"""Uji tambahan revisi pembimbing (Desember 2026). Tanpa root; angka harapan dihitung tangan.

Kategori: kasus normal, kasus batas, dan masukan tidak valid untuk fungsi yang ditambah atau diperkuat.
"""
import sys
import unittest
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from wcll import analysis, failure, forwarding, live, measurement, runner, sensitivity, topology  # noqa: E402


def triangle():
    return topology.TopologyDef("T", 10, ["s1", "s2", "s3"], {"h1": "s1", "h2": "s2", "h3": "s3"},
                                [("s1", "s2", 1), ("s2", "s3", 1), ("s1", "s3", 1)],
                                {"s1": [0, 1], "s2": [1, 0], "s3": [-1, 0]})


def square():
    return topology.TopologyDef("Q", 10, ["s1", "s2", "s3", "s4"], {"h1": "s1", "h3": "s3"},
                                [("s1", "s2", 1), ("s2", "s3", 1), ("s3", "s4", 1), ("s1", "s4", 1)])


OD = [{"id": "OD-1", "src": "h1", "dst": "h2"}, {"id": "OD-2", "src": "h2", "dst": "h1"},
      {"id": "OD-3", "src": "h1", "dst": "h3"}]
RULE = (" cookie=0x0, duration=1.2s, table=0, n_packets=0, n_bytes=0, "
        "priority={p},ip,in_port={i},nw_src=10.0.0.1,nw_dst=10.0.0.2 actions=output:{o}\n")


class ForwardingValidationTest(unittest.TestCase):
    def test_missing_failed_link_rejected(self):
        with self.assertRaises(ValueError):
            forwarding.compute_paths(triangle(), [("s1", "s9")], OD)

    def test_unknown_host_rejected(self):
        with self.assertRaises(ValueError):
            forwarding.compute_paths(triangle(), [], [{"id": "X", "src": "h1", "dst": "h9"}])

    def test_same_source_and_destination_rejected(self):
        with self.assertRaises(ValueError):
            forwarding.compute_paths(triangle(), [], [{"id": "X", "src": "h1", "dst": "h1"}])

    def test_cache_uses_one_computation_per_switch_pair(self):
        paths, _ = forwarding.compute_paths(triangle(), [], OD)
        self.assertEqual(paths["OD-2"], paths["OD-1"][::-1])

    def test_compare_flows_exact_match(self):
        expected = [("s1", 1, "10.0.0.1", "10.0.0.2", 2)]
        self.assertEqual(forwarding.compare_flows(expected, {"s1": RULE.format(p=100, i=1, o=2)}), [])

    def test_compare_flows_reports_unparsed_priority_and_duplicate(self):
        expected = [("s1", 1, "10.0.0.1", "10.0.0.2", 2)]
        odd = " cookie=0x0, duration=1s, table=0, priority=100,arp actions=drop\n"
        problems = forwarding.compare_flows(expected, {"s1": RULE.format(p=100, i=1, o=2) + odd})
        self.assertTrue(any("tidak sesuai pola" in p for p in problems))
        problems = forwarding.compare_flows(expected, {"s1": RULE.format(p=200, i=1, o=2)})
        self.assertTrue(any("prioritas 200" in p for p in problems))
        problems = forwarding.compare_flows(expected, {"s1": RULE.format(p=100, i=1, o=2) * 2})
        self.assertTrue(any("ganda" in p for p in problems))

    def test_compare_flows_reports_missing_rule(self):
        expected = [("s1", 1, "10.0.0.1", "10.0.0.2", 2), ("s2", 2, "10.0.0.1", "10.0.0.2", 1)]
        problems = forwarding.compare_flows(expected, {"s1": RULE.format(p=100, i=1, o=2), "s2": ""})
        self.assertTrue(any("kurang" in p for p in problems))
        self.assertTrue(any("jumlah baris aturan 1" in p for p in problems))

    def test_parse_dump_flows_ignores_other_priority(self):
        self.assertEqual(forwarding.parse_dump_flows("s1", RULE.format(p=5, i=1, o=2)), set())


