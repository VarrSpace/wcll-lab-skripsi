"""Gambar 4.2-4.8 skripsi dari data/processed dan data/pilot. Pemakaian: python3 tools/gambar_bab4.py . figures/skripsi"""
import csv, json, os, shutil, statistics as st, sys
from collections import defaultdict
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

REPO, OUT = sys.argv[1:3]
P = lambda *a: os.path.join(REPO, *a)
os.makedirs(OUT, exist_ok=True)
rows = lambda p: list(csv.DictReader(open(p, newline="")))
LEVELS = ["rendah", "sedang", "tinggi"]
LV = ["Rendah", "Sedang", "Tinggi"]
C3 = ["#2a78d6", "#eb6834", "#1baf7a"]   # palet kategorikal tervalidasi (3 slot)
MK = ["o", "s", "^"]
INK, INK2, MUTED, GRID = "#0b0b0b", "#52514e", "#898781", "#e6e5e1"
comma = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))

plt.rcParams.update({"font.size": 9, "axes.edgecolor": MUTED, "axes.labelcolor": INK2, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False, "savefig.dpi": 200, "figure.facecolor": "white"})

rq2 = {(r["topologi"], int(r["k"]), r["tingkat_trafik"]): r for r in rows(P("data/processed/tabel_rq2_base_condition.csv"))}
wc = lambda t, k, l: float(rq2[(t, k, l)]["wcll_pct"])
low = lambda t, k, l: "100" not in rq2[(t, k, l)]["r_od_scenario_wcll_pct"].split(";")[0] or float(rq2[(t, k, l)]["r_od_scenario_wcll_pct"].split(";")[0]) < 100
note = "Penanda berongga: instance penghasil WCLL memiliki R_OD < 100% [R]."


def save(fig, name):
    fig.savefig(os.path.join(OUT, name), bbox_inches="tight")
    plt.close(fig)


# 4.2 salinan
shutil.copy(P("figures/pilot3_welch.png"), os.path.join(OUT, "gambar_4_2_pilot3_welch.png"))

# 4.3 WCLL vs k
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.2), sharey=True)
for ax, t in zip(axs, "AB"):
    for i, l in enumerate(LEVELS):
        ys = [wc(t, k, l) for k in range(3)]
        ax.plot(range(3), ys, color=C3[i], lw=2, zorder=2)
        for k, y in enumerate(ys):
            hollow = low(t, k, l)
            ax.plot(k, y, MK[i], ms=8, color=C3[i], mfc="white" if hollow else C3[i], mew=2, zorder=3)
        ax.annotate(LV[i], (2, ys[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK2, fontsize=8)
    ax.set_title(f"Topologi {t}", color=INK, fontsize=10, loc="left")
    ax.set_xticks(range(3)); ax.set_xlabel("Jumlah tautan gagal k"); ax.set_ylim(0, 105); ax.set_xlim(-0.2, 2.6)
    ax.yaxis.set_major_formatter(comma)
axs[0].set_ylabel("WCLL (%)")
h = [plt.Line2D([], [], color=C3[i], marker=MK[i], lw=2, ms=7, label=LV[i]) for i in range(3)]
fig.legend(handles=h, title="Taraf trafik", loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.08))
fig.text(0.01, -0.04, note, fontsize=7.5, color=INK2)
save(fig, "gambar_4_3_wcll_vs_k.png")

# 4.4 WCLL vs taraf
fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.2), sharey=True)
for ax, t in zip(axs, "AB"):
    for k in range(3):
        ys = [wc(t, k, l) for l in LEVELS]
        ax.plot(range(3), ys, color=C3[k], lw=2, zorder=2)
        for j, y in enumerate(ys):
            hollow = low(t, k, LEVELS[j])
            ax.plot(j, y, MK[k], ms=8, color=C3[k], mfc="white" if hollow else C3[k], mew=2, zorder=3)
        ax.annotate(f"k = {k}", (2, ys[-1]), xytext=(6, 0), textcoords="offset points", va="center", color=INK2, fontsize=8)
    ax.set_title(f"Topologi {t}", color=INK, fontsize=10, loc="left")
    ax.set_xticks(range(3)); ax.set_xticklabels(LV); ax.set_xlabel("Taraf trafik"); ax.set_ylim(0, 105); ax.set_xlim(-0.2, 2.6)
    ax.yaxis.set_major_formatter(comma)
