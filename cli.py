#!/usr/bin/env python3
"""CLI prototipe kerangka eksperimen WCLL (Bab 3.6)."""
import argparse
import json
import sys
from pathlib import Path

from wcll import analysis, export, forwarding, report, runner, topology, traffic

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


def cmd_traffic(args):
    """Jalur baseline, n_maks, Tabel 3.4 per kandidat C_e, dan cek kumpulan tautan non-kritis."""
    import itertools

    import networkx as nx
    import pandas as pd

    cfg = runner.load_config(args.config_dir)
    ods = cfg.od_pairs
    unit = {od["id"]: 1 for od in ods}
    path_rows, load_rows, n_max, worst = [], [], {}, []
    for name in args.topo:
        td = cfg.topo(name)
        g = td.graph()
        paths, lost = forwarding.compute_paths(td, [], ods)
        if lost:
            raise SystemExit(f"Topologi {name}: OD terputus pada k = 0: {lost}")
        for od in ods:
            a, b = td.hosts[od["src"]], td.hosts[od["dst"]]
            if a == b:
                raise SystemExit(f"{od['id']}: asal dan tujuan pada switch yang sama")
            path_rows.append({"topologi": name, "pasangan_od": od["id"], "asal": od["src"], "tujuan": od["dst"],
                              "jalur": "-".join(paths[od["id"]]), "hop": len(paths[od["id"]]) - 1,
                              "jumlah_jalur_terpendek": len(list(nx.all_shortest_paths(g, a, b, weight="weight"))),
                              "jalur_saling_lepas": len(list(nx.edge_disjoint_paths(g, a, b)))})
        counts = traffic.demanded_load(paths, unit)
        n_max[name] = int(max(counts.values()))
        by_link = {}
        for (a, b), n in sorted(counts.items()):
            load_rows.append({"topologi": name, "arah": f"{a}->{b}", "jumlah_od": int(n)})
            key = td.graph().edges[a, b]["link_id"]
            by_link[key] = max(by_link.get(key, 0), int(n))
        top = {k for k, v in by_link.items() if v == n_max[name]}
        structural = topology.bridges(g) | topology.min_cut_union(g)[2]
        non_critical = [g.edges[e]["link_id"] for e in g.edges()
                        if g.edges[e]["link_id"] not in structural and g.edges[e]["link_id"] not in top]
        print(f"Topologi {name}: n_maks = {n_max[name]}; tautan tertinggi (dari jalur) = {sorted(top)}")
        print(f"  non-kritis setelah tautan tertinggi dikeluarkan = {non_critical}; "
              f"acak+acak maks = {len(non_critical) * (len(non_critical) - 1) // 2}")
        for k in (1, 2):
            peak, count = 0, 0
            for combo in itertools.combinations(td.links, k):
                failed = [(a, b) for a, b, _ in combo]
                alt, _ = forwarding.compute_paths(td, failed, ods)
                peak = max([peak] + [int(v) for v in traffic.demanded_load(alt, unit).values()])
                count += 1
            worst.append({"topologi": name, "k": k, "kombinasi_diperiksa": count, "n_maks_pascakegagalan": peak})
    largest = max(n_max.values())
    print(f"n_maks dipakai (terbesar dari kedua topologi) = {largest}")
    targets = cfg.traffic["target_wcll_pct"]
    rates = [{"C_e_mbps": c, **{f"laju_{lvl}_mbps": round(traffic.rate_for_target(t, c, largest), 4)
                                for lvl, t in targets.items()}} for c in args.kapasitas]
    template = [{"pasangan_od": od["id"], "asal": od["src"], "tujuan": od["dst"], "port": traffic.od_port(cfg.traffic, i),
                 "laju_rendah": "TODO", "laju_sedang": "TODO", "laju_tinggi": "TODO"} for i, od in enumerate(ods)]
    out = cfg.data_dir / "pilot"
    pd.DataFrame(path_rows).to_csv(out / "traffic_baseline_paths.csv", index=False)
    pd.DataFrame(load_rows).to_csv(out / "traffic_baseline_load.csv", index=False)
    pd.DataFrame(rates).to_csv(out / "traffic_rate_candidates.csv", index=False)
    pd.DataFrame(template).to_csv(out / "tabel_3_4.csv", index=False)
    print(pd.DataFrame(path_rows).to_string(index=False))
    print(pd.DataFrame(load_rows).pivot_table(index="arah", columns="topologi", values="jumlah_od").fillna(0).astype(int).to_string())
    print(pd.DataFrame(worst).to_string(index=False))
    print(pd.DataFrame(rates).to_string(index=False))
    print(pd.DataFrame(template).to_string(index=False))
    return 0


