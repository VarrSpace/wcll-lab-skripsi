"""Analisis sensitivitas dan pemeriksaan tambahan (koreksi pembimbing, Desember 2026).

Semua fungsi di sini membaca konfigurasi, daftar skenario, dan data hasil eksperimen; tidak ada yang
menulis ke data/raw. Dua jenis hasil dibedakan dengan tegas:
  * analitis  : beban dihitung dari jalur terpasang x laju OD x rasio header / C_e (model beban diminta);
  * terukur   : dihitung dari penghitung port OVS (data/raw/link_counter_raw.csv).
Model analitis hanya sah bila beban di bawah C_e; kesesuaiannya dengan hasil terukur diperiksa di
model_vs_measured dan harus dilaporkan bersama setiap hasil analitis.
"""
import itertools
import random
from pathlib import Path

import networkx as nx
import pandas as pd

from wcll import analysis, failure, forwarding, topology, traffic


def demand_utilization(td, paths, rate_mbps, header_ratio):
    """{link_id: utilisasi tautan (%) = maks dua arah} menurut model beban diminta."""
    load = traffic.demanded_load(paths, {od: rate_mbps for od in paths})
    capacity = float(td.capacity_mbps)
    result = {}
    for a, b, _ in td.links:
        flows = max(load.get((a, b), 0.0), load.get((b, a), 0.0))
        result[topology.link_id(a, b)] = flows * header_ratio / capacity * 100
    return result


def equal_cost_choices(td, failed, od_pairs):
    """Semua kombinasi pilihan jalur terpendek berbobot sama, satu jalur per pasangan switch tak berurut
    (jalur balik = kebalikan jalur maju, sama dengan aturan prototipe)."""
    g = td.graph()
    g.remove_edges_from(failed)
    keys = []
    for od in od_pairs:
        key = tuple(sorted((td.hosts[od["src"]], td.hosts[od["dst"]])))
        if key not in keys:
            keys.append(key)
    options = []
    for key in keys:
        try:
            options.append([list(p) for p in nx.all_shortest_paths(g, key[0], key[1])])
        except nx.NetworkXNoPath:
            options.append([None])
    for combo in itertools.product(*options):
        chosen = dict(zip(keys, combo))
        paths = {}
        for od in od_pairs:
            a, b = td.hosts[od["src"]], td.hosts[od["dst"]]
            key = tuple(sorted((a, b)))
            if chosen[key] is not None:
                paths[od["id"]] = chosen[key] if a == key[0] else chosen[key][::-1]
        yield paths


def _top(util, tolerance):
    peak = max(util.values())
    return sorted(l for l, v in util.items() if v >= peak - tolerance)


def tiebreak_range(cfg, scenarios, tolerance):
    """Per skenario dan taraf: WCLL analitis dengan pemecah seri prototipe, serta minimum dan maksimum
    WCLL analitis di antara SEMUA pilihan jalur berbobot sama."""
    ratio = float(cfg.params["rasio_counter_iperf"])
    rows = []
    for s in scenarios:
        td = cfg.topo(s["topologi"])
        failed = failure.parse_failed_links(s["tautan_gagal"])
        code_paths, lost = forwarding.compute_paths(td, failed, cfg.od_pairs)
        choices = list(equal_cost_choices(td, failed, cfg.od_pairs))
        for level, rate in cfg.traffic["laju_mbps"].items():
            code = demand_utilization(td, code_paths, rate, ratio)
            values, tops = [], set()
            for paths in choices:
                util = demand_utilization(td, paths, rate, ratio)
                values.append(max(util.values()))
                tops |= set(_top(util, tolerance))
            rows.append({"topologi": s["topologi"], "scenario_id": s["scenario_id"], "k": int(s["k"]),
                         "tingkat_trafik": level, "jumlah_pilihan_jalur": len(choices),
                         "wcll_analitis_prototipe_pct": max(code.values()),
                         "tautan_tertinggi_prototipe": ";".join(_top(code, tolerance)),
                         "wcll_analitis_min_pct": min(values), "wcll_analitis_maks_pct": max(values),
                         "tautan_tertinggi_mungkin": ";".join(sorted(tops)),
                         "r_od_pct": (len(cfg.od_pairs) - len(lost)) / len(cfg.od_pairs) * 100})
    return pd.DataFrame(rows)