axs[0].set_ylabel("WCLL (%)")
h = [plt.Line2D([], [], color=C3[k], marker=MK[k], lw=2, ms=7, label=f"k = {k}") for k in range(3)]
fig.legend(handles=h, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.06))
fig.text(0.01, -0.04, note, fontsize=7.5, color=INK2)
save(fig, "gambar_4_4_wcll_vs_taraf.png")

# 4.5 batang berkelompok A vs B
fig, ax = plt.subplots(figsize=(7.4, 3.4))
combos = [(k, l) for k in range(3) for l in LEVELS]
bw = 0.38
for j, t in enumerate("AB"):
    for i, (k, l) in enumerate(combos):
        x = i + (j - 0.5) * (bw + 0.02)
        y = wc(t, k, l)
        hollow = low(t, k, l)
        ax.bar(x, y, bw, color="white" if hollow else C3[j], edgecolor=C3[j], linewidth=1.5, hatch="///" if hollow else None)
        rod = rq2[(t, k, l)]["r_od_scenario_wcll_pct"].split(";")[0]
        ax.text(x, y + 1.2, rod.replace(".", ","), ha="center", va="bottom", fontsize=6.5, color=INK2, rotation=90)
ax.set_xticks(range(9)); ax.set_xticklabels([f"k={k}\n{l[:3]}" for k, l in combos], fontsize=8)
ax.set_ylabel("WCLL (%)"); ax.set_ylim(0, 115); ax.yaxis.set_major_formatter(comma); ax.grid(axis="x", visible=False)
ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=C3[0], label="Topologi A (8 tautan, 400 Mbit/s)"),
                   plt.Rectangle((0, 0), 1, 1, color=C3[1], label="Topologi B (10 tautan, 500 Mbit/s)"),
                   plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=INK2, hatch="///", label="R_OD < 100% [R]")],
          loc="upper left", ncol=3, fontsize=7.5, bbox_to_anchor=(0, 1.12))
fig.text(0.01, -0.03, "Angka di atas batang: R_OD (%) instance penghasil WCLL.", fontsize=7.5, color=INK2)
save(fig, "gambar_4_5_wcll_A_vs_B.png")

# 4.6 ΔWCLL
rk = {(r["topologi"], int(r["k"]), r["tingkat_trafik"]): r for r in rows(P("data/processed/tabel_rq4_peringkat_base_condition.csv"))}
fig, axs = plt.subplots(1, 2, figsize=(8.0, 3.3), sharey=True)
for ax, t in zip(axs, "AB"):
    for j, k in enumerate((1, 2)):
        for i, l in enumerate(LEVELS):
            r = rk[(t, k, l)]
            y = float(r["delta_wcll_pct"])
            hollow = r["penanda"] == "[R]"
            x = i + (j - 0.5) * 0.44
            ax.bar(x, y, 0.36, color="white" if hollow else C3[j], edgecolor=C3[j], linewidth=1.5, hatch="///" if hollow else None)
            ax.text(x, y + (0.8 if y >= 0 else -0.8), f"{y:+.2f}".replace(".", ",").replace("-", "−"), ha="center",
                    va="bottom" if y >= 0 else "top", fontsize=6.3, color=INK2)
    ax.axhline(0, color=MUTED, lw=0.8)
    ax.set_title(f"Topologi {t}", color=INK, fontsize=10, loc="left")
    ax.set_xticks(range(3)); ax.set_xticklabels(LV); ax.set_xlabel("Taraf trafik"); ax.set_ylim(-25, 25)
    ax.yaxis.set_major_formatter(comma); ax.grid(axis="x", visible=False)
axs[0].set_ylabel("ΔWCLL (poin persentase)")
fig.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=C3[0], label="k = 1"), plt.Rectangle((0, 0), 1, 1, color=C3[1], label="k = 2"),
                    plt.Rectangle((0, 0), 1, 1, facecolor="white", edgecolor=INK2, hatch="///", label="R_OD < 100% [R]")],
           loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.07))
save(fig, "gambar_4_6_delta_wcll.png")

# 4.7 peta panas U_maks per base condition (median antarrepetisi, maks antar-instance; tautan gagal dikecualikan)
scen = {s["scenario_id"]: s for s in rows(P("failure_scenarios.csv"))}
meta = {m["run_id"]: m for m in rows(P("data/raw/run_metadata.csv"))}
per = defaultdict(list)
for r in rows(P("data/processed/link_utilization.csv")):
    if r["arah"].split("->")[0] < r["arah"].split("->")[1]:   # satu baris per tautan per run
        m = meta[r["run_id"]]
        per[(m["topologi"], m["scenario_id"], m["tingkat_trafik"], r["link_id"])].append(float(r["utilisasi_link_pct"]))