class ScenarioRevisionTest(unittest.TestCase):
    def candidates(self):
        # Segitiga s1-s2-s3 ditambah bridge s3-s4: hanya s3-s4 yang kritis, sehingga kelas kritis+kritis kosong.
        td = topology.TopologyDef("P", 10, ["s1", "s2", "s3", "s4"], {"h1": "s1", "h4": "s4"},
                                  [("s1", "s2", 1), ("s2", "s3", 1), ("s1", "s3", 1), ("s3", "s4", 1)])
        return failure.build_candidates(td, [], 7)

    def test_select_rejects_class_without_enough_candidates(self):
        with self.assertRaises(ValueError):
            failure.select_scenarios(self.candidates(), 1, random_random=1)

    def test_select_allows_empty_class_with_zero_target(self):
        rows = failure.select_scenarios(self.candidates(), 0, random_random=1)
        self.assertEqual([r["kelas_pemilihan"] for r in rows if r["k"] == 2], ["acak+acak"])

    def test_complete_k2_continues_numbering_and_skips_frozen(self):
        frozen = [{"scenario_id": "T-k2-01", "topologi": "T", "k": "2", "tautan_gagal": "s1-s2;s2-s3"}]
        rows = failure.complete_k2(triangle(), frozen)
        self.assertEqual([r["scenario_id"] for r in rows], ["T-k2-02", "T-k2-03"])
        self.assertEqual({r["tautan_gagal"] for r in rows}, {"s1-s2;s1-s3", "s2-s3;s1-s3"})
        self.assertTrue(all(r["kelas_pemilihan"] == "enumerasi" for r in rows))

    def test_k1_coverage(self):
        rows = [{"topologi": "T", "k": "1", "tautan_gagal": "s1-s2"}]
        tested, missing = failure.k1_coverage(triangle(), rows)
        self.assertEqual(tested, ["s1-s2"])
        self.assertEqual(missing, ["s2-s3", "s1-s3"])

    def test_explicit_k1_enumeration_covers_every_link(self):
        td = square()
        rows = failure.build_candidates(td, [], 3, k1_seluruh_tautan=True)
        tested, missing = failure.k1_coverage(td, rows)
        self.assertEqual(missing, [])


class CounterIntegrityTest(unittest.TestCase):
    def frame(self, tx):
        return pd.DataFrame([{"timestamp": 100.0 + i, "run_id": "r", "link_id": "s1-s2", "endpoint_a": "s1",
                              "endpoint_b": "s2", "tx_bytes_a": v, "tx_bytes_b": 0} for i, v in enumerate(tx)])

    def test_reset_is_rejected(self):
        with self.assertRaises(ValueError):
            analysis.utilization_from_counters(self.frame([0, 100, 50]), {"r": 1e6})

    def test_empty_value_is_rejected(self):
        with self.assertRaises(ValueError):
            analysis.utilization_from_counters(self.frame([0, None, 200]), {"r": 1e6})

    def test_integrity_summary_by_hand(self):
        table = analysis.counter_integrity(self.frame([0, 100, 250]))
        row = table.iloc[0]
        self.assertEqual(row["jumlah_sampel"], 3)
        self.assertAlmostEqual(row["interval_rerata_s"], 1.0)
        self.assertEqual(row["reset_penghitung"], 0)

    def test_missing_port_raises_in_sample(self):
        original = measurement.read_switch
        measurement.read_switch = lambda sw, timing=None: (1.0, {2: {"tx_bytes": 5, "rx_bytes": 5, "tx_dropped": 0}})
        try:
            ports = {"links": [{"link_id": "s1-s2", "endpoint_a": "s1", "endpoint_b": "s2", "iface_a": "a",
                                "iface_b": "b", "ovs_port_a": 2, "ovs_port_b": 3}]}
            with self.assertRaises(RuntimeError):
                measurement.sample_once(["s1", "s2"], ports, "r", "x")
        finally:
            measurement.read_switch = original


