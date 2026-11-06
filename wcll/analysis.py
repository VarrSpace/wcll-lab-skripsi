"""WCLL Analysis Module (Tabel 3.7, Bab 3.8).

Semua angka dihitung dari data mentah. Agregasi: median antarrepetisi, maksimum
antar-failure instance, maksimum antar-base condition. WCLL selalu disertai R_OD.
"""
import json
from pathlib import Path

import pandas as pd

from wcll.export import SCHEMA, write_table


def utilization_from_counters(counters, capacity_by_run):
    """Selisih tx_bytes per arah selama jendela -> bitrate -> utilisasi per arah -> maks dua arah."""
    rows = []
    counters = counters.sort_values("timestamp")
    for (run_id, link), group in counters.groupby(["run_id", "link_id"], sort=False):
        first, last = group.iloc[0], group.iloc[-1]
        elapsed = float(last["timestamp"]) - float(first["timestamp"])
        if elapsed <= 0:
            raise ValueError(f"{run_id}/{link}: jendela pengukuran kosong")
        capacity = capacity_by_run[run_id]
        directions = []
        for side, src, dst in (("a", first["endpoint_a"], first["endpoint_b"]),
                               ("b", first["endpoint_b"], first["endpoint_a"])):
            delta = float(last[f"tx_bytes_{side}"]) - float(first[f"tx_bytes_{side}"])
            bitrate = 8 * delta / elapsed
            directions.append({"run_id": run_id, "link_id": link, "arah": f"{src}->{dst}", "bitrate_bps": bitrate,
                               "kapasitas_bps": capacity, "utilisasi_pct": bitrate / capacity * 100})
        peak = max(d["utilisasi_pct"] for d in directions)
        for d in directions:
            d["utilisasi_link_pct"] = peak
        rows.extend(directions)
    return pd.DataFrame(rows, columns=SCHEMA["link_utilization.csv"])


def per_link(utilization):
    return utilization.drop_duplicates(["run_id", "link_id"])[["run_id", "link_id", "utilisasi_link_pct"]]


def top_links(series, tolerance):
    """Tautan berutilisasi tertinggi, termasuk nilai seri."""
    peak = series.max()
    return sorted(series[series >= peak - tolerance].index)


def format_n_theta(values, grid):
    return ";".join(f"{theta:g}={int((values > theta).sum())}" for theta in grid)


def run_summary(utilization, metadata, grid, tolerance):
    links = per_link(utilization)
    rows = []
    for meta in metadata.itertuples():
        values = links[links["run_id"] == meta.run_id].set_index("link_id")["utilisasi_link_pct"]
        if values.empty:
            raise ValueError(f"{meta.run_id}: tidak ada data counter")
        rows.append({"run_id": meta.run_id, "scenario_id": meta.scenario_id, "topologi": meta.topologi, "k": meta.k,
                     "tingkat_trafik": meta.tingkat_trafik, "wcll_pct": values.max(),
                     "link_wcll": ";".join(top_links(values, tolerance)),
                     "jumlah_pelanggaran_ambang": format_n_theta(values, grid)})
    return pd.DataFrame(rows)


def instance_table(summary, reachability, metadata):
    """Persamaan (3.1), CoV (3.4), dan dDeltaWCLL per failure instance."""
    merged = summary.merge(reachability[["run_id", "r_od_pct"]], on="run_id")
    keys = ["topologi", "scenario_id", "k", "tingkat_trafik"]
    grouped = merged.groupby(keys)["wcll_pct"]
    table = grouped.agg(wcll_pct="median", rerata="mean", simpangan_baku="std", n_repetisi="count").reset_index()
    table["simpangan_baku"] = table["simpangan_baku"].fillna(0.0)
    table["cov_pct"] = (table["simpangan_baku"] / table["rerata"].where(table["rerata"] > 0)) * 100
    table = table.merge(merged.groupby(keys)["r_od_pct"].median().reset_index(), on=keys)
    baseline = (table[table["k"] == 0].set_index(["topologi", "tingkat_trafik"])["wcll_pct"])
    table["delta_wcll_pct"] = [
        row.wcll_pct - baseline[(row.topologi, row.tingkat_trafik)]
        if (row.topologi, row.tingkat_trafik) in baseline.index else float("nan")
        for row in table.itertuples()
    ]
    return table


