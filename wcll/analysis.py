"""WCLL Analysis Module (Tabel 3.7, Bab 3.8).

Semua angka dihitung dari data mentah. Agregasi: median antarrepetisi, maksimum
antar-failure instance, maksimum antar-base condition. WCLL selalu disertai R_OD.
"""
import json
from pathlib import Path

import pandas as pd

from wcll import traffic
from wcll.export import SCHEMA, write_table


COUNTER_COLUMNS = ("tx_bytes_a", "tx_bytes_b")


def check_counter_series(group, run_id, link):
    """Galat bila penghitung kosong atau menurun (reset) di dalam jendela ukur.

    Topologi dibangun ulang pada setiap run sebelum jendela ukur dimulai, sehingga reset di dalam jendela
    hanya mungkin terjadi bila switch atau antarmuka dibuat ulang saat pengukuran; data seperti itu ditolak.
    """
    for column in COUNTER_COLUMNS:
        values = pd.to_numeric(group[column], errors="coerce")
        if values.isna().any():
            raise ValueError(f"{run_id}/{link}: {column} kosong pada {int(values.isna().sum())} sampel")
        if (values.diff().dropna() < 0).any():
            raise ValueError(f"{run_id}/{link}: {column} menurun di dalam jendela (reset penghitung)")


def counter_integrity(counters):
    """Ringkasan per run: jumlah sampel, interval antarsampel, selisih waktu baca antar-tautan, reset, nilai kosong."""
    rows = []
    for run_id, group in counters.groupby("run_id", sort=False):
        links = group["link_id"].nunique()
        stamps = group["timestamp"].astype(float).to_numpy()
        usable = len(stamps) // links * links
        grid = stamps[:usable].reshape(-1, links)
        sample_time = grid.mean(axis=1)
        gaps = sample_time[1:] - sample_time[:-1]
        resets = empty = 0
        for _, part in group.groupby("link_id"):
            for column in COUNTER_COLUMNS:
                values = pd.to_numeric(part[column], errors="coerce")
                empty += int(values.isna().sum())
                resets += int((values.diff().dropna() < 0).sum())
        rows.append({"run_id": run_id, "jumlah_sampel": len(sample_time), "jendela_s": sample_time[-1] - sample_time[0],
                     "interval_rerata_s": gaps.mean(), "interval_sd_s": gaps.std(), "interval_min_s": gaps.min(),
                     "interval_maks_s": gaps.max(), "selisih_baca_median_s": float(pd.Series(grid.max(axis=1) - grid.min(axis=1)).median()),
                     "selisih_baca_maks_s": float((grid.max(axis=1) - grid.min(axis=1)).max()),
                     "reset_penghitung": resets, "nilai_kosong": empty})
    return pd.DataFrame(rows)