def cmd_pilot(args):
    import os
    import subprocess

    import pandas as pd

    if args.nomor not in (1, 2, 3, 4, 5):
        print(f"Pilot {args.nomor} diimplementasikan saat diminta.", file=sys.stderr)
        return 2
    table_name = {1: "pilot1_capacity.csv", 2: "pilot2_rates.csv", 3: "pilot3_durations.csv", 4: "pilot4_runs.csv", 5: "pilot5_runs.csv"}[args.nomor]
    cfg = runner.load_config(args.config_dir)
    out = cfg.data_dir / "pilot"
    if args.olah and args.nomor == 5:
        (ROOT / "figures").mkdir(exist_ok=True)
        grid = args.kisi
        capacity = cfg.topo(args.topo[0]).capacity_bps()
        result = analysis.pilot5(out, capacity, grid, ROOT / "figures" / "pilot5_histogram.png")
        pd.set_option("display.width", 220, "display.max_columns", 30)
        print(result["n_theta"].round(3).to_string(index=False))
        print(result["stabilitas"].round(5).to_string(index=False))
        print(result["sebaran"].pivot_table(index="link_id", columns=["tingkat_trafik", "topologi"], values="u_median_pct").round(2).to_string())
        return 0
    if args.olah and args.nomor == 4:
        result = runner.pilot4_report(cfg, args.topo)
        pd.set_option("display.width", 220, "display.max_columns", 30)
        print(result["ringkasan"].round(4).to_string(index=False))
        print(result["batas"])
        print(result["anggaran"].to_string(index=False))
        print(result["seri"].groupby("n_aliran")["rentang_poin"].describe(percentiles=[0.5, 0.99]).round(4).to_string())
        print(result["runs"][["startup_s", "cleanup_s", "total_s", "vm_idle_min_pct"]].describe().loc[["mean", "min", "max"]].round(2).to_string())
        return 0
    if args.olah:
        (ROOT / "figures").mkdir(exist_ok=True)
        result = analysis.pilot3(out, ROOT / "figures" / "pilot3_welch.png")
        pd.set_option("display.width", 200, "display.max_columns", 30)
        print(result["warmup"].to_string(index=False))
        print("warm-up yang dipakai untuk tabel jendela dan interval:", result["warmup_dipakai_s"])
        print(result["jendela"].round(4).to_string(index=False))
        print(result["interval"].groupby(["topologi", "tingkat_trafik", "interval_s"])[
            ["rerata_pct", "cv_pct", "min_pct", "maks_pct"]].mean().round(3).to_string())
        return 0
    if args.pemecah_seri_cetak:
        pd.DataFrame(runner.tiebreak_rows(cfg, args.topo)).to_csv(sys.stdout, index=False)
        return 0
    if args.gabung_host:
        host = pd.read_csv(args.gabung_host)
        table = pd.read_csv(out / table_name)
        for i, row in table.iterrows():
            part = host[(host["epoch"] >= row["t_mulai_jendela"]) & (host["epoch"] <= row["t_akhir_jendela"])]
            table.loc[i, "host_idle_min_pct"] = part["host_idle_pct"].min()
            table.loc[i, "host_idle_rerata_pct"] = round(part["host_idle_pct"].mean(), 2)
            table.loc[i, "qemu_cpu_maks_pct"] = part["qemu_cpu_pct"].max()
            table.loc[i, "qemu_cpu_rerata_pct"] = round(part["qemu_cpu_pct"].mean(), 2)
            table.loc[i, "mem_tersedia_min_mb"] = part["mem_tersedia_mb"].min()
            table.loc[i, "sampel_host"] = len(part)
        table.to_csv(out / table_name, index=False)
        return 0
    if args.pemecah_seri:
        versions = []
        for seed in ("0", "1", "12345"):
            env = dict(os.environ, PYTHONHASHSEED=seed)
            versions.append(subprocess.check_output(
                [sys.executable, str(ROOT / "cli.py"), "--config-dir", args.config_dir, "pilot", "--nomor", "1",
                 "--pemecah-seri-cetak", "--topo", *args.topo], env=env, text=True))
        import io

        import networkx

        table = pd.read_csv(io.StringIO(versions[0]))
        table["stabil_3_kali"] = len(set(versions)) == 1
        table["versi_networkx"] = networkx.__version__
        table.to_csv(out / "pilot1_tiebreak.csv", index=False)
        print(f"baris {len(table)}, stabil {len(set(versions)) == 1}, networkx {networkx.__version__}")
        return 0
    try:
        if args.nomor == 1:
            runner.run_pilot1(cfg, args.topo, args.kapasitas)
        elif args.nomor == 2:
            runner.run_pilot2(cfg, args.topo)
        elif args.nomor == 3:
            runner.run_pilot3(cfg, args.topo)
        elif args.nomor == 4:
            runner.run_pilot4(cfg, args.topo)
        else:
            runner.run_pilot5(cfg, args.topo)
    finally:
        export.give_back_to_sudo_user(out)
    return 0


