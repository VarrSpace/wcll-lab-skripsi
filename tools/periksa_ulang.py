#!/usr/bin/env python3
"""Pemeriksaan ulang tanpa VM: kode -> data mentah -> hasil olahan.

1. Menjalankan 49 uji unit.
2. Mencocokkan hash SHA-256 data mentah dengan evidence/eksperimen_raw.sha256.
3. Menjalankan ulang analysis.analyze + report.build dari data/raw ke folder sementara,
   lalu membandingkan setiap tabel dengan data/processed yang dipakai di Bab IV.
Tidak ada berkas di repositori yang ditulis ulang.
"""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent).resolve()
sys.path.insert(0, str(REPO))

import pandas as pd  # noqa: E402

from wcll import analysis, report, runner  # noqa: E402


def judul(teks):
    print("\n" + "=" * 70 + f"\n{teks}\n" + "=" * 70, flush=True)


judul("1. Uji unit (tests/test_unit.py)")
uji = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=REPO,
                     capture_output=True, text=True)
print(uji.stderr.strip().splitlines()[-3] if uji.stderr else "", uji.stderr.strip().splitlines()[-1])
ok_uji = uji.returncode == 0

judul("2. Hash SHA-256 data mentah dan daftar skenario beku (evidence/*.sha256)")
ok_hash, jumlah = True, 0
daftar = (REPO / "evidence/eksperimen_raw.sha256").read_text() + (REPO / "evidence/failure_scenarios.sha256").read_text()
for baris in daftar.splitlines():
    if not baris.strip():
        continue
    nilai, nama = baris.split(maxsplit=1)
    nama = nama.lstrip("*")
    berkas = REPO / nama
    if not berkas.exists():
        continue
    jumlah += 1
    print(f"  {nilai[:16]}...  {nama}")
    if hashlib.sha256(berkas.read_bytes()).hexdigest() != nilai:
        ok_hash = False
        print("  BERBEDA:", nama)
print(f"  {jumlah} berkas diperiksa: {'semua cocok' if ok_hash else 'ADA YANG BERBEDA'}")

judul("3. Hitung ulang dari data/raw lalu bandingkan dengan data/processed")
cfg = runner.load_config(REPO / "config")
scenarios = runner.load_scenarios(cfg)
capacities = {n: cfg.topo(n).capacity_bps() for n in {s["topologi"] for s in scenarios}}
ok_tabel = True
with tempfile.TemporaryDirectory() as tmp:
    out, fig = Path(tmp) / "processed", Path(tmp) / "figures"
    hasil = analysis.analyze(cfg.raw_dir(), out, capacities, cfg.params["kisi_theta_pct"],
                             cfg.params["toleransi_seri_pct"])
    report.build(cfg, out, fig, cfg.scenario_file)
    print(f"  Run tercatat {hasil['run_tercatat']}, dianalisis {hasil['run_dianalisis']}, "
          f"GAGAL {hasil['run_gagal_dilewati']}, PERIKSA dipakai {len(hasil['run_periksa_dipakai'])}")
    for simpan in sorted((REPO / "data/processed").iterdir()):
        baru = out / simpan.name
        if not baru.exists():
            print(f"  {simpan.name:42s} (tidak dihasilkan ulang)")
            continue
        if simpan.suffix == ".csv":
            a, b = pd.read_csv(simpan), pd.read_csv(baru)
            try:
                pd.testing.assert_frame_equal(a, b, check_exact=False, rtol=1e-9, atol=1e-9, check_dtype=False)
                status = "SAMA"
            except AssertionError:
                status, ok_tabel = "BERBEDA", False
            print(f"  {simpan.name:42s} {len(a):6d} baris  {status}")
        else:
            sama = simpan.read_text() == baru.read_text()
            ok_tabel &= sama
            print(f"  {simpan.name:42s} {'':6s}        {'SAMA' if sama else 'BERBEDA'}")
    base = pd.read_csv(out / "agregat_base_condition.csv")
    tinggi = base[base["tingkat_trafik"] == "tinggi"][["topologi", "k", "wcll_pct", "r_od_scenario_wcll_pct",
                                                       "r_od_min_pct", "scenario_wcll"]]
    print("\n  WCLL per base condition, taraf tinggi (hasil hitung ulang):")
    print(tinggi.round(3).to_string(index=False))

judul("Ringkasan")
for nama, ok in (("Uji unit", ok_uji), ("Hash data mentah", ok_hash), ("Hitung ulang = data/processed", ok_tabel)):
    print(f"  {nama:32s} {'LULUS' if ok else 'TIDAK LULUS'}")
sys.exit(0 if ok_uji and ok_hash and ok_tabel else 1)
