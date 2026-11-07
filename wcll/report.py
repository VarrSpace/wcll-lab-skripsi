"""Tabel dan grafik Tahap 8 untuk RQ2-RQ4 (Bab 3.8).

Hanya membaca berkas turunan di data/processed yang sudah dihitung analysis.analyze dari data mentah,
lalu menyusunnya per pertanyaan penelitian. Tidak ada angka yang dihitung di luar rantai Bab 3.8,
kecuali sifat graf (NetworkX) untuk kolom perancu.

Penanda R_OD:
  [R]  WCLL baris ini berasal dari failure instance dengan R_OD < 100%.
  [r]  WCLL baris ini dari instance dengan R_OD = 100%, tetapi ada instance lain pada base condition
       yang sama dengan R_OD < 100%.
"""
from pathlib import Path

import pandas as pd

from wcll import topology

LEVELS = ["rendah", "sedang", "tinggi"]
# Palet kategorikal tervalidasi (slot 1-3), urutan tetap.
SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]
TOPO_COLOR = {"A": SERIES[0], "B": SERIES[1]}
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"


def _level_order(frame):
    frame = frame.copy()
    frame["tingkat_trafik"] = pd.Categorical(frame["tingkat_trafik"], LEVELS, ordered=True)
    return frame


def _mark(r_od_worst, r_od_min):
    if r_od_worst < 100:
        return "[R]"
    if r_od_min < 100:
        return "[r]"
    return ""


def _uniq(text):
    return "/".join(sorted(set(str(text).split(";")), key=float))


def _ties(group, tolerance):
    peak = group["wcll_pct"].max()
    tied = group[group["wcll_pct"] >= peak - tolerance].sort_values("scenario_id")
    return tied


def instance_top_links(instance_links, tolerance):
    rows = []
    for keys, group in instance_links.groupby(["topologi", "scenario_id", "tingkat_trafik"]):
        values = group.set_index("link_id")["utilisasi_link_pct"]
        peak = values.max()
        rows.append(dict(zip(["topologi", "scenario_id", "tingkat_trafik"], keys),
                         link_wcll=";".join(sorted(values[values >= peak - tolerance].index))))
    return pd.DataFrame(rows)


def od_multiplicity(cfg, names):
    """Jumlah jalur saling lepas tautan per pasangan OD (multiplisitas jalur)."""
    rows = []
    for name in names:
        td = cfg.topo(name)
        props = topology.graph_properties(td, cfg.traffic["pasangan_od"])
        for od in cfg.traffic["pasangan_od"]:
            rows.append({"topologi": name, "pasangan_od": od["id"], "src": od["src"], "dst": od["dst"],
                         "jalur_saling_lepas": props["jalur_saling_lepas"][od["id"]]})
    return pd.DataFrame(rows)


def graph_summary(cfg, names, multiplicity):
    rows = {}
    for name in names:
        td = cfg.topo(name)
        p = topology.graph_properties(td, topology.all_host_pairs(td))
        values = list(p["jalur_saling_lepas"].values())
        od = multiplicity[multiplicity["topologi"] == name]["jalur_saling_lepas"]
        rows[name] = {
            "V": p["V"], "E": p["E"], "derajat": f"{p['derajat_min']}/{p['derajat_maks']}/{p['derajat_rerata']:.2f}",
            "bridge": len(p["bridge"]), "bridge_daftar": ";".join(p["bridge"]) or "–",
            "siklus": p["jumlah_siklus"], "lambda": p["lambda"],
            "jalur_lepas_semua_pasangan": f"{min(values)}–{max(values)}, rerata {sum(values) / len(values):.2f}",
            "jalur_lepas_od": f"{od.min()}–{od.max()}, rerata {od.mean():.2f}",
            "C_e": td.capacity_mbps, "agregat": p["E"] * td.capacity_mbps,
        }
    return rows


def tie_rank(values, tolerance):
    """Peringkat menurun; nilai yang berada dalam toleransi seri dari nilai teratas kelompoknya berbagi peringkat."""
    order = values.sort_values(ascending=False)
    ranks, rank, top = {}, 0, None
    for position, (index, value) in enumerate(order.items(), 1):
        if top is None or value < top - tolerance:
            rank, top = position, value
        ranks[index] = rank
    return pd.Series(ranks).reindex(values.index)


