#!/usr/bin/env python3
"""Menelusuri satu hasil dari data mentah sampai tabel Bab IV (hanya membaca, tidak menulis berkas apa pun).

Pemakaian:  python3 tools/telusur_data.py A-k1-01 tinggi  [folder repositori]

Setiap langkah dihitung ulang di sini dengan rumus Bab III secara langsung (tanpa memanggil analysis.py),
lalu dibandingkan dengan isi data/processed yang dibuat analysis.py saat eksperimen.
"""
import json
import statistics
import sys
from pathlib import Path

import pandas as pd
import yaml

sid = sys.argv[1] if len(sys.argv) > 1 else "A-k1-01"
level = sys.argv[2] if len(sys.argv) > 2 else "tinggi"
REPO = Path(sys.argv[3] if len(sys.argv) > 3 else Path(__file__).resolve().parent.parent).resolve()
RAW, PROC = REPO / "data/raw", REPO / "data/processed"
TOL = yaml.safe_load((REPO / "config/params.yaml").read_text())["toleransi_seri_pct"]


def cocok(a, b):
    return "SAMA" if abs(float(a) - float(b)) < 1e-9 else f"BERBEDA ({a} vs {b})"


def judul(teks):
    print(f"\n{'=' * 100}\n{teks}\n{'=' * 100}")


meta = pd.read_csv(RAW / "run_metadata.csv", dtype={"catatan": str}).fillna({"catatan": ""})
if sid not in set(meta["scenario_id"]):
    raise SystemExit(f"{sid} tidak ada; contoh: A-k0, A-k1-01, B-k2-03")
topo = meta.loc[meta["scenario_id"] == sid, "topologi"].iloc[0]
k = int(meta.loc[meta["scenario_id"] == sid, "k"].iloc[0])
cap_bps = {t: yaml.safe_load((REPO / f"config/topo_{t}.yaml").read_text())["capacity_mbps"] * 1e6 for t in "AB"}
counters = pd.read_csv(RAW / "link_counter_raw.csv")

# ---------------------------------------------------------------------------------------------------------------
judul("0) Peta berkas: dari mana data berasal dan program apa yang mengolahnya")
print("DATA MENTAH (ditulis wcll/runner.py:run_one saat run, tidak pernah diubah sesudahnya)")
for f, isi in [("run_metadata.csv", "satu baris per run: skenario, taraf, repetisi, waktu, commit kode, catatan"),
               ("link_counter_raw.csv", "counter tx_bytes/rx_bytes kedua ujung tiap tautan, tiap 1 s (61 sampel)"),
               ("traffic_endpoints.csv", "laju diminta dan diterima iperf3 per pasangan OD"),
               ]:
    n = sum(1 for _ in open(RAW / f)) - 1
    print(f"  data/raw/{f:<24s}{n:>8d} baris  {isi}")
print(f"  data/raw/paths/          {len(list((RAW / 'paths').glob('*.json'))):>8d} berkas jalur terpasang dan OD terputus per run")
print("\nDATA OLAHAN (python3 cli.py analyze -> wcll/analysis.py:analyze, lalu wcll/report.py:build)")
for f, fungsi in [("link_utilization.csv", "utilization_from_counters  (selisih tx_bytes -> utilisasi per arah)"),
                  ("wcll_summary.csv", "run_summary                 (WCLL per run = maks antartautan)"),
                  ("reachability.csv", "reachability_rows           (R_OD dari paths/*.json)"),
                  ("agregat_failure_instance.csv", "instance_table              (median 5 repetisi, CoV, dWCLL)"),
                  ("agregat_base_condition.csv", "base_condition_table        (maks antar-instance)"),
                  ("agregat_topologi.csv", "topology_table              (maks antar-base condition)"),
                  ("u_maks.csv, clf.csv, n_theta.csv", "u_maks_table, clf_table, n_theta_table"),
                  ("tabel_rq2/rq3/rq4_*.csv", "report.build (menyusun ulang tabel Bab IV, tanpa rumus baru)")]:
    print(f"  data/processed/{f:<34s}<- {fungsi}")

# ---------------------------------------------------------------------------------------------------------------
judul(f"1) Asal data: run untuk {sid}, Topologi {topo}, k = {k}, taraf {level}  (data/raw/run_metadata.csv)")
runs = meta[(meta["scenario_id"] == sid) & (meta["tingkat_trafik"] == level)]
print(runs[["run_id", "timestamp_mulai", "timestamp_selesai", "commit_kode", "warmup_s", "durasi_ukur_s",
            "catatan"]].to_string(index=False))
print(f"   Log tiap run: logs/logs_eksperimen.tar.gz -> <run_id>/ (linimasa.json, flows.txt, port_map.json, iperf3)")