def base_condition_table(instances):
    """Persamaan (3.2). Karena baseline tetap per topologi dan taraf, nilai ini sama
    dengan maksimum DeltaWCLL antar-instance pada base condition tersebut."""
    rows = []
    for (topo, k, level), group in instances.groupby(["topologi", "k", "tingkat_trafik"]):
        worst = group.loc[group["wcll_pct"].idxmax()]
        rows.append({"topologi": topo, "k": k, "tingkat_trafik": level, "wcll_pct": worst["wcll_pct"],
                     "scenario_wcll": worst["scenario_id"], "r_od_scenario_wcll_pct": worst["r_od_pct"],
                     "r_od_min_pct": group["r_od_pct"].min(), "delta_wcll_pct": worst["delta_wcll_pct"],
                     "jumlah_instance": len(group)})
    return pd.DataFrame(rows)


def topology_table(base):
    """Persamaan (3.3), disertai kondisi yang menghasilkannya."""
    rows = []
    for topo, group in base.groupby("topologi"):
        worst = group.loc[group["wcll_pct"].idxmax()]
        rows.append({"topologi": topo, "wcll_t_pct": worst["wcll_pct"], "k": worst["k"],
                     "tingkat_trafik": worst["tingkat_trafik"], "scenario_wcll": worst["scenario_wcll"],
                     "r_od_scenario_wcll_pct": worst["r_od_scenario_wcll_pct"]})
    return pd.DataFrame(rows)


def instance_link_table(utilization, metadata):
    links = per_link(utilization).merge(
        metadata[["run_id", "topologi", "scenario_id", "k", "tingkat_trafik"]], on="run_id")
    return (links.groupby(["topologi", "scenario_id", "k", "tingkat_trafik", "link_id"])["utilisasi_link_pct"]
            .median().reset_index())


def u_maks_table(instance_links):
    """Utilisasi tertinggi tiap tautan di antara failure instance yang dievaluasi."""
    return (instance_links.groupby(["topologi", "link_id"])["utilisasi_link_pct"].max().reset_index()
            .rename(columns={"utilisasi_link_pct": "u_maks_pct"}))


def clf_table(instance_links, tolerance):
    """CLF atas failure instance (k > 0) per taraf, termasuk nilai seri."""
    rows = []
    for topo, group in instance_links[instance_links["k"] > 0].groupby("topologi"):
        counts, total = {}, 0
        for _, instance in group.groupby(["scenario_id", "tingkat_trafik"]):
            total += 1
            values = instance.set_index("link_id")["utilisasi_link_pct"]
            for link in top_links(values, tolerance):
                counts[link] = counts.get(link, 0) + 1
        for link, count in sorted(counts.items()):
            rows.append({"topologi": topo, "link_id": link, "jumlah_tertinggi": count, "jumlah_instance": total,
                         "clf": count / total})
    return pd.DataFrame(rows, columns=["topologi", "link_id", "jumlah_tertinggi", "jumlah_instance", "clf"])


def n_theta_table(instance_links, grid):
    rows = []
    for keys, group in instance_links.groupby(["topologi", "scenario_id", "k", "tingkat_trafik"]):
        for theta in grid:
            rows.append(dict(zip(["topologi", "scenario_id", "k", "tingkat_trafik"], keys), theta_pct=theta,
                             n_theta=int((group["utilisasi_link_pct"] > theta).sum())))
    return pd.DataFrame(rows)


def reachability_rows(paths_dir, metadata):
    rows = []
    for meta in metadata.itertuples():
        with open(Path(paths_dir) / f"{meta.run_id}.json") as fh:
            info = json.load(fh)
        tested = len(info["od"])
        lost = info["unreachable"]
        rows.append({"run_id": meta.run_id, "scenario_id": meta.scenario_id, "pasangan_diuji": tested,
                     "pasangan_terjangkau": tested - len(lost), "r_od_pct": (tested - len(lost)) / tested * 100,
                     "daftar_pasangan_terputus": ";".join(lost)})
    return pd.DataFrame(rows, columns=SCHEMA["reachability.csv"])