def rq2_table(instances, scenarios, tolerance):
    rows = []
    for (topo, k, level), group in instances.groupby(["topologi", "k", "tingkat_trafik"]):
        tied = _ties(group, tolerance)
        worst = group.loc[group["wcll_pct"].idxmax()]
        r_worst = tied["r_od_pct"].min()
        rows.append({
            "topologi": topo, "k": k, "tingkat_trafik": level, "wcll_pct": round(worst["wcll_pct"], 3),
            "delta_wcll_pct": round(worst["delta_wcll_pct"], 3),
            "scenario_wcll_seri": ";".join(tied["scenario_id"]),
            "tautan_gagal_seri": " | ".join(scenarios.loc[s, "tautan_gagal"] for s in tied["scenario_id"]),
            "r_od_scenario_wcll_pct": ";".join(f"{v:g}" for v in tied["r_od_pct"]),
            "r_od_min_pct": group["r_od_pct"].min(), "r_od_rerata_pct": round(group["r_od_pct"].mean(), 2),
            "instance_r_od_lt_100": int((group["r_od_pct"] < 100).sum()), "jumlah_instance": len(group),
            "penanda": _mark(r_worst, group["r_od_pct"].min()),
        })
    return _level_order(pd.DataFrame(rows)).sort_values(["topologi", "k", "tingkat_trafik"]).reset_index(drop=True)


def rq4_ranking(instances, scenarios, tops, tolerance):
    table = instances[instances["k"] > 0].merge(tops, on=["topologi", "scenario_id", "tingkat_trafik"])
    table = table.join(scenarios[["tautan_gagal", "kelas_pemilihan"]], on="scenario_id")
    table["penanda"] = ["[R]" if v < 100 else "" for v in table["r_od_pct"]]
    table["peringkat"] = (table.groupby(["topologi", "tingkat_trafik"])["delta_wcll_pct"]
                          .transform(lambda v: tie_rank(v, tolerance)).astype(int))
    cols = ["topologi", "tingkat_trafik", "peringkat", "scenario_id", "k", "tautan_gagal", "kelas_pemilihan",
            "wcll_pct", "delta_wcll_pct", "r_od_pct", "link_wcll", "cov_pct", "penanda"]
    table = _level_order(table[cols]).sort_values(["topologi", "tingkat_trafik", "peringkat", "scenario_id"])
    return table.round({"wcll_pct": 3, "delta_wcll_pct": 3, "cov_pct": 4}).reset_index(drop=True)


def rq4_base_ranking(rq2, tolerance):
    table = rq2[rq2["k"] > 0].copy()
    table["peringkat"] = (table.groupby("topologi")["delta_wcll_pct"]
                          .transform(lambda v: tie_rank(v, tolerance)).astype(int))
    return table.sort_values(["topologi", "peringkat", "k", "tingkat_trafik"])[
        ["topologi", "peringkat", "k", "tingkat_trafik", "delta_wcll_pct", "wcll_pct", "scenario_wcll_seri",
         "r_od_scenario_wcll_pct", "r_od_min_pct", "penanda"]].reset_index(drop=True)


def n_theta_base(n_theta):
    """N_theta per base condition: maksimum dan nilai pada tiap instance (untuk RQ3)."""
    wide = n_theta.pivot_table(index=["topologi", "k", "tingkat_trafik", "scenario_id"], columns="theta_pct",
                               values="n_theta").reset_index()
    grid = [c for c in wide.columns if isinstance(c, (int, float))]
    agg = wide.groupby(["topologi", "k", "tingkat_trafik"])[grid].max().reset_index()
    agg["n_theta_maks"] = agg[grid].apply(lambda r: ";".join(f"{t:g}={int(r[t])}" for t in grid), axis=1)
    return agg[["topologi", "k", "tingkat_trafik", "n_theta_maks"]], grid


def rq3_table(rq2, n_base, graph, multiplicity_mean):
    rows = []
    a = rq2[rq2["topologi"] == "A"].set_index(["k", "tingkat_trafik"])
    b = rq2[rq2["topologi"] == "B"].set_index(["k", "tingkat_trafik"])
    nt = n_base.set_index(["topologi", "k", "tingkat_trafik"])["n_theta_maks"]
    for key in a.index:
        if key not in b.index:
            continue
        ra, rb = a.loc[key], b.loc[key]
        rows.append({
            "k": key[0], "tingkat_trafik": key[1], "wcll_A_pct": ra["wcll_pct"], "wcll_B_pct": rb["wcll_pct"],
            "selisih_wcll_B_min_A": round(rb["wcll_pct"] - ra["wcll_pct"], 3),
            "delta_wcll_A_pct": ra["delta_wcll_pct"], "delta_wcll_B_pct": rb["delta_wcll_pct"],
            "r_od_scenario_wcll_A": ra["r_od_scenario_wcll_pct"], "r_od_scenario_wcll_B": rb["r_od_scenario_wcll_pct"],
            "r_od_min_A": ra["r_od_min_pct"], "r_od_min_B": rb["r_od_min_pct"],
            "r_od_rerata_A": ra["r_od_rerata_pct"], "r_od_rerata_B": rb["r_od_rerata_pct"],
            "n_theta_maks_A": nt[("A",) + key], "n_theta_maks_B": nt[("B",) + key],
            "scenario_wcll_A": ra["scenario_wcll_seri"], "scenario_wcll_B": rb["scenario_wcll_seri"],
            "jumlah_tautan_A": graph["A"]["E"], "jumlah_tautan_B": graph["B"]["E"],
            "kapasitas_agregat_A_mbps": graph["A"]["agregat"], "kapasitas_agregat_B_mbps": graph["B"]["agregat"],
            "jalur_lepas_rerata_od_A": round(multiplicity_mean["A"], 3),
            "jalur_lepas_rerata_od_B": round(multiplicity_mean["B"], 3),
            "penanda_A": ra["penanda"], "penanda_B": rb["penanda"],
        })
    return pd.DataFrame(rows)


