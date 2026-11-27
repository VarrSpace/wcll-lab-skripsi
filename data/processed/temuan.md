# Temuan eksperimen penuh (Tahap 8)

Sumber angka: `data/processed/` hasil `python3 cli.py analyze` dari `data/raw/` (450 run, commit kode run
`2579ada`). Angka WCLL dalam persen C_e = 50 Mbit/s. Penanda **[R]**: WCLL berasal dari failure instance
dengan R_OD < 100%. Penanda **[r]**: WCLL dari instance dengan R_OD 100%, tetapi base condition yang sama
memuat instance lain dengan R_OD < 100%. Bagian bertanda **[PERLU DITAFSIRKAN]** sengaja tidak diberi
penjelasan sebab; tafsirnya keputusan penulis.

Perbandingan A dan B di bawah selalu dibaca bersama perancu struktural berikut (Tabel 3.11):
jumlah tautan 8 vs 10 (selisih 2), kapasitas agregat 400 vs 500 Mbit/s (selisih 100 Mbit/s),
jalur saling lepas per pasangan OD rerata 1,25 vs 2,00 (A: OD-1 sampai OD-6 = 1, OD-7/8 = 2; B: semua = 2).

## 0. Kelengkapan dan mutu data

- 450 dari 450 run tercatat dan dianalisis; 0 GAGAL, 0 ber-PERIKSA, tidak ada run ulang.
- CoV WCLL antarrepetisi per failure instance paling besar 0,0079% (`cov_failure_instance.csv`).
- Fidelity dalam jendela pengukuran (`evidence/eksperimen_fidelity.csv`): idle CPU VM paling rendah 28,99%;
  idle CPU laptop paling rendah 1,02% (run `A-k1-07_tinggi_r03`), tidak pernah 0%. Tujuh run punya idle
  laptop minimum < 5%. Jumlah sampel `mpstat` per jendela paling sedikit 47 dari sekitar 60.
- Tidak ada OOM atau reboot VM selama eksperimen (uptime VM 14 jam 52 menit saat diperiksa).
- Satu angka WCLL dihitung ulang manual dan cocok: `evidence/cek_manual_wcll.md`.

## 1. RQ2: pengaruh k dan taraf trafik di dalam setiap topologi

Tabel: `tabel_rq2_base_condition.csv`. Grafik: `figures/rq2_wcll_vs_k.png`, `figures/rq2_wcll_vs_taraf.png`.

| Topologi | k | rendah | sedang | tinggi | R_OD instance WCLL | R_OD min | Penanda |
|---|---|---|---|---|---|---|---|
| A | 0 | 25,725 | 51,450 | 77,175 | 100 | 100 | |
| A | 1 | 32,157 | 64,312 | 96,470 | 100 | 62,5 | [r] |
| A | 2 | 19,294 | 38,588 | 57,882 | 62,5 | 25,0 | [R] |
| B | 0 | 25,726 | 51,451 | 77,175 | 100 | 100 | |
| B | 1 | 32,157 | 64,313 | 96,471 | 100 | 100 | |
| B | 2 | 32,157 | 64,312 | 96,470 | 100 | 62,5 | [r] |

Fakta yang terbaca:

1. Pada setiap base condition, WCLL taraf sedang dan tinggi adalah 2 dan 3 kali WCLL taraf rendah
   (misalnya A k=1: 32,157 / 64,312 / 96,470). ΔWCLL ikut berskala sama (A k=1: +6,43 / +12,86 / +19,30 poin).
2. Topologi A, k=0 ke k=1: WCLL naik 6,43 / 12,86 / 19,30 poin. Instance WCLL adalah A-k1-01 (s1-s2 gagal)
   dan A-k1-08 (s3-s4 gagal), seri dalam toleransi 0,05 poin, keduanya R_OD 100%. Empat dari delapan
   instance k=1 di A (bridge s1-s8, s2-s5, s3-s6, s4-s7) memutus tiga pasangan OD (R_OD 62,5%).
3. Topologi A, k=2: WCLL lebih rendah daripada baseline (ΔWCLL −6,43 / −12,86 / −19,29 poin) dan **seluruh
   lima instance k=2 memutus pasangan OD** (R_OD 62,5% pada empat instance, 25% pada A-k2-02).
   WCLL k=2 di A tidak boleh dibaca sebagai beban yang lebih ringan tanpa menyebut R_OD-nya.
   **[PERLU DITAFSIRKAN]**: bagaimana WCLL yang turun bersama hilangnya pasangan OD diposisikan di Bab 4.
