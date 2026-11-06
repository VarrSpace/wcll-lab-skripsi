"""Experiment Runner (Tabel 3.7, Bab 3.7.2): linimasa delapan langkah satu run."""
import csv
import json
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml

from wcll import export, failure, forwarding, measurement, topology, traffic

ROOT = Path(__file__).resolve().parent.parent
CLIENT_MARGIN_S = 3  # trafik harus tetap berjalan sampai jendela pengukuran selesai


def find_todos(obj, prefix=""):
    if isinstance(obj, dict):
        return [t for k, v in obj.items() for t in find_todos(v, f"{prefix}{k}.")]
    if isinstance(obj, list):
        return [t for i, v in enumerate(obj) for t in find_todos(v, f"{prefix}{i}.")]
    return [prefix.rstrip(".")] if topology.is_todo(obj) else []


@dataclass
class Config:
    config_dir: Path
    params: dict
    traffic: dict
    smoke: bool
    data_dir: Path
    scenario_file: Path
    logs_dir: Path

    def topo(self, name):
        return topology.TopologyDef.load(self.config_dir / f"topo_{name}.yaml")

    @property
    def od_pairs(self):
        return self.traffic["pasangan_od"]

    def raw_dir(self):
        return self.data_dir / "raw"

    def processed_dir(self):
        return self.data_dir / "processed"


def load_config(config_dir):
    config_dir = Path(config_dir)
    params = yaml.safe_load((config_dir / "params.yaml").read_text())
    traffic_cfg = yaml.safe_load((config_dir / "traffic.yaml").read_text())
    smoke = bool(params.get("smoke"))
    if smoke:
        return Config(config_dir, params, traffic_cfg, True, ROOT / "data/smoke",
                      config_dir / "failure_scenarios.csv", ROOT / "data/smoke/logs")
    return Config(config_dir, params, traffic_cfg, False, ROOT / "data",
                  ROOT / "failure_scenarios.csv", ROOT / "logs")


def require_ready(cfg, topologies):
    """Run penuh ditolak bila ada TODO atau parameter di bawah batas metode."""
    problems = find_todos(cfg.params) + find_todos(cfg.traffic)
    capacities = set()
    for name in topologies:
        td = cfg.topo(name)
        problems += [f"topo_{name}.{t}" for t in find_todos({"capacity_mbps": td.capacity_mbps})]
        capacities.add(str(td.capacity_mbps))
    if problems:
        raise SystemExit("Masih ada nilai TODO: " + ", ".join(problems))
    if len(capacities) != 1:
        raise SystemExit(f"C_e harus sama pada semua topologi, ditemukan {capacities}")
    if not cfg.smoke:
        p = cfg.params
        if p["stabilisasi_s"] < 5 or p["jendela_s"] < 60 or p["jeda_pasca_trafik_s"] < 2:
            raise SystemExit("Parameter melanggar batas metode: stabilisasi >= 5, jendela >= 60, jeda >= 2")


def load_scenarios(cfg):
    with open(cfg.scenario_file, newline="") as fh:
        return list(csv.DictReader(fh))