def cov_summary(instances):
    return (instances.groupby(["topologi", "tingkat_trafik"])["cov_pct"]
            .agg(cov_maks_pct="max", cov_median_pct="median").reset_index().round(5))


# Tabel Bab 3 ---------------------------------------------------------------------------------


def md_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines += ["| " + " | ".join(str(c) for c in row) + " |" for row in rows]
    return "\n".join(lines)


def table_3_3(graph, multiplicity, cfg):
    a, b = graph["A"], graph["B"]
    ods = ", ".join(f"{o['id']} {o['src']}→{o['dst']}" for o in cfg.traffic["pasangan_od"])
    per_od = lambda t: ", ".join(f"{r.pasangan_od}={r.jalur_saling_lepas}"
                                 for r in multiplicity[multiplicity["topologi"] == t].itertuples())
    rows = [
        ["Jumlah simpul \\|V\\|", f"{a['V']} switch", f"{b['V']} switch", "Ya", "Simpul berupa switch virtual"],
        ["Jumlah tautan \\|E\\|", a["E"], b["E"], "Tidak", "Variabel perancu"],
        ["Sebaran derajat (min/maks/rerata)", a["derajat"], b["derajat"], "Tidak", "Sebaran konektivitas"],
        ["Jumlah bridge", f"{a['bridge']} ({a['bridge_daftar']})", f"{b['bridge']}", "Tidak",
         "Tidak seluruh tautan merupakan bridge"],
        ["Keberadaan siklus", f"Ya ({a['siklus']} siklus basis)", f"Ya ({b['siklus']} siklus basis)", "Ya (syarat)",
         "Syarat terjadinya redistribusi trafik"],
        ["Konektivitas tautan λ(G)", a["lambda"], b["lambda"], "Tidak", "Jumlah tautan minimum yang memutus graf"],
        ["Jalur saling lepas per pasangan OD", f"{a['jalur_lepas_od']} ({per_od('A')})",
         f"{b['jalur_lepas_od']} ({per_od('B')})", "Tidak", "Multiplisitas jalur; variabel perancu"],
        ["Kapasitas per tautan C_e", f"{a['C_e']} Mbit/s", f"{b['C_e']} Mbit/s", "Ya", "Dibentuk melalui TCLink"],
        ["Kapasitas agregat", f"{a['agregat']} Mbit/s", f"{b['agregat']} Mbit/s", "Tidak", "Variabel perancu"],
        ["Pasangan OD dan matriks trafik", ods, "Sama dengan Topologi A", "Ya", "Proporsi laju sama"],
    ]
    note = (f"Jalur saling lepas untuk seluruh 28 pasangan host: A {a['jalur_lepas_semua_pasangan']}; "
            f"B {b['jalur_lepas_semua_pasangan']}.")
    return md_table(["Karakteristik", "Topologi A", "Topologi B", "Dikontrol?", "Keterangan"], rows) + "\n\n" + note