def tiebreak_base_condition(table):
    """Batas WCLL(c) atas semua aturan pemecah seri: [maks_s min_s, maks_s maks_s]; bila sama, WCLL(c) kokoh."""
    rows = []
    for (topo, k, level), g in table.groupby(["topologi", "k", "tingkat_trafik"]):
        low, high = g["wcll_analitis_min_pct"].max(), g["wcll_analitis_maks_pct"].max()
        rows.append({"topologi": topo, "k": k, "tingkat_trafik": level,
                     "wcll_c_prototipe_pct": g["wcll_analitis_prototipe_pct"].max(),
                     "wcll_c_batas_bawah_pct": low, "wcll_c_batas_atas_pct": high,
                     "kokoh_terhadap_pemecah_seri": abs(high - low) < 1e-6})
    return pd.DataFrame(rows)


def edge_order_permutation(cfg, scenarios, trials=200, seed=1):
    """Ubah urutan penyisipan sisi graf secara acak dan hitung berapa kali jalur dan WCLL analitis berubah."""
    ratio = float(cfg.params["rasio_counter_iperf"])
    rate = cfg.traffic["laju_mbps"]["tinggi"]
    rng = random.Random(seed)
    rows = []
    for name in sorted({s["topologi"] for s in scenarios}):
        td = cfg.topo(name)
        mine = [s for s in scenarios if s["topologi"] == name]
        base = {s["scenario_id"]: forwarding.compute_paths(td, failure.parse_failed_links(s["tautan_gagal"]),
                                                           cfg.od_pairs)[0] for s in mine}
        changed_paths = changed_wcll = total = 0
        affected = set()
        for _ in range(trials):
            links = list(td.links)
            rng.shuffle(links)
            shuffled = topology.TopologyDef(td.name, td.capacity_mbps, td.switches, td.hosts, links, td.pos)
            for s in mine:
                paths, _ = forwarding.compute_paths(shuffled, failure.parse_failed_links(s["tautan_gagal"]), cfg.od_pairs)
                total += 1
                if paths != base[s["scenario_id"]]:
                    changed_paths += 1
                    w1 = max(demand_utilization(td, base[s["scenario_id"]], rate, ratio).values())
                    w2 = max(demand_utilization(td, paths, rate, ratio).values())
                    if abs(w1 - w2) > 0.01:
                        changed_wcll += 1
                        affected.add(s["scenario_id"])
        rows.append({"topologi": name, "permutasi": trials, "pasangan_skenario_permutasi": total,
                     "jalur_berubah": changed_paths, "wcll_tinggi_berubah": changed_wcll,
                     "skenario_terdampak": ";".join(sorted(affected))})
    return pd.DataFrame(rows)


def complete_k2_analytic(cfg, frozen, tolerance):
    """Seluruh kombinasi dua tautan per topologi (analitis): WCLL per taraf, R_OD, OD terputus, dan apakah
    kombinasi itu termasuk sampel daftar beku."""
    ratio = float(cfg.params["rasio_counter_iperf"])
    sampled = {(s["topologi"], frozenset(s["tautan_gagal"].split(";"))): s["scenario_id"]
               for s in frozen if str(s["k"]) == "2"}
    rows = []
    for name in ("A", "B"):
        td = cfg.topo(name)
        for pair in itertools.combinations([(a, b) for a, b, _ in td.links], 2):
            ids = [topology.link_id(*e) for e in pair]
            paths, lost = forwarding.compute_paths(td, list(pair), cfg.od_pairs)
            row = {"topologi": name, "tautan_gagal": ";".join(ids),
                   "scenario_beku": sampled.get((name, frozenset(ids)), ""),
                   "r_od_pct": (len(cfg.od_pairs) - len(lost)) / len(cfg.od_pairs) * 100,
                   "od_terputus": ";".join(lost)}
            for level, rate in cfg.traffic["laju_mbps"].items():
                util = demand_utilization(td, paths, rate, ratio)
                row[f"wcll_{level}_pct"] = max(util.values()) if paths else 0.0
                if level == "tinggi":
                    row["tautan_tertinggi"] = ";".join(_top(util, tolerance)) if paths else ""
            values = [max(demand_utilization(td, p, cfg.traffic["laju_mbps"]["tinggi"], ratio).values()) if p else 0.0
                      for p in equal_cost_choices(td, list(pair), cfg.od_pairs)]
            row["wcll_tinggi_seri_min_pct"], row["wcll_tinggi_seri_maks_pct"] = min(values), max(values)
            rows.append(row)
    return pd.DataFrame(rows)


