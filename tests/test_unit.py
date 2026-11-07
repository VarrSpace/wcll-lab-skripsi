"""Uji tanpa root. Angka harapan dihitung tangan."""
import json
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wcll import analysis, export, failure, forwarding, measurement, report, runner, topology, traffic  # noqa: E402


def triangle():
    return topology.TopologyDef("T", 10, ["s1", "s2", "s3"], {"h1": "s1", "h2": "s2", "h3": "s3"},
                                [("s1", "s2", 1), ("s2", "s3", 1), ("s1", "s3", 1)])


class GraphTest(unittest.TestCase):
    def test_triangle_all_links_in_min_cuts(self):
        lam, cuts, members = topology.min_cut_union(triangle().graph())
        self.assertEqual(lam, 2)
        self.assertEqual(len(cuts), 3)
        self.assertEqual(members, {"s1-s2", "s2-s3", "s1-s3"})

    def test_lambda_one_equals_bridges(self):
        td = topology.TopologyDef("T", 10, ["s1", "s2", "s3", "s4"], {},
                                  [("s1", "s2", 1), ("s2", "s3", 1), ("s1", "s3", 1), ("s3", "s4", 1)])
        lam, _, members = topology.min_cut_union(td.graph())
        self.assertEqual(lam, 1)
        self.assertEqual(members, topology.bridges(td.graph()))
        self.assertEqual(members, {"s3-s4"})

    def test_all_cuts_not_only_one(self):
        # Dua siklus berbagi s1: ada lebih dari satu potongan minimum di tempat berbeda.
        td = topology.TopologyDef("T", 10, ["s1", "s2", "s3", "s4", "s5"], {},
                                  [("s1", "s2", 1), ("s2", "s3", 1), ("s1", "s3", 1),
                                   ("s1", "s4", 1), ("s4", "s5", 1), ("s1", "s5", 1)])
        _, _, members = topology.min_cut_union(td.graph())
        self.assertEqual(len(members), 6)

    def test_weight_other_than_one_rejected(self):
        path = Path(__file__).parent / "_w.yaml"
        path.write_text("name: T\nswitches: [s1, s2]\nhosts: {}\nlinks:\n  - {a: s1, b: s2, weight: 2}\n")
        try:
            with self.assertRaises(ValueError):
                topology.TopologyDef.load(path)
        finally:
            path.unlink()


class CandidateTopologyTest(unittest.TestCase):
    """Angka harapan dihitung tangan dari definisi kandidat Tahap 2."""
    CONFIG = Path(__file__).resolve().parent.parent / "config"

    def test_candidate_A(self):
        td = topology.TopologyDef.load(self.CONFIG / "topo_A.yaml")
        props = topology.graph_properties(td)
        self.assertEqual((props["V"], props["E"], props["jumlah_siklus"], props["lambda"]), (8, 8, 1, 1))
        self.assertEqual(props["bridge"], ["s1-s8", "s2-s5", "s3-s6", "s4-s7"])
        self.assertEqual(props["anggota_potongan_minimum"], props["bridge"])
        self.assertEqual((props["C_E_1"], props["C_E_2"]), (8, 28))

    def test_candidate_B(self):
        td = topology.TopologyDef.load(self.CONFIG / "topo_B.yaml")
        props = topology.graph_properties(td)
        self.assertEqual((props["V"], props["E"], props["lambda"]), (8, 10, 2))
        self.assertEqual(props["bridge"], [])
        self.assertEqual((props["C_E_1"], props["C_E_2"]), (10, 45))
        self.assertEqual(set(topology.TopologyDef.load(self.CONFIG / "topo_B.yaml").graph().edges[e]["link_id"]
                             for e in td.graph().edges()) - set(props["anggota_potongan_minimum"]),
                         {"s2-s3", "s1-s4"})


