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
    """(a) normal, (b) satu tautan gagal dengan jalur alternatif, (c) dua tautan gagal tanpa jalur alternatif."""
    fig, axes = plt.subplots(1, 3, figsize=(12.6, 3.9))
    pos = {"A": (0, 0), "P": (1.5, 0.9), "Q": (1.5, -0.9), "B": (3, 0)}
    links = [("A", "P"), ("P", "B"), ("A", "Q"), ("Q", "B")]
    cases = ((axes[0], (), ["A", "P", "B"], "(a) Operasi normal (k = 0)",
              "Trafik A→B melalui jalur utama A–P–B"),
             (axes[1], (("P", "B"),), ["A", "Q", "B"], "(b) Tautan P–B gagal (k = 1)",
              "Ada jalur alternatif: trafik dialihkan ke A–Q–B;\nbeban A–Q dan Q–B bertambah"),
             (axes[2], (("P", "B"), ("Q", "B")), None, "(c) P–B dan Q–B gagal (k = 2)",
              "Tidak ada jalur alternatif: pasangan A→B terputus,\nR$_{OD}$ turun dan beban A→B hilang dari semua tautan"))
    for ax, gagal, jalur, judul, catatan in cases:
        for a, b in links:
            (x1, y1), (x2, y2) = pos[a], pos[b]
            if (a, b) in gagal:
                ax.plot([x1, x2], [y1, y2], color=FAIL, lw=2, ls=(0, (4, 3)), zorder=1)
                ax.text((x1 + x2) / 2 + 0.05, (y1 + y2) / 2 + 0.05, "×", color=FAIL, fontsize=22,
                        ha="center", va="center", weight="bold", zorder=3)
            else:
                ax.plot([x1, x2], [y1, y2], color=GRAY, lw=2, zorder=1)
        if jalur:
            off = 0.16 if jalur[1] == "P" else -0.16
            for a, b in zip(jalur, jalur[1:]):
                (x1, y1), (x2, y2) = pos[a], pos[b]
                arrow(ax, (x1 + 0.18, y1 + off), (x2 - 0.18, y2 + off), color=ACCENT, lw=2.6, ms=16)
        else:
            ax.text(1.5, 0, "A→B\nterputus", ha="center", va="center", fontsize=11.5, color=FAIL, weight="bold")
        for n, (x, y) in pos.items():
            ax.add_patch(plt.Circle((x, y), 0.2, fc=FILL, ec=INK, lw=1.3, zorder=2))
            ax.text(x, y, n, ha="center", va="center", fontsize=13, weight="bold", zorder=3)
        ax.text(1.5, -1.6, catatan, ha="center", fontsize=10)
        ax.set_title(judul, fontsize=11.5)
        ax.set_xlim(-0.5, 3.5)
        ax.set_ylim(-2.1, 1.4)
        ax.set_aspect("equal")
        ax.axis("off")
    fig.tight_layout()
    save(fig, "gambar_2_1_redistribusi.png")