def utilisasi_run(run_id, cap):
    """Rumus Bab III langsung dari counter: 8 x selisih tx_bytes / selang waktu / C_e, per arah; tautan = maks dua arah."""
    rows = {}
    part = counters[counters["run_id"] == run_id].sort_values("timestamp")
    for link, g in part.groupby("link_id"):
        a, b = g.iloc[0], g.iloc[-1]
        dt = b["timestamp"] - a["timestamp"]
        ua = 8 * (b["tx_bytes_a"] - a["tx_bytes_a"]) / dt / cap * 100
        ub = 8 * (b["tx_bytes_b"] - a["tx_bytes_b"]) / dt / cap * 100
        rows[link] = (ua, ub, max(ua, ub), a, b, dt, len(g))
    return rows


def r_od(run_id):
    info = json.loads((RAW / "paths" / f"{run_id}.json").read_text())
    return (len(info["od"]) - len(info["unreachable"])) / len(info["od"]) * 100, info["unreachable"]


# ---------------------------------------------------------------------------------------------------------------
r1 = runs["run_id"].iloc[0]
u1 = utilisasi_run(r1, cap_bps[topo])
wl = max(u1, key=lambda x: u1[x][2])
ua, ub, ul, a, b, dt, n = u1[wl]
judul(f"2) Data mentah: counter tautan {wl} pada {r1}  (data/raw/link_counter_raw.csv)")
print(f"   {n} sampel untuk tautan ini (awal jendela, tiap 1 s, akhir jendela). Sampel pertama dan terakhir:")
print(f"   {'':8s}{'timestamp':>20s}{'tx_bytes_a (' + a['endpoint_a'] + ')':>24s}{'tx_bytes_b (' + a['endpoint_b'] + ')':>24s}")
print(f"   {'pertama':8s}{a['timestamp']:>20.6f}{int(a['tx_bytes_a']):>24d}{int(a['tx_bytes_b']):>24d}")
print(f"   {'terakhir':8s}{b['timestamp']:>20.6f}{int(b['tx_bytes_a']):>24d}{int(b['tx_bytes_b']):>24d}")

judul("3) Hitung tangan utilisasi tautan itu (Persamaan 3.1 dan 3.2, subbab 3.7.3) dan bandingkan dengan data/processed/link_utilization.csv")
lu = pd.read_csv(PROC / "link_utilization.csv")
lur = lu[(lu["run_id"] == r1) & (lu["link_id"] == wl)].set_index("arah")
for side, src, dst, u in (("a", a["endpoint_a"], a["endpoint_b"], ua), ("b", a["endpoint_b"], a["endpoint_a"], ub)):
    d = int(b[f"tx_bytes_{side}"] - a[f"tx_bytes_{side}"])
    print(f"   arah {src}->{dst}: 8 x {d} B / {dt:.6f} s / {cap_bps[topo] / 1e6:.0f} Mbit/s = {u:.4f}%"
          f"   processed {lur.loc[f'{src}->{dst}', 'utilisasi_pct']:.4f}%  {cocok(u, lur.loc[f'{src}->{dst}', 'utilisasi_pct'])}")
print(f"   utilisasi tautan = maks dua arah = {ul:.4f}%   processed {lur['utilisasi_link_pct'].iloc[0]:.4f}%  "
      f"{cocok(ul, lur['utilisasi_link_pct'].iloc[0])}")

judul(f"4) WCLL per run = utilisasi tertinggi antartautan (Persamaan 3.3; {r1}); bandingkan dengan wcll_summary.csv")
for link in sorted(u1, key=lambda x: -u1[x][2]):
    print(f"   {link:7s} {u1[link][2]:9.4f}%" + ("   <- tertinggi" if link == wl else ""))
ws = pd.read_csv(PROC / "wcll_summary.csv").set_index("run_id")
top = sorted(l for l in u1 if u1[l][2] >= ul - TOL)
print(f"   WCLL run = {ul:.4f}% pada {';'.join(top)}   processed {ws.loc[r1, 'wcll_pct']:.4f}% pada "
      f"{ws.loc[r1, 'link_wcll']}  {cocok(ul, ws.loc[r1, 'wcll_pct'])}")


def instance(scenario):
    rs = meta[(meta["scenario_id"] == scenario) & (meta["tingkat_trafik"] == level)]["run_id"]
    w = [max(v[2] for v in utilisasi_run(r, cap_bps[topo]).values()) for r in rs]
    ro = [r_od(r)[0] for r in rs]
    return list(rs), w, statistics.median(w), statistics.median(ro)


judul(f"5) Median antarrepetisi untuk {sid} (Persamaan 3.4) dan R_OD; bandingkan dengan agregat_failure_instance.csv")
rs, w, med, ro = instance(sid)
for r, v in zip(rs, w):
    print(f"   {r:28s} WCLL {v:9.4f}%   (wcll_summary {ws.loc[r, 'wcll_pct']:.4f}%  {cocok(v, ws.loc[r, 'wcll_pct'])})")