def table_3_11(graph, scenarios, cfg, multiplicity):
    a, b = graph["A"], graph["B"]
    p = cfg.params
    laju = cfg.traffic["laju_mbps"]

    def rule(t):
        s = scenarios[scenarios["topologi"] == t]
        k1 = s[s["k"] == 1]["kelas_pemilihan"].value_counts()
        k2 = s[s["k"] == 2]["kelas_pemilihan"].value_counts()
        k1_text = ", ".join(f"{n} {c}" for c, n in k1.items())
        k2_text = ", ".join(f"{n} {c}" for c, n in k2.items())
        return f"k=1: {len(s[s['k'] == 1])} ({k1_text}); k=2: {len(s[s['k'] == 2])} ({k2_text})"

    timing = (f"warm-up {p['warmup_s']} s, jendela {p['jendela_s']} s, interval {p['interval_sampling_s']} s, "
              f"{p['repetisi']} repetisi")
    od_mean = lambda t: multiplicity[multiplicity["topologi"] == t]["jalur_saling_lepas"].mean()
    env = "VM mininet-lab yang sama (2 vCPU, 4096 MB), Mininet 2.3.0, OVS 2.17.12, iperf3 3.9, NetworkX 2.4"
    rows = [
        ["Jumlah simpul", a["V"], b["V"], "Ya", "Perbedaan ukuran jaringan", "Jumlah simpul disamakan"],
        ["Kapasitas per tautan", f"{a['C_e']} Mbit/s", f"{b['C_e']} Mbit/s", "Ya", "Perbedaan batas atas utilisasi",
         "Nilai C_e sama untuk seluruh tautan"],
        ["Pasangan OD dan matriks trafik", f"8 OD; {laju['rendah']}/{laju['sedang']}/{laju['tinggi']} Mbit/s per OD",
         "Sama dengan A", "Ya", "Beban berbeda bukan karena struktur", "Pasangan dan proporsi laju sama"],
        ["Mekanisme penerusan", "Jalur terpendek (bobot 1)", "Jalur terpendek (bobot 1)", "Ya",
         "Perbedaan pemecah seri", "Aturan pemecah seri NetworkX yang sama dicatat (data/pilot/pilot1_tiebreak.csv)"],
        ["Aturan pemilihan skenario", rule("A"), rule("B"), "Ya", "Skenario lebih ringan pada salah satu topologi",
         f"Kelas dan urutan pemilihan sama (m=2, acak+acak=1, seed {p['seed']}); daftar dibekukan"],
        ["Warm-up, jendela, interval sampling, repetisi", timing, timing, "Ya", "Variabilitas pengukuran berbeda",
         "Parameter hasil uji pendahuluan sama"],
        ["Kisi ambang θ", ", ".join(f"{t}%" for t in p["kisi_theta_pct"]), "Sama dengan A", "Ya",
         "Ambang berbeda antartopologi", "Kisi θ sama"],
        ["Lingkungan komputasi", env, "Sama dengan A", "Ya", "Fidelity berbeda",
         "Perangkat dan versi perangkat lunak sama; idle CPU VM dan laptop dicatat per run"],
        ["Jumlah tautan", a["E"], b["E"], "Tidak", "Lebih banyak tautan untuk membagi beban",
         f"Selisih {b['E'] - a['E']} tautan dilaporkan pada setiap perbandingan"],
        ["Kapasitas agregat", f"{a['agregat']} Mbit/s", f"{b['agregat']} Mbit/s", "Tidak",
         "WCLL berbeda karena kapasitas total berbeda",
         f"Selisih {b['agregat'] - a['agregat']} Mbit/s dilaporkan; bahasa asosiasi"],
        ["Multiplisitas jalur", f"rerata {od_mean('A'):.3f} jalur lepas per OD", f"rerata {od_mean('B'):.3f}",
         "Tidak", "Lebih banyak pilihan jalur pascakegagalan", "Jalur saling lepas per pasangan OD dilaporkan"],
    ]
    return md_table(["Parameter", "Topologi A", "Topologi B", "Dikontrol?", "Potensi bias", "Mitigasi"], rows)


# Grafik --------------------------------------------------------------------------------------


def _style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(INK2)
    ax.tick_params(colors=INK2, labelsize=9)


def _plt():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.size": 10, "axes.titlesize": 11, "axes.labelcolor": INK, "text.color": INK})
    return plt