def git_commit():
    git = ["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT)]
    commit = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(
        git + ["status", "--porcelain", "--", "cli.py", "wcll", "config", "failure_scenarios.csv"], text=True).strip()
    return commit, bool(dirty)


def has_freeze_tag():
    git = ["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT)]
    return subprocess.call(git + ["rev-parse", "-q", "--verify", "refs/tags/skenario-beku"],
                           stdout=subprocess.DEVNULL) == 0


def iso(epoch):
    return datetime.fromtimestamp(epoch, timezone.utc).isoformat()


def done_run_ids(cfg):
    path = cfg.raw_dir() / "run_metadata.csv"
    if not path.exists():
        return {}
    with open(path, newline="") as fh:
        rows = list(csv.DictReader(fh))
    return {r["run_id"]: r["catatan"] for r in rows}


def mn_cleanup():
    subprocess.call(["mn", "-c"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def run_one(cfg, scenario, level, repetition, run_id, commit, note=""):
    params = cfg.params
    td = cfg.topo(scenario["topologi"])
    failed = failure.parse_failed_links(scenario["tautan_gagal"])
    log_dir = cfg.logs_dir / run_id
    log_dir.mkdir(parents=True, exist_ok=True)
    phases, notes = {}, [note] if note else []
    mark = lambda name: phases.__setitem__(name, time.time())

    start = time.time()
    net, traffic_run, mpstat, mpstat_log = None, None, None, None
    samples, endpoint_rows, error = [], [], None
    paths, unreachable, ports = {}, [], None
    try:
        mark("1_startup")
        mn_cleanup()
        net = topology.build_network(td)
        ports = topology.port_map(td, net)
        topology.assert_secure(td)
        (log_dir / "port_map.json").write_text(json.dumps(ports, indent=1))

        mark("2_stabilisasi")
        time.sleep(params["stabilisasi_s"])

        mark("3_kegagalan_dan_aturan")
        states = failure.apply_failures(net, failed)
        paths, unreachable = forwarding.compute_paths(td, failed, cfg.od_pairs)
        flows = forwarding.build_flows(td, ports, cfg.od_pairs, paths)
        forwarding.install_flows(td, flows)
        raw_flows = forwarding.verify_flows(td, flows)
        (log_dir / "flows.txt").write_text("\n".join(f"== {s}\n{t}" for s, t in raw_flows.items()))
        (log_dir / "status_antarmuka_gagal.json").write_text(json.dumps(states, indent=1))

        mark("4_mulai_trafik")
        mpstat_log = open(log_dir / "mpstat.log", "w")
        mpstat = subprocess.Popen(["mpstat", "1"], stdout=mpstat_log, stderr=subprocess.STDOUT,
                                  env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
        traffic_run = traffic.TrafficRun(net, td, cfg.traffic, level, log_dir, run_id)
        duration = int(params["warmup_s"] + params["jendela_s"] + CLIENT_MARGIN_S)
        traffic_run.start(cfg.od_pairs, set(paths), duration)

        mark("5_warmup")
        time.sleep(params["warmup_s"])

        mark("6_jendela_pengukuran")
        samples = measurement.run_window(td.switches, ports, run_id, scenario["scenario_id"],
                                         params["jendela_s"], params["interval_sampling_s"])

        mark("7_henti_trafik")
        forced = traffic_run.stop()
        if forced:
            notes.append("iperf3 dihentikan paksa: " + ",".join(forced))
        time.sleep(params["jeda_pasca_trafik_s"])
        tc_stats = []
        for link in ports["links"]:
            for iface in (link["iface_a"], link["iface_b"]):
                tc_stats.append(f"== {iface}\n" + subprocess.run(
                    ["tc", "-s", "qdisc", "show", "dev", iface], capture_output=True, text=True).stdout)
        (log_dir / "tc_qdisc.txt").write_text("\n".join(tc_stats))
        endpoint_rows, problems = traffic_run.results(cfg.od_pairs)
        if problems:
            notes.append("iperf3: " + "; ".join(problems))
    except Exception as exc:  # run gagal tetap dicatat, tidak dihapus
        error = f"{type(exc).__name__}: {exc}"
        if traffic_run is not None:
            traffic_run.stop(deadline_s=1)
    finally:
        mark("8_cleanup")
        if mpstat is not None:
            mpstat.terminate()
            mpstat.wait()
            mpstat_log.close()
        if net is not None:
            try:
                failure.restore_failures(net, failed)
                forwarding.clear_flows(td)
                net.stop()
            except Exception as exc:
                notes.append(f"cleanup: {exc}")
        mn_cleanup()
        mark("selesai")
    end = time.time()
    (log_dir / "linimasa.json").write_text(json.dumps({k: iso(v) for k, v in phases.items()}, indent=1))

    raw = cfg.raw_dir()
    if error is None:
        paths_dir = raw / "paths"
        paths_dir.mkdir(parents=True, exist_ok=True)
        (paths_dir / f"{run_id}.json").write_text(json.dumps(
            {"od": [o["id"] for o in cfg.od_pairs], "paths": paths, "unreachable": unreachable}, indent=1))
        export.append_rows(raw, "link_counter_raw.csv", samples)
        export.append_rows(raw, "traffic_endpoints.csv", endpoint_rows)
    else:
        notes.insert(0, "GAGAL: " + error)
    export.append_rows(raw, "run_metadata.csv", [{
        "run_id": run_id, "timestamp_mulai": iso(start), "timestamp_selesai": iso(end),
        "topologi": scenario["topologi"], "scenario_id": scenario["scenario_id"], "k": scenario["k"],
        "tingkat_trafik": level, "repetisi_ke": repetition, "seed": scenario.get("seed", ""),
        "commit_kode": commit, "warmup_s": params["warmup_s"], "durasi_ukur_s": params["jendela_s"],
        "interval_sampling_s": params["interval_sampling_s"], "catatan": " | ".join(notes),
    }])
    return {"run_id": run_id, "error": error, "durasi_s": end - start, "catatan": notes}


def parse_mpstat(text):
    """(idle, steal) per detik; baris Average diabaikan."""
    samples = []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 12 and parts[1] == "all" and not parts[0].startswith("Average"):
            samples.append((float(parts[-1]), float(parts[8])))
    return samples


def tiebreak_rows(cfg, topologies):
    """OD dengan lebih dari satu jalur terpendek pada setiap G tanpa F_s, k = 0, 1, 2."""
    import itertools

    import networkx as nx

    rows = []
    for name in topologies:
        td = cfg.topo(name)
        for k in (0, 1, 2):
            for combo in itertools.combinations(td.links, k):
                failed = [(a, b) for a, b, _ in combo]
                active = td.graph()
                active.remove_edges_from(failed)
                paths, _ = forwarding.compute_paths(td, failed, cfg.od_pairs)
                for od in cfg.od_pairs:
                    if od["id"] not in paths:
                        continue
                    a, b = td.hosts[od["src"]], td.hosts[od["dst"]]
                    options = sorted("-".join(p) for p in nx.all_shortest_paths(active, a, b, weight="weight"))
                    if len(options) > 1:
                        rows.append({"topologi": name, "k": k, "tautan_gagal": ";".join(f"{x}-{y}" for x, y in failed),
                                     "pasangan_od": od["id"], "jumlah_jalur_terpendek": len(options),
                                     "jalur_terpilih": "-".join(paths[od["id"]]), "semua_jalur": " | ".join(options)})
    return rows


def pilot_case(cfg, td, capacity, ods, rate_mbps, label, window_s, raw_dir, cpu_log, commit, repetition=None, failed=()):
    """Satu kasus pilot. Nilai durasi di sini khusus pilot, bukan parameter final."""
    import pandas as pd

    from wcll import analysis

    td.capacity_mbps = capacity
    case = f"{td.name}_C{capacity:g}_{label}" + (f"_r{repetition:02d}" if repetition else "")
    log_dir = raw_dir / case
    log_dir.mkdir(parents=True, exist_ok=True)
    row = {"kasus": case, "topologi": td.name, "C_e_mbps": capacity, "uji": label, "jumlah_od": len(ods),
           "laju_per_od_mbps": rate_mbps, "repetisi": repetition or "",
           "tautan_gagal": ";".join(f"{a}-{b}" for a, b in failed), "commit_kode": commit, "galat": ""}
    t_start = time.time()
    mn_cleanup()
    net = None
    try:
        net = topology.build_network(td)
        ports = topology.port_map(td, net)
        topology.assert_secure(td)
        row["startup_s"] = round(time.time() - t_start, 2)
        probe = ports["links"][0]["iface_a"]
        row["tc_kelas_antar_switch"] = subprocess.run(
            ["tc", "class", "show", "dev", probe], capture_output=True, text=True).stdout.strip()[:70]
        host_iface = next(iter(ports["hosts"].values()))["iface"]
        row["qdisc_host_switch"] = subprocess.run(
            ["tc", "qdisc", "show", "dev", host_iface], capture_output=True, text=True).stdout.strip()[:40]
        time.sleep(5)
        failure.apply_failures(net, list(failed))
        paths, lost = forwarding.compute_paths(td, list(failed), ods)
        flows = forwarding.build_flows(td, ports, ods, paths)
        forwarding.install_flows(td, flows)
        forwarding.verify_flows(td, flows)
        row["r_od_graf_pct"] = (len(ods) - len(lost)) / len(ods) * 100
        ok = 0
        for od in ods:
            reply = net[od["src"]].cmd(f"ping -c 2 -W 2 {td.host_ip(od['dst'])}")
            ok += " 0% packet loss" in reply
        row["r_od_ping_pct"] = ok / len(ods) * 100

        cfg_case = {"base_port": cfg.traffic.get("base_port", 5201), "laju_mbps": {label: rate_mbps}}
        run = traffic.TrafficRun(net, td, cfg_case, label, log_dir, case)
        run.start(ods, set(paths), 5 + window_s + CLIENT_MARGIN_S)
        time.sleep(5)
        row["t_mulai_jendela"] = time.time()
        mpstat = subprocess.Popen(["mpstat", "1", str(window_s)], stdout=subprocess.PIPE, text=True,
                                  env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
        samples = measurement.run_window(td.switches, ports, case, case, window_s, 1)
        row["t_akhir_jendela"] = time.time()
        output = mpstat.communicate()[0]
        forced = run.stop()
        time.sleep(2)
        endpoints, problems = run.results(ods)
        row["galat"] = "; ".join(problems + ([f"dihentikan paksa {forced}"] if forced else []))
        export.append_rows(raw_dir, "link_counter_raw.csv", samples)
        export.append_rows(raw_dir, "traffic_endpoints.csv", endpoints)
        with open(cpu_log, "a") as fh:
            fh.write(f"=== {case}\n{output}\n")
        cpu = parse_mpstat(output)
        row["vm_idle_min_pct"] = min(c[0] for c in cpu)
        row["vm_idle_rerata_pct"] = round(sum(c[0] for c in cpu) / len(cpu), 2)
        row["vm_steal_maks_pct"] = max(c[1] for c in cpu)

        frame = pd.DataFrame(samples)
        for col in ("timestamp", "tx_bytes_a", "tx_bytes_b", "tx_dropped_a", "tx_dropped_b"):
            frame[col] = pd.to_numeric(frame[col])
        util = analysis.utilization_from_counters(frame, {case: capacity * 1e6})
        top = util.loc[util["utilisasi_pct"].idxmax()]
        row["arah_tertinggi"] = top["arah"]
        row["bitrate_tertinggi_mbps"] = round(top["bitrate_bps"] / 1e6, 4)
        row["utilisasi_tertinggi_pct"] = round(top["utilisasi_pct"], 3)
        got = pd.DataFrame(endpoints)
        row["diterima_total_mbps"] = round(pd.to_numeric(got["laju_diterima_bps"]).sum() / 1e6, 3)
        row["diminta_total_mbps"] = round(rate_mbps * len(ods), 3)
        row["loss_maks_pct"] = pd.to_numeric(got["loss_pct"]).max()
        row["rasio_diterima_min_pct"] = round(
            (pd.to_numeric(got["laju_diterima_bps"]) / pd.to_numeric(got["laju_diminta_bps"])).min() * 100, 3)
        ordered = frame.sort_values("timestamp")
        last, first = ordered.groupby("link_id").last(), ordered.groupby("link_id").first()
        row["tx_dropped_ovs"] = int((last["tx_dropped_a"] - first["tx_dropped_a"]
                                     + last["tx_dropped_b"] - first["tx_dropped_b"]).sum())
        qdisc = []
        for link in ports["links"]:
            for iface in (link["iface_a"], link["iface_b"]):
                qdisc.append(f"== {iface}\n" + subprocess.run(["tc", "-s", "qdisc", "show", "dev", iface],
                                                              capture_output=True, text=True).stdout)
        (log_dir / "tc_qdisc.txt").write_text("\n".join(qdisc))
    except Exception as exc:
        row["galat"] = f"{type(exc).__name__}: {exc}"
    finally:
        t_cleanup = time.time()
        if net is not None:
            try:
                net.stop()
            except Exception as exc:
                row["galat"] += f" | cleanup: {exc}"
        mn_cleanup()
        row["cleanup_s"] = round(time.time() - t_cleanup, 2)
    return row


def run_pilot1(cfg, topologies, capacities, window_s=30):
    import pandas as pd

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode atau konfigurasi belum di-commit; Pilot 1 ditolak.")
    out = cfg.data_dir / "pilot"
    raw_dir = out / "pilot1_raw"
    if raw_dir.exists():
        raise SystemExit(f"{raw_dir} sudah ada; data pilot tidak ditimpa.")
    raw_dir.mkdir(parents=True)
    cpu_log = out / "pilot1_cpu.log"
    unit = {od["id"]: 1 for od in cfg.od_pairs}
    n_max = 0
    for name in topologies:
        paths, _ = forwarding.compute_paths(cfg.topo(name), [], cfg.od_pairs)
        n_max = max(n_max, int(max(traffic.demanded_load(paths, unit).values())))
    single = [od for od in cfg.od_pairs if od["id"] == "OD-7"]
    target = cfg.traffic["target_wcll_pct"]["tinggi"]
    rows = []
    for capacity in capacities:
        for name in topologies:
            for label, ods, rate in (("aliran_tunggal", single, capacity * 1.05),
                                     ("trafik_tinggi", cfg.od_pairs, traffic.rate_for_target(target, capacity, n_max))):
                row = pilot_case(cfg, cfg.topo(name), capacity, ods, rate, label, window_s, raw_dir, cpu_log, commit)
                rows.append(row)
                print({k: row.get(k) for k in ("kasus", "utilisasi_tertinggi_pct", "vm_idle_min_pct", "loss_maks_pct",
                                               "r_od_ping_pct", "galat")}, flush=True)
                pd.DataFrame(rows).to_csv(out / "pilot1_capacity.csv", index=False)
    return rows


def heaviest_single_failure(cfg, td):
    """Kegagalan k = 1 tanpa OD terputus dengan n terbesar; khusus uji CPU Pilot 2."""
    unit = {od["id"]: 1 for od in cfg.od_pairs}
    best, best_n = None, -1
    for a, b, _ in td.links:
        paths, lost = forwarding.compute_paths(td, [(a, b)], cfg.od_pairs)
        if lost:
            continue
        n = int(max(traffic.demanded_load(paths, unit).values()))
        if n > best_n:
            best, best_n = (a, b), n
    return best, best_n


def run_pilot2(cfg, topologies, repetitions=3, window_s=30):
    import pandas as pd

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode atau konfigurasi belum di-commit; Pilot 2 ditolak.")
    out = cfg.data_dir / "pilot"
    raw_dir = out / "pilot2_raw"
    if raw_dir.exists():
        raise SystemExit(f"{raw_dir} sudah ada; data pilot tidak ditimpa.")
    raw_dir.mkdir(parents=True)
    cpu_log = out / "pilot2_cpu.log"
    rows = []

    def record(row):
        rows.append(row)
        print({k: row.get(k) for k in ("kasus", "utilisasi_tertinggi_pct", "loss_maks_pct", "rasio_diterima_min_pct",
                                       "vm_idle_min_pct", "galat")}, flush=True)
        pd.DataFrame(rows).to_csv(out / "pilot2_rates.csv", index=False)

    for name in topologies:
        capacity = cfg.topo(name).capacity_mbps
        for level, rate in cfg.traffic["laju_mbps"].items():
            for rep in range(1, repetitions + 1):
                record(pilot_case(cfg, cfg.topo(name), capacity, cfg.od_pairs, rate, level, window_s, raw_dir, cpu_log,
                                  commit, repetition=rep))
    for name in topologies:
        td = cfg.topo(name)
        link, n = heaviest_single_failure(cfg, td)
        print(f"Uji CPU {name}: gagal {link}, n = {n}", flush=True)
        record(pilot_case(cfg, cfg.topo(name), td.capacity_mbps, cfg.od_pairs, cfg.traffic["laju_mbps"]["tinggi"],
                          "uji_cpu_k1", window_s, raw_dir, cpu_log, commit, failed=(link,)))
    return rows


def pilot3_case(cfg, td, level, rate_mbps, repetition, raw_dir, cpu_log, commit, traffic_s, pre_s=3, post_s=5):
    """Deret counter dari sebelum trafik mulai sampai sesudah trafik berhenti, k = 0."""
    import threading

    case = f"{td.name}_{level}_r{repetition:02d}"
    log_dir = raw_dir / case
    log_dir.mkdir(parents=True, exist_ok=True)
    row = {"kasus": case, "topologi": td.name, "tingkat_trafik": level, "repetisi": repetition,
           "C_e_mbps": td.capacity_mbps, "laju_per_od_mbps": rate_mbps, "durasi_trafik_s": traffic_s,
           "commit_kode": commit, "galat": ""}
    samples, sampler_errors = [], []
    t_start = time.time()
    mn_cleanup()
    net = None
    try:
        net = topology.build_network(td)
        ports = topology.port_map(td, net)
        topology.assert_secure(td)
        row["startup_s"] = round(time.time() - t_start, 3)
        time.sleep(5)
        t_rules = time.time()
        paths, lost = forwarding.compute_paths(td, [], cfg.od_pairs)
        if lost:
            raise RuntimeError(f"OD terputus pada k = 0: {lost}")
        flows = forwarding.build_flows(td, ports, cfg.od_pairs, paths)
        forwarding.install_flows(td, flows)
        forwarding.verify_flows(td, flows)
        row["pasang_aturan_s"] = round(time.time() - t_rules, 3)

        def sample():
            try:
                samples.extend(measurement.run_window(td.switches, ports, case, case,
                                                      pre_s + traffic_s + post_s, 1))
            except Exception as exc:
                sampler_errors.append(f"{type(exc).__name__}: {exc}")

        cfg_case = {"base_port": cfg.traffic.get("base_port", 5201), "laju_mbps": {level: rate_mbps}}
        run = traffic.TrafficRun(net, td, cfg_case, level, log_dir, case)
        sampler = threading.Thread(target=sample)
        sampler.start()
        time.sleep(pre_s)
        mpstat = subprocess.Popen(["mpstat", "1", str(traffic_s)], stdout=subprocess.PIPE, text=True,
                                  env={"LC_ALL": "C", "PATH": "/usr/bin:/bin"})
        row["t_mulai_jendela"] = time.time()
        run.start(cfg.od_pairs, set(paths), traffic_s)
        row["t_mulai_trafik"] = time.time()
        sampler.join()
        row["t_akhir_jendela"] = time.time()
        output = mpstat.communicate()[0]
        forced = run.stop()
        time.sleep(2)
        endpoints, problems = run.results(cfg.od_pairs)
        row["galat"] = "; ".join(sampler_errors + problems + ([f"dihentikan paksa {forced}"] if forced else []))
        if samples:
            export.append_rows(raw_dir, "link_counter_raw.csv", samples)
        export.append_rows(raw_dir, "traffic_endpoints.csv", endpoints)
        with open(cpu_log, "a") as fh:
            fh.write(f"=== {case}\n{output}\n")
        cpu = parse_mpstat(output)
        row["vm_idle_min_pct"] = min(c[0] for c in cpu)
        row["vm_idle_rerata_pct"] = round(sum(c[0] for c in cpu) / len(cpu), 2)
        row["vm_steal_maks_pct"] = max(c[1] for c in cpu)
        row["loss_maks_pct"] = max(float(e["loss_pct"]) for e in endpoints if e["loss_pct"] != "")
    except Exception as exc:
        row["galat"] = f"{type(exc).__name__}: {exc}"
    finally:
        t_cleanup = time.time()
        if net is not None:
            try:
                forwarding.clear_flows(td)
                net.stop()
            except Exception as exc:
                row["galat"] += f" | cleanup: {exc}"
        mn_cleanup()
        row["cleanup_s"] = round(time.time() - t_cleanup, 3)
        row["total_s"] = round(time.time() - t_start, 3)
    return row


def run_pilot3(cfg, topologies, levels=("tinggi", "rendah"), repetitions=5, traffic_s=120):
    import pandas as pd

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode atau konfigurasi belum di-commit; Pilot 3 ditolak.")
    out = cfg.data_dir / "pilot"
    raw_dir = out / "pilot3_raw"
    if raw_dir.exists():
        raise SystemExit(f"{raw_dir} sudah ada; data pilot tidak ditimpa.")
    raw_dir.mkdir(parents=True)
    rows = []
    for level in levels:
        for name in topologies:
            for rep in range(1, repetitions + 1):
                row = pilot3_case(cfg, cfg.topo(name), level, cfg.traffic["laju_mbps"][level], rep, raw_dir,
                                  out / "pilot3_cpu.log", commit, traffic_s)
                rows.append(row)
                print({k: row.get(k) for k in ("kasus", "total_s", "vm_idle_min_pct", "loss_maks_pct", "galat")},
                      flush=True)
                pd.DataFrame(rows).to_csv(out / "pilot3_durations.csv", index=False)
    return rows


def run_matrix(cfg, scenario_ids=None, levels=None, repetitions=None, allow_dirty=False):
    scenarios = load_scenarios(cfg)
    if scenario_ids:
        scenarios = [s for s in scenarios if s["scenario_id"] in scenario_ids]
        missing = set(scenario_ids) - {s["scenario_id"] for s in scenarios}
        if missing:
            raise SystemExit(f"Skenario tidak ada di daftar: {sorted(missing)}")
    require_ready(cfg, sorted({s["topologi"] for s in scenarios}))
    commit, dirty = git_commit()
    note = ""
    if dirty:
        if not (allow_dirty or cfg.smoke):
            raise SystemExit("Kode atau konfigurasi belum di-commit; run ditolak.")
        note = "kode tidak bersih saat run"
    if not cfg.smoke and not has_freeze_tag():
        raise SystemExit("Tag skenario-beku belum ada; eksperimen penuh ditolak.")
    levels = levels or list(cfg.traffic["laju_mbps"])
    repetitions = repetitions or cfg.params["repetisi"]
    history = done_run_ids(cfg)
    results = []
    for scenario in scenarios:
        for level in levels:
            for rep in range(1, repetitions + 1):
                base_id = f"{scenario['scenario_id']}_{level}_r{rep:02d}"
                attempts = {k: v for k, v in history.items() if k == base_id or k.startswith(base_id + "_a")}
                if any(not v.startswith("GAGAL") for v in attempts.values()):
                    continue  # dukungan --resume: run berhasil tidak diulang
                run_id = base_id if not attempts else f"{base_id}_a{len(attempts) + 1}"
                result = run_one(cfg, scenario, level, rep, run_id, commit, note)
                results.append(result)
                status = "GAGAL " + result["error"] if result["error"] else "ok"
                print(f"{run_id}: {status} ({result['durasi_s']:.1f} s)", flush=True)
    return results
