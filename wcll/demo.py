"""Demo satu kegagalan untuk presentasi (Tahap 9, Bab 3.9.4).

Satu run singkat dengan metode yang sama seperti eksperimen (controller=None, failMode secure, OpenFlow13,
configLinkStatus, jalur terpendek NetworkX, iperf3 UDP, counter dump-ports). Bedanya hanya jendela yang lebih
pendek dan hasilnya TIDAK ditulis ke data/raw: berkas iperf3 disimpan di direktori sementara.
"""
import tempfile
import time

import pandas as pd

from wcll import analysis, failure, forwarding, measurement, runner, topology, traffic

WIDTH = 78


def _title(text):
    print("\n" + "=" * WIDTH + f"\n{text}\n" + "=" * WIDTH)


def _path_text(path):
    return " → ".join(path) if path else "TERPUTUS"


def _flow_line(flow, td):
    sw, in_port, src, dst, out_port = flow
    return f"{sw}: in_port={in_port}, {src} → {dst}, output:{out_port}"


def new_flows_by_sw(flows, sw):
    return [f for f in flows if f[0] == sw]


def _stored(cfg, scenario_id, level):
    path = cfg.processed_dir() / "agregat_failure_instance.csv"
    if not path.exists():
        return None
    table = pd.read_csv(path)
    row = table[(table["scenario_id"] == scenario_id) & (table["tingkat_trafik"] == level)]
    return None if row.empty else row.iloc[0]