class ForwardingTest(unittest.TestCase):
    OD = [{"id": "OD-1", "src": "h1", "dst": "h2"}, {"id": "OD-2", "src": "h2", "dst": "h1"},
          {"id": "OD-3", "src": "h1", "dst": "h3"}]
    PORTS = {
        "links": [
            {"link_id": "s1-s2", "endpoint_a": "s1", "endpoint_b": "s2", "ovs_port_a": 2, "ovs_port_b": 2},
            {"link_id": "s2-s3", "endpoint_a": "s2", "endpoint_b": "s3", "ovs_port_a": 3, "ovs_port_b": 2},
            {"link_id": "s1-s3", "endpoint_a": "s1", "endpoint_b": "s3", "ovs_port_a": 3, "ovs_port_b": 3},
        ],
        "hosts": {h: {"switch": s, "ovs_port": 1} for h, s in (("h1", "s1"), ("h2", "s2"), ("h3", "s3"))},
    }

    def test_reroute_after_failure(self):
        paths, lost = forwarding.compute_paths(triangle(), [("s1", "s2")], self.OD)
        self.assertEqual(paths["OD-1"], ["s1", "s3", "s2"])
        self.assertEqual(paths["OD-2"], ["s2", "s3", "s1"])
        self.assertEqual(lost, [])

    def test_disconnected_od_is_not_forced(self):
        paths, lost = forwarding.compute_paths(triangle(), [("s1", "s3"), ("s2", "s3")], self.OD)
        self.assertEqual(lost, ["OD-3"])
        self.assertNotIn("OD-3", paths)
        self.assertEqual(paths["OD-1"], ["s1", "s2"])

    def test_opposite_od_share_path_and_flows_both_ways(self):
        paths, _ = forwarding.compute_paths(triangle(), [], self.OD)
        flows = forwarding.build_flows(triangle(), self.PORTS, self.OD[:2], paths)
        self.assertEqual(flows, sorted([
            ("s1", 1, "10.0.0.1", "10.0.0.2", 2), ("s2", 2, "10.0.0.1", "10.0.0.2", 1),
            ("s2", 1, "10.0.0.2", "10.0.0.1", 2), ("s1", 2, "10.0.0.2", "10.0.0.1", 1),
        ]))

    def test_parse_dump_flows(self):
        text = (" cookie=0x0, duration=1.2s, table=0, n_packets=0, n_bytes=0, "
                "priority=100,ip,in_port=1,nw_src=10.0.0.1,nw_dst=10.0.0.2 actions=output:2\n")
        self.assertEqual(forwarding.parse_dump_flows("s1", text), {("s1", 1, "10.0.0.1", "10.0.0.2", 2)})


class MeasurementTest(unittest.TestCase):
    def test_parse_dump_ports(self):
        text = ("OFPST_PORT reply (OF1.3) (xid=0x2): 3 ports\n"
                "  port LOCAL: rx pkts=0, bytes=0, drop=7, errs=0, frame=0, over=0, crc=0\n"
                "           tx pkts=0, bytes=0, drop=0, errs=0, coll=0\n"
                "           duration=5.1s\n"
                "  port  1: rx pkts=5, bytes=500, drop=0, errs=0, frame=0, over=0, crc=0\n"
                "           tx pkts=6, bytes=600, drop=1, errs=0, coll=0\n"
                "           duration=5.1s\n"
                "  port  2: rx pkts=7, bytes=700, drop=0, errs=0, frame=?, over=?, crc=?\n"
                "           tx pkts=8, bytes=800, drop=2, errs=?, coll=?\n")
        stats = measurement.parse_dump_ports(text)
        self.assertEqual(set(stats), {1, 2})
        self.assertEqual(stats[1], {"tx_bytes": 600, "rx_bytes": 500, "tx_dropped": 1})
        self.assertEqual(stats[2], {"tx_bytes": 800, "rx_bytes": 700, "tx_dropped": 2})


def counter_row(run, link, ts, tx_a, tx_b):
    a, b = link.split("-")
    return {"timestamp": ts, "run_id": run, "scenario_id": "x", "link_id": link, "endpoint_a": a, "endpoint_b": b,
            "tx_bytes_a": tx_a, "tx_bytes_b": tx_b}