def top_baseline_links(cfg, name, tolerance):
    """Tautan tertinggi baseline per taraf dari data pilot terukur (Pilot 4 dan 5)."""
    import pandas as pd

    table = pd.read_csv(cfg.data_dir / "pilot" / "pilot5_util_dist.csv")
    table = table[table["topologi"] == name]
    chosen = set()
    for _, group in table.groupby("tingkat_trafik"):
        chosen |= set(group[group["u_median_pct"] >= group["u_median_pct"].max() - tolerance]["link_id"])
    return sorted(chosen)


def cmd_freeze(args):
    import pandas as pd

    from wcll import failure

    cfg = runner.load_config(args.config_dir)
    if args.pelengkap_k2:
        return freeze_supplement(cfg)
    seed = cfg.params["seed"]
    if not isinstance(seed, int):
        raise SystemExit("Seed belum ditetapkan di config/params.yaml")
    tolerance = cfg.params["toleransi_seri_pct"]
    evidence = ROOT / "evidence"
    candidates, critical = [], []
    for name in ("A", "B"):
        td = cfg.topo(name)
        top = top_baseline_links(cfg, name, tolerance)
        for link, reasons in failure.critical_links(td, top).items():
            critical.append({"topologi": name, "link_id": link, "alasan": "; ".join(reasons)})
        candidates += failure.build_candidates(td, top, seed)
    if args.bekukan is None:
        pd.DataFrame(critical).sort_values(["topologi", "link_id"]).to_csv(evidence / "critical_links.csv", index=False)
        pd.DataFrame(candidates).to_csv(evidence / "failure_scenarios_kandidat.csv", index=False)
        for m in args.m:
            rows = failure.select_scenarios(candidates, m)
            count = {}
            for row in rows:
                count[(row["topologi"], row["k"])] = count.get((row["topologi"], row["k"]), 0) + 1
            print(f"m = {m}: {count}")
        print(f"Kandidat ditulis ke evidence/. failure_scenarios.csv TIDAK diubah.")
        return 0
    if runner.has_freeze_tag():
        raise SystemExit("Tag skenario-beku sudah ada; daftar tidak boleh diubah.")
    from datetime import date

    rows = failure.select_scenarios(candidates, args.bekukan, args.acak_acak, date.today().isoformat())
    pd.DataFrame(rows, columns=failure.SCENARIO_COLUMNS).to_csv(ROOT / "failure_scenarios.csv", index=False)
    print(f"failure_scenarios.csv: {len(rows)} skenario, m = {args.bekukan}.")
    return 0