def figure_rq2(rq2, path_k, path_level):
    plt = _plt()
    topologies = sorted(rq2["topologi"].unique())
    # WCLL vs k, trafik tetap
    fig, axes = plt.subplots(1, len(topologies), figsize=(10, 4), sharey=True)
    for ax, topo in zip(axes, topologies):
        part = rq2[rq2["topologi"] == topo]
        for color, level in zip(SERIES, LEVELS):
            line = part[part["tingkat_trafik"] == level].sort_values("k")
            ax.plot(line["k"], line["wcll_pct"], color=color, linewidth=2, marker="o", markersize=8,
                    markeredgecolor="white", markeredgewidth=1.5, label=f"trafik {level}")
            for row in line.itertuples():
                if row.penanda == "[R]":
                    ax.annotate(f"R_OD {_uniq(row.r_od_scenario_wcll_pct)}%", (row.k, row.wcll_pct),
                                textcoords="offset points", xytext=(6, -12), fontsize=8, color=INK2)
        ax.axhline(100, color=INK2, linewidth=1, linestyle="--")
        ax.set_title(f"Topologi {topo}")
        ax.set_xticks([0, 1, 2])
        ax.set_xlabel("k (jumlah tautan gagal)")
        ax.set_ylim(0, 105)
        _style(ax)
    axes[0].set_ylabel("WCLL (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=9, loc="lower center", ncol=3)
    fig.suptitle("WCLL per base condition, trafik tetap (garis putus = C_e)", fontsize=11)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path_k, dpi=200)
    plt.close(fig)
    # WCLL vs taraf, k tetap
    fig, axes = plt.subplots(1, len(topologies), figsize=(10, 4), sharey=True)
    for ax, topo in zip(axes, topologies):
        part = rq2[rq2["topologi"] == topo]
        for color, k in zip(SERIES, sorted(part["k"].unique())):
            line = part[part["k"] == k].sort_values("tingkat_trafik")
            x = [LEVELS.index(v) for v in line["tingkat_trafik"]]
            ax.plot(x, line["wcll_pct"], color=color, linewidth=2, marker="o", markersize=8,
                    markeredgecolor="white", markeredgewidth=1.5, label=f"k = {k}")
        ax.axhline(100, color=INK2, linewidth=1, linestyle="--")
        ax.set_xticks(range(3))
        ax.set_xticklabels(LEVELS)
        ax.set_xlabel("taraf trafik")
        ax.set_title(f"Topologi {topo}")
        ax.set_ylim(0, 105)
        _style(ax)
    axes[0].set_ylabel("WCLL (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=9, loc="lower center", ncol=3)
    fig.suptitle("WCLL per base condition, k tetap (garis putus = C_e)", fontsize=11)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    fig.savefig(path_level, dpi=200)
    plt.close(fig)


def figure_rq3(rq3, graph, path):
    plt = _plt()
    ks = sorted(rq3["k"].unique())
    fig, axes = plt.subplots(1, len(ks), figsize=(11, 4.2), sharey=True)
    width = 0.38
    for ax, k in zip(axes, ks):
        part = rq3[rq3["k"] == k].copy()
        part["x"] = [LEVELS.index(v) for v in part["tingkat_trafik"]]
        for offset, topo in ((-width / 2, "A"), (width / 2, "B")):
            ax.bar(part["x"] + offset, part[f"wcll_{topo}_pct"], width=width - 0.04, color=TOPO_COLOR[topo],
                   label=f"Topologi {topo}")
            for row in part.itertuples():
                value = getattr(row, f"wcll_{topo}_pct")
                r_od = _uniq(getattr(row, f"r_od_scenario_wcll_{topo}"))
                ax.text(row.x + offset, value + 1.5, f"{value:.1f}", ha="center", fontsize=8, color=INK)
                ax.text(row.x + offset, 2, f"R_OD\n{r_od}%", ha="center", fontsize=7, color="white")
        ax.axhline(100, color=INK2, linewidth=1, linestyle="--")
        ax.set_xticks(range(3))
        ax.set_xticklabels(LEVELS)
        ax.set_title(f"k = {k}")
        ax.set_ylim(0, 108)
        _style(ax)
    axes[0].set_ylabel("WCLL (%)")
    fig.legend(*axes[0].get_legend_handles_labels(), frameon=False, fontsize=9, loc="lower center", ncol=2)
    a, b = graph["A"], graph["B"]
    fig.suptitle(f"WCLL A vs B per sel (|E| A={a['E']}, B={b['E']}; kapasitas agregat {a['agregat']} vs "
                 f"{b['agregat']} Mbit/s; jalur lepas OD rerata {rq3['jalur_lepas_rerata_od_A'].iloc[0]:.2f} vs "
                 f"{rq3['jalur_lepas_rerata_od_B'].iloc[0]:.2f})", fontsize=10)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    fig.savefig(path, dpi=200)
    plt.close(fig)


def figure_u_maks(u_maks, path):
    plt = _plt()
    from matplotlib.colors import LinearSegmentedColormap

    cmap = LinearSegmentedColormap.from_list("biru", ["#eef4fc", "#2a78d6", "#0d3a73"])
    wide = u_maks.pivot(index="link_id", columns="topologi", values="u_maks_pct")
    wide = wide.loc[sorted(wide.index, key=lambda l: (wide.loc[l].isna().any(), l))]
    fig, ax = plt.subplots(figsize=(4.8, 5.2))
    ax.imshow(wide.values, cmap=cmap, vmin=0, vmax=100, aspect="auto")
    for i, link in enumerate(wide.index):
        for j, topo in enumerate(wide.columns):
            value = wide.loc[link, topo]
            text = "–" if pd.isna(value) else f"{value:.1f}"
            ax.text(j, i, text, ha="center", va="center", fontsize=9,
                    color="white" if not pd.isna(value) and value > 55 else INK)
    ax.set_xticks(range(len(wide.columns)))
    ax.set_xticklabels([f"Topologi {t}" for t in wide.columns])
    ax.set_yticks(range(len(wide.index)))
    ax.set_yticklabels(wide.index)
    ax.set_title("U_maks per tautan (%), semua failure instance", fontsize=10)
    for side in ax.spines.values():
        side.set_visible(False)
    ax.tick_params(length=0, labelsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def figure_clf(clf, path):
    plt = _plt()
    links = sorted(clf["link_id"].unique())
    fig, ax = plt.subplots(figsize=(7, 4))
    width = 0.38
    for offset, topo in ((-width / 2, "A"), (width / 2, "B")):
        part = clf[clf["topologi"] == topo].set_index("link_id").reindex(links)
        ax.bar([i + offset for i in range(len(links))], part["clf"].fillna(0), width=width - 0.04,
               color=TOPO_COLOR[topo], label=f"Topologi {topo} (n = {int(part['jumlah_instance'].max())})")
    ax.set_xticks(range(len(links)))
    ax.set_xticklabels(links, fontsize=9)
    ax.set_ylabel("CLF")
    ax.set_ylim(0, 1)
    ax.set_title("Critical Link Frequency (termasuk seri), failure instance k > 0", fontsize=10)
    ax.legend(frameon=False, fontsize=9)
    _style(ax)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def figure_ranking(ranking, level, path):
    plt = _plt()
    part = ranking[ranking["tingkat_trafik"] == level].sort_values(["delta_wcll_pct", "scenario_id"])
    fig, ax = plt.subplots(figsize=(7.5, 0.28 * len(part) + 1.2))
    y = range(len(part))
    ax.barh(list(y), part["delta_wcll_pct"], color=[TOPO_COLOR[t] for t in part["topologi"]], height=0.7)
    labels = [f"{r.scenario_id} ({r.tautan_gagal}){' [R]' if r.penanda else ''}" for r in part.itertuples()]
    for position, value in zip(y, part["delta_wcll_pct"]):
        if abs(value) < 0.5:
            ax.text(0.4, position, f"≈ 0 ({value:+.3f})", va="center", fontsize=7, color=INK2)
    ax.set_yticks(list(y))
    ax.set_yticklabels(labels, fontsize=7.5)
    ax.axvline(0, color=INK2, linewidth=1)
    ax.set_xlabel("ΔWCLL (poin persentase terhadap baseline)")
    ax.set_title(f"Peringkat ΔWCLL failure instance, trafik {level}; [R] = R_OD < 100%", fontsize=10)
    from matplotlib.patches import Patch

    ax.legend(handles=[Patch(color=TOPO_COLOR[t], label=f"Topologi {t}") for t in ("A", "B")], frameon=False,
              fontsize=8, loc="lower right")
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors=INK2)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


# Perpindahan jalur (fakta pendukung tafsir) ----------------------------------------------------


def _direction_flows(paths):
    """{(a, b): [OD...]} dari jalur terpasang; satu aliran per OD pada setiap arah yang dilewati."""
    flows = {}
    for od, path in paths.items():
        for a, b in zip(path, path[1:]):
            flows.setdefault((a, b), []).append(od)
    return {k: sorted(v) for k, v in flows.items()}


def path_shift(raw_dir, metadata, scenarios):
    """Jalur tiap OD pada baseline dan pada skenario, dari data/raw/paths (tanpa tafsir).

    Jalur diambil dari semua run skenario dan diperiksa identik antar-run; bila tidak, kolom
    `jalur_identik_antar_run` bernilai False.
    """
    import json

    paths_dir = Path(raw_dir) / "paths"
    per_scenario = {}
    for row in metadata.itertuples():
        info = json.loads((paths_dir / f"{row.run_id}.json").read_text())
        per_scenario.setdefault(row.scenario_id, []).append(
            json.dumps({"paths": info["paths"], "unreachable": info["unreachable"]}, sort_keys=True))
    loaded = {sid: (json.loads(v[0]), len(set(v)) == 1) for sid, v in per_scenario.items()}
    od_rows, dir_rows = [], []
    for sid, (info, same) in sorted(loaded.items()):
        topo = scenarios.loc[sid, "topologi"]
        if scenarios.loc[sid, "k"] == 0:
            continue
        base = loaded[f"{topo}-k0"][0]
        for od in sorted(set(base["paths"]) | set(info["paths"]) | set(info["unreachable"])):
            old, new = base["paths"].get(od), info["paths"].get(od)
            status = "terputus" if new is None else ("sama" if old == new else "berubah")
            od_rows.append({"topologi": topo, "scenario_id": sid, "tautan_gagal": scenarios.loc[sid, "tautan_gagal"],
                            "pasangan_od": od, "jalur_baseline": "-".join(old or []),
                            "jalur_skenario": "-".join(new or []), "status": status,
                            "jalur_identik_antar_run": same})
        old_dir, new_dir = _direction_flows(base["paths"]), _direction_flows(info["paths"])
        for a, b in sorted(set(old_dir) | set(new_dir)):
            before, after = old_dir.get((a, b), []), new_dir.get((a, b), [])
            dir_rows.append({"topologi": topo, "scenario_id": sid, "arah": f"{a}->{b}",
                             "aliran_baseline": ";".join(before), "aliran_skenario": ";".join(after),
                             "jumlah_baseline": len(before), "jumlah_skenario": len(after),
                             "selisih": len(after) - len(before)})
    return pd.DataFrame(od_rows), pd.DataFrame(dir_rows)


def flow_count_check(instances, dir_rows, cfg):
    """Banding WCLL terukur dengan n_maks x laju x rasio header / C_e, n_maks = aliran terbanyak pada satu arah."""
    n_max = dir_rows.groupby("scenario_id")["jumlah_skenario"].max().to_dict()
    for name in instances["topologi"].unique():
        base = dir_rows[dir_rows["scenario_id"].str.startswith(f"{name}-")]["jumlah_baseline"].max()
        n_max[f"{name}-k0"] = int(base)
    rates = cfg.traffic["laju_mbps"]
    ratio = float(cfg.params.get("rasio_counter_iperf", 1.029))
    table = instances[["topologi", "scenario_id", "k", "tingkat_trafik", "wcll_pct"]].copy()
    table["aliran_maks_satu_arah"] = table["scenario_id"].map(n_max)
    table["wcll_hitung_pct"] = [n * rates[l] * ratio / float(cfg.topo(t).capacity_mbps) * 100
                                for n, l, t in zip(table["aliran_maks_satu_arah"], table["tingkat_trafik"],
                                                   table["topologi"])]
    table["selisih_poin"] = table["wcll_pct"] - table["wcll_hitung_pct"]
    return table


def path_shift_markdown(od_rows, dir_rows, ranking, level="tinggi", check=None):
    """Ringkasan fakta per skenario k > 0 dengan R_OD 100% dan |dWCLL| di atas toleransi; tanpa penjelasan sebab."""
    top = ranking[(ranking["tingkat_trafik"] == level) & (ranking["r_od_pct"] >= 100)
                  & (ranking["delta_wcll_pct"].abs() > 0.05)]
    lines = ["# Perpindahan jalur pada skenario dengan R_OD 100% dan \u0394WCLL \u2260 0", "",
             f"Sumber: `data/raw/paths/` (semua run), `tabel_rq4_peringkat_instance.csv` (taraf {level}).",
             "Isi berkas ini fakta jalur dan jumlah aliran per arah; penjelasan sebab ditulis penulis.",
             "Jumlah aliran per arah dibandingkan dengan baseline topologi yang sama.", ""]
    if check is not None:
        lines += ["Fakta hitung untuk seluruh failure instance (`wcll_vs_aliran_maks.csv`): WCLL terukur sama dengan "
                  "n_maks x laju per OD x 1,029 / C_e, dengan n_maks = jumlah aliran terbanyak pada satu arah tautan; "
                  f"selisih absolut terbesar {check['selisih_poin'].abs().max():.4f} poin pada {len(check)} instance.", ""]
    for r in top.sort_values(["topologi", "delta_wcll_pct"], ascending=[True, False]).itertuples():
        ods = od_rows[od_rows["scenario_id"] == r.scenario_id]
        dirs = dir_rows[dir_rows["scenario_id"] == r.scenario_id]
        lines += [f"## {r.scenario_id} (gagal: {r.tautan_gagal}), \u0394WCLL {r.delta_wcll_pct:+.3f} poin, "
                  f"WCLL {r.wcll_pct:.3f}% di {r.link_wcll}", ""]
        changed = ods[ods["status"] != "sama"]
        lines += ["| OD | Jalur baseline | Jalur skenario |", "|---|---|---|"]
        lines += [f"| {o.pasangan_od} | {o.jalur_baseline} | {o.jalur_skenario or 'terputus'} |"
                  for o in changed.itertuples()]
        busiest_before = dirs["jumlah_baseline"].max()
        busiest_after = dirs["jumlah_skenario"].max()
        lines += ["", f"Aliran terbanyak pada satu arah: baseline {busiest_before}, skenario {busiest_after}.", "",
                  "| Arah | Aliran baseline | Aliran skenario | Selisih |", "|---|---|---|---|"]
        for d in dirs[dirs["selisih"] != 0].sort_values(["selisih", "arah"], ascending=[False, True]).itertuples():
            lines.append(f"| {d.arah} | {d.jumlah_baseline} ({d.aliran_baseline or '-'}) | "
                         f"{d.jumlah_skenario} ({d.aliran_skenario or '-'}) | {d.selisih:+d} |")
        lines.append("")
    return "\n".join(lines)


# Utama ---------------------------------------------------------------------------------------


def build(cfg, processed_dir, figures_dir, scenario_file):
    processed_dir, figures_dir = Path(processed_dir), Path(figures_dir)
    figures_dir.mkdir(exist_ok=True)
    tolerance = cfg.params["toleransi_seri_pct"]
    scenarios = pd.read_csv(scenario_file).set_index("scenario_id")
    instances = pd.read_csv(processed_dir / "agregat_failure_instance.csv")
    n_theta = pd.read_csv(processed_dir / "n_theta.csv")
    u_maks = pd.read_csv(processed_dir / "u_maks.csv")
    clf = pd.read_csv(processed_dir / "clf.csv")
    instance_links = _instance_links(processed_dir)
    names = sorted(instances["topologi"].unique())

    multiplicity = od_multiplicity(cfg, names)
    graph = graph_summary(cfg, names, multiplicity)
    rq2 = rq2_table(instances, scenarios, tolerance)
    tops = instance_top_links(instance_links, tolerance)
    ranking = rq4_ranking(instances, scenarios, tops, tolerance)
    base_rank = rq4_base_ranking(rq2, tolerance)
    n_base, _ = n_theta_base(n_theta)
    rq3 = rq3_table(rq2, n_base, graph,
                    multiplicity.groupby("topologi")["jalur_saling_lepas"].mean().to_dict())
    cov = cov_summary(instances)
    meta = pd.read_csv(processed_dir / "wcll_summary.csv")[["run_id", "scenario_id"]]
    od_shift, dir_shift = path_shift(cfg.raw_dir(), meta, scenarios)
    check = flow_count_check(instances, dir_shift, cfg)
    (processed_dir / "jalur_tafsir.md").write_text(path_shift_markdown(od_shift, dir_shift, ranking, check=check))

    outputs = {
        "tabel_rq2_base_condition.csv": rq2, "tabel_rq3_A_vs_B.csv": rq3,
        "tabel_rq4_peringkat_instance.csv": ranking, "tabel_rq4_peringkat_base_condition.csv": base_rank,
        "multiplisitas_jalur_od.csv": multiplicity, "cov_failure_instance.csv": cov,
        "perpindahan_jalur_od.csv": od_shift, "aliran_per_arah.csv": dir_shift,
        "wcll_vs_aliran_maks.csv": check.round({"wcll_pct": 4, "wcll_hitung_pct": 4, "selisih_poin": 4}),
    }
    for name, frame in outputs.items():
        frame.to_csv(processed_dir / name, index=False)
    (processed_dir / "tabel_3_3.md").write_text(
        "# Tabel 3.3 Karakteristik Topologi A dan Topologi B (terisi)\n\n"
        + table_3_3(graph, multiplicity, cfg) + "\n\nSumber: olahan penulis (NetworkX 2.4, config/topo_*.yaml)\n")
    (processed_dir / "tabel_3_11.md").write_text(
        "# Tabel 3.11 Audit Perbandingan Terkontrol (terisi)\n\n"
        + table_3_11(graph, scenarios.reset_index(), cfg, multiplicity) + "\n\nSumber: olahan penulis\n")

    figures = {
        "rq2_wcll_vs_k.png": None, "rq2_wcll_vs_taraf.png": None, "rq3_wcll_A_vs_B.png": None,
        "rq4_u_maks.png": None, "rq4_clf.png": None,
    }
    figure_rq2(rq2, figures_dir / "rq2_wcll_vs_k.png", figures_dir / "rq2_wcll_vs_taraf.png")
    figure_rq3(rq3, graph, figures_dir / "rq3_wcll_A_vs_B.png")
    figure_u_maks(u_maks, figures_dir / "rq4_u_maks.png")
    figure_clf(clf, figures_dir / "rq4_clf.png")
    for level in LEVELS:
        name = f"rq4_peringkat_delta_{level}.png"
        figure_ranking(ranking, level, figures_dir / name)
        figures[name] = None
    return {"rq2": rq2, "rq3": rq3, "ranking": ranking, "base_rank": base_rank, "cov": cov, "graph": graph,
            "multiplicity": multiplicity, "clf": clf, "u_maks": u_maks, "n_base": n_base,
            "tabel": list(outputs) + ["tabel_3_3.md", "tabel_3_11.md", "jalur_tafsir.md"], "grafik": list(figures)}


def _instance_links(processed_dir):
    """Median antarrepetisi utilisasi per tautan, dari link_utilization.csv + wcll_summary.csv."""
    util = pd.read_csv(processed_dir / "link_utilization.csv").drop_duplicates(["run_id", "link_id"])
    meta = pd.read_csv(processed_dir / "wcll_summary.csv")[["run_id", "topologi", "scenario_id", "tingkat_trafik"]]
    merged = util.merge(meta, on="run_id")
    return (merged.groupby(["topologi", "scenario_id", "tingkat_trafik", "link_id"])["utilisasi_link_pct"]
            .median().reset_index())