class AggregationRevisionTest(unittest.TestCase):
    def test_r_od_min_identity_recorded(self):
        inst = pd.DataFrame({"topologi": "A", "k": 2, "tingkat_trafik": "tinggi",
                             "scenario_id": ["A-k2-01", "A-k2-02"], "wcll_pct": [57.9, 38.6],
                             "r_od_pct": [62.5, 25.0], "delta_wcll_pp": [-19.3, -38.6]})
        row = analysis.base_condition_table(inst).iloc[0]
        self.assertEqual(row["scenario_wcll"], "A-k2-01")
        self.assertEqual(row["scenario_r_od_min"], "A-k2-02")

    def test_clf_per_scenario_equals_per_level_when_ranking_same(self):
        rows = []
        for sid, top in (("A-k1-01", "e1"), ("A-k1-02", "e2")):
            for level, scale in (("rendah", 1), ("tinggi", 3)):
                for link, base in (("e1", 10), ("e2", 5)):
                    value = base * scale if link != top else 20 * scale
                    rows.append({"topologi": "A", "scenario_id": sid, "k": 1, "tingkat_trafik": level,
                                 "link_id": link, "utilisasi_link_pct": value})
        links = pd.DataFrame(rows)
        a = analysis.clf_table(links, 0.05)
        b = analysis.clf_table(links, 0.05, ("scenario_id",))
        self.assertEqual(list(a["clf"]), [0.5, 0.5])
        self.assertEqual(list(b["clf"]), [0.5, 0.5])


class OverloadVerdictTest(unittest.TestCase):
    ROW = {"utilisasi_tertinggi_pct": 99.4, "arah_tertinggi": "s1->s2", "diminta_total_mbps": 60.0,
           "diterima_total_mbps": 48.27, "loss_maks_pct": 0.0, "tx_dropped_ovs": 0}

    def test_sender_held_back_passes_with_mechanism(self):
        status, detail = runner.overload_verdict(self.ROW, {"s1-eth2": 0}, {"laju_kirim_mbps": 48.34, "paket_kirim": 10})
        self.assertEqual(status, "LULUS (mekanisme: pengirim tertahan)")
        self.assertIn("tidak pernah dikirim", detail)

    def test_recorded_drop_passes(self):
        status, _ = runner.overload_verdict(self.ROW, {"s1-eth2": 30}, {"laju_kirim_mbps": 60.0, "paket_kirim": 10})
        self.assertIs(status, True)

    def test_load_above_capacity_fails(self):
        status, _ = runner.overload_verdict(dict(self.ROW, utilisasi_tertinggi_pct=110), {}, {"laju_kirim_mbps": 60, "paket_kirim": 1})
        self.assertIs(status, False)

    def test_reduced_receive_without_sender_data_passes(self):
        status, _ = runner.overload_verdict(self.ROW, {}, {"laju_kirim_mbps": 60.0, "paket_kirim": 10})
        self.assertIs(status, True)

    def test_excess_not_recorded_fails(self):
        status, _ = runner.overload_verdict(dict(self.ROW, diterima_total_mbps=60.0), {}, {"laju_kirim_mbps": 60, "paket_kirim": 1})
        self.assertIs(status, False)


class SensitivityTest(unittest.TestCase):
    def test_demand_utilization_by_hand(self):
        # Satu aliran 2 Mbit/s lewat s1->s2, rasio header 1,0, C_e 10 -> 20%; tautan lain 0%.
        util = sensitivity.demand_utilization(triangle(), {"OD-1": ["s1", "s2"]}, 2.0, 1.0)
        self.assertEqual(util, {"s1-s2": 20.0, "s2-s3": 0.0, "s1-s3": 0.0})

    def test_equal_cost_choices_on_square(self):
        od = [{"id": "OD-1", "src": "h1", "dst": "h3"}]
        choices = list(sensitivity.equal_cost_choices(square(), [], od))
        self.assertEqual(sorted(c["OD-1"][1] for c in choices), ["s2", "s4"])

    def test_tiebreak_base_condition_flags_robustness(self):
        table = pd.DataFrame([
            {"topologi": "Q", "k": 1, "tingkat_trafik": "tinggi", "wcll_analitis_prototipe_pct": 40,
             "wcll_analitis_min_pct": 40, "wcll_analitis_maks_pct": 40},
            {"topologi": "Q", "k": 0, "tingkat_trafik": "tinggi", "wcll_analitis_prototipe_pct": 40,
             "wcll_analitis_min_pct": 20, "wcll_analitis_maks_pct": 40}])
        result = sensitivity.tiebreak_base_condition(table).set_index("k")
        self.assertTrue(result.loc[1, "kokoh_terhadap_pemecah_seri"])
        self.assertFalse(result.loc[0, "kokoh_terhadap_pemecah_seri"])