def freeze_supplement(cfg):
    """Daftar pelengkap seluruh kombinasi k = 2 yang belum ada di daftar beku. Daftar beku tidak disentuh."""
    import pandas as pd
    from datetime import date

    from wcll import failure

    if runner.has_freeze_tag(runner.SUPPLEMENT_TAG):
        raise SystemExit(f"Tag {runner.SUPPLEMENT_TAG} sudah ada; daftar pelengkap tidak boleh diubah.")
    frozen = runner.load_scenarios(cfg, "beku")
    rows = []
    for name in ("A", "B"):
        rows += failure.complete_k2(cfg.topo(name), frozen, date.today().isoformat())
    pd.DataFrame(rows, columns=failure.SCENARIO_COLUMNS).to_csv(cfg.supplement_file, index=False)
    count = {}
    for row in rows:
        count[row["topologi"]] = count.get(row["topologi"], 0) + 1
    print(f"{cfg.supplement_file.name}: {len(rows)} skenario pelengkap {count}. Commit lalu beri tag {runner.SUPPLEMENT_TAG}.")
    return 0


def cmd_validate(args):
    cfg = runner.load_config(args.config_dir)
    if args.batas_atas_ulang:
        print(runner.reevaluate_overload(ROOT / "evidence").drop(columns=["rincian"]).to_string(index=False))
        return 0
    if args.mekanisme_batas_atas:
        try:
            print(runner.run_overload_mechanism(cfg, args.topo).to_string(index=False))
        finally:
            export.give_back_to_sudo_user(ROOT / "evidence")
        return 0
    if args.gabung_host:
        print(runner.validation_host_merge(cfg, args.topo, args.gabung_host))
        return 0
    if args.hanya_pemetaan:
        try:
            rows = runner.rerun_port_mapping(cfg, args.topo)
        finally:
            export.give_back_to_sudo_user(ROOT / "evidence")
        return 1 if any(r["status"] == "GAGAL" for r in rows) else 0
    try:
        rows = runner.run_validation(cfg, args.topo)
    finally:
        export.give_back_to_sudo_user(ROOT / "evidence")
    failed = [r for r in rows if r["status"] == "GAGAL"]
    partial = [r for r in rows if r["status"] == "SEBAGIAN"]
    print(f"Butir: {len(rows)}, gagal: {len(failed)}, sebagian: {len(partial)}")
    return 1 if failed else 0


def cmd_run(args):
    cfg = runner.load_config(args.config_dir)
    scenario_ids = None if args.all else args.scenario
    if not scenario_ids and not args.all:
        raise SystemExit("Pilih --all atau --scenario <id>")
    try:
        results = runner.run_matrix(cfg, scenario_ids, args.tingkat, args.repetisi, args.allow_dirty, args.cakupan)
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
    scenarios = runner.load_scenarios(cfg, args.cakupan)
    capacities = {name: cfg.topo(name).capacity_bps() for name in {s["topologi"] for s in scenarios}}
    # Daftar beku -> data/processed (hasil utama); daftar lengkap -> data/processed/k2_lengkap.
    out_dir = cfg.processed_dir() if args.cakupan == "beku" else cfg.processed_dir() / "k2_lengkap"
    try:
        result = analysis.analyze(cfg.raw_dir(), out_dir, capacities, cfg.params["kisi_theta_pct"],
                                  cfg.params["toleransi_seri_pct"], [s["scenario_id"] for s in scenarios])
    finally:
        export.give_back_to_sudo_user(cfg.processed_dir())
    print(f"Run tercatat: {result['run_tercatat']}, dianalisis: {result['run_dianalisis']}, "
          f"gagal dilewati: {result['run_gagal_dilewati']}, ber-PERIKSA tetap dipakai: {result['run_periksa_dipakai']}")
    print(result["base"].to_string(index=False))
    if args.cakupan != "beku":
        return 0
    try:
        built = report.build(cfg, cfg.processed_dir(), ROOT / "figures", cfg.scenario_file)
    finally:
        export.give_back_to_sudo_user(cfg.processed_dir(), ROOT / "figures")
    print("Tabel Tahap 8:", ", ".join(built["tabel"]))
    print("Grafik Tahap 8:", ", ".join(built["grafik"]))
    return 0