def run_demo(cfg, topo_name, scenario_id, level="tinggi", window_s=10, warmup_s=5):
    scenarios = {s["scenario_id"]: s for s in runner.load_scenarios(cfg)}
    if scenario_id not in scenarios:
        raise SystemExit(f"Skenario {scenario_id} tidak ada di failure_scenarios.csv")
    scenario = scenarios[scenario_id]
    if scenario["topologi"] != topo_name:
        raise SystemExit(f"{scenario_id} milik Topologi {scenario['topologi']}, bukan {topo_name}")
    td = cfg.topo(topo_name)
    failed = failure.parse_failed_links(scenario["tautan_gagal"])
    ods = cfg.od_pairs
    rate = traffic.rate_bps(cfg.traffic, level)

    _title(f"DEMO WCLL  Topologi {topo_name}  skenario {scenario_id}  trafik {level}")
    print(f"Tautan gagal : {scenario['tautan_gagal']}  (k = {scenario['k']}, kelas {scenario['kelas_pemilihan']})")
    print(f"Kapasitas    : C_e = {td.capacity_mbps} Mbit/s per tautan antar-switch")
    print(f"Trafik       : {len(ods)} aliran UDP iperf3, masing-masing {rate / 1e6:g} Mbit/s")
    print(f"Jendela demo : warm-up {warmup_s} s, ukur {window_s} s (eksperimen: {cfg.params['warmup_s']} s / "
          f"{cfg.params['jendela_s']} s); hasil tidak ditulis ke data/raw")

    before, _ = forwarding.compute_paths(td, [], ods)
    after, unreachable = forwarding.compute_paths(td, failed, ods)
    _title("1. Jalur tiap OD sebelum dan sesudah kegagalan (NetworkX, bobot 1)")
    for od in ods:
        old, new = before.get(od["id"]), after.get(od["id"])
        flag = "" if old == new else ("  << TERPUTUS" if new is None else "  << berubah")
        print(f"{od['id']} {od['src']}→{od['dst']}")
        print(f"   sebelum : {_path_text(old)}")
        print(f"   sesudah : {_path_text(new)}{flag}")

    net, run = None, None
    tmp = tempfile.mkdtemp(prefix="wcll-demo-")
    try:
        runner.mn_cleanup()
        net = topology.build_network(td)
        ports = topology.port_map(td, net)
        topology.assert_secure(td)
        time.sleep(cfg.params["stabilisasi_s"])

        base_flows = forwarding.build_flows(td, ports, ods, before)
        forwarding.install_flows(td, base_flows)
        forwarding.verify_flows(td, base_flows)

        states = failure.apply_failures(net, failed)
        new_flows = forwarding.build_flows(td, ports, ods, after)
        forwarding.install_flows(td, new_flows)
        raw = forwarding.verify_flows(td, new_flows)

        _title("2. Status antarmuka dan perubahan aturan OpenFlow (diverifikasi dump-flows)")
        if states:
            print("Antarmuka tautan gagal (configLinkStatus down): "
                  + ", ".join(f"{k}={'up' if v else 'down'}" for k, v in sorted(states.items())))
        removed, added = set(base_flows) - set(new_flows), set(new_flows) - set(base_flows)
        changed = sorted({f[0] for f in removed | added})
        print(f"Switch yang aturannya berubah: {', '.join(changed) if changed else 'tidak ada'}")
        for sw in changed:
            print(f"\n-- {sw}")
            for flow in sorted(f for f in removed if f[0] == sw):
                print("   - dihapus : " + _flow_line(flow, td))
            for flow in sorted(f for f in added if f[0] == sw):
                print("   + dipasang: " + _flow_line(flow, td))
            lines = [l[l.index("priority="):].strip() for l in raw[sw].splitlines() if "priority=" in l][:3]
            print(f"   cuplikan ovs-ofctl dump-flows {sw} ({len(new_flows_by_sw(new_flows, sw))} aturan):")
            for line in lines:
                print("     " + line)

        run = traffic.TrafficRun(net, td, cfg.traffic, level, tmp, "demo")
        run.start(ods, set(after), int(warmup_s + window_s + runner.CLIENT_MARGIN_S))
        print(f"\nTrafik berjalan; warm-up {warmup_s} s, lalu membaca tx_bytes tiap 1 s selama {window_s} s ...")
        time.sleep(warmup_s)
        samples = measurement.run_window(td.switches, ports, "demo", scenario_id, window_s, 1)
        run.stop()
        endpoints, _ = run.results(ods)
    finally:
        if run is not None:
            run.stop(deadline_s=1)
        if net is not None:
            try:
                failure.restore_failures(net, failed)
                forwarding.clear_flows(td)
                net.stop()
            except Exception as exc:  # cleanup tetap dilanjutkan
                print(f"cleanup: {exc}")
        runner.mn_cleanup()

    util = analysis.utilization_from_counters(pd.DataFrame(samples), {"demo": td.capacity_bps()})
    demanded = traffic.demanded_load(after, {od: rate for od in after})
    links = util.drop_duplicates("link_id").set_index("link_id")["utilisasi_link_pct"]
    peak = links.max()
    tol = cfg.params["toleransi_seri_pct"]
    _title("3. Utilisasi per tautan antar-switch dari counter tx_bytes (maks dua arah)")
    print(f"{'tautan':<8}{'arah':<11}{'U arah (%)':>11}{'diminta (%)':>13}{'U tautan (%)':>14}")
    failed_ids = {topology.link_id(a, b) for a, b in failed}
    for link_id, group in util.groupby("link_id", sort=True):
        for i, row in enumerate(group.itertuples()):
            a, b = row.arah.split("->")
            asked = demanded.get((a, b), 0) / td.capacity_bps() * 100
            total = f"{row.utilisasi_link_pct:>14.2f}" if i == 0 else ""
            mark = ""
            if i == 0 and row.utilisasi_link_pct >= peak - tol:
                mark = "  ◄ WCLL"
            elif i == 0 and link_id in failed_ids:
                mark = "  (gagal)"
            print(f"{link_id if i == 0 else '':<8}{row.arah:<11}{row.utilisasi_pct:>11.2f}{asked:>13.2f}{total}{mark}")
    reach = len(ods) - len(unreachable)
    _title("4. Ringkasan")
    print(f"WCLL demo  : {peak:.2f}% pada {', '.join(sorted(links[links >= peak - tol].index))}")
    print(f"R_OD       : {reach}/{len(ods)} = {reach / len(ods) * 100:g}%"
          + (f"  (terputus: {', '.join(unreachable)})" if unreachable else ""))
    received = [float(r["laju_diterima_bps"]) for r in endpoints if r["laju_diterima_bps"] != ""]
    if received:
        print(f"iperf3     : laju diterima {min(received) / 1e6:.3f}–{max(received) / 1e6:.3f} Mbit/s per OD "
              f"(diminta {rate / 1e6:g})")
    stored = _stored(cfg, scenario_id, level)
    if stored is not None:
        print(f"Eksperimen : WCLL {stored['wcll_pct']:.3f}% (median 5 repetisi, jendela {cfg.params['jendela_s']} s), "
              f"R_OD {stored['r_od_pct']:g}%  -> data/processed/agregat_failure_instance.csv")
    print("Catatan    : angka demo hanya ilustrasi; angka penelitian adalah yang di data/processed.")
    return {"wcll_pct": peak, "r_od_pct": reach / len(ods) * 100}