class AnalysisTest(unittest.TestCase):
    def test_utilization_direction_and_link_max(self):
        # 10 s, s1->s2: 12,5 MB = 10 Mbit/s = 10% dari 100 Mbit/s; s2->s1: 2,5 MB = 2%.
        counters = pd.DataFrame([counter_row("r", "s1-s2", 100.0, 0, 0), counter_row("r", "s1-s2", 105.0, 1, 1),
                                 counter_row("r", "s1-s2", 110.0, 12_500_000, 2_500_000)])
        util = analysis.utilization_from_counters(counters, {"r": 100e6}).set_index("arah")
        self.assertAlmostEqual(util.loc["s1->s2", "bitrate_bps"], 10e6)
        self.assertAlmostEqual(util.loc["s1->s2", "utilisasi_pct"], 10.0)
        self.assertAlmostEqual(util.loc["s2->s1", "utilisasi_pct"], 2.0)
        self.assertAlmostEqual(util.loc["s2->s1", "utilisasi_link_pct"], 10.0)

    def test_three_level_aggregation(self):
        def s(run, sc, k, wcll):
            return {"run_id": run, "scenario_id": sc, "topologi": "A", "k": k, "tingkat_trafik": "rendah",
                    "wcll_pct": wcll}
        summary = pd.DataFrame([s("b1", "A-k0", 0, 20), s("b2", "A-k0", 0, 22), s("b3", "A-k0", 0, 90),
                                s("i1", "A-k1-01", 1, 30), s("i2", "A-k1-01", 1, 40), s("i3", "A-k1-01", 1, 50),
                                s("j1", "A-k1-02", 1, 60), s("j2", "A-k1-02", 1, 70), s("j3", "A-k1-02", 1, 80)])
        reach = pd.DataFrame({"run_id": summary["run_id"],
                              "r_od_pct": [100, 100, 100, 100, 100, 100, 50, 50, 50]})
        inst = analysis.instance_table(summary, reach, None).set_index("scenario_id")
        self.assertEqual(inst.loc["A-k0", "wcll_pct"], 22)  # median, bukan rerata 44
        self.assertEqual(inst.loc["A-k1-01", "wcll_pct"], 40)
        self.assertEqual(inst.loc["A-k1-02", "delta_wcll_pct"], 48)  # 70 - 22
        base = analysis.base_condition_table(inst.reset_index())
        row = base[base["k"] == 1].iloc[0]
        self.assertEqual(row["wcll_pct"], 70)  # maksimum antar-instance
        self.assertEqual(row["scenario_wcll"], "A-k1-02")
        self.assertEqual(row["r_od_scenario_wcll_pct"], 50)
        self.assertEqual(row["delta_wcll_pct"], 48)
        topo = analysis.topology_table(base).iloc[0]
        self.assertEqual(topo["wcll_t_pct"], 70)

    def test_n_theta_is_strictly_above(self):
        values = pd.Series({"e1": 33.0, "e2": 34.0, "e3": 90.0})
        self.assertEqual(analysis.format_n_theta(values, [33, 90]), "33=2;90=0")

    def test_clf_counts_ties_and_excludes_baseline(self):
        rows = []
        for sc, k, u1, u2 in (("A-k0", 0, 99, 1), ("A-k1-01", 1, 50, 50), ("A-k1-02", 1, 70, 10)):
            rows += [{"topologi": "A", "scenario_id": sc, "k": k, "tingkat_trafik": "rendah", "link_id": "e1",
                      "utilisasi_link_pct": u1},
                     {"topologi": "A", "scenario_id": sc, "k": k, "tingkat_trafik": "rendah", "link_id": "e2",
                      "utilisasi_link_pct": u2}]
        clf = analysis.clf_table(pd.DataFrame(rows), 0.0).set_index("link_id")
        self.assertEqual(clf.loc["e1", "clf"], 1.0)
        self.assertEqual(clf.loc["e2", "clf"], 0.5)


class TrafficTest(unittest.TestCase):
    def test_demanded_load_is_per_direction(self):
        paths = {"a": ["s1", "s2", "s3"], "b": ["s1", "s2"], "c": ["s2", "s1"]}
        load = traffic.demanded_load(paths, {"a": 1, "b": 2, "c": 4})
        self.assertEqual(load, {("s1", "s2"): 3.0, ("s2", "s3"): 1.0, ("s2", "s1"): 4.0})

    def test_rate_formula_matches_guide_example(self):
        # Contoh panduan: C_e = 10, n_maks = 3 -> 0,83 / 1,67 / 2,5 Mbit/s.
        self.assertAlmostEqual(traffic.rate_for_target(25, 10, 3), 0.8333, places=3)
        self.assertAlmostEqual(traffic.rate_for_target(75, 10, 3), 2.5)

    def test_rate_still_todo_is_rejected(self):
        with self.assertRaises(ValueError):
            traffic.rate_bps({"laju_mbps": {"rendah": "TODO"}}, "rendah")

    def test_ports_are_unique(self):
        ports = [traffic.od_port({"base_port": 5201}, i) for i in range(8)]
        self.assertEqual(len(set(ports)), 8)

    def test_receiver_rate_from_intervals_when_end_sum_is_zero(self):
        # Bentuk JSON penerima iperf3 3.9: end.sum.bytes = 0. 2 s, 500 kB -> 2 Mbit/s.
        data = {"intervals": [{"sum": {"start": 0, "end": 1, "bytes": 250000}},
                              {"sum": {"start": 1, "end": 2, "bytes": 250000}}],
                "end": {"sum": {"bytes": 0, "bits_per_second": 0, "lost_percent": 12.5}}}
        path = Path(__file__).parent / "_r.json"
        path.write_text(json.dumps(data))
        try:
            result = traffic.parse_receiver(path)
        finally:
            path.unlink()
        self.assertAlmostEqual(result["bps"], 2e6)
        self.assertEqual(result["loss_pct"], 12.5)