# ---------------------------------------------------------------- Gambar 2.2
def gambar_2_2():
    """Kerangka konseptual dengan jenis variabel yang sama dengan rancangan eksperimen Bab III."""
    fig, ax = plt.subplots(figsize=(10.4, 7.6))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 9.6)
    ax.axis("off")
    # kolom kiri: variabel bebas
    box(ax, 1.75, 6.2, 3.1, 2.6, "VARIABEL BEBAS\n(diubah di dalam satu topologi)\n\n• Jumlah tautan gagal k = 0, 1, 2\n"
        "• Taraf trafik: rendah, sedang,\n  tinggi\n\nFaktor skenario: identitas\ntautan gagal F$_s$", size=9.3,
        fill="#e8f0fb", edge=ACCENT, lw=1.4)
    # atas: faktor pembanding dan perancu
    box(ax, 6.5, 8.75, 5.8, 1.15, "FAKTOR PEMBANDING: Topologi A vs Topologi B\nperancu yang ikut berbeda: jumlah tautan (8 vs 10), "
        "kapasitas\nnominal agregat (8×C$_e$ vs 10×C$_e$), multiplisitas jalur (1,25 vs 2,00)", size=9, fill="#fff4e8",
        edge="#c8591b", lw=1.4)
    # proses
    chain = ["Graf aktif G − F$_s$", "Jalur terpendek berbobot 1\n(aturan pemecah seri tetap)",
             "Redistribusi trafik ke\ntautan yang masih aktif", "Utilisasi per arah dari\npenghitung tx_bytes OVS"]
    ys = [7.0, 5.85, 4.7, 3.55]
    for i, (y, t) in enumerate(zip(ys, chain)):
        box(ax, 6.5, y, 3.6, 0.8, t, size=9.5)
        if i:
            arrow(ax, (6.5, ys[i - 1] - 0.4), (6.5, y + 0.42))
    arrow(ax, (3.32, 6.6), (4.68, 7.0))
    arrow(ax, (3.32, 5.6), (4.68, 4.7), color=GRAY)
    ax.text(3.95, 5.0, "laju per OD", fontsize=8, color="#555555", rotation=-33)
    arrow(ax, (6.5, 8.16), (6.5, 7.42), color="#c8591b", ls="--")
    # kolom kanan: variabel terikat
    box(ax, 11.25, 5.3, 3.1, 3.5, "VARIABEL TERIKAT\n\nUtama: WCLL\n(maksimum spasial antartautan,\nrerata jendela ukur)\n\n"
        "Pendamping wajib: R$_{OD}$\n(analitis dari graf)\n\nPendukung: ΔWCLL, U$_{maks}$,\nN$_θ$, CLF", size=9.3,
        fill="#e9f5ee", edge="#1b8a5a", lw=1.4)
    arrow(ax, (8.32, 3.55), (9.68, 4.6))
    arrow(ax, (8.32, 7.0), (9.68, 6.6), color=GRAY, ls="--")
    ax.text(8.6, 7.25, "OD tanpa jalur → R$_{OD}$", fontsize=8, color="#555555")
    # bawah: variabel kontrol
    box(ax, 6.5, 1.75, 11.4, 1.35, "VARIABEL KONTROL (sama pada kedua topologi)\nC$_e$ = 50 Mbit/s per tautan antar-switch • 8 pasangan OD "
        "dan laju yang sama • UDP laju tetap • penerusan statis tanpa controller\n• warm-up, jendela ukur, interval sampling, "
        "jumlah pengulangan • kisi θ • perangkat dan versi perangkat lunak", size=9, fill="#f3f3f3", edge=GRAY, lw=1.2)
    arrow(ax, (6.5, 2.45), (6.5, 3.13), color=GRAY, ls="--")
    box(ax, 11.25, 2.95, 3.1, 0.75, "Profil ketahanan terbatas pada\nruang skenario yang diuji", size=8.8, fill="#ffffff",
        edge="#1b8a5a")
    arrow(ax, (11.25, 3.53), (11.25, 3.35), color="#1b8a5a")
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
    # Loop perbaikan: validasi (tahap 6) tidak lulus -> kembali ke pengembangan prototipe (tahap 3)
    y6, y3 = (n - 6) * gap, (n - 3) * gap
    ax.plot([5.4 + w / 2, 9.75, 9.75], [y6, y6, y3], color=FAIL, lw=1.4)
    arrow(ax, (9.75, y3), (5.4 + w / 2 + 0.02, y3), color=FAIL, lw=1.4)
    ax.text(9.85, (y6 + y3) / 2, "butir validasi\ntidak lulus:\nperbaiki dan\nulangi", ha="left", va="center",
            fontsize=9, color=FAIL)
    ax.text(5.4 + 0.2, y6 - 0.5, "lulus", ha="left", va="center", fontsize=9, color="#1b8a5a")
    # uji pendahuluan (tahap 5) gagal memenuhi kriteria -> ulangi dengan kandidat lain
    y5 = (n - 5) * gap
    ax.annotate("", xy=(5.4 - w / 2 - 0.05, y5 + 0.18), xytext=(5.4 - w / 2 - 0.05, y5 - 0.18),
                arrowprops=dict(arrowstyle="-|>", color=FAIL, lw=1.2, connectionstyle="arc3,rad=-1.6"))
    ax.text(5.4 - w / 2 - 0.55, y5, "kriteria\nbelum\nterpenuhi", ha="right", va="center", fontsize=8, color=FAIL)
    ax.set_xlim(-0.6, 11.6)
    fig.set_size_inches(7.8, 7.6)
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
        degree = {n: sum(n in l for l in links) for n in POS}
        for n, (x, y) in POS.items():
            ax.text(x + 0.3, y + (0.3 if y < 0 else -0.33), f"d={degree[n]}", fontsize=8.5, color=ACCENT)
        if nama == "A":
            judul = ("(a) Topologi A: |E| = 8, 4 sisi jembatan, λ(G) = 1, derajat 1–3 (rerata 2,0),\n"
                     "jalur saling lepas per OD: 1 (OD-1 s.d. OD-6), 2 (OD-7, OD-8)")
        else:
            judul = ("(b) Topologi B: |E| = 10, 0 sisi jembatan, λ(G) = 2, derajat 2–3 (rerata 2,5),\n"
                     "jalur saling lepas per OD: 2 untuk semua OD; s5–s6 dan s7–s8 menaikkan derajat s5–s8 dari 1 ke 2")
        ax.set_title(judul, fontsize=10.5)
        ax.set_xlim(-3.3, 3.3)
        ax.set_ylim(-1.95, 1.95)
        ax.set_aspect("equal")
        ax.axis("off")
    # legenda
    from matplotlib.lines import Line2D
    items = [Line2D([], [], color=INK, lw=2.2, label="Tautan antar-switch (C$_e$ = 50 Mbit/s)"),
             Line2D([], [], color=FAIL, lw=2.2, ls=(0, (5, 3)), label="Sisi jembatan (bridge edge) Topologi A"),
             Line2D([], [], color=ACCENT, lw=3.6, label="Tautan tambahan Topologi B (s5–s6, s7–s8)"),
             Line2D([], [], color=GRAY, lw=1.1, label="Tautan host–switch (tanpa batas kapasitas)")]
    fig.legend(handles=items, loc="lower center", ncol=2, frameon=False, fontsize=10, handlelength=3.2)
    fig.tight_layout(rect=(0, 0.07, 1, 1))
    save(fig, "gambar_3_2_topologi_A_B.png")


