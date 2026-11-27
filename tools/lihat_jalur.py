#!/usr/bin/env python3
"""Demo tanpa VM untuk satu failure instance (hanya membaca, tidak menulis berkas apa pun).

Pemakaian:  python3 tools/lihat_jalur.py A-k1-01   (aturan OpenFlow diperiksa bila log sudah diekstrak)

1. Path/Forwarding Module (wcll/forwarding.py) menghitung ulang jalur sebelum dan sesudah kegagalan.
2. Jalur itu dicocokkan dengan jalur yang tercatat saat run (data/raw/paths/<run_id>.json).
3. Aturan OpenFlow dihitung ulang dari jalur + peta port run, lalu dicocokkan dengan dump-flows run (flows.txt).
4. Hasil terukur instance itu ditampilkan dari data/processed (median 5 repetisi).
"""
import json
import sys
from pathlib import Path

import pandas as pd

sid = sys.argv[1] if len(sys.argv) > 1 else "A-k1-01"
REPO = Path(sys.argv[2] if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent).resolve()
LOGS = Path(sys.argv[3]) if len(sys.argv) > 3 else REPO / "logs"  # tar xzf logs/logs_eksperimen.tar.gz
sys.path.insert(0, str(REPO))
from wcll import failure, forwarding, runner, traffic  # noqa: E402

cfg = runner.load_config(REPO / "config")
scen = {s["scenario_id"]: s for s in runner.load_scenarios(cfg)}
if sid not in scen:
    raise SystemExit(f"{sid} tidak ada di failure_scenarios.csv; contoh: A-k1-01, A-k1-02, B-k2-01")
s = scen[sid]
td = cfg.topo(s["topologi"])
gagal = failure.parse_failed_links(s["tautan_gagal"])
ods = cfg.od_pairs

print(f"\n=== {sid}: Topologi {s['topologi']}, k = {s['k']}, tautan gagal = {s['tautan_gagal']} "
      f"({s['kelas_pemilihan']}; {s['alasan']})")

awal, _ = forwarding.compute_paths(td, [], ods)
akhir, putus = forwarding.compute_paths(td, gagal, ods)
print("\n1) Jalur terpendek berbobot 1 (NetworkX), sebelum dan sesudah kegagalan")
rows = []
for od in ods:
    a = "-".join(awal[od["id"]])
    b = "-".join(akhir[od["id"]]) if od["id"] in akhir else "TERPUTUS"
    rows.append({"OD": od["id"], "asal->tujuan": f"{od['src']}->{od['dst']}", "baseline": a, "setelah gagal": b,
                 "": "" if a == b else ("<- terputus" if b == "TERPUTUS" else "<- pindah")})
print(pd.DataFrame(rows).to_string(index=False))
r_od = (len(ods) - len(putus)) / len(ods) * 100
print(f"   R_OD = {len(ods) - len(putus)}/{len(ods)} = {r_od:.1f}%")

beban = traffic.demanded_load(akhir, {o: 1 for o in akhir})
if beban:
    n = max(beban.values())
    arah = sorted(f"{x}->{y}" for (x, y), v in beban.items() if v == n)
    print(f"   Aliran terbanyak pada satu arah = {int(n)} ({', '.join(arah)}); pada taraf tinggi "
          f"{int(n)} x 9,375 Mbit/s x 1,029 (header) / 50 Mbit/s = {n * 9.375 * 1.029 / 50 * 100:.2f}%")

run_id = f"{sid}_tinggi_r01"
print(f"\n2) Dicocokkan dengan jalur yang tercatat saat run ({run_id})")
rec = json.loads((REPO / "data/raw/paths" / f"{run_id}.json").read_text())
sama = rec["paths"] == akhir and sorted(rec["unreachable"]) == sorted(putus)
print(f"   data/raw/paths/{run_id}.json: {'SAMA' if sama else 'BERBEDA'}")

log = LOGS / run_id
if (log / "port_map.json").exists():
    ports = json.loads((log / "port_map.json").read_text())
    hitung = set(forwarding.build_flows(td, ports, ods, akhir))
    teks = (log / "flows.txt").read_text()
    terpasang = set()
    for blok in teks.split("== ")[1:]:
        sw, isi = blok.split("\n", 1)
        terpasang |= forwarding.parse_dump_flows(sw.strip(), isi)
    print(f"\n3) Aturan OpenFlow: dihitung ulang {len(hitung)}, terbaca dump-flows saat run {len(terpasang)} -> "
          f"{'SAMA' if hitung == terpasang else 'BERBEDA'}")
    contoh = sorted(f for f in terpasang if f[0] == "s1")[:4]
    for sw, inp, src, dst, out in contoh:
        print(f"   {sw}: priority=100,ip,in_port={inp},nw_src={src},nw_dst={dst} actions=output:{out}")
else:
    print(f"\n3) Log {log} tidak ditemukan; ekstrak logs/logs_eksperimen.tar.gz untuk memeriksa aturan.")

print("\n4) Hasil terukur instance ini (median 5 repetisi, jendela 60 s; data/processed)")
inst = pd.read_csv(REPO / "data/processed/agregat_failure_instance.csv")
summ = pd.read_csv(REPO / "data/processed/wcll_summary.csv")
part = inst[inst["scenario_id"] == sid].copy()
part["tautan_wcll"] = [";".join(sorted(set(";".join(summ[(summ.scenario_id == sid) & (summ.tingkat_trafik == t)]
                                                 ["link_wcll"]).split(";")))) for t in part["tingkat_trafik"]]
part["urut"] = part["tingkat_trafik"].map({"rendah": 0, "sedang": 1, "tinggi": 2})
part = part.sort_values("urut")
print(part[["tingkat_trafik", "wcll_pct", "delta_wcll_pct", "r_od_pct", "cov_pct", "tautan_wcll"]]
      .round(3).to_string(index=False))
print("   Bila R_OD < 100%, penurunan WCLL berarti trafik tidak terkirim, bukan ketahanan.\n")