class AttemptSelectionTest(unittest.TestCase):
    def test_policy_prefers_first_healthy_and_keeps_flagged_only_when_needed(self):
        def row(run, rep, note):
            return {"run_id": run, "scenario_id": "A-k1-01", "tingkat_trafik": "tinggi", "repetisi_ke": rep, "catatan": note}
        meta = pd.DataFrame([row("r1", 1, "PERIKSA: x"), row("r1_a2", 1, ""),      # diulang dan sehat
                             row("r2", 2, ""),                                     # sehat sejak awal
                             row("r3", 3, "PERIKSA: x"), row("r3_a2", 3, "PERIKSA: y"),  # dua kali ber-PERIKSA
                             row("r4", 4, "GAGAL: z"), row("r4_a2", 4, "")])       # gagal lalu sehat
        self.assertEqual(sorted(analysis.select_attempts(meta)["run_id"]), ["r1_a2", "r2", "r3_a2", "r4_a2"])

    def test_quiescent_gap_by_hand(self):
        def row(tx_a, rx_b, tx_b, rx_a):
            return {"link_id": "s1-s2", "endpoint_a": "s1", "endpoint_b": "s2", "tx_bytes_a": tx_a, "rx_bytes_b": rx_b,
                    "tx_bytes_b": tx_b, "rx_bytes_a": rx_a}
        # 2 MB terkirim, 1 kB hilang = 0,05%; arah balik kecil tidak dihitung persennya tetapi bytenya dicatat.
        pct, size, rows = runner.quiescent_port_gap([row(0, 0, 0, 0)], [row(2_000_000, 1_999_000, 500, 400)])
        self.assertAlmostEqual(pct, 0.05)
        self.assertEqual(size, 1000)
        self.assertEqual(rows[1]["selisih_byte"], 100)

    def test_demand_deviation_by_hand(self):
        # 10 s, satu aliran 10 Mbit/s, rasio 1 pada C_e 100: harapan 10%. Terukur 11 Mbit/s = 11%, simpangan 1 poin.
        def sample(t, tx):
            return {"timestamp": str(t), "link_id": "s1-s2", "endpoint_a": "s1", "endpoint_b": "s2",
                    "tx_bytes_a": tx, "tx_bytes_b": 999999}
        samples = [sample(0, 0), sample(10, 13_750_000)]
        self.assertAlmostEqual(runner.demand_deviation(samples, {"OD": ["s1", "s2"]}, 10, 100, 1.0), 1.0)

    def test_demand_deviation_ignores_unused_direction(self):
        samples = [{"timestamp": str(t), "link_id": "s1-s2", "endpoint_a": "s1", "endpoint_b": "s2", "tx_bytes_a": 0,
                    "tx_bytes_b": t * 1000} for t in (0, 10)]
        self.assertEqual(runner.demand_deviation(samples, {}, 10, 100, 1.0), 0.0)

    def test_parse_ports_desc_and_down_markers(self):
        text = ("OFPST_PORT_DESC reply (OF1.3) (xid=0x2):\n"
                " 1: addr:aa\n     config:     0\n     state:      LIVE\n"
                " 2: addr:bb\n     config:     PORT_DOWN\n     state:      LINK_DOWN\n"
                " LOCAL: addr:cc\n     config:     PORT_DOWN\n     state:      LINK_DOWN\n")
        blocks = runner.parse_ports_desc(text)
        self.assertEqual(set(blocks), {1, 2})
        self.assertFalse(runner.port_is_down(blocks[1]))
        self.assertTrue(runner.port_is_down(blocks[2]))

    def test_parse_tc_dropped_sums_per_interface(self):
        text = ("== s1-eth2\nqdisc htb 5: root\n Sent 10 bytes 1 pkt (dropped 3, overlimits 0 requeues 0)\n"
                "== s2-eth2\nqdisc htb 5: root\n Sent 10 bytes 1 pkt (dropped 0, overlimits 0 requeues 0)\n"
                "qdisc pfifo 10: parent 5:1\n Sent 1 bytes 1 pkt (dropped 2, overlimits 0 requeues 0)\n")
        self.assertEqual(runner.parse_tc_dropped(text), {"s1-eth2": 3, "s2-eth2": 2})

    def test_lowest_received_ignores_disconnected_od(self):
        rows = [{"laju_diterima_bps": 990, "laju_diminta_bps": 1000}, {"laju_diterima_bps": "", "laju_diminta_bps": 1000},
                {"laju_diterima_bps": 999, "laju_diminta_bps": 1000}]
        self.assertEqual(runner.lowest_received_pct(rows), 99.0)
        self.assertIsNone(runner.lowest_received_pct([{"laju_diterima_bps": "", "laju_diminta_bps": 1}]))