def complete_k2_summary(complete):
    rows = []
    for name, g in complete.groupby("topologi"):
        sample = g[g["scenario_beku"] != ""]
        worst = g.loc[g["wcll_tinggi_pct"].idxmax()]
        lowest = g.loc[g["r_od_pct"].idxmin()]
        rows.append({"topologi": name, "jumlah_kombinasi": len(g), "jumlah_sampel_beku": len(sample),
                     "cakupan_sampel_pct": len(sample) / len(g) * 100,
                     "kombinasi_memutus_od": int((g["r_od_pct"] < 100).sum()),
                     "wcll_tinggi_maks_semua_pct": worst["wcll_tinggi_pct"],
                     "wcll_tinggi_maks_sampel_pct": sample["wcll_tinggi_pct"].max(),
                     "jumlah_kombinasi_pada_maks": int((abs(g["wcll_tinggi_pct"] - worst["wcll_tinggi_pct"]) < 1e-6).sum()),
                     "r_od_min_semua_pct": lowest["r_od_pct"], "kombinasi_r_od_min": lowest["tautan_gagal"],
                     "r_od_min_sampel_pct": sample["r_od_pct"].min(),
                     "wcll_tinggi_maks_semua_pemecah_seri_pct": g["wcll_tinggi_seri_maks_pct"].max()})
    return pd.DataFrame(rows)


def nested_k1_k2(cfg, complete):
    """Skenario bertingkat: untuk setiap {e, f}, bandingkan WCLL k = 2 dengan WCLL k = 1 untuk e dan f
    (analitis, taraf tinggi), sehingga pengaruh menambah satu tautan gagal terpisah dari identitas tautannya."""
    ratio = float(cfg.params["rasio_counter_iperf"])
    rate = cfg.traffic["laju_mbps"]["tinggi"]
    single = {}
    for name in ("A", "B"):
        td = cfg.topo(name)
        for a, b, _ in td.links:
            paths, lost = forwarding.compute_paths(td, [(a, b)], cfg.od_pairs)
            single[(name, topology.link_id(a, b))] = (max(demand_utilization(td, paths, rate, ratio).values()),
                                                      (len(cfg.od_pairs) - len(lost)) / len(cfg.od_pairs) * 100)
    rows = []
    for r in complete.itertuples():
        e, f = r.tautan_gagal.split(";")
        for first, second in ((e, f), (f, e)):
            w1, rod1 = single[(r.topologi, first)]
            rows.append({"topologi": r.topologi, "tautan_awal": first, "tautan_tambahan": second,
                         "wcll_k1_pct": w1, "r_od_k1_pct": rod1, "wcll_k2_pct": r.wcll_tinggi_pct,
                         "r_od_k2_pct": r.r_od_pct, "perubahan_wcll_pp": r.wcll_tinggi_pct - w1,
                         "perubahan_r_od_pp": r.r_od_pct - rod1})
    return pd.DataFrame(rows)


def model_vs_measured(analytic, instances):
    """Selisih WCLL terukur (median antarrepetisi) terhadap WCLL analitis pemecah seri prototipe."""
    merged = instances.merge(analytic[["scenario_id", "tingkat_trafik", "wcll_analitis_prototipe_pct"]],
                             on=["scenario_id", "tingkat_trafik"])
    merged["selisih_pp"] = merged["wcll_pct"] - merged["wcll_analitis_prototipe_pct"]
    return merged[["topologi", "scenario_id", "k", "tingkat_trafik", "wcll_pct", "wcll_analitis_prototipe_pct",
                   "selisih_pp", "r_od_pct"]]