4. Topologi B, k=1 dan k=2 menghasilkan WCLL yang sama dalam toleransi seri (96,471 vs 96,470 pada taraf
   tinggi). Instance WCLL k=1 ada empat yang seri (B-k1-01 s1-s2, B-k1-02 s3-s4, B-k1-05 s3-s6, B-k1-06 s4-s7),
   semuanya R_OD 100%; instance WCLL k=2 adalah B-k2-01 (s1-s2; s1-s8), R_OD 100%. Satu instance k=2 di B
   (B-k2-02, s1-s8; s7-s8) memutus tiga pasangan OD.
5. Tidak ada tautan yang melampaui C_e pada base condition mana pun: N_100 = 0 di semua instance, WCLL
   tertinggi 96,47%. Pada nilai ini permintaan payload di tautan WCLL 93,75% C_e (lima aliran 9,375 Mbit/s);
   selisihnya sama dengan faktor header counter 1,029 (lihat cek manual).
6. Kestabilan: CoV ≤ 0,0079%, sehingga perbedaan antar-instance yang lebih besar dari 0,05 poin bukan
   akibat variasi antarrepetisi.

## 2. RQ3: perbedaan A dan B pada sel yang bersesuaian

Tabel: `tabel_rq3_A_vs_B.csv`, `tabel_3_11.md`. Grafik: `figures/rq3_wcll_A_vs_B.png`.

| k | taraf | WCLL A | WCLL B | Selisih B − A | R_OD inst. WCLL A / B | R_OD min A / B | R_OD rerata A / B |
|---|---|---|---|---|---|---|---|
| 0 | rendah | 25,725 | 25,726 | +0,001 | 100 / 100 | 100 / 100 | 100 / 100 |
| 0 | sedang | 51,450 | 51,451 | +0,001 | 100 / 100 | 100 / 100 | 100 / 100 |
| 0 | tinggi | 77,175 | 77,175 | 0,000 | 100 / 100 | 100 / 100 | 100 / 100 |
| 1 | rendah | 32,157 | 32,157 | 0,000 | 100 / 100 | 62,5 / 100 | 81,25 / 100 |
| 1 | sedang | 64,312 | 64,313 | +0,001 | 100 / 100 | 62,5 / 100 | 81,25 / 100 |
| 1 | tinggi | 96,470 | 96,471 | +0,001 | 100 / 100 | 62,5 / 100 | 81,25 / 100 |
| 2 | rendah | 19,294 [R] | 32,157 [r] | +12,863 | 62,5 / 100 | 25 / 62,5 | 55 / 92,5 |
| 2 | sedang | 38,588 [R] | 64,312 [r] | +25,724 | 62,5 / 100 | 25 / 62,5 | 55 / 92,5 |
| 2 | tinggi | 57,882 [R] | 96,470 [r] | +38,588 | 62,5 / 100 | 25 / 62,5 | 55 / 92,5 |

Fakta yang terbaca (bahasa perbedaan, bukan keunggulan):

1. Pada k=0 dan k=1, WCLL A dan B berbeda paling banyak 0,001 poin, jauh di bawah toleransi seri 0,05 poin,
   meskipun B memiliki 2 tautan lebih banyak, kapasitas agregat 100 Mbit/s lebih besar, dan rerata jalur
   saling lepas per OD 2,00 dibanding 1,25. Jalur baseline A dan B identik (dicatat sejak Tahap 2).
2. Pada k=1 perbedaan A dan B tampak pada R_OD, bukan pada WCLL: R_OD minimum A 62,5% (empat instance bridge),
   B 100% (B tidak memiliki bridge, λ(G) = 2).
3. Pada k=2, WCLL B lebih tinggi daripada A sebesar 12,86 / 25,72 / 38,59 poin, dan pada sel yang sama R_OD
   instance WCLL A 62,5% sedangkan B 100% (rerata R_OD antar-instance 55% vs 92,5%). Perbedaan WCLL k=2
   berasosiasi dengan perbedaan jumlah pasangan OD yang masih terlayani.
   **[PERLU DITAFSIRKAN]**: apakah perbedaan WCLL k=2 ditulis sebagai perbedaan beban atau sebagai akibat
   perbedaan himpunan trafik yang masih terkirim.