class ScenarioTest(unittest.TestCase):
    CONFIG = Path(__file__).resolve().parent.parent / "config"

    def candidates(self, name, seed=20261106):
        td = topology.TopologyDef.load(self.CONFIG / f"topo_{name}.yaml")
        return failure.build_candidates(td, ["s1-s2"], seed)

    def test_critical_counts_by_hand(self):
        for name, critical, others in (("A", 5, 3), ("B", 8, 2)):
            rows = self.candidates(name)
            k1 = [r for r in rows if r["k"] == 1]
            self.assertEqual(sum(r["kelas_pemilihan"] == "kritis" for r in k1), critical)
            self.assertEqual(sum(r["kelas_pemilihan"] == "acak" for r in k1), others)

    def test_class_sizes_by_hand(self):
        sizes = {"A": {"kritis+kritis": 10, "kritis+acak": 15, "acak+acak": 3},
                 "B": {"kritis+kritis": 28, "kritis+acak": 16, "acak+acak": 1}}
        for name, expected in sizes.items():
            got = {}
            for row in self.candidates(name):
                if row["k"] == 2:
                    got[row["kelas_pemilihan"]] = got.get(row["kelas_pemilihan"], 0) + 1
            self.assertEqual(got, expected)

    def test_same_seed_same_list_and_seed_matters(self):
        self.assertEqual(self.candidates("A"), self.candidates("A"))
        self.assertNotEqual(self.candidates("A", 1), self.candidates("A", 2))

    def test_small_m_is_prefix_of_large_m(self):
        rows = self.candidates("A")
        small = {r["tautan_gagal"] for r in failure.select_scenarios(rows, 1) if r["k"] == 2}
        large = {r["tautan_gagal"] for r in failure.select_scenarios(rows, 3) if r["k"] == 2}
        self.assertTrue(small < large)

    def test_selection_counts_and_columns(self):
        rows = failure.select_scenarios(self.candidates("B"), 2, 1, "2026-11-07")
        self.assertEqual(sum(r["k"] == 0 for r in rows), 1)
        self.assertEqual(sum(r["k"] == 1 for r in rows), 10)
        self.assertEqual(sum(r["k"] == 2 for r in rows), 5)
        self.assertEqual(list(rows[0]), failure.SCENARIO_COLUMNS)
        k2 = [r for r in rows if r["k"] == 2]
        self.assertEqual(k2[0]["scenario_id"], "B-k2-01")
        self.assertEqual(k2[0]["tanggal_dibekukan"], "2026-11-07")


class PilotFiveTest(unittest.TestCase):
    def test_n_theta_baseline_is_strict_and_per_topology(self):
        summary = pd.DataFrame([
            {"topologi": "A", "tingkat_trafik": "tinggi", "link_id": "e1", "u_median_pct": 77.2},
            {"topologi": "A", "tingkat_trafik": "tinggi", "link_id": "e2", "u_median_pct": 67.0},
            {"topologi": "A", "tingkat_trafik": "tinggi", "link_id": "e3", "u_median_pct": 20.0},
        ])
        row = analysis.n_theta_baseline(summary, [33, 67, 80]).iloc[0]
        self.assertEqual((row["N_33"], row["N_67"], row["N_80"]), (2, 1, 0))  # 67,0 tidak lebih dari 67
        self.assertEqual(row["u_maks_pct"], 77.2)


