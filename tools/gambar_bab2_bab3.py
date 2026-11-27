"""Gambar 2.1, 2.2, 3.1, 3.2, dan 3.3 skripsi, digambar dari uraian naskah (14-11-2026).

Sumber isi:
- Gambar 2.1: uraian Subbab 2.3.2 (jalur utama A-P-B, jalur alternatif A-Q-B).
- Gambar 2.2: uraian Subbab 2.13 (rantai topologi/trafik -> kegagalan k -> jalur ulang -> redistribusi
  -> utilisasi per arah -> WCLL dan metrik pendukung, dibaca bersama R_OD -> profil ketahanan).
- Gambar 3.1: spesifikasi penanda di BAB3.pdf hlm. 55 (sembilan tahap, atas ke bawah).
- Gambar 3.2: config/topo_A.yaml dan topo_B.yaml (posisi switch sama dengan figures/topologi_*.png).
- Gambar 3.3: spesifikasi penanda di BAB3.pdf hlm. 73 dan uraian Subbab 3.6.1.

Pemakaian: python3 gambar_bab2_bab3.py <folder keluaran>
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "mathtext.fontset": "stix"})

INK = "#222222"
GRAY = "#8a8a8a"
FILL = "#eef2f7"
ACCENT = "#1f5fa8"
FAIL = "#b03030"
DPI = 220


def box(ax, x, y, w, h, text, fill=FILL, edge=INK, lw=1.2, size=11, weight="normal", style="square,pad=0"):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle=style, fc=fill, ec=edge, lw=lw))
    ax.text(x, y, text, ha="center", va="center", fontsize=size, weight=weight, color=INK, wrap=True)


def arrow(ax, p, q, color=INK, lw=1.3, style="-|>", ls="-", rad=0.0, ms=12):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=ms, color=color, lw=lw, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=0))


def save(fig, name):
    fig.savefig(OUT / name, dpi=DPI, facecolor="white")
    plt.close(fig)


# ---------------------------------------------------------------- Gambar 2.1
def gambar_2_1():
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.6))
    pos = {"A": (0, 0), "P": (1.5, 0.9), "Q": (1.5, -0.9), "B": (3, 0)}
    links = [("A", "P"), ("P", "B"), ("A", "Q"), ("Q", "B")]
    for ax, gagal, judul in ((axes[0], None, "(a) Operasi normal (baseline, k = 0)"),
                             (axes[1], ("P", "B"), "(b) Tautan P–B gagal (k = 1)")):
        for a, b in links:
            (x1, y1), (x2, y2) = pos[a], pos[b]
            if (a, b) == gagal:
                ax.plot([x1, x2], [y1, y2], color=FAIL, lw=2, ls=(0, (4, 3)), zorder=1)
                ax.text((x1 + x2) / 2 + 0.05, (y1 + y2) / 2 + 0.05, "×", color=FAIL, fontsize=22,
                        ha="center", va="center", weight="bold", zorder=3)
            else:
                ax.plot([x1, x2], [y1, y2], color=GRAY, lw=2, zorder=1)
        jalur = ["A", "P", "B"] if gagal is None else ["A", "Q", "B"]
        for a, b in zip(jalur, jalur[1:]):
            (x1, y1), (x2, y2) = pos[a], pos[b]
            off = 0.16 if gagal is None else -0.16
            arrow(ax, (x1 + 0.18, y1 + off * (1 if b != "B" else 1)), (x2 - 0.18, y2 + off),
                  color=ACCENT, lw=2.6, ms=16)
        for n, (x, y) in pos.items():
            ax.add_patch(plt.Circle((x, y), 0.2, fc=FILL, ec=INK, lw=1.3, zorder=2))
            ax.text(x, y, n, ha="center", va="center", fontsize=13, weight="bold", zorder=3)
        if gagal is None:
            ax.text(1.5, -1.55, "Trafik A→B melalui jalur utama A–P–B", ha="center", fontsize=10.5)
        else:
            ax.text(1.5, -1.55, "Trafik A→B dialihkan ke jalur alternatif A–Q–B;\n"
                                "beban tautan A–Q dan Q–B bertambah", ha="center", fontsize=10.5)
        ax.set_title(judul, fontsize=11.5)
        ax.set_xlim(-0.5, 3.5)
        ax.set_ylim(-2.0, 1.4)
        ax.set_aspect("equal")
        ax.axis("off")
    fig.tight_layout()
    save(fig, "gambar_2_1_redistribusi.png")


# ---------------------------------------------------------------- Gambar 2.2
def gambar_2_2():
    fig, ax = plt.subplots(figsize=(8.2, 8.4))
    ax.set_xlim(0, 10.4)
    ax.set_ylim(0, 11)
    ax.axis("off")
    w, h = 6.0, 0.82
    x = 4.3
    ys = [10.2, 8.95, 7.7, 6.45, 5.2, 3.95]
    teks = [
        "Konfigurasi topologi (Topologi A / Topologi B)\ndan permintaan trafik antarpasangan OD",
        "Kegagalan k tautan (k = 0, 1, 2)\nmengubah graf jaringan",
        "Jalur terpendek dihitung ulang pada graf tersisa\ndan dipasang sebagai aturan penerusan",
        "Trafik terdistribusi ulang\nke tautan yang masih aktif",
        "Beban setiap tautan antar-switch\ndiukur sebagai utilisasi per arah",
        "WCLL (metrik utama)",
    ]
    for i, (y, t) in enumerate(zip(ys, teks)):
        box(ax, x, y, w, h, t, weight="bold" if i == 5 else "normal", fill="#dce7f5" if i == 5 else FILL)
        if i:
            arrow(ax, (x, ys[i - 1] - h / 2), (x, y + h / 2 + 0.02))
    yp = 2.45
    ax.text(0.25, 3.12, "Metrik pendukung", ha="left", va="center", fontsize=10, style="italic", color="#444444")
    for xx, t in ((1.6, "\u0394WCLL"), (4.3, "Jumlah pelanggaran\nambang (N$_\u03b8$)"),
                  (7.0, "Critical-link\nfrequency (CLF)")):
        box(ax, xx, yp, 2.4, 0.82, t, size=10.5)
        arrow(ax, (x, ys[-1] - h / 2), (xx, yp + 0.43), color=GRAY, lw=1.1)
    box(ax, 9.25, 3.95, 1.85, 1.25, "OD\nreachability\n(R$_{OD}$)", size=10, fill="#ffffff", edge=ACCENT, lw=1.4)
    arrow(ax, (8.3, 3.95), (x + w / 2 + 0.03, 3.95), color=ACCENT, lw=1.3, ls="--")
    arrow(ax, (9.25, 3.3), (8.25, yp), color=ACCENT, lw=1.3, ls="--", rad=-0.2)
    ax.text(9.25, 4.7, "dibaca bersama\nseluruh metrik beban", ha="center", va="bottom", fontsize=9, color=ACCENT)
    box(ax, x, 0.85, w, 0.75, "Profil ketahanan jaringan", weight="bold", fill="#dce7f5")
    arrow(ax, (x, yp - 0.42), (x, 1.24), color=INK)
    fig.tight_layout()
    save(fig, "gambar_2_2_kerangka_konseptual.png")


# ---------------------------------------------------------------- Gambar 3.1
def gambar_3_1():
    tahap = ["Studi literatur", "Perancangan model, variabel, dan skenario", "Pengembangan prototipe",
             "Implementasi lingkungan emulasi", "Uji pendahuluan", "Validasi implementasi dan pengukuran",
             "Eksperimen dan pengumpulan data", "Pengolahan data dan analisis WCLL serta sensitivitas",
             "Penulisan laporan"]
    fig, ax = plt.subplots(figsize=(6.6, 7.6))
    n = len(tahap)
    gap = 1.0
    ax.set_xlim(0, 10)
    ax.set_ylim(-0.6, n * gap - 0.2)
    ax.axis("off")
    w, h = 7.4, 0.62
    for i, t in enumerate(tahap):
        y = (n - 1 - i) * gap
        box(ax, 5.4, y, w, h, "", size=11.5)
        ax.add_patch(Rectangle((5.4 - w / 2, y - h / 2), 0.75, h, fc=INK, ec=INK))
        ax.text(5.4 - w / 2 + 0.375, y, str(i + 1), color="white", ha="center", va="center", fontsize=11.5,
                weight="bold")
        ax.text(5.4 + 0.375, y, t, ha="center", va="center", fontsize=11.5, color=INK)
        if i:
            arrow(ax, (5.4, y + gap - h / 2), (5.4, y + h / 2 + 0.01))
    fig.tight_layout()
    save(fig, "gambar_3_1_alur_penelitian.png")


# ---------------------------------------------------------------- Gambar 3.2
POS = {"s1": (-1, 1), "s2": (1, 1), "s3": (1, -1), "s4": (-1, -1),
       "s5": (2.6, 1), "s6": (2.6, -1), "s7": (-2.6, -1), "s8": (-2.6, 1)}
LINKS_A = [("s1", "s2"), ("s2", "s3"), ("s3", "s4"), ("s1", "s4"), ("s1", "s8"), ("s2", "s5"), ("s3", "s6"),
           ("s4", "s7")]
BRIDGES_A = {("s1", "s8"), ("s2", "s5"), ("s3", "s6"), ("s4", "s7")}
EXTRA_B = [("s5", "s6"), ("s7", "s8")]


def gambar_3_2():
    fig, axes = plt.subplots(2, 1, figsize=(8, 8.4))
    for ax, nama in zip(axes, "AB"):
        links = LINKS_A + (EXTRA_B if nama == "B" else [])
        for a, b in links:
            (x1, y1), (x2, y2) = POS[a], POS[b]
            if nama == "A" and (a, b) in BRIDGES_A:
                ax.plot([x1, x2], [y1, y2], color=FAIL, lw=2.2, ls=(0, (5, 3)), zorder=1)
            elif nama == "B" and (a, b) in EXTRA_B:
                ax.plot([x1, x2], [y1, y2], color=ACCENT, lw=3.6, zorder=1)
            else:
                ax.plot([x1, x2], [y1, y2], color=INK, lw=2.2, zorder=1)
        for s, (x, y) in POS.items():
            hy = y + 0.62 if y > 0 else y - 0.62
            ax.plot([x, x], [y, hy], color=GRAY, lw=1.1, zorder=0)
            ax.add_patch(Rectangle((x - 0.2, hy - 0.14), 0.4, 0.28, fc="white", ec=GRAY, lw=1, zorder=2))
            ax.text(x, hy, "h" + s[1:], ha="center", va="center", fontsize=9.5, color="#333333", zorder=3)
            ax.add_patch(plt.Circle((x, y), 0.27, fc=FILL, ec=INK, lw=1.3, zorder=2))
            ax.text(x, y, s, ha="center", va="center", fontsize=11.5, zorder=3)
        if nama == "A":
            judul = "(a) Topologi A: 8 switch, 8 tautan antar-switch, 4 bridge, λ(G) = 1"
        else:
            judul = "(b) Topologi B: 8 switch, 10 tautan antar-switch, 0 bridge, λ(G) = 2"
        ax.set_title(judul, fontsize=11.5)
        ax.set_xlim(-3.3, 3.3)
        ax.set_ylim(-1.95, 1.95)
        ax.set_aspect("equal")
        ax.axis("off")
    # legenda
    from matplotlib.lines import Line2D
    items = [Line2D([], [], color=INK, lw=2.2, label="Tautan antar-switch (C$_e$ = 50 Mbit/s)"),
             Line2D([], [], color=FAIL, lw=2.2, ls=(0, (5, 3)), label="Bridge pada Topologi A"),
             Line2D([], [], color=ACCENT, lw=3.6, label="Tautan tambahan Topologi B (s5–s6, s7–s8)"),
             Line2D([], [], color=GRAY, lw=1.1, label="Tautan host–switch (tanpa batas kapasitas)")]
    fig.legend(handles=items, loc="lower center", ncol=2, frameon=False, fontsize=10, handlelength=3.2)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    save(fig, "gambar_3_2_topologi_A_B.png")


# ---------------------------------------------------------------- Gambar 3.3
def gambar_3_3():
    fig, ax = plt.subplots(figsize=(9, 7.2))
    ax.set_xlim(0, 12.4)
    ax.set_ylim(0, 9.6)
    ax.axis("off")
    box(ax, 1.55, 6.3, 2.6, 2.5, "Masukan\n\nDefinisi topologi\nMatriks trafik\nDaftar skenario beku\nParameter run",
        size=10, fill="#ffffff")
    ax.add_patch(Rectangle((3.15, 0.25), 9.0, 9.1, fill=False, ec=GRAY, lw=1.1, ls=(0, (4, 3))))
    ax.text(12.05, 9.15, "VM mininet-lab (Ubuntu, QEMU/KVM) dikelola GNS3", ha="right", va="top", fontsize=9.5,
            color="#555555", style="italic")
    box(ax, 7.4, 8.15, 4.6, 0.7, "Experiment Runner", weight="bold", fill="#dce7f5")
    ax.text(9.85, 8.15, "memanggil modul sesuai\nlinimasa satu run", ha="left", va="center", fontsize=8.8,
            color="#555555", style="italic")
    arrow(ax, (2.85, 7.2), (5.1, 8.05))
    mods = ["Topology\nModule", "Failure Scenario\nModule", "Path/Forwarding\nModule", "Traffic\nModule",
            "Measurement\nModule"]
    xs = [4.2, 5.8, 7.4, 9.0, 10.6]
    ym = 6.25
    for xx, m in zip(xs, mods):
        pf = "Path" in m
        box(ax, xx, ym, 1.45, 1.0, m, size=9.5, fill="#dce7f5" if pf else FILL, edge=ACCENT if pf else INK,
            lw=1.6 if pf else 1.2)
        arrow(ax, (7.4, 7.8), (xx, ym + 0.52), color=GRAY, lw=1.0)
    ax.add_patch(FancyBboxPatch((3.5, 3.15), 7.8, 1.45, boxstyle="square,pad=0", fc="#f6f6f6", ec=INK, lw=1.2))
    ax.text(7.4, 4.25, "Mininet / Open vSwitch", ha="center", va="center", fontsize=11, weight="bold")
    ax.text(7.4, 3.65, "switch s1\u2013s8 (failMode secure, OpenFlow 1.3, tanpa controller),\nhost h1\u2013h8, tautan TCLink",
            ha="center", va="center", fontsize=8.8)
    lbl = ["membangun\ntopologi", "configLinkStatus\ndown/up", "add-flow\n(satu-satunya\npenulis aturan)",
           "iperf3 UDP\nper OD", "dump-ports\n(tx_bytes)"]
    for xx, l in zip(xs, lbl):
        pf = "add-flow" in l
        if "dump" in l:
            arrow(ax, (xx, 4.62), (xx, ym - 0.52), color=INK)
        else:
            arrow(ax, (xx, ym - 0.52), (xx, 4.62), color=ACCENT if pf else INK, lw=1.8 if pf else 1.3)
        ax.text(xx + 0.08, 5.2, l, ha="left", va="center", fontsize=7.8, color=ACCENT if pf else "#333333")
    # data mentah dicatat oleh Traffic dan Measurement Module
    ax.plot([11.33, 11.75, 11.75], [ym, ym, 2.05], color=INK, lw=1.3)
    arrow(ax, (11.75, 2.3), (11.75, 2.04))
    box(ax, 10.6, 1.55, 2.4, 0.95, "Data mentah\n(counter port, JSON iperf3)", size=9, fill="#ffffff")
    ax.text(11.62, 2.62, "dicatat per run", ha="right", va="center", fontsize=8, color="#333333")
    box(ax, 7.55, 1.55, 2.1, 0.95, "WCLL Analysis\nModule", size=9.5)
    box(ax, 4.75, 1.55, 2.1, 0.95, "Result Export\nModule", size=9.5)
    arrow(ax, (9.4, 1.55), (8.62, 1.55))
    arrow(ax, (6.5, 1.55), (5.82, 1.55))
    ax.text(4.75, 0.62, "berkas CSV dan log", ha="center", fontsize=9, style="italic", color="#333333")
    fig.tight_layout()
    save(fig, "gambar_3_3_arsitektur_prototipe.png")


if __name__ == "__main__":
    gambar_2_1()
    gambar_2_2()
    gambar_3_1()
    gambar_3_2()
    gambar_3_3()
    print("selesai:", sorted(p.name for p in OUT.glob("gambar_[23]_*.png")))