class LiveSnapshotTest(unittest.TestCase):
    def snapshot(self, down=()):
        td = triangle()
        paths, lost = forwarding.compute_paths(td, [tuple(x.split("-")) for x in down], OD)
        ports = TestPorts.PORTS
        links = [{"link_id": l["link_id"], "a": l["endpoint_a"], "b": l["endpoint_b"], "iface_a": "x", "iface_b": "y",
                  "port_a": l["ovs_port_a"], "port_b": l["ovs_port_b"], "up_a": l["link_id"] not in down,
                  "up_b": l["link_id"] not in down, "htb_a_mbps": 10.0, "htb_b_mbps": 10.0,
                  "dirancang_gagal": l["link_id"] in down} for l in ports["links"]]
        rules = len(forwarding.build_flows(td, ports, OD, paths))
        return {"topologi": "T", "waktu": "t", "scenario_id": "T-k1-01",
                "switch": [{"nama": s, "fail_mode": "secure", "jumlah_port": 3, "jumlah_aturan": 0} for s in td.switches[:-1]]
                + [{"nama": "s3", "fail_mode": "secure", "jumlah_port": 3, "jumlah_aturan": rules}],
                "host": [{"host": h, "ip": td.host_ip(h), "switch": s, "iface_switch": "z", "port": 1, "up": True,
                          "htb_mbps": None} for h, s in td.hosts.items()],
                "tautan": links, "tautan_gagal": sorted(down), "jalur": paths, "od_terputus": lost, "ping": {}}

    def test_parse_htb_rate(self):
        self.assertEqual(live.parse_htb_rate("class htb 5:1 root prio 0 rate 50Mbit ceil 50Mbit burst 15Kb"), 50.0)
        self.assertIsNone(live.parse_htb_rate(""))

    def test_check_passes_for_consistent_snapshot(self):
        items, ok = live.check(triangle(), self.snapshot(["s1-s2"]), 10, OD)
        self.assertTrue(ok, items)

    def test_check_detects_failed_link_still_up(self):
        snap = self.snapshot(["s1-s2"])
        snap["tautan"][0]["up_a"] = snap["tautan"][0]["up_b"] = True
        items, ok = live.check(triangle(), snap, 10, OD)
        self.assertFalse(ok)

    def test_svg_drawn_from_snapshot(self):
        svg = live.to_svg(self.snapshot(["s1-s2"]), triangle().pos)
        self.assertIn("stroke-dasharray", svg)  # tautan gagal digambar putus-putus
        self.assertEqual(svg.count("<circle"), 3)


class TestPorts:
    PORTS = {
        "links": [
            {"link_id": "s1-s2", "endpoint_a": "s1", "endpoint_b": "s2", "ovs_port_a": 2, "ovs_port_b": 2},
            {"link_id": "s2-s3", "endpoint_a": "s2", "endpoint_b": "s3", "ovs_port_a": 3, "ovs_port_b": 2},
            {"link_id": "s1-s3", "endpoint_a": "s1", "endpoint_b": "s3", "ovs_port_a": 3, "ovs_port_b": 3},
        ],
        "hosts": {h: {"switch": s, "ovs_port": 1} for h, s in (("h1", "s1"), ("h2", "s2"), ("h3", "s3"))},
    }


if __name__ == "__main__":
    unittest.main()