cov = statistics.stdev(w) / statistics.mean(w) * 100
inst = pd.read_csv(PROC / "agregat_failure_instance.csv")
ir = inst[(inst["scenario_id"] == sid) & (inst["tingkat_trafik"] == level)].iloc[0]
lost = r_od(rs[0])[1]
print(f"   median = {med:.4f}%   processed {ir['wcll_pct']:.4f}%  {cocok(med, ir['wcll_pct'])}")
print(f"   CoV = simpangan baku / rerata = {cov:.4f}%   processed {ir['cov_pct']:.4f}%  {cocok(cov, ir['cov_pct'])}")
print(f"   R_OD = {ro:.1f}% (OD terputus: {', '.join(lost) if lost else 'tidak ada'}; dari data/raw/paths)"
      f"   processed {ir['r_od_pct']:.1f}%  {cocok(ro, ir['r_od_pct'])}")

# ---------------------------------------------------------------------------------------------------------------
judul(f"6) Base condition Topologi {topo}, k = {k}, taraf {level} = maks antar-instance (Persamaan 3.5)")
ids = sorted(meta[(meta["topologi"] == topo) & (meta["k"] == k)]["scenario_id"].unique())
base_id = f"{topo}-k0"
_, _, base_med, _ = instance(base_id)
hasil = {}
for s in ids:
    _, _, m, r = instance(s)
    hasil[s] = (m, r)
    p = inst[(inst["scenario_id"] == s) & (inst["tingkat_trafik"] == level)].iloc[0]
    print(f"   {s:9s} WCLL median {m:9.4f}%  R_OD {r:5.1f}%   processed {p['wcll_pct']:9.4f}%  {cocok(m, p['wcll_pct'])}")
best = max(hasil, key=lambda s: hasil[s][0])
bc = pd.read_csv(PROC / "agregat_base_condition.csv")
br = bc[(bc["topologi"] == topo) & (bc["k"] == k) & (bc["tingkat_trafik"] == level)].iloc[0]
print(f"   maks = {hasil[best][0]:.4f}% ({best}, R_OD {hasil[best][1]:.1f}%); R_OD minimum antar-instance "
      f"{min(r for _, r in hasil.values()):.1f}%")
print(f"   dWCLL = {hasil[best][0]:.4f} - baseline {base_id} {base_med:.4f} = {hasil[best][0] - base_med:.4f} poin")
print(f"   processed agregat_base_condition.csv: WCLL {br['wcll_pct']:.4f}% ({br['scenario_wcll']}), "
      f"R_OD {br['r_od_scenario_wcll_pct']:.1f}%, R_OD min {br['r_od_min_pct']:.1f}%, dWCLL {br['delta_wcll_pct']:.4f}"
      f"  {cocok(hasil[best][0], br['wcll_pct'])}")
seri = sorted(s for s in hasil if hasil[s][0] >= hasil[best][0] - TOL)
rq2 = pd.read_csv(PROC / "tabel_rq2_base_condition.csv")
qr = rq2[(rq2["topologi"] == topo) & (rq2["k"] == k) & (rq2["tingkat_trafik"] == level)].iloc[0]
print(f"   instance seri (dalam {TOL} poin dari maks): {';'.join(seri)}   processed tabel_rq2_base_condition.csv: "
      f"{qr['scenario_wcll_seri']}  {'SAMA' if ';'.join(seri) == qr['scenario_wcll_seri'] else 'BERBEDA'}")
print(f"   Di skripsi: Tabel {'4.15 (hal. 109)' if topo == 'A' else '4.16 (hal. 110)'}, baris k = {k}, taraf {level}: "
      f"WCLL {round(qr['wcll_pct'], 3):g}%, instance {qr['scenario_wcll_seri']}, R_OD {qr['r_od_scenario_wcll_pct']} "
      f"(min {qr['r_od_min_pct']:g}; rerata {qr['r_od_rerata_pct']:g}) {qr['penanda'] if isinstance(qr['penanda'], str) else ''}")

judul(f"7) WCLL topologi = maks antar-base condition (Persamaan 3.6); agregat_topologi.csv")
tb = pd.read_csv(PROC / "agregat_topologi.csv")
for t in "AB":
    sub = bc[bc["topologi"] == t]
    m = sub.loc[sub["wcll_pct"].idxmax()]
    tr = tb[tb["topologi"] == t].iloc[0]
    print(f"   Topologi {t}: maks dari {len(sub)} base condition = {m['wcll_pct']:.4f}% (k = {m['k']}, {m['tingkat_trafik']}, "
          f"{m['scenario_wcll']})   processed {tr['wcll_t_pct']:.4f}%  {cocok(m['wcll_pct'], tr['wcll_t_pct'])}")
print("\nSeluruh 22 berkas data/processed dihitung ulang sekaligus dengan: python3 tools/periksa_ulang.py\n")