med = {k: st.median(v) for k, v in per.items()}
order = ["s1-s2", "s2-s3", "s3-s4", "s1-s4", "s1-s8", "s2-s5", "s3-s6", "s4-s7", "s5-s6", "s7-s8"]
cols = [(k, l) for k in "012" for l in LEVELS]
fig, axs = plt.subplots(1, 2, figsize=(9.6, 4.0), sharey=True)
cmap = matplotlib.colors.LinearSegmentedColormap.from_list("biru", ["#f4f8fd", "#cde2fb", "#86b6ef", "#3987e5", "#1c5cab", "#0d366b"])
for ax, t in zip(axs, "AB"):
    data = []
    for link in order:
        row = []
        for k, l in cols:
            sids = [s for s, v in scen.items() if v["topologi"] == t and v["k"] == k]
            vals = [med[(t, s, l, link)] for s in sids if (t, s, l, link) in med and link.replace("-", "") not in
                    [x.replace("-", "") for x in ["-".join(sorted(y.split("-"))) for y in scen[s]["tautan_gagal"].split(";")] if scen[s]["tautan_gagal"] != "–"]]
            exists = any((t, s, l, link) in med for s in sids)
            row.append(max(vals) if vals else (float("nan") if not exists else -1))
        data.append(row)
    import numpy as np
    arr = np.array(data, dtype=float)
    shown = np.ma.masked_where(~np.isfinite(arr) | (arr < 0), arr)
    im = ax.imshow(shown, cmap=cmap, vmin=0, vmax=100, aspect="auto")
    for i in range(len(order)):
        for j in range(len(cols)):
            v = arr[i, j]
            if not np.isfinite(v):
                continue
            if v < 0:
                ax.text(j, i, "×", ha="center", va="center", color=INK2); continue
            ax.text(j, i, f"{v:.1f}".replace(".", ","), ha="center", va="center", fontsize=6.5, color="white" if v > 60 else INK)
    ax.set_xticks(range(len(cols))); ax.set_xticklabels([f"k={k}\n{l[:3]}" for k, l in cols], fontsize=7)
    ax.set_yticks(range(len(order))); ax.set_yticklabels([o.replace("-", "–") for o in order])
    ax.set_title(f"Topologi {t}", color=INK, fontsize=10, loc="left"); ax.grid(False)
    for s in ax.spines.values():
        s.set_visible(False)
cb = fig.colorbar(im, ax=axs, shrink=0.85, pad=0.02); cb.set_label("U_maks (%)"); cb.ax.yaxis.set_major_formatter(comma)
fig.text(0.01, -0.02, "Sel kosong: tautan tidak ada pada topologi. ×: tautan gagal pada seluruh instance base condition.", fontsize=7.5, color=INK2)
save(fig, "gambar_4_7_heatmap_u_maks.png")

# 4.8 N_theta
nmax = defaultdict(int)
for r in rows(P("data/processed/n_theta.csv")):
    key = (r["topologi"], int(r["k"]), r["tingkat_trafik"], int(r["theta_pct"]))
    nmax[key] = max(nmax[key], int(r["n_theta"]))
TH = [33, 67, 80, 90, 100]
fig, axs = plt.subplots(2, 3, figsize=(8.2, 4.6), sharex=True, sharey=True)
for a, t in enumerate("AB"):
    for b, l in enumerate(LEVELS):
        ax = axs[a][b]
        for k in range(3):
            off = (k - 1) * 0.9
            ax.plot([x + off for x in TH], [nmax[(t, k, l, th)] for th in TH], marker=MK[k], color=C3[k], lw=2, ms=6, label=f"k = {k}")
        ax.set_title(f"Topologi {t} · {LV[b]}", color=INK, fontsize=9, loc="left")
        ax.set_xticks(TH); ax.set_ylim(-0.4, 10.5); ax.set_yticks(range(0, 11, 2))
        if b == 0: ax.set_ylabel("N_θ (tautan)")
        if a == 1: ax.set_xlabel("θ (%)")
h = [plt.Line2D([], [], color=C3[k], marker=MK[k], lw=2, ms=6, label=f"k = {k}") for k in range(3)]
fig.legend(handles=h, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.04))
fig.text(0.01, -0.02, "N_θ maksimum antar-failure instance. Titik digeser sedikit mendatar agar seri yang sama tidak bertumpuk. Batas atas: A 8, B 10 tautan.", fontsize=7.5, color=INK2)
fig.tight_layout()
save(fig, "gambar_4_8_n_theta.png")
print("ok")