# ---------------------------------------------------------------- Gambar 3.3
def gambar_3_3():
    """Arsitektur prototipe. Biru: kode yang dikembangkan penulis (paket wcll, Python). Abu-abu: perangkat lunak
    pihak ketiga. Semua komponen berjalan di dalam VM mininet-lab; GNS3 hanya mengelola VM tersebut."""
    OWN, OWN_EDGE, THIRD, THIRD_EDGE = "#dce7f5", INK, "#e9e9e9", GRAY
    fig, ax = plt.subplots(figsize=(9.6, 8.4))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 11)
    ax.axis("off")
    ax.add_patch(Rectangle((0.2, 0.9), 12.6, 9.9, fill=False, ec=GRAY, lw=1.1, ls=(0, (4, 3))))
    ax.text(12.7, 10.62, "VM mininet-lab (Ubuntu 22.04, QEMU/KVM), dikelola GNS3 3.1", ha="right", va="top",
            fontsize=9.5, color="#555555", style="italic")
    box(ax, 1.75, 9.15, 2.7, 1.45, "Masukan (YAML/CSV)\ntopologi, matriks trafik,\ndaftar skenario,\nparameter run",
        size=9, fill="#ffffff")
    box(ax, 7.6, 9.45, 4.8, 0.7, "Experiment Runner (runner.py, cli.py)", weight="bold", fill=OWN, size=10)
    arrow(ax, (3.1, 9.3), (5.18, 9.42))
    mods = [("Topology\nModule", 3.75), ("Failure Scenario\nModule", 5.55), ("Path/Forwarding\nModule", 7.35),
            ("Measurement\nModule", 9.15), ("Traffic\nModule", 11.15)]
    ym = 7.75
    for m, xx in mods:
        pf = "Path" in m
        box(ax, xx, ym, 1.65, 1.0, m, size=9, fill=OWN, edge=ACCENT if pf else OWN_EDGE, lw=1.8 if pf else 1.2)
        arrow(ax, (7.6, 9.1), (xx, ym + 0.52), color=GRAY, lw=0.9)
    box(ax, 1.55, 7.75, 1.9, 1.0, "NetworkX 2.4\n(graf, jalur\nterpendek)", size=8.6, fill=THIRD, edge=THIRD_EDGE)
    arrow(ax, (2.5, 7.75), (2.92, 7.75), color=GRAY, lw=1.0, ls=":")
    ax.text(1.55, 7.05, "dipakai Topology dan\nPath/Forwarding Module", ha="center", va="top", fontsize=7.6, color="#555555")
    ax.add_patch(Rectangle((2.7, 4.55), 7.4, 1.35, fc=THIRD, ec=INK, lw=1.2))
    ax.text(6.35, 5.5, "Mininet 2.3.0 / Open vSwitch 2.17.12", ha="center", va="center", fontsize=10.5, weight="bold")
    ax.text(6.35, 4.95, "switch s1–s8 (failMode secure, OpenFlow 1.3, tanpa controller),\nhost h1–h8, tautan TCLink",
            ha="center", va="center", fontsize=8.6)
    box(ax, 11.4, 5.22, 2.2, 1.35, "iperf3 3.9\n(berjalan di\nhost h1–h8)", size=8.6, fill=THIRD, edge=THIRD_EDGE)
    ax.add_patch(Rectangle((2.7, 3.55), 9.8, 0.75, fc=THIRD, ec=THIRD_EDGE, lw=1.0))
    ax.text(7.6, 3.92, "Kernel Linux 5.15: network namespace, veth, tc HTB (pembentuk kapasitas C$_e$)", ha="center",
            va="center", fontsize=8.8)
    labels = ["membangun\ntopologi", "configLinkStatus\ndown/up", "add-flow\n(satu-satunya\npenulis aturan)",
              "dump-ports\n(tx_bytes)", "menjalankan\niperf3 per OD"]
    for (m, xx), label in zip(mods, labels):
        pf = "add-flow" in label
        if "dump" in label:
            arrow(ax, (xx, 5.92), (xx, ym - 0.52), color=INK)
        elif "iperf3" in label:
            arrow(ax, (xx, ym - 0.52), (xx, 5.92), color=INK)
        else:
            arrow(ax, (xx, ym - 0.52), (xx, 5.92), color=ACCENT if pf else INK, lw=1.8 if pf else 1.3)
        ax.text(xx + 0.08, 6.6, label, ha="left", va="center", fontsize=7.4, color=ACCENT if pf else "#333333")
    box(ax, 11.0, 2.2, 2.6, 0.95, "Data mentah\n(penghitung port,\nJSON iperf3)", size=8.6, fill="#ffffff")
    ax.plot([10.0, 12.6, 12.6], [9.45, 9.45, 2.2], color=INK, lw=1.2)
    arrow(ax, (12.6, 2.2), (12.32, 2.2))
    ax.text(12.5, 2.95, "Runner menulis\ndata per run", ha="right", va="center", fontsize=7.6, color="#333333")
    box(ax, 7.6, 2.2, 2.4, 0.95, "WCLL Analysis Module\n(analysis.py, report.py)", size=8.4, fill=OWN)
    box(ax, 4.2, 2.2, 2.4, 0.95, "Result Export Module\n(export.py)", size=8.4, fill=OWN)
    arrow(ax, (9.7, 2.2), (8.82, 2.2))
    arrow(ax, (6.38, 2.2), (5.42, 2.2))
    ax.text(4.2, 1.45, "berkas CSV dan log", ha="center", fontsize=8.6, style="italic", color="#333333")
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(fc=OWN, ec=INK, label="Dikembangkan penulis (paket wcll, Python)"),
                       Patch(fc=OWN, ec=ACCENT, lw=1.8, label="Satu-satunya modul yang mengubah aturan OVS"),
                       Patch(fc=THIRD, ec=THIRD_EDGE, label="Perangkat lunak pihak ketiga")],
              loc="lower center", bbox_to_anchor=(0.5, -0.02), ncol=3, fontsize=8, frameon=False)
    fig.tight_layout()
    save(fig, "gambar_3_3_arsitektur_prototipe.png")


if __name__ == "__main__":
    gambar_2_1()
    gambar_2_2()
    gambar_3_1()
    gambar_3_2()
    gambar_3_3()
    print("selesai:", sorted(p.name for p in OUT.glob("gambar_[23]_*.png")))