class PilotFourTest(unittest.TestCase):
    def test_statistics_by_hand(self):
        # 2, 4, 6: rerata 4, median 4, s = 2, CoV 50%, IK = 4,303 x 2 / akar 3 = 4,969.
        stats = runner.repetition_statistics([2, 4, 6])
        self.assertEqual((stats["rerata_pct"], stats["median_pct"], stats["std_pct"]), (4, 4, 2))
        self.assertAlmostEqual(stats["cov_pct"], 50)
        self.assertAlmostEqual(stats["ik95_setengah_pct"], 4.9687, places=3)

    def test_median_stability_needs_five_values_and_small_change(self):
        self.assertFalse(runner.median_is_stable([50, 50, 50, 50]))
        self.assertTrue(runner.median_is_stable([50, 50, 50, 50, 50.1]))
        self.assertFalse(runner.median_is_stable([50, 60, 70, 80, 90]))

    def test_criterion_rejects_high_cov(self):
        self.assertFalse(runner.repetition_criterion_met([40, 60, 40, 60, 40, 60]))
        self.assertTrue(runner.repetition_criterion_met([50, 50.1, 49.9, 50, 50, 50.1]))

    def test_scenario_budget_on_candidates_by_hand(self):
        config = Path(__file__).resolve().parent.parent / "config"
        limits = runner.scenario_budget(topology.TopologyDef.load(config / "topo_A.yaml"),
                                        topology.TopologyDef.load(config / "topo_B.yaml"))
        # A: 4 bridge + s1-s2 = 5 kritis, 3 non-kritis. B: 8 anggota potongan (sudah termasuk s1-s2), 2 non-kritis.
        self.assertEqual(limits["A"], {"tautan_kritis": 5, "tautan_non_kritis": 3, "n_1": 8, "maks_kritis_kritis": 10,
                                       "maks_kritis_acak": 15, "maks_acak_acak": 3})
        self.assertEqual(limits["B"], {"tautan_kritis": 8, "tautan_non_kritis": 2, "n_1": 10, "maks_kritis_kritis": 28,
                                       "maks_kritis_acak": 16, "maks_acak_acak": 1})


class PilotThreeTest(unittest.TestCase):
    def test_welch_formula_by_hand(self):
        # w = 1: titik pertama sendiri; berikutnya rerata 3 titik; titik terakhir dibuang.
        self.assertEqual(analysis.welch_moving_average([1, 2, 3, 4, 5], 1), [1, 2, 3, 4])
        # w = 2, indeks 1 memakai 3 titik, indeks 2 memakai 5 titik.
        self.assertEqual(analysis.welch_moving_average([0, 3, 6, 9, 12, 15], 2), [0, 3, 6, 9])

    def test_warmup_is_first_point_after_last_excursion(self):
        times = list(range(10))
        smooth = [0, 50, 90, 100, 100, 100, 100, 100, 100, 100]
        warm, steady = analysis.welch_warmup(times, smooth, steady_from=4, tolerance_pct=1)
        self.assertEqual(steady, 100)
        self.assertEqual(warm, 3)

    def test_warmup_ignores_return_within_tolerance_only_after_last_excursion(self):
        times = list(range(8))
        smooth = [100, 100, 90, 100, 100, 100, 100, 100]
        warm, _ = analysis.welch_warmup(times, smooth, steady_from=4, tolerance_pct=1)
        self.assertEqual(warm, 3)

    def test_interval_series_two_second_step_uses_every_other_sample(self):
        frame = pd.DataFrame([counter_row("r", "s1-s2", 100 + i, i * 1_250_000, 0) for i in range(5)])
        one = analysis.interval_series(frame, 100e6, 100.0, 1)
        two = analysis.interval_series(frame, 100e6, 100.0, 2)
        forward_one = one[one["arah"] == "s1->s2"]
        forward_two = two[two["arah"] == "s1->s2"]
        self.assertEqual(len(forward_one), 4)
        self.assertEqual(len(forward_two), 2)
        self.assertAlmostEqual(forward_one["utilisasi_pct"].iloc[0], 10.0)
        self.assertAlmostEqual(forward_two["utilisasi_pct"].iloc[0], 10.0)
        self.assertEqual(list(forward_two["t_s"]), [2.0, 4.0])

    def test_window_wcll_uses_only_samples_inside_window(self):
        rows = [counter_row("r", "s1-s2", t, tx, 0) for t, tx in
                ((0.0, 0), (10.0, 99_000_000), (20.0, 100_250_000), (30.0, 101_500_000))]
        # Jendela 10-30 s: 2,5 MB dalam 20 s = 1 Mbit/s = 10% dari 10 Mbit/s.
        self.assertAlmostEqual(analysis.window_wcll(pd.DataFrame(rows), 10e6, 10.0, 30.0), 10.0)


