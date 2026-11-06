#!/usr/bin/env python3
"""CLI prototipe kerangka eksperimen WCLL (Bab 3.6)."""
import argparse
import json
import sys
from pathlib import Path

from wcll import analysis, export, forwarding, runner, topology

ROOT = Path(__file__).resolve().parent


def cmd_build(args):
    cfg = runner.load_config(args.config_dir)
    td = cfg.topo(args.topo)
    print(json.dumps(topology.graph_properties(td, cfg.od_pairs), indent=1, ensure_ascii=False))
    runner.mn_cleanup()
    net = topology.build_network(td)
    try:
        print(json.dumps(topology.port_map(td, net), indent=1))
        print({sw: topology.get_fail_mode(sw) for sw in td.switches})
    finally:
        net.stop()
        runner.mn_cleanup()


def cmd_graph(args):
    """Sifat graf, tanpa root dan tanpa Mininet. Mengisi data/pilot dan figures."""
    import pandas as pd

    cfg = runner.load_config(args.config_dir)
    summary, per_pair = [], []
    (ROOT / "figures").mkdir(exist_ok=True)
    for name in args.topo:
        td = cfg.topo(name)
        props = topology.graph_properties(td, topology.all_host_pairs(td))
        disjoint = props["jalur_saling_lepas"]
        values = list(disjoint.values())
        summary.append({
            "topologi": name, "V": props["V"], "E": props["E"], "derajat_min": props["derajat_min"],
            "derajat_maks": props["derajat_maks"], "derajat_rerata": props["derajat_rerata"],
            "jumlah_bridge": len(props["bridge"]), "bridge": ";".join(props["bridge"]),
            "jumlah_siklus": props["jumlah_siklus"], "lambda": props["lambda"],
            "jumlah_potongan_minimum": len(props["potongan_minimum"]),
            "potongan_minimum": ";".join("+".join(c) for c in props["potongan_minimum"]),
            "anggota_potongan_minimum": ";".join(props["anggota_potongan_minimum"]),
            "C_E_1": props["C_E_1"], "C_E_2": props["C_E_2"], "jumlah_pasangan_host": len(values),
            "pasangan_jalur_lepas_gt1": sum(v > 1 for v in values), "jalur_lepas_min": min(values),
            "jalur_lepas_maks": max(values), "jalur_lepas_rerata": sum(values) / len(values),
            "kapasitas_per_tautan": td.capacity_mbps,
        })
        per_pair += [{"topologi": name, "pasangan": k, "jalur_saling_lepas": v} for k, v in disjoint.items()]
        topology.draw_topology(td, ROOT / "figures" / f"topologi_{name}.png")
    out = cfg.data_dir / "pilot"
    pd.DataFrame(summary).to_csv(out / "graph_properties.csv", index=False)
    pd.DataFrame(per_pair).to_csv(out / "graph_disjoint_paths.csv", index=False)
    print(pd.DataFrame(summary).T.to_string(header=False))
    return 0


def cmd_run(args):
    cfg = runner.load_config(args.config_dir)
    scenario_ids = None if args.all else args.scenario
    if not scenario_ids and not args.all:
        raise SystemExit("Pilih --all atau --scenario <id>")
    try:
        results = runner.run_matrix(cfg, scenario_ids, args.tingkat, args.repetisi, args.allow_dirty)
    finally:
        export.give_back_to_sudo_user(cfg.data_dir, cfg.logs_dir)
    failed = [r for r in results if r["error"]]
    print(f"Run dijalankan: {len(results)}, gagal: {len(failed)}")
    return 1 if failed else 0


def cmd_analyze(args):
    cfg = runner.load_config(args.config_dir)
    missing = runner.find_todos({"kisi": cfg.params.get("kisi_theta_pct"), "seri": cfg.params.get("toleransi_seri_pct")})
    if missing:
        raise SystemExit("Masih TODO: " + ", ".join(missing))
    scenarios = runner.load_scenarios(cfg)
    capacities = {name: cfg.topo(name).capacity_bps() for name in {s["topologi"] for s in scenarios}}
    try:
        result = analysis.analyze(cfg.raw_dir(), cfg.processed_dir(), capacities, cfg.params["kisi_theta_pct"],
                                  cfg.params["toleransi_seri_pct"])
    finally:
        export.give_back_to_sudo_user(cfg.processed_dir())
    print(f"Run dianalisis: {result['run_dianalisis']}, run gagal dilewati: {result['run_gagal_dilewati']}")
    print(result["base"].to_string(index=False))
    return 0


def not_yet(stage):
    def handler(_args):
        print(f"Perintah ini diimplementasikan pada {stage}, belum tersedia di Tahap 1.", file=sys.stderr)
        return 2
    return handler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config-dir", default=str(ROOT / "config"))
    sub = parser.add_subparsers(dest="command", required=True)

    build = sub.add_parser("build", help="bangun topologi, tampilkan sifat graf dan peta port")
    build.add_argument("--topo", required=True)
    build.set_defaults(func=cmd_build)

    graph = sub.add_parser("graph", help="sifat graf, data/pilot/graph_properties.csv, gambar topologi")
    graph.add_argument("--topo", nargs="+", default=["A", "B"])
    graph.set_defaults(func=cmd_graph)

    run = sub.add_parser("run", help="jalankan run sesuai daftar skenario")
    run.add_argument("--all", action="store_true")
    run.add_argument("--scenario", action="append")
    run.add_argument("--tingkat", action="append")
    run.add_argument("--repetisi", type=int)
    run.add_argument("--allow-dirty", action="store_true", help="dicatat di kolom catatan")
    run.add_argument("--resume", action="store_true", help="perilaku bawaan: run berhasil tidak diulang")
    run.set_defaults(func=cmd_run)

    sub.add_parser("analyze", help="hitung metrik Bab 3.8").set_defaults(func=cmd_analyze)

    for name, stage in (("pilot", "Tahap 4"), ("freeze", "Tahap 5"), ("validate", "Tahap 6"), ("demo", "Tahap 9")):
        placeholder = sub.add_parser(name, help=f"diimplementasikan pada {stage}")
        placeholder.add_argument("rest", nargs=argparse.REMAINDER)
        placeholder.set_defaults(func=not_yet(stage))

    args = parser.parse_args()
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
