"""Experiment Runner (Tabel 3.7, Bab 3.7.2): linimasa delapan langkah satu run."""
import csv
import json
import re
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import yaml

from wcll import export, failure, forwarding, measurement, topology, traffic

ROOT = Path(__file__).resolve().parent.parent
CLIENT_MARGIN_S = 3  # trafik harus tetap berjalan sampai jendela pengukuran selesai
# Pengaman fidelity. Run sehat pada linimasa final minimal 99,90%; saat CPU laptop terganggu 99,72% dan 74%.
MIN_RECEIVED_PCT = 99.8
# Simpangan utilisasi terukur terhadap yang dihitung dari jalur, untuk beban di bawah C_e. Lihat demand_deviation.
MAX_DEVIATION_POINTS = 0.1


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

    @property
    def supplement_file(self):
        """Daftar pelengkap seluruh kombinasi k = 2 (permintaan pembimbing); daftar beku tidak diubah."""
        return self.scenario_file.with_name("failure_scenarios_k2_lengkap.csv")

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


CAKUPAN = ("beku", "pelengkap", "lengkap")
SUPPLEMENT_TAG = "skenario-k2-lengkap"


def load_scenarios(cfg, cakupan="beku"):
    """beku: daftar yang dibekukan sebelum eksperimen; pelengkap: kombinasi k = 2 tambahan; lengkap: keduanya."""
    if cakupan not in CAKUPAN:
        raise ValueError(f"cakupan {cakupan} tidak dikenal")
    rows = []
    if cakupan in ("beku", "lengkap"):
        with open(cfg.scenario_file, newline="") as fh:
            rows += list(csv.DictReader(fh))
    if cakupan in ("pelengkap", "lengkap"):
        if not cfg.supplement_file.exists():
            raise SystemExit(f"{cfg.supplement_file.name} belum dibuat (cli.py freeze --pelengkap-k2)")
        with open(cfg.supplement_file, newline="") as fh:
            rows += list(csv.DictReader(fh))
    ids = [r["scenario_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit("scenario_id ganda antara daftar beku dan daftar pelengkap")
    return rows


def git_commit():
    git = ["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT)]
    commit = subprocess.check_output(git + ["rev-parse", "HEAD"], text=True).strip()
    dirty = subprocess.check_output(
        git + ["status", "--porcelain", "--", "cli.py", "wcll", "config", "failure_scenarios.csv"], text=True).strip()
    return commit, bool(dirty)


def has_freeze_tag(tag="skenario-beku"):
    git = ["git", "-c", f"safe.directory={ROOT}", "-C", str(ROOT)]
    return subprocess.call(git + ["rev-parse", "-q", "--verify", f"refs/tags/{tag}"],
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


def lowest_received_pct(endpoint_rows):
    """Rasio terendah laju diterima terhadap diminta; OD terputus (kosong) dilewati."""
    ratios = [float(r["laju_diterima_bps"]) / float(r["laju_diminta_bps"]) * 100
              for r in endpoint_rows if r["laju_diterima_bps"] != ""]
    return min(ratios) if ratios else None


def demand_deviation(samples, paths, rate_mbps, capacity_mbps, header_ratio):
    """Simpangan terbesar (poin) utilisasi per arah terhadap n x laju x rasio header / C_e, pada arah yang terpakai.

    Hanya bermakna saat beban diminta di bawah C_e. Mendeteksi VM yang kekurangan CPU; bukan ukuran hasil.
    """
    load = traffic.demanded_load(paths, {od: 1 for od in paths})
    first, last = {}, {}
    for row in sorted(samples, key=lambda r: float(r["timestamp"])):
        first.setdefault(row["link_id"], row)
        last[row["link_id"]] = row
    worst = 0.0
    for link, start in first.items():
        end = last[link]
        elapsed = float(end["timestamp"]) - float(start["timestamp"])
        for side, src, dst in (("a", start["endpoint_a"], start["endpoint_b"]), ("b", start["endpoint_b"], start["endpoint_a"])):
            if (src, dst) not in load:
                continue
            bits = 8 * (float(end[f"tx_bytes_{side}"]) - float(start[f"tx_bytes_{side}"]))
            measured = bits / elapsed / (capacity_mbps * 1e6) * 100
            expected = load[(src, dst)] * rate_mbps * header_ratio / capacity_mbps * 100
            worst = max(worst, abs(measured - expected))
    return worst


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
        timing = []
        samples = measurement.run_window(td.switches, ports, run_id, scenario["scenario_id"],
                                         params["jendela_s"], params["interval_sampling_s"], timing)
        export.write_rows(log_dir / "waktu_baca_switch.csv", timing, ["sampel", "switch", "t_mulai", "t_selesai"])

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
        low = lowest_received_pct(endpoint_rows)
        if low is not None and low < MIN_RECEIVED_PCT:
            notes.append(f"PERIKSA: laju diterima minimum {low:.2f}% di bawah {MIN_RECEIVED_PCT}%")
        if paths and samples:
            off = demand_deviation(samples, paths, traffic_run.bps / 1e6, float(td.capacity_mbps),
                                   float(params.get("rasio_counter_iperf", 1.029)))
            if off > MAX_DEVIATION_POINTS:
                notes.append(f"PERIKSA: simpangan utilisasi {off:.3f} poin di atas {MAX_DEVIATION_POINTS}")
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


# Nilai t 0,975 untuk derajat bebas 1-29 (tabel distribusi t baku).
T_975 = [12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228, 2.201, 2.179, 2.160, 2.145, 2.131,
         2.120, 2.110, 2.101, 2.093, 2.086, 2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045]


def repetition_statistics(values):
    """Rerata, median, simpangan baku, CoV, dan setengah lebar IK 95% (distribusi t) untuk n >= 2."""
    import statistics

    n = len(values)
    mean = statistics.mean(values)
    std = statistics.stdev(values)
    half = T_975[n - 2] * std / n ** 0.5 if n <= 30 else 1.96 * std / n ** 0.5
    return {"n": n, "rerata_pct": mean, "median_pct": statistics.median(values), "std_pct": std,
            "cov_pct": std / mean * 100 if mean else float("nan"), "ik95_setengah_pct": half}


def median_is_stable(values, lookback=5, tolerance_pct=0.5):
    """Median dianggap stabil bila median n, n-1, ..., n-lookback+1 berbeda paling banyak toleransi."""
    import statistics

    if len(values) < lookback:
        return False
    medians = [statistics.median(values[:len(values) - i]) for i in range(lookback)]
    return (max(medians) - min(medians)) / statistics.median(values) * 100 <= tolerance_pct


def repetition_criterion_met(values, cov_limit=2.0):
    return len(values) >= 2 and repetition_statistics(values)["cov_pct"] <= cov_limit and median_is_stable(values)


def scenario_budget(td_a, td_b, top_link="s1-s2"):
    """n_1,T dan batas m per kelas dari rumus panduan; tautan tertinggi baseline dari data."""
    result = {}
    for td in (td_a, td_b):
        g = td.graph()
        critical = topology.bridges(g) | topology.min_cut_union(g)[2] | {top_link}
        others = [g.edges[e]["link_id"] for e in g.edges() if g.edges[e]["link_id"] not in critical]
        c, o = len(critical), len(others)
        result[td.name] = {"tautan_kritis": c, "tautan_non_kritis": o, "n_1": c + min(c, o),
                           "maks_kritis_kritis": c * (c - 1) // 2, "maks_kritis_acak": c * o,
                           "maks_acak_acak": o * (o - 1) // 2}
    return result


def pilot4_conditions(cfg, topologies):
    """Baseline dan kondisi terberat yang diukur, keduanya taraf tinggi."""
    out = []
    for name in topologies:
        td = cfg.topo(name)
        link, _ = heaviest_single_failure(cfg, td)
        out.append({"scenario_id": f"{name}-k0", "topologi": name, "k": "0", "tautan_gagal": "", "seed": ""})
        out.append({"scenario_id": f"{name}-k1-terberat", "topologi": name, "k": "1",
                    "tautan_gagal": topology.link_id(*link), "seed": ""})
    return out


def run_pilot4(cfg, topologies, minimum=10, maximum=30, level="tinggi"):
    """Tambah repetisi sampai kriteria terpenuhi, minimal `minimum`, batas atas `maximum`. Bisa dilanjutkan."""
    from dataclasses import replace

    import pandas as pd

    from wcll import analysis

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode atau konfigurasi belum di-commit; Pilot 4 ditolak.")
    base = cfg.data_dir / "pilot" / "pilot4_raw"
    local = replace(cfg, data_dir=base, logs_dir=base / "logs")
    capacity = None
    failures = 0
    for scenario in pilot4_conditions(cfg, topologies):
        td = cfg.topo(scenario["topologi"])
        capacity = td.capacity_bps()
        rep = 0
        while True:
            history = done_run_ids(local)
            rep = sum(1 for rid, note in history.items()
                      if rid.startswith(f"{scenario['scenario_id']}_{level}_") and not note.startswith("GAGAL"))
            values = pilot4_values(local, scenario["scenario_id"], level, capacity) if rep else []
            if rep >= maximum or (rep >= minimum and repetition_criterion_met(values)):
                print(f"{scenario['scenario_id']}: berhenti pada n = {rep}", flush=True)
                break
            attempts = sum(1 for rid in history if rid.startswith(f"{scenario['scenario_id']}_{level}_"))
            run_id = f"{scenario['scenario_id']}_{level}_r{attempts + 1:02d}"
            result = run_one(local, scenario, level, rep + 1, run_id, commit)
            print(f"{run_id}: {'GAGAL ' + result['error'] if result['error'] else 'ok'} ({result['durasi_s']:.1f} s)",
                  flush=True)
            if result["error"]:
                failures += 1
                if failures >= 3:
                    raise SystemExit("Tiga run gagal; Pilot 4 dihentikan untuk diperiksa.")
    return local


def pilot4_values(local, scenario_id, level, capacity_bps):
    import pandas as pd

    from wcll import analysis

    meta = pd.read_csv(local.raw_dir() / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    meta = meta[(meta["scenario_id"] == scenario_id) & (meta["tingkat_trafik"] == level)
                & ~meta["catatan"].str.startswith("GAGAL")]
    raw = pd.read_csv(local.raw_dir() / "link_counter_raw.csv")
    raw = raw[raw["run_id"].isin(meta["run_id"])]
    util = analysis.utilization_from_counters(raw, {r: capacity_bps for r in meta["run_id"]})
    peak = util.groupby("run_id")["utilisasi_pct"].max()
    return [float(peak[r]) for r in meta["run_id"]]


def pilot4_report(cfg, topologies, level="tinggi", budget_hours=(4, 8, 12, 24, 48)):
    """Tabel CoV per n, durasi run, kebisingan antar-tautan setara, dan anggaran skenario."""
    from dataclasses import replace
    from datetime import datetime

    import pandas as pd

    from wcll import analysis

    out = cfg.data_dir / "pilot"
    base = out / "pilot4_raw"
    local = replace(cfg, data_dir=base, logs_dir=base / "logs")
    meta = pd.read_csv(local.raw_dir() / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    good = meta[~meta["catatan"].str.startswith("GAGAL")]
    rows, picks, run_rows, spread_rows = [], [], [], []
    for scenario in pilot4_conditions(cfg, topologies):
        capacity = cfg.topo(scenario["topologi"]).capacity_bps()
        values = pilot4_values(local, scenario["scenario_id"], level, capacity)
        pick = None
        for n in range(2, len(values) + 1):
            stats = repetition_statistics(values[:n])
            met = repetition_criterion_met(values[:n])
            rows.append({"scenario_id": scenario["scenario_id"], "tautan_gagal": scenario["tautan_gagal"],
                         "median_stabil": median_is_stable(values[:n]), "kriteria_terpenuhi": met, **stats})
            if met and pick is None:
                pick = n
        picks.append({"scenario_id": scenario["scenario_id"], "n_dijalankan": len(values),
                      "repetisi_terkecil_memenuhi": pick, **repetition_statistics(values)})
    pd.DataFrame(rows).to_csv(out / "pilot4_cov.csv", index=False)
    picks = pd.DataFrame(picks)
    picks.to_csv(out / "pilot4_ringkasan.csv", index=False)

    raw = pd.read_csv(local.raw_dir() / "link_counter_raw.csv")
    raw = raw[raw["run_id"].isin(good["run_id"])]
    for run in good.itertuples():
        info = json.loads((local.raw_dir() / "paths" / f"{run.run_id}.json").read_text())
        unit = {od: 1 for od in info["paths"]}
        load = traffic.demanded_load(info["paths"], unit)
        capacity = cfg.topo(run.topologi).capacity_bps()
        util = analysis.utilization_from_counters(raw[raw["run_id"] == run.run_id], {run.run_id: capacity})
        by_dir = util.set_index("arah")["utilisasi_pct"]
        groups = {}
        for (a, b), n in load.items():
            groups.setdefault(int(n), []).append(by_dir[f"{a}->{b}"])
        for n, members in groups.items():
            if len(members) > 1:
                spread_rows.append({"run_id": run.run_id, "n_aliran": n, "jumlah_arah": len(members),
                                    "rentang_poin": max(members) - min(members)})
        timeline = json.loads((local.logs_dir / run.run_id / "linimasa.json").read_text())
        epoch = {k: datetime.fromisoformat(v).timestamp() for k, v in timeline.items()}
        cpu = parse_mpstat((local.logs_dir / run.run_id / "mpstat.log").read_text())
        run_rows.append({"kasus": run.run_id, "scenario_id": run.scenario_id, "t_mulai_jendela": epoch["6_jendela_pengukuran"],
                         "t_akhir_jendela": epoch["7_henti_trafik"], "startup_s": epoch["2_stabilisasi"] - epoch["1_startup"],
                         "cleanup_s": epoch["selesai"] - epoch["8_cleanup"], "total_s": epoch["selesai"] - epoch["1_startup"],
                         "vm_idle_min_pct": min(c[0] for c in cpu), "vm_steal_maks_pct": max(c[1] for c in cpu)})
    runs = pd.DataFrame(run_rows)
    runs.to_csv(out / "pilot4_runs.csv", index=False)
    spread = pd.DataFrame(spread_rows)
    spread.to_csv(out / "pilot4_seri.csv", index=False)

    limits = scenario_budget(cfg.topo("A"), cfg.topo("B"))
    t_run = runs["total_s"].mean()
    r_used = int(picks["repetisi_terkecil_memenuhi"].max()) if picks["repetisi_terkecil_memenuhi"].notna().all() else None
    budget = []
    if r_used:
        for hours in budget_hours:
            m_cap = min(limits[t]["maks_kritis_kritis"] for t in limits)
            ka_cap = min(limits[t]["maks_kritis_acak"] for t in limits)
            n1a, n1b = limits["A"]["n_1"], limits["B"]["n_1"]
            # acak+acak dibatasi kombinasi yang ada; m berlaku untuk kritis+kritis dan kritis+acak.
            aa = min(limits[t]["maks_acak_acak"] for t in limits)
            best = None
            for m in range(1, min(m_cap, ka_cap) + 1):
                aa_used = min(m, aa)
                n_run = 3 * r_used * ((1 + n1a + 2 * m + aa_used) + (1 + n1b + 2 * m + aa_used))
                if n_run * t_run <= hours * 3600:
                    best = (m, aa_used, n_run)
            row = {"W_jam": hours, "repetisi": r_used, "t_run_s": round(t_run, 1), "n_1_A": n1a, "n_1_B": n1b}
            if best:
                row.update({"m_kritis_kritis_dan_kritis_acak": best[0], "acak_acak": best[1], "N_run": best[2],
                            "durasi_jam": round(best[2] * t_run / 3600, 2)})
            else:
                row.update({"m_kritis_kritis_dan_kritis_acak": "", "acak_acak": "", "N_run": "",
                            "durasi_jam": "tidak cukup untuk m = 1"})
            budget.append(row)
    pd.DataFrame(budget).to_csv(out / "pilot4_budget.csv", index=False)
    return {"ringkasan": picks, "batas": limits, "anggaran": pd.DataFrame(budget), "runs": runs, "seri": spread}


def run_pilot5(cfg, topologies, levels=("rendah", "sedang"), repetitions=5):
    """Baseline dengan linimasa final; taraf tinggi memakai data Pilot 4."""
    from dataclasses import replace

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode atau konfigurasi belum di-commit; Pilot 5 ditolak.")
    base = cfg.data_dir / "pilot" / "pilot5_raw"
    local = replace(cfg, data_dir=base, logs_dir=base / "logs")
    failures = 0
    for name in topologies:
        scenario = {"scenario_id": f"{name}-k0", "topologi": name, "k": "0", "tautan_gagal": "", "seed": ""}
        for level in levels:
            for rep in range(1, repetitions + 1):
                run_id = f"{name}-k0_{level}_r{rep:02d}"
                if run_id in done_run_ids(local):
                    continue
                result = run_one(local, scenario, level, rep, run_id, commit)
                print(f"{run_id}: {'GAGAL ' + result['error'] if result['error'] else 'ok'} "
                      f"({result['durasi_s']:.1f} s)", flush=True)
                if result["error"]:
                    failures += 1
                    if failures >= 3:
                        raise SystemExit("Tiga run gagal; Pilot 5 dihentikan untuk diperiksa.")
    return local


# Validasi Tahap 6 (Tabel 3.10) -----------------------------------------------------------------


def parse_ports_desc(text):
    """{nomor_port: teks blok} dari dump-ports-desc --no-names."""
    blocks, current = {}, None
    for line in text.splitlines():
        match = re.match(r"\s*(\d+|LOCAL)(?:\([^)]*\))?:", line)
        if match:
            current = match.group(1)
            blocks[current] = line
        elif current is not None:
            blocks[current] += "\n" + line
    return {int(k): v for k, v in blocks.items() if k.isdigit()}


def port_is_down(block):
    return "LINK_DOWN" in block or "PORT_DOWN" in block


def parse_tc_dropped(text):
    """Jumlah paket dibuang per antarmuka dari berkas tc_qdisc.txt."""
    dropped, iface = {}, None
    for line in text.splitlines():
        if line.startswith("== "):
            iface = line[3:].strip()
            dropped[iface] = 0
        else:
            match = re.search(r"dropped (\d+)", line)
            if match and iface:
                dropped[iface] += int(match.group(1))
    return dropped


def sender_totals(log_dir):
    """Laju kirim (Mbit/s) dan paket menurut sisi pengirim iperf3 (*_client.json) pada satu kasus."""
    rate, packets = 0.0, 0
    for path in sorted(Path(log_dir).glob("*_client.json")):
        end = json.loads(path.read_text())["end"]["sum"]
        rate += end.get("bits_per_second", 0) / 1e6
        packets += end.get("packets", 0)
    return {"laju_kirim_mbps": rate, "paket_kirim": packets}


def receiver_packets(log_dir):
    packets, lost = 0, 0
    for path in sorted(Path(log_dir).glob("*_server.json")):
        end = json.loads(path.read_text())["end"]["sum"]
        packets += end.get("packets", 0)
        lost += end.get("lost_packets", 0)
    return packets, lost


def overload_verdict(row, drops, sent, received_packets=None):
    """Status butir batas atas menurut Tabel 3.13: (1) beban terbawa tidak melampaui sekitar C_e, dan
    (2) kelebihan permintaan tercatat sebagai paket dibuang ATAU sebagai laju diterima yang turun.

    Versi lama hanya memeriksa paket dibuang, sehingga butir yang memenuhi cabang (2b) diberi status
    SEBAGIAN. Bila laju kirim pengirim sendiri sudah sama dengan laju diterima dan tidak ada paket dibuang,
    kelebihan permintaan tertahan di pengirim (tidak pernah dikirim); hal ini dicatat sebagai mekanisme.
    """
    total_drop = sum(drops.values())
    bound_ok = row["utilisasi_tertinggi_pct"] <= 101
    dropped = total_drop > 0 or row["tx_dropped_ovs"] > 0 or row["loss_maks_pct"] > 0
    requested, received = row["diminta_total_mbps"], row["diterima_total_mbps"]
    reduced = received < 0.99 * requested
    held = (not dropped and sent["laju_kirim_mbps"] > 0
            and abs(sent["laju_kirim_mbps"] - received) <= 0.01 * received)
    detail = (f"terbawa {row['utilisasi_tertinggi_pct']:.2f}% pada {row['arah_tertinggi']}; diminta {requested:.2f}, "
              f"dikirim {sent['laju_kirim_mbps']:.2f}, diterima {received:.2f} Mbit/s; paket kirim {sent['paket_kirim']}"
              + (f", terima {received_packets}" if received_packets is not None else "")
              + f"; loss iperf3 maks {row['loss_maks_pct']}%, tc dropped {total_drop}, tx_dropped OVS {row['tx_dropped_ovs']}")
    if not bound_ok:
        return False, detail + "; beban terbawa melampaui C_e"
    if dropped:
        return True, detail + "; kelebihan permintaan tercatat sebagai paket dibuang"
    if reduced and held:
        return "LULUS (mekanisme: pengirim tertahan)", detail + (
            "; tidak ada paket dibuang, kelebihan permintaan tidak pernah dikirim karena pengirim tertahan")
    if reduced:
        return True, detail + "; kelebihan permintaan tercatat sebagai laju diterima yang turun"
    return False, detail + "; kelebihan permintaan tidak tercatat"


def reevaluate_overload(evidence):
    """Nilai ulang butir batas atas dari bukti tersimpan (tanpa VM). Laporan lama tidak ditimpa."""
    import pandas as pd

    rows = []
    for name in ("A", "B"):
        path = evidence / f"validation_cases_{name}.csv"
        if not path.exists():
            continue
        for case in pd.read_csv(path).fillna({"galat": ""}).to_dict("records"):
            if case["uji"] not in ("batas_atas", "macet_tengah", "aliran_tunggal_bw"):
                continue
            log_dir = evidence / "kasus" / case["kasus"]
            drops = parse_tc_dropped((log_dir / "tc_qdisc.txt").read_text())
            sent = sender_totals(log_dir)
            got, lost = receiver_packets(log_dir)
            status, detail = overload_verdict(case, drops, sent, got)
            rows.append({"topologi": name, "kasus": case["uji"], "status": status if isinstance(status, str)
                         else ("LULUS" if status else "GAGAL"), "laju_diminta_mbps": case["diminta_total_mbps"],
                         "laju_kirim_mbps": round(sent["laju_kirim_mbps"], 3), "laju_diterima_mbps": case["diterima_total_mbps"],
                         "paket_kirim": sent["paket_kirim"], "paket_terima": got, "paket_hilang_iperf3": lost,
                         "terbawa_pct": case["utilisasi_tertinggi_pct"], "tc_dropped": sum(drops.values()),
                         "tx_dropped_ovs": case["tx_dropped_ovs"], "rincian": detail})
    table = pd.DataFrame(rows)
    table.to_csv(evidence / "validasi_batas_atas_ulang.csv", index=False)
    lines = ["# Penilaian ulang butir batas atas (tanpa run baru)", "",
             "Sumber: evidence/validation_cases_{A,B}.csv dan evidence/kasus/*/ (iperf3 JSON, tc_qdisc.txt).",
             "Laporan validasi asli (validation_report.md) tidak diubah. Penilaian ulang memakai kriteria Tabel 3.13",
             "secara lengkap: kelebihan permintaan boleh tercatat sebagai paket dibuang ATAU laju diterima yang turun.", "",
             "| Topologi | Kasus | Status | Diminta | Dikirim | Diterima (Mbit/s) | Paket kirim | Paket terima | tc dropped |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['topologi']} | {r['kasus']} | {r['status']} | {r['laju_diminta_mbps']} | {r['laju_kirim_mbps']} | "
                     f"{r['laju_diterima_mbps']} | {r['paket_kirim']} | {r['paket_terima']} | {r['tc_dropped']} |")
    (evidence / "validasi_batas_atas_ulang.md").write_text("\n".join(lines) + "\n")
    return table


def overload_mechanism_case(cfg, name, multiplier, evidence, commit, window_s=30):
    """Uji mekanisme batas atas: OD-7 dengan laju multiplier x C_e; setiap 1 s dicatat statistik qdisc
    antarmuka bottleneck (paket terkirim, dibuang, backlog) dan statistik UDP serta memori soket di host
    pengirim (/proc/net/snmp dan ss -uam). Tujuannya memperlihatkan di mana kelebihan permintaan tertahan."""
    td = cfg.topo(name)
    capacity = float(td.capacity_mbps)
    od = next(o for o in cfg.od_pairs if o["id"] == "OD-7")
    case = f"{name}_mekanisme_x{multiplier:g}"
    log_dir = evidence / "kasus_mekanisme" / case
    log_dir.mkdir(parents=True, exist_ok=True)
    mn_cleanup()
    net = topology.build_network(td)
    series = []
    try:
        ports = topology.port_map(td, net)
        topology.assert_secure(td)
        time.sleep(5)
        paths, _ = forwarding.compute_paths(td, [], [od])
        flows = forwarding.build_flows(td, ports, [od], paths)
        forwarding.install_flows(td, flows)
        forwarding.verify_flows(td, flows)
        path = paths["OD-7"]
        link = next(l for l in ports["links"] if {l["endpoint_a"], l["endpoint_b"]} == {path[0], path[1]})
        iface = link["iface_a"] if link["endpoint_a"] == path[0] else link["iface_b"]
        sender = net[od["src"]]
        cfg_case = {"base_port": cfg.traffic.get("base_port", 5201), "laju_mbps": {"uji": capacity * multiplier}}
        run = traffic.TrafficRun(net, td, cfg_case, "uji", log_dir, case)
        run.start([od], {"OD-7"}, window_s + 5)
        for second in range(window_s):
            qdisc = subprocess.run(["tc", "-s", "qdisc", "show", "dev", iface], capture_output=True, text=True).stdout
            snmp = sender.cmd("cat /proc/net/snmp")
            sockets = sender.cmd("ss -u -a -m -n")
            sent = re.search(r"Sent (\d+) bytes (\d+) pkt \(dropped (\d+), overlimits (\d+) requeues (\d+)\)", qdisc)
            backlog = re.search(r"backlog (\d+)b (\d+)p", qdisc)
            udp = [l.split() for l in snmp.splitlines() if l.startswith("Udp:")]
            udp_row = dict(zip(udp[0][1:], udp[1][1:])) if len(udp) >= 2 else {}
            skmem = re.search(r"skmem:\(r(\d+),rb(\d+),t(\d+),tb(\d+)", sockets)
            series.append({"detik": second, "waktu": f"{time.time():.3f}", "antarmuka": iface,
                           "qdisc_byte": sent and sent.group(1), "qdisc_paket": sent and sent.group(2),
                           "qdisc_dibuang": sent and sent.group(3), "qdisc_overlimits": sent and sent.group(4),
                           "backlog_byte": backlog and backlog.group(1), "backlog_paket": backlog and backlog.group(2),
                           "udp_out_datagrams": udp_row.get("OutDatagrams"), "udp_sndbuf_errors": udp_row.get("SndbufErrors"),
                           "soket_t_wmem": skmem and skmem.group(3), "soket_tb_sndbuf": skmem and skmem.group(4)})
            (log_dir / "ss_terakhir.txt").write_text(sockets)
            time.sleep(1)
        run.stop()
        time.sleep(2)
    finally:
        try:
            net.stop()
        finally:
            mn_cleanup()
    export.write_rows(log_dir / "deret_mekanisme.csv", series, list(series[0]) if series else ["detik"])
    sent = sender_totals(log_dir)
    got, lost = receiver_packets(log_dir)
    drops = [int(r["qdisc_dibuang"] or 0) for r in series]
    tmem = [int(r["soket_t_wmem"] or 0) for r in series]
    tb = [int(r["soket_tb_sndbuf"] or 0) for r in series]
    return {"kasus": case, "commit_kode": commit, "laju_diminta_mbps": capacity * multiplier,
            "laju_kirim_mbps": round(sent["laju_kirim_mbps"], 3), "paket_kirim": sent["paket_kirim"],
            "paket_terima": got, "paket_hilang_iperf3": lost, "qdisc_dibuang_akhir": drops[-1] if drops else None,
            "backlog_paket_maks": max(int(r["backlog_paket"] or 0) for r in series) if series else None,
            "soket_wmem_maks": max(tmem) if tmem else None, "soket_sndbuf": max(tb) if tb else None}


def run_overload_mechanism(cfg, topologies, multipliers=(1.2, 2.0)):
    import pandas as pd

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode belum di-commit; uji ditolak.")
    evidence = ROOT / "evidence"
    rows = [overload_mechanism_case(cfg, name, m, evidence, commit) for name in topologies for m in multipliers]
    table = pd.DataFrame(rows)
    table.to_csv(evidence / "kasus_mekanisme" / "ringkasan_mekanisme.csv", index=False)
    return table


def quiescent_port_gap(before, after):
    """Selisih tx pengirim terhadap rx tetangga dari dua pembacaan saat tidak ada trafik.

    Saat diam, jeda antarpembacaan switch tidak berpengaruh, sehingga selisihnya murni soal pemetaan port
    atau paket yang benar-benar hilang di tautan. Mengembalikan (persen terbesar, byte terbesar, baris rinci).
    """
    start = {r["link_id"]: r for r in before}
    worst_pct, worst_bytes, rows = 0.0, 0, []
    for end in after:
        first = start[end["link_id"]]
        for tx, rx, arah in (("tx_bytes_a", "rx_bytes_b", f"{end['endpoint_a']}->{end['endpoint_b']}"),
                             ("tx_bytes_b", "rx_bytes_a", f"{end['endpoint_b']}->{end['endpoint_a']}")):
            sent, got = int(end[tx]) - int(first[tx]), int(end[rx]) - int(first[rx])
            gap = abs(sent - got)
            rows.append({"link_id": end["link_id"], "arah": arah, "tx_byte": sent, "rx_byte": got, "selisih_byte": sent - got})
            worst_bytes = max(worst_bytes, gap)
            if sent > 1e6:
                worst_pct = max(worst_pct, gap / sent * 100)
    return worst_pct, worst_bytes, rows


def validate_port_mapping(cfg, td, scenario, evidence):
    """Butir pemetaan port: trafik tertinggi 20 detik, counter dibaca sebelum dan sesudah saat diam."""
    import pandas as pd

    sid = scenario["scenario_id"]
    failed = failure.parse_failed_links(scenario["tautan_gagal"])
    mn_cleanup()
    net = topology.build_network(td)
    try:
        ports = topology.port_map(td, net)
        time.sleep(cfg.params["stabilisasi_s"])
        failure.apply_failures(net, failed)
        paths, _ = forwarding.compute_paths(td, failed, cfg.od_pairs)
        flows = forwarding.build_flows(td, ports, cfg.od_pairs, paths)
        forwarding.install_flows(td, flows)
        forwarding.verify_flows(td, flows)
        before = measurement.sample_once(td.switches, ports, sid, sid)
        rate = cfg.traffic["laju_mbps"]["tinggi"]
        cfg_case = {"base_port": cfg.traffic.get("base_port", 5201), "laju_mbps": {"tinggi": rate}}
        run = traffic.TrafficRun(net, td, cfg_case, "tinggi", evidence / "traffic_pemetaan" / sid, sid)
        run.start(cfg.od_pairs, set(paths), 20)
        time.sleep(21)
        run.stop()
        time.sleep(cfg.params["jeda_pasca_trafik_s"])
        after = measurement.sample_once(td.switches, ports, sid, sid)
    finally:
        net.stop()
        mn_cleanup()
    pct, size, rows = quiescent_port_gap(before, after)
    pd.DataFrame(rows).to_csv(evidence / f"pemetaan_{sid}.csv", index=False)
    limit = cfg.params["toleransi_port_pct"]
    return (f"Pemetaan port ({sid})", pct <= limit,
            f"saat diam: selisih tx/rx maksimum {pct:.5f}%, {size} byte (batas {limit}%)", f"pemetaan_{sid}.csv")


def validate_scenario(cfg, td, scenario, evidence, commit):
    """Topologi, keterjangkauan, kegagalan, aturan, dan trafik di jalur baru untuk satu skenario."""
    import pandas as pd

    sid = scenario["scenario_id"]
    failed = failure.parse_failed_links(scenario["tautan_gagal"])
    items = []
    mn_cleanup()
    net = topology.build_network(td)
    try:
        ports = topology.port_map(td, net)
        if not failed:
            links = {l["link_id"] for l in ports["links"]}
            expected = {topology.link_id(a, b) for a, b, _ in td.links}
            hosts_ok = set(ports["hosts"]) == set(td.hosts) and set(net.switches and [s.name for s in net.switches]) == set(td.switches)
            show = subprocess.check_output(["ovs-vsctl", "show"], text=True)
            (evidence / f"topo_{td.name}_ports.txt").write_text(json.dumps(ports, indent=1) + "\n\n" + show)
            items.append(("Topologi terbangun", links == expected and hosts_ok,
                          f"{len(net.switches)} switch, {len(links)} tautan, {len(ports['hosts'])} host",
                          f"topo_{td.name}_ports.txt"))
            modes = {sw: topology.get_fail_mode(sw) for sw in td.switches}
            (evidence / f"failmode_{td.name}.txt").write_text(json.dumps(modes, indent=1))
            items.append(("Mode kegagalan", set(modes.values()) == {"secure"}, f"{len(modes)} switch secure",
                          f"failmode_{td.name}.txt"))
        time.sleep(cfg.params["stabilisasi_s"])
        failure.apply_failures(net, failed)
        paths, lost = forwarding.compute_paths(td, failed, cfg.od_pairs)
        flows = forwarding.build_flows(td, ports, cfg.od_pairs, paths)
        forwarding.install_flows(td, flows)
        raw_flows = forwarding.verify_flows(td, flows)
        (evidence / f"paths_{sid}.json").write_text(json.dumps({"paths": paths, "unreachable": lost}, indent=1))
        (evidence / f"flows_{sid}.txt").write_text("\n".join(f"== {k}\n{v}" for k, v in raw_flows.items()))
        items.append((f"Jalur dan aturan ({sid})", True, f"{len(flows)} aturan cocok, OD terputus: {lost or '-'}",
                      f"paths_{sid}.json, flows_{sid}.txt"))
        if failed:
            lines, ok, marks = [], True, set()
            for a, b in failed:
                link = next(l for l in ports["links"] if l["link_id"] == topology.link_id(a, b))
                for sw, port, iface in ((a, link["ovs_port_a"], link["iface_a"]), (b, link["ovs_port_b"], link["iface_b"])):
                    text = subprocess.check_output(forwarding.OFCTL + ["dump-ports-desc", sw], text=True)
                    block = parse_ports_desc(text).get(port, "")
                    ip_line = subprocess.run(["ip", "-br", "link", "show", iface], capture_output=True, text=True).stdout
                    ok = ok and port_is_down(block) and " DOWN " in f" {ip_line} "
                    marks |= {m for m in ("LINK_DOWN", "PORT_DOWN") if m in block}
                    lines.append(f"== {sw} port {port} ({iface})\n{block}\nip link: {ip_line}")
            (evidence / f"fail_{sid}.txt").write_text("\n".join(lines))
            items.append((f"Kegagalan tautan ({sid})", ok, f"penanda: {', '.join(sorted(marks)) or 'tidak ada'}",
                          f"fail_{sid}.txt"))

        ok, reply_ok = True, 0
        for od in cfg.od_pairs:
            reply = net[od["src"]].cmd(f"ping -c 2 -W 2 {td.host_ip(od['dst'])}")
            reach = " 0% packet loss" in reply
            reply_ok += reach
            ok = ok and (reach == (od["id"] in paths))
        tested = len(cfg.od_pairs)
        r_od = (tested - len(lost)) / tested * 100
        pd.DataFrame([{"scenario_id": sid, "pasangan_diuji": tested, "pasangan_terjangkau": tested - len(lost),
                       "r_od_pct": r_od, "ping_berhasil": reply_ok, "daftar_pasangan_terputus": ";".join(lost)}]).to_csv(
            evidence / f"reachability_{sid}.csv", index=False)
        if not failed:
            items.append(("Keterjangkauan baseline", ok and r_od == 100, f"R_OD {r_od:g}%, ping {reply_ok}/{tested}",
                          f"reachability_{sid}.csv"))
        else:
            items.append((f"R_OD graf cocok ping ({sid})", ok, f"R_OD {r_od:g}%, ping {reply_ok}/{tested}",
                          f"reachability_{sid}.csv"))

        rate = cfg.traffic["laju_mbps"]["tinggi"]
        cfg_case = {"base_port": cfg.traffic.get("base_port", 5201), "laju_mbps": {"tinggi": rate}}
        log_dir = evidence / "traffic" / sid
        run = traffic.TrafficRun(net, td, cfg_case, "tinggi", log_dir, sid)
        # Jendela final, karena batas pemetaan port berasal dari jendela 60 detik (Pilot 4).
        run.start(cfg.od_pairs, set(paths), int(cfg.params["warmup_s"] + cfg.params["jendela_s"] + CLIENT_MARGIN_S))
        time.sleep(cfg.params["warmup_s"])
        samples = measurement.run_window(td.switches, ports, sid, sid, cfg.params["jendela_s"],
                                         cfg.params["interval_sampling_s"])
        run.stop()
        off = demand_deviation(samples, paths, rate, float(td.capacity_mbps), cfg.params["rasio_counter_iperf"])
        items.append((f"Simpangan utilisasi ({sid})", off <= MAX_DEVIATION_POINTS,
                      f"simpangan maksimum {off:.3f} poin (batas {MAX_DEVIATION_POINTS})", "link_counter_raw.csv"))
        export.append_rows(evidence, "link_counter_raw.csv", samples)
        frame = pd.DataFrame(samples).sort_values("timestamp")
        for col in ("tx_bytes_a", "tx_bytes_b", "rx_bytes_a", "rx_bytes_b"):
            frame[col] = pd.to_numeric(frame[col])
        first, last = frame.groupby("link_id").first(), frame.groupby("link_id").last()
        delta = {}
        for link in ports["links"]:
            lid = link["link_id"]
            delta[(link["endpoint_a"], link["endpoint_b"])] = last.loc[lid, "tx_bytes_a"] - first.loc[lid, "tx_bytes_a"]
            delta[(link["endpoint_b"], link["endpoint_a"])] = last.loc[lid, "tx_bytes_b"] - first.loc[lid, "tx_bytes_b"]
        used = traffic.demanded_load(paths, {o: 1 for o in paths})
        new_ok = all(delta[d] > 0 for d in used)
        fail_ok = all(delta[(a, b)] == 0 and delta[(b, a)] == 0 for a, b in failed)
        items.append((f"Trafik melewati jalur ({sid})", new_ok and fail_ok,
                      f"{len(used)} arah terpakai bertambah; tautan gagal tidak bertambah: {fail_ok if failed else 'n/a'}",
                      "link_counter_raw.csv"))
    finally:
        net.stop()
        mn_cleanup()
    return items


def validate_measurement(cfg, name, evidence, commit):
    """Aliran tunggal, batas atas, kemacetan di tengah jalur, dan fidelity pada trafik tertinggi."""
    import pandas as pd

    td = cfg.topo(name)
    capacity = float(td.capacity_mbps)
    by_id = {od["id"]: od for od in cfg.od_pairs}
    raw_dir = evidence / "kasus"
    raw_dir.mkdir(parents=True, exist_ok=True)
    cpu_log = evidence / "cpu_validasi.log"
    tinggi = cfg.traffic["laju_mbps"]["tinggi"]
    cases = [("aliran_tunggal_rasio", [by_id["OD-7"]], tinggi, ()),
             ("aliran_tunggal_bw", [by_id["OD-7"]], capacity * 1.05, ()),
             ("batas_atas", [by_id["OD-7"]], capacity * 1.2, ()),
             ("macet_tengah", [by_id["OD-3"], by_id["OD-5"]], capacity * 0.6, ()),
             ("trafik_tinggi", cfg.od_pairs, tinggi, ()),
             ("trafik_tinggi_k1", cfg.od_pairs, tinggi, (("s1", "s2"),))]
    rows, items = {}, []
    failed_of = {label: failed for label, _, _, failed in cases}
    for label, ods, rate, failed in cases:
        rows[label] = pilot_case(cfg, cfg.topo(name), capacity, ods, rate, label, 30, raw_dir, cpu_log, commit, failed=failed)
    table = pd.DataFrame(rows.values())
    table.to_csv(evidence / f"validation_cases_{name}.csv", index=False)
    for label, row in rows.items():
        if row.get("galat"):
            items.append((f"Kasus {label}", False, str(row["galat"])[:120], f"validation_cases_{name}.csv"))

    def ok_row(label, keys=("utilisasi_tertinggi_pct",)):
        return not rows[label].get("galat") and all(k in rows[label] for k in keys)

    if ok_row("aliran_tunggal_rasio"):
        got = rows["aliran_tunggal_rasio"]
        ratio = got["bitrate_tertinggi_mbps"] / got["diterima_total_mbps"]
        target, tol = cfg.params["rasio_counter_iperf"], cfg.params["toleransi_rasio_counter_iperf"]
        items.append(("Counter terhadap iperf3", abs(ratio - target) <= tol, f"rasio {ratio:.4f} (target {target} +- {tol})",
                      f"validation_cases_{name}.csv"))
    if ok_row("aliran_tunggal_bw"):
        value, limit = rows["aliran_tunggal_bw"]["utilisasi_tertinggi_pct"], cfg.params["toleransi_aliran_tunggal_min_pct"]
        items.append(("Aliran tunggal", value >= limit, f"{value:.2f}% dari bw (batas >= {limit}%)", f"validation_cases_{name}.csv"))
    for label, title in (("batas_atas", "Batas atas beban terbawa"), ("macet_tengah", "Kemacetan di tengah jalur")):
        if ok_row(label):
            row = rows[label]
            log_dir = raw_dir / row["kasus"]
            drops = parse_tc_dropped((log_dir / "tc_qdisc.txt").read_text())
            sent = sender_totals(log_dir)
            items.append((title, *overload_verdict(row, drops, sent), f"kasus/{row['kasus']}/"))
    for label in ("trafik_tinggi", "trafik_tinggi_k1"):
        if ok_row(label, ("vm_idle_min_pct",)):
            row = rows[label]
            received = row["rasio_diterima_min_pct"]
            paths, _ = forwarding.compute_paths(td, list(failed_of[label]), cfg.od_pairs)
            n_peak = max(traffic.demanded_load(paths, {o: 1 for o in paths}).values())
            expected = n_peak * tinggi * cfg.params["rasio_counter_iperf"] / capacity * 100
            gap = abs(row["utilisasi_tertinggi_pct"] - expected)
            items.append((f"Fidelity CPU VM ({label})",
                          row["vm_idle_min_pct"] > 0 and received >= MIN_RECEIVED_PCT and gap <= MAX_DEVIATION_POINTS,
                          f"idle VM minimum {row['vm_idle_min_pct']}%, laju diterima minimum {received}%, WCLL "
                          f"{row['utilisasi_tertinggi_pct']}% (hitungan {expected:.3f}%, selisih {gap:.3f} poin)", "cpu_validasi.log"))
    return items


def run_validation(cfg, topologies):
    import pandas as pd

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode atau konfigurasi belum di-commit; validasi ditolak.")
    if not has_freeze_tag():
        raise SystemExit("Tag skenario-beku belum ada.")
    evidence = ROOT / "evidence"
    scenarios = load_scenarios(cfg)
    rows = []

    def add(name, items):
        for title, passed, detail, files in items:
            status = passed if isinstance(passed, str) else ("LULUS" if passed else "GAGAL")
            rows.append({"topologi": name, "butir": title, "status": status, "angka": detail, "berkas": files})
            print(f"{name} | {title} | {status} | {detail}", flush=True)
        pd.DataFrame(rows).to_csv(evidence / "validation_items.csv", index=False)

    for name in topologies:
        td = cfg.topo(name)
        chosen = [s for s in scenarios if s["topologi"] == name and s["k"] == "0"]
        chosen += [s for s in scenarios if s["topologi"] == name and s["k"] != "0"][:2]
        for scenario in chosen:
            add(name, validate_scenario(cfg, td, scenario, evidence, commit))
            add(name, [validate_port_mapping(cfg, td, scenario, evidence)])
        add(name, validate_measurement(cfg, name, evidence, commit))
    validation_report(evidence, commit)
    return rows


def rerun_port_mapping(cfg, topologies):
    """Mengganti butir pemetaan port pada laporan; hasil sebelumnya disimpan di evidence/percobaan2_items.csv."""
    import pandas as pd

    commit, dirty = git_commit()
    if dirty:
        raise SystemExit("Kode belum di-commit.")
    evidence = ROOT / "evidence"
    table = pd.read_csv(evidence / "validation_items.csv").fillna("")
    table.to_csv(evidence / "percobaan2_items.csv", index=False)
    scenarios = load_scenarios(cfg)
    fresh = []
    for name in topologies:
        td = cfg.topo(name)
        chosen = [s for s in scenarios if s["topologi"] == name and s["k"] == "0"]
        chosen += [s for s in scenarios if s["topologi"] == name and s["k"] != "0"][:2]
        for scenario in chosen:
            title, passed, detail, files = validate_port_mapping(cfg, td, scenario, evidence)
            status = "LULUS" if passed else "GAGAL"
            fresh.append({"topologi": name, "butir": title, "status": status, "angka": detail, "berkas": files})
            print(f"{name} | {title} | {status} | {detail}", flush=True)
    table = table[~table["butir"].str.startswith("Pemetaan port")]
    pd.concat([table, pd.DataFrame(fresh)], ignore_index=True).to_csv(evidence / "validation_items.csv", index=False)
    validation_report(evidence, commit)
    return fresh


def validation_report(evidence, commit=""):
    import pandas as pd

    table = pd.read_csv(evidence / "validation_items.csv").fillna("")
    lines = ["# Laporan validasi (Tabel 3.10)", "", f"Commit: {commit}", "",
             "| Topologi | Butir | Status | Angka | Berkas bukti |", "|---|---|---|---|---|"]
    for row in table.itertuples():
        lines.append(f"| {row.topologi} | {row.butir} | {row.status} | {row.angka} | {row.berkas} |")
    (evidence / "validation_report.md").write_text("\n".join(lines) + "\n")


def validation_host_merge(cfg, topologies, host_file):
    """Fidelity pada mesin induk, dari log tools/host_monitor.py di laptop."""
    import pandas as pd

    evidence = ROOT / "evidence"
    host = pd.read_csv(host_file)
    table = pd.read_csv(evidence / "validation_items.csv").fillna("")
    extra = []
    for name in topologies:
        cases = pd.read_csv(evidence / f"validation_cases_{name}.csv")
        for case in cases.itertuples():
            part = host[(host["epoch"] >= case.t_mulai_jendela) & (host["epoch"] <= case.t_akhir_jendela)]
            if case.uji.startswith("trafik_tinggi"):
                idle = part["host_idle_pct"]
                extra.append({"topologi": name, "butir": f"Fidelity CPU laptop ({case.uji})",
                              "status": "LULUS" if idle.min() > 0 else "GAGAL",
                              "angka": f"idle minimum {idle.min()}%, rerata {idle.mean():.1f}%, QEMU maks {part['qemu_cpu_pct'].max()}%",
                              "berkas": "validation_host.csv"})
    table = table[~table["butir"].str.startswith("Fidelity CPU laptop")]
    pd.concat([table, pd.DataFrame(extra)], ignore_index=True).to_csv(evidence / "validation_items.csv", index=False)
    validation_report(evidence, git_commit()[0])
    return extra


def run_matrix(cfg, scenario_ids=None, levels=None, repetitions=None, allow_dirty=False, cakupan="beku"):
    scenarios = load_scenarios(cfg, cakupan)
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
    if not cfg.smoke and cakupan != "beku" and not has_freeze_tag(SUPPLEMENT_TAG):
        raise SystemExit(f"Tag {SUPPLEMENT_TAG} belum ada; daftar pelengkap harus di-commit dan diberi tag dulu.")
    levels = levels or list(cfg.traffic["laju_mbps"])
    repetitions = repetitions or cfg.params["repetisi"]
    results = []
    failures_in_row = 0

    def execute(scenario, level, rep, run_id):
        nonlocal failures_in_row
        result = run_one(cfg, scenario, level, rep, run_id, commit, note)
        results.append(result)
        status = "GAGAL " + result["error"] if result["error"] else "ok"
        extra = [n for n in result["catatan"] if n.startswith("PERIKSA")]
        print(f"{run_id}: {status} ({result['durasi_s']:.1f} s) {' | '.join(extra)}", flush=True)
        failures_in_row = failures_in_row + 1 if result["error"] else 0
        if failures_in_row >= 5:
            raise SystemExit("Lima run berturut-turut gagal; eksperimen dihentikan untuk diperiksa.")

    def attempts_of(base_id):
        history = done_run_ids(cfg)
        return {k: v for k, v in history.items() if k == base_id or k.startswith(base_id + "_a")}

    combos = [(scenario, level, rep) for scenario in scenarios for level in levels for rep in range(1, repetitions + 1)]
    # Putaran utama: setiap kombinasi dijalankan satu kali; yang sudah tercatat tidak diulang (--resume).
    for scenario, level, rep in combos:
        base_id = f"{scenario['scenario_id']}_{level}_r{rep:02d}"
        attempts = attempts_of(base_id)
        if any(not v.startswith("GAGAL") for v in attempts.values()):
            continue
        run_id = base_id if not attempts else f"{base_id}_a{len(attempts) + 1}"
        execute(scenario, level, rep, run_id)
    # Putaran ulang: run ber-PERIKSA diulang sekali; run GAGAL dicoba sampai tiga percobaan. Catatan lama tetap ada.
    for scenario, level, rep in combos:
        base_id = f"{scenario['scenario_id']}_{level}_r{rep:02d}"
        attempts = attempts_of(base_id)
        healthy = [v for v in attempts.values() if not v.startswith("GAGAL") and "PERIKSA" not in v]
        flagged = [v for v in attempts.values() if "PERIKSA" in v]
        if healthy or len(flagged) >= 2 or len(attempts) >= 3:
            continue
        execute(scenario, level, rep, f"{base_id}_a{len(attempts) + 1}")
    return results