class PilotTest(unittest.TestCase):
    def test_heaviest_failure_keeps_all_od_connected(self):
        class Cfg:
            od_pairs = ForwardingTest.OD

            @staticmethod
            def topo(_):
                return triangle()
        # Gagal s1-s3: OD-3 pindah ke s1-s2-s3, s1->s2 membawa OD-1 + OD-3 = 2.
        link, n = runner.heaviest_single_failure(Cfg, triangle())
        self.assertEqual(n, 2)
        self.assertIn(link, [("s1", "s2"), ("s1", "s3")])

    def test_parse_mpstat(self):
        text = ("Linux 5.15 (mininet-lab) 11/06/26 _x86_64_ (2 CPU)\n\n"
                "04:00:00 CPU %usr %nice %sys %iowait %irq %soft %steal %guest %gnice %idle\n"
                "04:00:01 all 10.00 0.00 5.00 0.00 0.00 1.00 2.50 0.00 0.00 81.50\n"
                "04:00:02 all 20.00 0.00 5.00 0.00 0.00 1.00 0.00 0.00 0.00 74.00\n"
                "Average: all 15.00 0.00 5.00 0.00 0.00 1.00 1.25 0.00 0.00 77.75\n")
        self.assertEqual(runner.parse_mpstat(text), [(81.5, 2.5), (74.0, 0.0)])


class SchemaTest(unittest.TestCase):
    def test_seven_files_of_table_3_9(self):
        self.assertEqual(len(export.SCHEMA), 7)
        self.assertEqual(export.SCHEMA["wcll_summary.csv"],
                         ["run_id", "scenario_id", "topologi", "k", "tingkat_trafik", "wcll_pct", "link_wcll",
                          "delta_wcll_pct", "jumlah_pelanggaran_ambang"])

    def test_parse_failed_links(self):
        self.assertEqual(failure.parse_failed_links("s1-s2;s3-s4"), [("s1", "s2"), ("s3", "s4")])
        self.assertEqual(failure.parse_failed_links("–"), [])


class ReportTest(unittest.TestCase):
    def test_tie_rank_shares_rank_within_tolerance(self):
        values = pd.Series([19.296, 19.295, 0.002, -19.29, 19.30], index=list("abcde"))
        ranks = report.tie_rank(values, 0.05)
        self.assertEqual(ranks.to_dict(), {"a": 1, "b": 1, "c": 4, "d": 5, "e": 1})

    def test_rq2_marks_and_ties(self):
        inst = pd.DataFrame({"topologi": ["A"] * 3, "k": [1] * 3, "tingkat_trafik": ["tinggi"] * 3,
                             "scenario_id": ["A-k1-01", "A-k1-02", "A-k1-03"], "wcll_pct": [96.47, 96.45, 50.0],
                             "delta_wcll_pct": [19.3, 19.28, -27.0], "r_od_pct": [100.0, 100.0, 62.5]})
        scen = pd.DataFrame({"scenario_id": ["A-k1-01", "A-k1-02", "A-k1-03"],
                             "tautan_gagal": ["s1-s2", "s3-s4", "s1-s8"]}).set_index("scenario_id")
        row = report.rq2_table(inst, scen, 0.05).iloc[0]
        self.assertEqual(row["scenario_wcll_seri"], "A-k1-01;A-k1-02")
        self.assertEqual(row["penanda"], "[r]")
        self.assertEqual(row["instance_r_od_lt_100"], 1)

    def test_direction_flows_counts_each_hop(self):
        flows = report._direction_flows({"OD-1": ["s1", "s2", "s3"], "OD-2": ["s3", "s2"]})
        self.assertEqual(flows, {("s1", "s2"): ["OD-1"], ("s2", "s3"): ["OD-1"], ("s3", "s2"): ["OD-2"]})


if __name__ == "__main__":
    unittest.main()