def cmd_sensitivity(args):
    """Analisis sensitivitas dan pemeriksaan tambahan; tanpa root, tanpa Mininet."""
    from wcll import sensitivity

    cfg = runner.load_config(args.config_dir)
    scenarios = runner.load_scenarios(cfg, "beku")
    out = cfg.processed_dir() / "sensitivitas"
    result = sensitivity.run_all(cfg, scenarios, cfg.processed_dir(), out, ROOT / "evidence" / "eksperimen_fidelity.csv")
    import pandas as pd

    pd.set_option("display.width", 220, "display.max_columns", 30)
    for name in ("pemecah_seri_base_condition", "urutan_sisi", "k2_lengkap_ringkasan", "pengeluaran_idle_rendah",
                 "contoh_cov"):
        if name in result:
            print(f"== {name}")
            print(result[name].to_string(index=False))
    gap = result["model_vs_terukur"]["selisih_pp"].abs().max()
    print(f"== selisih maksimum WCLL terukur vs analitis: {gap:.4f} poin persentase")
    print(f"Tabel ditulis ke {out}")
    return 0


def cmd_live(args):
    """Bukti topologi aktif: baca keadaan OVS/Mininet, periksa otomatis, gambar PNG dan SVG untuk GNS3."""
    from wcll import live

    cfg = runner.load_config(args.config_dir)
    scenarios = {s["scenario_id"]: s for s in runner.load_scenarios(cfg, args.cakupan)}
    if args.scenario not in scenarios:
        raise SystemExit(f"Skenario {args.scenario} tidak ada pada cakupan {args.cakupan}")
    out = ROOT / "evidence" / "topologi_aktif"
    try:
        snap, items, ok = live.take_snapshot(cfg, args.topo, scenarios[args.scenario], out, ping=not args.tanpa_ping)
    finally:
        export.give_back_to_sudo_user(out)
    for item in items:
        print(f"{item['status']:6} {item['butir']}: {item['terbaca']} (diharapkan {item['diharapkan']})")
    print(f"Berkas: {out}/topologi_aktif_{args.scenario}.{{json,png,svg,txt}}")
    return 0 if ok else 1