def clf_tolerance(instance_links, tolerances=(0.0, 0.01, 0.05, 0.1, 0.5)):
    frames = []
    for tol in tolerances:
        for per, label in ((("scenario_id", "tingkat_trafik"), "skenario x taraf"), (("scenario_id",), "skenario")):
            table = analysis.clf_table(instance_links, tol, per)
            table.insert(0, "basis", label)
            table.insert(0, "toleransi_pp", tol)
            frames.append(table)
    return pd.concat(frames, ignore_index=True)


def ranking_identical_across_levels(instance_links, tolerance):
    """Skenario yang himpunan tautan tertingginya berbeda antartaraf (kosong = identik di semua skenario)."""
    differ = []
    for (topo, sid), g in instance_links[instance_links["k"] > 0].groupby(["topologi", "scenario_id"]):
        sets = {lvl: tuple(analysis.top_links(gl.set_index("link_id")["utilisasi_link_pct"], tolerance))
                for lvl, gl in g.groupby("tingkat_trafik")}
        if len(set(sets.values())) > 1:
            differ.append({"topologi": topo, "scenario_id": sid, **{f"tertinggi_{k}": ";".join(v) for k, v in sets.items()}})
    return pd.DataFrame(differ, columns=["topologi", "scenario_id"] if not differ else None)