def demanded_rows(paths_dir, metadata, endpoints, capacity_by_run):
    """Utilisasi diminta: jumlah laju OD pada jalur terpasang dibagi C_e (bukan dari counter)."""
    rows = []
    for meta in metadata.itertuples():
        with open(Path(paths_dir) / f"{meta.run_id}.json") as fh:
            info = json.load(fh)
        demand = endpoints[endpoints["run_id"] == meta.run_id].set_index("pasangan_od")["laju_diminta_bps"]
        totals = {}
        for od_id, path in info["paths"].items():
            for a, b in zip(path, path[1:]):
                totals[(a, b)] = totals.get((a, b), 0.0) + float(demand[od_id])
        for (a, b), value in sorted(totals.items()):
            rows.append({"run_id": meta.run_id, "arah": f"{a}->{b}", "diminta_bps": value,
                         "utilisasi_diminta_pct": value / capacity_by_run[meta.run_id] * 100})
    return pd.DataFrame(rows, columns=["run_id", "arah", "diminta_bps", "utilisasi_diminta_pct"])


def analyze(raw_dir, out_dir, capacity_by_topology, grid, tolerance):
    raw_dir, out_dir = Path(raw_dir), Path(out_dir)
    metadata = pd.read_csv(raw_dir / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    failed = metadata[metadata["catatan"].str.startswith("GAGAL")]
    metadata = metadata[~metadata["catatan"].str.startswith("GAGAL")].reset_index(drop=True)
    if metadata.empty:
        raise ValueError("tidak ada run yang berhasil untuk dianalisis")
    counters = pd.read_csv(raw_dir / "link_counter_raw.csv")
    counters = counters[counters["run_id"].isin(metadata["run_id"])]
    endpoints = pd.read_csv(raw_dir / "traffic_endpoints.csv")
    capacity_by_run = {m.run_id: capacity_by_topology[m.topologi] for m in metadata.itertuples()}

    utilization = utilization_from_counters(counters, capacity_by_run)
    reachability = reachability_rows(raw_dir / "paths", metadata)
    summary = run_summary(utilization, metadata, grid, tolerance)
    instances = instance_table(summary, reachability, metadata)
    baseline = instances[instances["k"] == 0].set_index(["topologi", "tingkat_trafik"])["wcll_pct"]
    summary["delta_wcll_pct"] = [
        row.wcll_pct - baseline[(row.topologi, row.tingkat_trafik)]
        if (row.topologi, row.tingkat_trafik) in baseline.index else float("nan")
        for row in summary.itertuples()
    ]
    base = base_condition_table(instances)
    instance_links = instance_link_table(utilization, metadata)

    write_table(out_dir / "link_utilization.csv", utilization)
    write_table(out_dir / "wcll_summary.csv", summary)
    write_table(out_dir / "reachability.csv", reachability)
    # Berkas turunan di luar Tabel 3.9, untuk tingkat agregasi dan metrik yang tidak punya kolom di sana.
    write_table(out_dir / "agregat_failure_instance.csv", instances)
    write_table(out_dir / "agregat_base_condition.csv", base)
    write_table(out_dir / "agregat_topologi.csv", topology_table(base))
    write_table(out_dir / "u_maks.csv", u_maks_table(instance_links))
    write_table(out_dir / "clf.csv", clf_table(instance_links, tolerance))
    write_table(out_dir / "n_theta.csv", n_theta_table(instance_links, grid))
    write_table(out_dir / "utilisasi_diminta.csv", demanded_rows(raw_dir / "paths", metadata, endpoints, capacity_by_run))
    return {"run_dianalisis": len(metadata), "run_gagal_dilewati": len(failed), "base": base, "instances": instances,
            "summary": summary, "reachability": reachability}
