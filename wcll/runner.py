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