def cmd_demo(args):
    from wcll import demo

    cfg = runner.load_config(args.config_dir)
    demo.run_demo(cfg, args.topo, args.scenario, args.tingkat, args.jendela, args.warmup)
    return 0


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

    plan = sub.add_parser("traffic", help="jalur baseline, n_maks, kandidat laju, Tabel 3.4")
    plan.add_argument("--topo", nargs="+", default=["A", "B"])
    plan.add_argument("--kapasitas", nargs="+", type=float, default=[10, 50, 100])
    plan.set_defaults(func=cmd_traffic)

    run = sub.add_parser("run", help="jalankan run sesuai daftar skenario")
    run.add_argument("--all", action="store_true")
    run.add_argument("--scenario", action="append")
    run.add_argument("--tingkat", action="append")
    run.add_argument("--repetisi", type=int)
    run.add_argument("--allow-dirty", action="store_true", help="dicatat di kolom catatan")
    run.add_argument("--resume", action="store_true", help="perilaku bawaan: run berhasil tidak diulang")
    run.add_argument("--cakupan", default="beku", choices=["beku", "pelengkap"],
                     help="pelengkap: seluruh kombinasi k = 2 tambahan (perlu tag skenario-k2-lengkap)")
    run.set_defaults(func=cmd_run)

    analyze = sub.add_parser("analyze", help="hitung metrik Bab 3.8")
    analyze.add_argument("--cakupan", default="beku", choices=["beku", "lengkap"],
                         help="beku: daftar yang dibekukan (hasil utama); lengkap: beku + pelengkap k = 2")
    analyze.set_defaults(func=cmd_analyze)

    sens = sub.add_parser("sensitivitas", help="pemecah seri, enumerasi k = 2 analitis, CLF, linearitas, dll.")
    sens.set_defaults(func=cmd_sensitivity)

    live_cmd = sub.add_parser("topologi-aktif", help="bukti topologi aktif dari OVS/Mininet + gambar PNG/SVG")
    live_cmd.add_argument("--topo", required=True, choices=["A", "B"])
    live_cmd.add_argument("--scenario", required=True)
    live_cmd.add_argument("--cakupan", default="lengkap", choices=["beku", "pelengkap", "lengkap"])
    live_cmd.add_argument("--tanpa-ping", action="store_true")
    live_cmd.set_defaults(func=cmd_live)

    pilot = sub.add_parser("pilot", help="uji pendahuluan")
    pilot.add_argument("--nomor", type=int, required=True)
    pilot.add_argument("--topo", nargs="+", default=["A", "B"])
    pilot.add_argument("--kapasitas", nargs="+", type=float, default=[10, 50, 100])
    pilot.add_argument("--pemecah-seri", action="store_true")
    pilot.add_argument("--pemecah-seri-cetak", action="store_true", help=argparse.SUPPRESS)
    pilot.add_argument("--gabung-host", help="log tools/host_monitor.py dari laptop")
    pilot.add_argument("--kisi", nargs="+", type=float, default=[33, 67, 80, 90, 100],
                       help="kandidat kisi theta untuk pengolahan Pilot 5")
    pilot.add_argument("--olah", action="store_true", help="olah data Pilot 3, 4, atau 5 menjadi tabel")
    pilot.set_defaults(func=cmd_pilot)

    freeze = sub.add_parser("freeze", help="susun kandidat skenario; --bekukan menulis daftar final")
    freeze.add_argument("--m", nargs="+", type=int, default=[1, 2, 3, 5])
    freeze.add_argument("--bekukan", type=int, help="nilai m yang disetujui pengguna")
    freeze.add_argument("--acak-acak", type=int, default=1)
    freeze.add_argument("--pelengkap-k2", action="store_true",
                        help="tulis failure_scenarios_k2_lengkap.csv (seluruh kombinasi k = 2 di luar daftar beku)")
    freeze.set_defaults(func=cmd_freeze)

    validate = sub.add_parser("validate", help="validasi implementasi dan pengukuran (Tabel 3.10)")
    validate.add_argument("--topo", nargs="+", default=["A", "B"])
    validate.add_argument("--gabung-host", help="log tools/host_monitor.py dari laptop")
    validate.add_argument("--hanya-pemetaan", action="store_true", help="ulangi butir pemetaan port saja")
    validate.add_argument("--batas-atas-ulang", action="store_true",
                          help="nilai ulang butir batas atas dari bukti tersimpan (tanpa VM)")
    validate.add_argument("--mekanisme-batas-atas", action="store_true",
                          help="uji mekanisme kelebihan permintaan (qdisc, UDP, memori soket) di VM")
    validate.set_defaults(func=cmd_validate)

    demo_cmd = sub.add_parser("demo", help="satu run singkat untuk presentasi; tidak menulis ke data/raw")
    demo_cmd.add_argument("--topo", required=True, choices=["A", "B"])
    demo_cmd.add_argument("--scenario", required=True, help="scenario_id dari failure_scenarios.csv, misal A-k1-01")
    demo_cmd.add_argument("--tingkat", default="tinggi", choices=["rendah", "sedang", "tinggi"])
    demo_cmd.add_argument("--jendela", type=int, default=10, help="detik pengukuran demo (bawaan 10)")
    demo_cmd.add_argument("--warmup", type=int, default=5, help="detik warm-up demo (bawaan 5)")
    demo_cmd.set_defaults(func=cmd_demo)

    args = parser.parse_args()
    return args.func(args) or 0


if __name__ == "__main__":
    sys.exit(main())