4. N_θ maksimum antar-instance (`n_theta_maks_A/B`): pada k=1 tinggi N_67 A = 1, B = 2; N_80 = N_90 = 1 pada
   keduanya. Pada k=2 tinggi N_80 = N_90 = 1 di B dan 0 di A.
5. Jumlah instance per base condition tidak sama (k=1: 8 di A, 10 di B), karena aturan pemilihan mengambil
   semua tautan untuk k=1. WCLL per sel adalah maksimum atas daftar skenario masing-masing.

## 3. RQ4: kombinasi dan tautan yang menentukan beban terburuk

Tabel: `tabel_rq4_peringkat_instance.csv`, `tabel_rq4_peringkat_base_condition.csv`, `u_maks.csv`, `clf.csv`.
Grafik: `figures/rq4_peringkat_delta_{rendah,sedang,tinggi}.png`, `figures/rq4_u_maks.png`, `figures/rq4_clf.png`.

Peringkat memakai toleransi seri 0,05 poin; nilai dalam toleransi berbagi peringkat.

1. Peringkat 1 ΔWCLL (taraf tinggi, +19,3 poin): A-k1-01 (s1-s2) dan A-k1-08 (s3-s4) di A; B-k1-01 (s1-s2),
   B-k1-02 (s3-s4), B-k1-05 (s3-s6), B-k1-06 (s4-s7), dan B-k2-01 (s1-s2; s1-s8) di B. Semuanya R_OD 100%.
2. Di B, kegagalan s1-s8, s2-s5, s5-s6, s7-s8, atau s1-s4, serta B-k2-03 dan B-k2-04, memberi ΔWCLL ≈ 0
   (|Δ| ≤ 0,003 poin) dengan R_OD 100%.
3. Kegagalan s2-s3 atau s1-s4 di A (A-k1-06, A-k1-07) dan s2-s3 di B (B-k1-09, B-k2-05) menurunkan WCLL
   sebesar 19,29 poin pada taraf tinggi **dengan R_OD tetap 100%**.
   **[PERLU DITAFSIRKAN]**: mekanisme penurunan ini (pergeseran jalur terpendek dan pemecah seri) belum
   diuraikan; data jalurnya ada di `data/raw/paths/`.
4. U_maks: s1-s2 dan s3-s4 mencapai 96,5% di kedua topologi. Tautan cabang s1-s8, s2-s5, s3-s6, s4-s7
   mencapai 38,6% di A dan 77,2% di B; s1-s4 dan s2-s3 mencapai 57,9% di keduanya; s5-s6 dan s7-s8 (hanya
   ada di B) mencapai 38,6%.
5. CLF (failure instance k > 0, termasuk seri): s1-s2 tertinggi di kedua topologi (A 0,615 dari 39 instance;
   B 0,600 dari 45 instance), diikuti s3-s4 (A 0,385; B 0,200).

## 4. Batas tafsir yang perlu disebut di Bab 4

- Penerusan memakai satu jalur terpendek dengan pemecah seri NetworkX 2.4. Pada graf ini pemecah seri
  menentukan jalur yang dipilih (254 kasus seri di Pilot 1, stabil di tiga PYTHONHASHSEED), sehingga hasil
  terikat pada aturan itu. **[PERLU DITAFSIRKAN]**
- Daftar k=2 adalah sampel berdasarkan aturan (m = 2 per kelas kritis, 1 acak+acak), bukan seluruh kombinasi.
  Dari seluruh kombinasi k=2 di A, 28 dari 28 memutus pasangan OD (B: 7 dari 45), berdasarkan analisis graf
  Tahap 3, bukan run.
- WCLL maksimum 96,47% berada di bawah C_e; kriteria validasi "batas atas" berstatus SEBAGIAN
  (`evidence/validation_report.md`).
- Hasil berlaku untuk himpunan OD, laju, dan C_e yang dibekukan; tidak digeneralisasi ke matriks trafik lain.
- Tidak ada pernyataan bahwa A atau B lebih baik; setiap perbedaan di atas disertai selisih tautan,
  kapasitas agregat, dan multiplisitas jalur.