def exclusion_effect(raw_dir, fidelity_csv, capacities, grid, tolerance, scenario_ids, threshold=5.0):
    """Pengaruh mengeluarkan run dengan idle CPU laptop minimum < threshold terhadap WCLL dan CLF."""
    raw_dir = Path(raw_dir)
    fid = pd.read_csv(fidelity_csv)
    low = fid[fid["host_idle_min_pct"] < threshold]["run_id"].tolist()
    meta = pd.read_csv(raw_dir / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    meta = analysis.select_attempts(meta[meta["scenario_id"].isin(set(scenario_ids))])
    counters = pd.read_csv(raw_dir / "link_counter_raw.csv")
    counters = counters[counters["run_id"].isin(meta["run_id"])]
    cap = {m.run_id: capacities[m.topologi] for m in meta.itertuples()}
    util = analysis.utilization_from_counters(counters, cap)

    def summarize(m, u):
        links = analysis.instance_link_table(u, m)
        inst = links.groupby(["topologi", "scenario_id", "k", "tingkat_trafik"])["utilisasi_link_pct"].max()
        base = inst.groupby(["topologi", "k", "tingkat_trafik"]).max()
        return inst, base, analysis.clf_table(links, tolerance)

    i1, b1, c1 = summarize(meta, util)
    keep = ~meta["run_id"].isin(low)
    i2, b2, c2 = summarize(meta[keep], util[~util["run_id"].isin(low)])
    same_clf = c1.reset_index(drop=True).round(9).equals(c2.reset_index(drop=True).round(9))
    return pd.DataFrame([{"ambang_idle_pct": threshold, "run_dikeluarkan": ";".join(low), "jumlah": len(low),
                          "perubahan_maks_wcll_instance_pp": float((i1 - i2).abs().max()),
                          "perubahan_maks_wcll_base_condition_pp": float((b1 - b2).abs().max()),
                          "clf_identik": same_clf}])


def linearity(cfg, instances, analytic):
    """WCLL/(n_maks x laju x rasio header / C_e) per instance; nilai 1 berarti WCLL tepat mengikuti aliran
    terbanyak per arah (konsekuensi rancangan UDP laju tetap + jalur tetap)."""
    ratio = float(cfg.params["rasio_counter_iperf"])
    merged = instances.merge(analytic[["scenario_id", "tingkat_trafik", "wcll_analitis_prototipe_pct"]],
                             on=["scenario_id", "tingkat_trafik"])
    rows = []
    for r in merged.itertuples():
        rate = cfg.traffic["laju_mbps"][r.tingkat_trafik]
        capacity = float(cfg.topo(r.topologi).capacity_mbps)
        unit = rate * ratio / capacity * 100
        rows.append({"topologi": r.topologi, "scenario_id": r.scenario_id, "tingkat_trafik": r.tingkat_trafik,
                     "wcll_pct": r.wcll_pct, "n_maks_dari_jalur": round(r.wcll_analitis_prototipe_pct / unit),
                     "rasio_terukur_terhadap_n_maks": r.wcll_pct / (round(r.wcll_analitis_prototipe_pct / unit) * unit)
                     if r.wcll_analitis_prototipe_pct > 0 else float("nan")})
    return pd.DataFrame(rows)


def cov_example(raw_dir, processed_dir):
    """Lima nilai WCLL per repetisi untuk instance dengan CoV terbesar, beserta perhitungan CoV-nya."""
    inst = pd.read_csv(Path(processed_dir) / "agregat_failure_instance.csv")
    summary = pd.read_csv(Path(processed_dir) / "wcll_summary.csv")
    worst = inst.loc[inst["cov_pct"].idxmax()]
    values = summary[(summary["scenario_id"] == worst["scenario_id"])
                     & (summary["tingkat_trafik"] == worst["tingkat_trafik"])]["wcll_pct"].tolist()
    series = pd.Series(values)
    return pd.DataFrame([{"scenario_id": worst["scenario_id"], "tingkat_trafik": worst["tingkat_trafik"],
                          "nilai_repetisi": ";".join(f"{v:.5f}" for v in values), "median": series.median(),
                          "rerata": series.mean(), "simpangan_baku_sampel": series.std(),
                          "cov_pct": series.std() / series.mean() * 100}])


def run_all(cfg, scenarios, processed_dir, out_dir, fidelity_csv=None):
    """Tulis seluruh tabel sensitivitas ke out_dir; kembalikan {nama: DataFrame}."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    tol = cfg.params["toleransi_seri_pct"]
    grid = cfg.params["kisi_theta_pct"]
    processed_dir = Path(processed_dir)
    instances = pd.read_csv(processed_dir / "agregat_failure_instance.csv")
    utilization = pd.read_csv(processed_dir / "link_utilization.csv")
    meta = pd.read_csv(cfg.raw_dir() / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    meta = analysis.select_attempts(meta[meta["scenario_id"].isin({s["scenario_id"] for s in scenarios})])
    links = analysis.instance_link_table(utilization[utilization["run_id"].isin(meta["run_id"])], meta)
    result = {}
    result["pemecah_seri_instance"] = tiebreak_range(cfg, scenarios, tol)
    result["pemecah_seri_base_condition"] = tiebreak_base_condition(result["pemecah_seri_instance"])
    result["urutan_sisi"] = edge_order_permutation(cfg, scenarios)
    result["model_vs_terukur"] = model_vs_measured(result["pemecah_seri_instance"], instances)
    result["k2_lengkap_analitis"] = complete_k2_analytic(cfg, scenarios, tol)
    result["k2_lengkap_ringkasan"] = complete_k2_summary(result["k2_lengkap_analitis"])
    result["bertingkat_k1_k2"] = nested_k1_k2(cfg, result["k2_lengkap_analitis"])
    result["clf_toleransi"] = clf_tolerance(links)
    result["peringkat_beda_antartaraf"] = ranking_identical_across_levels(links, tol)
    result["linearitas"] = linearity(cfg, instances, result["pemecah_seri_instance"])
    result["contoh_cov"] = cov_example(cfg.raw_dir(), processed_dir)
    if fidelity_csv and Path(fidelity_csv).exists():
        capacities = {n: cfg.topo(n).capacity_bps() for n in ("A", "B")}
        result["pengeluaran_idle_rendah"] = exclusion_effect(cfg.raw_dir(), fidelity_csv, capacities, grid, tol,
                                                             [s["scenario_id"] for s in scenarios])
    for name, frame in result.items():
        frame.to_csv(out_dir / f"{name}.csv", index=False)
    return result
