# Cek manual satu angka WCLL dari data mentah

Tujuan: menunjukkan bahwa angka WCLL di `data/processed/` dapat dihitung ulang dengan tangan dari
`data/raw/link_counter_raw.csv`, tanpa bergantung pada kode analisis.

Run yang diperiksa: `A-k1-01_tinggi_r03` (Topologi A, tautan s1-s2 gagal, trafik tinggi, repetisi 3).
Tautan yang diperiksa: s3-s4, yaitu tautan WCLL pada run tersebut.

## 1. Ambil sampel pertama dan terakhir jendela pengukuran

```bash
cd ~/wcll-lab
grep "A-k1-01_tinggi_r03,A-k1-01,s3-s4," data/raw/link_counter_raw.csv | sed -n '1p;$p'
grep -c "A-k1-01_tinggi_r03,A-k1-01,s3-s4," data/raw/link_counter_raw.csv   # 61 sampel (60 s, interval 1 s)
```

Kolom yang dipakai: `timestamp` (1), `tx_bytes_a` (11, port s3-eth3 arah s3→s4), `tx_bytes_b` (13, port s4-eth2
arah s4→s3).

| Sampel | timestamp | tx_bytes_a (s3→s4) | tx_bytes_b (s4→s3) |
|---|---|---|---|
| pertama | 1794000843.756206 | 90 182 211 | 54 140 159 |
| terakhir | 1794000903.755828 | 451 942 431 | 271 196 049 |

## 2. Hitung (Bab 3.8)

- Δt = 1794000903.755828 − 1794000843.756206 = 59,999622 s
- Arah s3→s4: Δtx = 451 942 431 − 90 182 211 = 361 760 220 byte
  bitrate = 8 × 361 760 220 / 59,999622 = 48 234 999,99 bit/s
  U = 48 234 999,99 / 50 000 000 × 100% = **96,470%**
- Arah s4→s3: Δtx = 271 196 049 − 54 140 159 = 217 055 890 byte, U = **57,882%**
- U(s3-s4) = maks(96,470; 57,882) = **96,470%**

Keluaran program untuk run yang sama (`data/processed/link_utilization.csv`): 96,4699999730 dan 57,8819354501.
Keduanya sama dengan hitungan manual.

## 3. Dari run ke failure instance

WCLL lima repetisi `A-k1-01` trafik tinggi (`data/processed/wcll_summary.csv`): 96,46957; 96,47004; 96,47000;
96,46990; 96,47034. Diurutkan, nilai tengahnya 96,47000, sama dengan `wcll_pct` A-k1-01 tinggi di
`agregat_failure_instance.csv`.

## 4. Pembanding dari sisi permintaan

Jalur terpasang (`data/raw/paths/A-k1-01_tinggi_r03.json`) melewatkan OD-1, OD-3, OD-5, OD-6, dan OD-8 pada arah
s3→s4, yaitu 5 × 9,375 = 46,875 Mbit/s payload iperf3 (utilisasi diminta 93,75%). Rasio counter terhadap payload
96,470 / 93,75 = 1,0290, sama dengan `rasio_counter_iperf` 1,029 = (1448 + 42) / 1448 dari validasi.

Perintah ulang satu baris:

```bash
python3 -c "d=451942431-90182211; t=1794000903.755828-1794000843.756206; print(8*d/t/50e6*100)"
```