def utilization_from_counters(counters, capacity_by_run):
    """Selisih tx_bytes per arah selama jendela -> bitrate -> utilisasi per arah -> maks dua arah.

    Selang waktu memakai stempel waktu aktual sampel pertama dan terakhir. Penghitung yang kosong atau
    menurun ditolak (check_counter_series).
    """
    rows = []
    counters = counters.sort_values("timestamp")
    for (run_id, link), group in counters.groupby(["run_id", "link_id"], sort=False):
        check_counter_series(group, run_id, link)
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
    table["delta_wcll_pp"] = [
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
        lowest = group["r_od_pct"].min()
        rows.append({"topologi": topo, "k": k, "tingkat_trafik": level, "wcll_pct": worst["wcll_pct"],
                     "scenario_wcll": worst["scenario_id"], "r_od_scenario_wcll_pct": worst["r_od_pct"],
                     "r_od_min_pct": lowest, "delta_wcll_pp": worst["delta_wcll_pp"],
                     "jumlah_instance": len(group),
                     # WCLL maksimum dan R_OD minimum dapat berasal dari skenario berbeda; identitasnya dicatat.
                     "scenario_r_od_min": ";".join(sorted(group[group["r_od_pct"] == lowest]["scenario_id"]))})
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


def clf_table(instance_links, tolerance, per=("scenario_id", "tingkat_trafik")):
    """CLF atas failure instance (k > 0), termasuk nilai seri.

    Bawaan: proporsi kombinasi skenario x taraf. Dengan per=("scenario_id",) dihitung per skenario saja; bila
    peringkat tautan tertinggi sama pada setiap taraf (laju naik proporsional, jalur tetap), keduanya identik.
    CLF adalah frekuensi empiris di dalam ruang skenario yang diuji, bukan probabilitas kegagalan.
    """
    rows = []
    per = list(per)
    for topo, group in instance_links[instance_links["k"] > 0].groupby("topologi"):
        counts, total = {}, 0
        if per == ["scenario_id"]:
            group = group.groupby(["scenario_id", "link_id"])["utilisasi_link_pct"].max().reset_index()
        for _, instance in group.groupby(per):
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
        for (a, b), value in sorted(traffic.demanded_load(info["paths"], demand).items()):
            rows.append({"run_id": meta.run_id, "arah": f"{a}->{b}", "diminta_bps": value,
                         "utilisasi_diminta_pct": value / capacity_by_run[meta.run_id] * 100})
    return pd.DataFrame(rows, columns=["run_id", "arah", "diminta_bps", "utilisasi_diminta_pct"])


def select_attempts(metadata):
    """Satu percobaan per skenario, taraf, dan repetisi: yang sehat pertama, jika tidak ada yang ber-PERIKSA terakhir.

    Run GAGAL dan percobaan lain tetap ada di data mentah, tetapi tidak masuk analisis.
    """
    usable = metadata[~metadata["catatan"].str.startswith("GAGAL")]
    chosen = []
    for _, group in usable.groupby(["scenario_id", "tingkat_trafik", "repetisi_ke"], sort=False):
        healthy = group[~group["catatan"].str.contains("PERIKSA")]
        chosen.append(healthy.iloc[0] if len(healthy) else group.iloc[-1])
    return pd.DataFrame(chosen).reset_index(drop=True)


def analyze(raw_dir, out_dir, capacity_by_topology, grid, tolerance, scenario_ids=None):
    """Analisis Bab 3.8 dari data mentah.

    scenario_ids membatasi analisis pada daftar skenario tertentu, misalnya daftar beku saja. Data mentah
    hanya ditambah per baris, sehingga run daftar pelengkap tidak mengubah hasil daftar beku.
    """
    raw_dir, out_dir = Path(raw_dir), Path(out_dir)
    metadata = pd.read_csv(raw_dir / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    if scenario_ids is not None:
        metadata = metadata[metadata["scenario_id"].isin(set(scenario_ids))]
    failed = metadata[metadata["catatan"].str.startswith("GAGAL")]
    all_rows = len(metadata)
    metadata = select_attempts(metadata)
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
    summary["delta_wcll_pp"] = [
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
    write_table(out_dir / "integritas_penghitung.csv", counter_integrity(counters))
    used_flagged = metadata[metadata["catatan"].str.contains("PERIKSA")]["run_id"].tolist()
    return {"run_dianalisis": len(metadata), "run_gagal_dilewati": len(failed), "run_tercatat": all_rows,
            "run_periksa_dipakai": used_flagged, "base": base, "instances": instances,
            "summary": summary, "reachability": reachability}


# Pilot 3 --------------------------------------------------------------------------------------


def welch_moving_average(values, window):
    """Rerata bergerak Welch: 2i-1 titik di awal deret, 2w+1 titik sesudahnya, tanpa w titik terakhir."""
    values = list(values)
    result = []
    for i in range(len(values) - window):
        half = i if i < window else window
        part = values[i - half:i + half + 1]
        result.append(sum(part) / len(part))
    return result


def welch_warmup(times, smoothed, steady_from, tolerance_pct=1.0):
    """Saat pertama kurva tetap di dalam +-toleransi dari rerata keadaan tunak sampai akhir deret."""
    steady_values = [v for t, v in zip(times, smoothed) if t >= steady_from]
    if not steady_values:
        raise ValueError("tidak ada titik keadaan tunak")
    steady = sum(steady_values) / len(steady_values)
    limit = abs(steady) * tolerance_pct / 100
    last_outside = None
    for t, v in zip(times, smoothed):
        if abs(v - steady) > limit:
            last_outside = t
    if last_outside is None:
        return times[0], steady
    later = [t for t in times if t > last_outside]
    return (later[0] if later else None), steady


def interval_series(frame, capacity_bps, t_traffic, step):
    """Utilisasi per arah untuk tiap selang `step` sampel, t_s relatif terhadap mulai trafik."""
    rows = []
    for link, group in frame.sort_values("timestamp").groupby("link_id", sort=False):
        group = group.iloc[::step]
        stamps = group["timestamp"].astype(float).values
        for side, src, dst in (("a", group["endpoint_a"].iloc[0], group["endpoint_b"].iloc[0]),
                               ("b", group["endpoint_b"].iloc[0], group["endpoint_a"].iloc[0])):
            counts = group[f"tx_bytes_{side}"].astype(float).values
            for i in range(1, len(stamps)):
                bitrate = 8 * (counts[i] - counts[i - 1]) / (stamps[i] - stamps[i - 1])
                rows.append({"indeks": i, "t_s": stamps[i] - t_traffic, "link_id": link, "arah": f"{src}->{dst}",
                             "bitrate_bps": bitrate, "utilisasi_pct": bitrate / capacity_bps * 100})
    return pd.DataFrame(rows)


def window_wcll(frame, capacity_bps, start, end):
    """WCLL satu jendela [start, end] dari selisih counter awal dan akhir jendela."""
    part = frame[(frame["timestamp"] >= start) & (frame["timestamp"] <= end)]
    util = utilization_from_counters(part, {frame["run_id"].iloc[0]: capacity_bps})
    return util["utilisasi_pct"].max()


def pilot3(pilot_dir, figure_path, welch_window=5, steady_from=60, tolerance_pct=1.0):
    """Mengolah data Pilot 3 menjadi deret waktu, kurva Welch, tabel jendela, dan tabel interval."""
    pilot_dir = Path(pilot_dir)
    runs = pd.read_csv(pilot_dir / "pilot3_durations.csv")
    if runs["galat"].fillna("").astype(str).str.len().sum():
        raise ValueError("Ada kasus Pilot 3 dengan galat; periksa pilot3_durations.csv")
    raw = pd.read_csv(pilot_dir / "pilot3_raw" / "link_counter_raw.csv")
    series, top_rows = [], []
    for run in runs.itertuples():
        frame = raw[raw["run_id"] == run.kasus]
        for step in (1, 2):
            part = interval_series(frame, run.C_e_mbps * 1e6, run.t_mulai_trafik, step)
            part = part.assign(kasus=run.kasus, topologi=run.topologi, tingkat_trafik=run.tingkat_trafik,
                               repetisi=run.repetisi, interval_s=step)
            series.append(part)
    series = pd.concat(series, ignore_index=True)
    series.to_csv(pilot_dir / "pilot3_timeseries.csv", index=False)

    wcll_t = (series.groupby(["kasus", "topologi", "tingkat_trafik", "repetisi", "interval_s", "indeks"])
              .agg(t_s=("t_s", "median"), wcll_pct=("utilisasi_pct", "max")).reset_index())
    curves, warmups = [], []
    traffic_s = runs["durasi_trafik_s"].iloc[0]
    for (topo, level, step), group in wcll_t.groupby(["topologi", "tingkat_trafik", "interval_s"]):
        mean = group.groupby("indeks").agg(t_s=("t_s", "mean"), wcll_pct=("wcll_pct", "mean")).reset_index()
        mean = mean[(mean["t_s"] > -step) & (mean["t_s"] <= traffic_s)].reset_index(drop=True)
        width = max(1, int(round(welch_window / step)))
        smooth = welch_moving_average(mean["wcll_pct"], width)
        times = list(mean["t_s"].iloc[:len(smooth)])
        warm, steady = welch_warmup(times, smooth, steady_from, tolerance_pct)
        warmups.append({"topologi": topo, "tingkat_trafik": level, "interval_s": step, "lebar_welch_titik": width,
                        "warmup_kandidat_s": warm, "wcll_tunak_pct": steady, "toleransi_pct": tolerance_pct})
        curves.append(pd.DataFrame({"topologi": topo, "tingkat_trafik": level, "interval_s": step, "t_s": times,
                                    "welch_wcll_pct": smooth}))
    curves = pd.concat(curves, ignore_index=True)
    warmups = pd.DataFrame(warmups)
    curves.to_csv(pilot_dir / "pilot3_welch.csv", index=False)
    warmups.to_csv(pilot_dir / "pilot3_warmup.csv", index=False)

    warm_used = float(warmups["warmup_kandidat_s"].max())
    window_rows = []
    for run in runs.itertuples():
        frame = raw[raw["run_id"] == run.kasus].copy()
        start = run.t_mulai_trafik + warm_used
        for length in (30, 60, 90, 110):
            if warm_used + length > traffic_s:
                continue
            window_rows.append({"topologi": run.topologi, "tingkat_trafik": run.tingkat_trafik, "jendela_s": length,
                                "repetisi": run.repetisi,
                                "wcll_pct": window_wcll(frame, run.C_e_mbps * 1e6, start, start + length)})
    window = pd.DataFrame(window_rows)
    summary = window.groupby(["topologi", "tingkat_trafik", "jendela_s"])["wcll_pct"].agg(
        ["mean", "median", "std", "min", "max"]).reset_index()
    summary["cov_pct"] = summary["std"] / summary["mean"] * 100
    summary.to_csv(pilot_dir / "pilot3_window.csv", index=False)

    steady_part = series[(series["t_s"] >= warm_used) & (series["t_s"] <= traffic_s)]
    interval_rows = []
    for (kasus, topo, level, step), group in steady_part.groupby(["kasus", "topologi", "tingkat_trafik", "interval_s"]):
        peak = group.groupby("arah")["utilisasi_pct"].mean().idxmax()
        values = group[group["arah"] == peak]["utilisasi_pct"]
        interval_rows.append({"kasus": kasus, "topologi": topo, "tingkat_trafik": level, "interval_s": step,
                              "arah_tertinggi": peak, "rerata_pct": values.mean(), "std_pct": values.std(),
                              "cv_pct": values.std() / values.mean() * 100, "min_pct": values.min(),
                              "maks_pct": values.max()})
    intervals = pd.DataFrame(interval_rows)
    intervals.to_csv(pilot_dir / "pilot3_interval.csv", index=False)

    draw_welch(curves, warmups, figure_path)
    return {"warmup": warmups, "jendela": summary, "interval": intervals, "warmup_dipakai_s": warm_used}


def draw_welch(curves, warmups, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"A": "#2a78d6", "B": "#c8591b"}
    styles = {"A": "-", "B": (0, (4, 2))}
    levels = [lvl for lvl in ("rendah", "sedang", "tinggi") if lvl in set(curves["tingkat_trafik"])]
    fig, axes = plt.subplots(1, len(levels), figsize=(11, 4), sharex=True, squeeze=False)
    for ax, level in zip(axes[0], levels):
        part = curves[(curves["tingkat_trafik"] == level) & (curves["interval_s"] == 1)]
        for topo, group in part.groupby("topologi"):
            ax.plot(group["t_s"], group["welch_wcll_pct"], color=colors.get(topo, "#555555"),
                    linestyle=styles.get(topo, "-"), linewidth=2, label=f"Topologi {topo}")
        chosen = warmups[(warmups["tingkat_trafik"] == level) & (warmups["interval_s"] == 1)]["warmup_kandidat_s"].max()
        ax.axvline(chosen, color="#444444", linewidth=1, linestyle=":")
        ax.annotate(f"mendatar pada {chosen:.0f} s", (chosen, 0.04), xycoords=("data", "axes fraction"),
                    xytext=(6, 0), textcoords="offset points", fontsize=9, color="#333333")
        ax.set_title(f"Taraf {level}", fontsize=11, loc="left")
        ax.set_xlabel("Waktu sejak trafik mulai (detik)", color="#333333")
        ax.grid(axis="y", color="#e4e4e4", linewidth=0.8)
        ax.spines[["top", "right"]].set_visible(False)
        ax.set_ylim(bottom=0)
    axes[0][0].set_ylabel("WCLL, rerata bergerak Welch (%)", color="#333333")
    axes[0][0].legend(frameon=False, fontsize=9, loc="center right")
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# Pilot 5 --------------------------------------------------------------------------------------


def baseline_links(raw_dir, capacity_bps, levels=None, repetitions=None):
    """Utilisasi tautan per run dari data baseline satu berkas mentah."""
    raw_dir = Path(raw_dir)
    meta = pd.read_csv(raw_dir / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
    meta = meta[(meta["k"] == 0) & ~meta["catatan"].str.startswith("GAGAL")]
    if levels:
        meta = meta[meta["tingkat_trafik"].isin(levels)]
    if repetitions:
        meta = meta[meta["repetisi_ke"] <= repetitions]
    counters = pd.read_csv(raw_dir / "link_counter_raw.csv")
    counters = counters[counters["run_id"].isin(meta["run_id"])]
    util = utilization_from_counters(counters, {r: capacity_bps for r in meta["run_id"]})
    links = per_link(util).merge(meta[["run_id", "topologi", "tingkat_trafik", "repetisi_ke"]], on="run_id")
    return links


def n_theta_baseline(summary, grid):
    rows = []
    for (topo, level), group in summary.groupby(["topologi", "tingkat_trafik"]):
        row = {"topologi": topo, "tingkat_trafik": level, "jumlah_tautan": len(group),
               "u_maks_pct": group["u_median_pct"].max(), "u_min_pct": group["u_median_pct"].min()}
        for theta in grid:
            row[f"N_{theta:g}"] = int((group["u_median_pct"] > theta).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def draw_utilization_histogram(summary, grid, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = {"A": "#2a78d6", "B": "#c8591b"}
    levels = [lvl for lvl in ("rendah", "sedang", "tinggi") if lvl in set(summary["tingkat_trafik"])]
    fig, axes = plt.subplots(len(levels), 1, figsize=(9, 6.4), sharex=True, squeeze=False)
    width = 2.0
    for ax, level in zip(axes[:, 0], levels):
        part = summary[summary["tingkat_trafik"] == level]
        bins = range(0, 105, 5)
        for offset, topo in ((-width / 2 - 0.2, "A"), (width / 2 + 0.2, "B")):
            values = part[part["topologi"] == topo]["u_median_pct"]
            counts = [((values >= b) & (values < b + 5)).sum() for b in bins]
            ax.bar([b + 2.5 + offset for b in bins], counts, width=width, color=colors[topo], label=f"Topologi {topo}")
        for theta in grid:
            ax.axvline(theta, color="#555555", linewidth=1, linestyle=":")
        ax.set_title(f"Taraf {level}", fontsize=11, loc="left")
        ax.set_ylabel("Jumlah tautan", color="#333333")
        ax.yaxis.get_major_locator().set_params(integer=True)
        ax.grid(axis="y", color="#e4e4e4", linewidth=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
    axes[0, 0].legend(frameon=False, fontsize=9, loc="upper right")
    for theta in grid:
        axes[0, 0].annotate(f"\u03b8 = {theta:g}", (theta, 1.02), xycoords=("data", "axes fraction"), ha="center", fontsize=8,
                            color="#333333")
    axes[-1, 0].set_xlabel("Utilisasi tautan pada k = 0, median 5 repetisi (%)", color="#333333")
    axes[-1, 0].set_xlim(0, 105)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def pilot5(pilot_dir, capacity_bps, grid, figure_path, repetitions=5):
    pilot_dir = Path(pilot_dir)
    links = pd.concat([baseline_links(pilot_dir / "pilot5_raw" / "raw", capacity_bps),
                       baseline_links(pilot_dir / "pilot4_raw" / "raw", capacity_bps, ["tinggi"], repetitions)],
                      ignore_index=True)
    summary = (links.groupby(["topologi", "tingkat_trafik", "link_id"])["utilisasi_link_pct"]
               .agg(u_median_pct="median", u_std_pct="std", n_repetisi="count").reset_index())
    summary.to_csv(pilot_dir / "pilot5_util_dist.csv", index=False)
    table = n_theta_baseline(summary, grid)
    table.to_csv(pilot_dir / "pilot5_n_theta.csv", index=False)
    peak = links.groupby(["topologi", "tingkat_trafik", "run_id"])["utilisasi_link_pct"].max().reset_index()
    stability = peak.groupby(["topologi", "tingkat_trafik"])["utilisasi_link_pct"].agg(["median", "mean", "std", "count"]).reset_index()
    stability["cov_pct"] = stability["std"] / stability["mean"] * 100
    stability.to_csv(pilot_dir / "pilot5_stabilitas.csv", index=False)
    draw_utilization_histogram(summary, grid, figure_path)
    return {"sebaran": summary, "n_theta": table, "stabilitas": stability}
