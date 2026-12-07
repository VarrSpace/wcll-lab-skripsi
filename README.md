# wcll-lab: Evaluasi Worst-Case Link Load pada Topologi A dan B

Kode, data, dan hasil skripsi *Rancang Bangun dan Evaluasi Ketahanan Jaringan Virtual terhadap Kegagalan Multipel
dan Variasi Beban Trafik Menggunakan Analisis Worst-Case Link Load* (Program Studi S-1 Teknik Informatika,
FMIPA Universitas Padjadjaran, 2026).
Program ini mengukur **worst-case link load (WCLL)** dan **OD reachability (R_OD)** pada dua topologi
virtual (8 switch) ketika 0, 1, atau 2 tautan gagal, dengan emulasi Mininet dan Open vSwitch di dalam satu
VM yang dikelola GNS3 3.1.

## Isi repositori

| Folder / berkas | Isi | Bab skripsi |
|---|---|---|
| `cli.py`, `wcll/` | Program CLI Python, delapan modul (topology, traffic, failure, forwarding, measurement, runner, analysis, export) ditambah `sensitivity.py` (analisis sensitivitas) dan `live.py` (bukti topologi aktif) | 3.6, 4.1 |
| `config/` | Definisi Topologi A/B (`topo_A.yaml`, `topo_B.yaml`), pasangan OD dan laju (`traffic.yaml`), parameter final (`params.yaml`) | 3.4–3.5, 4.2 |
| `failure_scenarios.csv` | 30 skenario kegagalan yang ditetapkan sebelum eksperimen (tag `skenario-beku`); tidak pernah diubah | 3.5.2, Tabel 4.5 |
| `failure_scenarios_k2_lengkap.csv` | Daftar pelengkap: 63 kombinasi dua tautan gagal di luar daftar beku (A 23, B 40), atas permintaan pembimbing; tag `skenario-k2-lengkap` | 3.5.2, 4.4 |
| `tests/` | 80 uji unit: 49 uji asli (`test_unit.py`) + 31 uji revisi (`test_revisi.py`): kasus normal, batas, masukan tidak valid (`python3 -m unittest discover -s tests`) | 3.9.1, 4.1.7 |
| `tools/host_monitor.py` | Pemantau CPU mesin induk saat run | 4.3.2 |
| `tools/periksa_ulang.py` | Uji unit + cek hash + hitung ulang seluruh `data/processed` dari `data/raw` di folder sementara | 4.3.4 |
| `tools/telusur_data.py` | Satu hasil ditelusuri dari `data/raw` (counter) ke `data/processed` dan tabel Bab IV, dihitung ulang dengan rumus Bab III | 3.7.3, 3.8, 4.4 |
| `tools/lihat_jalur.py` | Satu failure instance tanpa VM: jalur sebelum/sesudah, cocok dengan jalur dan dump-flows saat run, hasil terukur | 4.1.5, 4.4 |
| `tools/gambar_bab4.py`, `tools/gambar_bab2_bab3.py` | Pembuat Gambar 4.2–4.8 (dari `data/processed`, `data/pilot`) dan diagram Gambar 2.1–3.3 | Bab II–IV |
| `env/` | Spesifikasi laptop dan VM (`lscpu`, `free`, versi perangkat lunak) | Tabel 3.1, 3.2, 4.1 |
| `data/pilot/` | Data uji pendahuluan Pilot 1–5 (log per run Pilot 4 dalam `pilot4_raw/logs_pilot4.tar.gz`) | 4.2 |
| `data/raw/` | Data mentah 450 run: `run_metadata.csv`, `link_counter_raw.csv`, `traffic_endpoints.csv`, `paths/` | 3.7.3, 4.1.7 |
| `data/processed/` | Hasil olahan: utilisasi, WCLL per run, agregat per instance, base condition, dan topologi, CLF, U_maks, N_θ, R_OD, integritas penghitung | 4.4–4.6 |
| `data/processed/sensitivitas/` | Pemecah seri (semua pilihan jalur berbobot sama), urutan sisi, enumerasi analitis seluruh k = 2, skenario bertingkat, sensitivitas toleransi CLF, linearitas, contoh CoV, pengaruh run ber-idle rendah | 4.3, 4.6, 4.7 |
| `data/processed/k2_lengkap/` | (setelah run pelengkap) analisis daftar beku + pelengkap | 4.4 |
| `evidence/` | Bukti validasi (failMode, dump-flows, port down, pemetaan port, hitung manual WCLL, hash SHA-256); `validasi_batas_atas_ulang.*` penilaian ulang butir batas atas; `topologi_aktif/` bukti topologi aktif; `kasus_mekanisme/` uji mekanisme kelebihan permintaan | 4.3 |
| `figures/` | Grafik bawaan `cli.py analyze` / `pilot --olah` | 4.2, 4.4–4.6 |
| `figures/skripsi/` | Gambar persis seperti di naskah (2.1–4.8) | Bab II–IV |
| `logs/` | `eksperimen.log` dan `logs_eksperimen.tar.gz` (log per run: linimasa, mpstat, flows, peta port, JSON iperf3) | 4.1.7 |
| `demo-gns3/` | Demo visual kecil di kanvas GNS3 (5 switch Docker); hasilnya **bukan** data penelitian | – |
| `REPRODUKSI.md` | Panduan lengkap mengulang eksperimen dari VM bersih | 3.9.4, 4.3.4 |

## Hasil utama (data/processed)

| Kondisi (trafik tinggi) | WCLL Topologi A | WCLL Topologi B | R_OD minimum A / B |
|---|---|---|---|
| k = 0 (baseline) | 77,175% | 77,175% | 100% / 100% |
| k = 1 | 96,470% | 96,471% | 62,5% / 100% |
| k = 2 | 57,882% | 96,470% | 25% / 62,5% |

- Pada taraf rendah, sedang, dan tinggi, k = 1 menaikkan WCLL 6,43 / 12,86 / 19,30 poin di kedua topologi.
- WCLL Topologi A pada k = 2 lebih rendah daripada baseline karena pasangan OD terputus, sehingga tidak ditafsirkan sebagai ketahanan.
- Tautan dengan CLF tertinggi adalah s1–s2 (A 0,615; B 0,600).
- Perbedaan A dan B bersifat asosiasi: kedua topologi berbeda pada jumlah tautan (8 dan 10), kapasitas agregat (400 dan 500 Mbit/s), dan jalur saling lepas (1,25 dan 2,00 per pasangan OD).

## Melihat data tanpa VM

Data dan grafik dapat dibuka langsung. Untuk menjalankan uji unit di laptop, gunakan NetworkX 2.4 (versi yang
dipakai eksperimen), karena versi lain dapat memilih jalur berbeda pada jalur berbiaya sama.

```bash
column -s, -t < data/processed/agregat_base_condition.csv | less -S
python3 -m unittest discover -s tests
```

## Pemeriksaan ulang tanpa VM

```bash
python3 tools/periksa_ulang.py            # perlu NetworkX 2.4, pandas, PyYAML
python3 tools/telusur_data.py A-k1-01 tinggi # mentah -> olahan -> Tabel 4.15, langkah demi langkah
python3 tools/lihat_jalur.py A-k1-01        # tar xzf logs/logs_eksperimen.tar.gz dulu untuk cek aturan
python3 tools/gambar_bab4.py . /tmp/gambar # identik byte dengan figures/skripsi bila matplotlib 3.6.3
python3 cli.py sensitivitas                 # tabel data/processed/sensitivitas (tanpa root)
python3 cli.py validate --batas-atas-ulang  # penilaian ulang butir batas atas dari evidence/
```

`periksa_ulang.py` tidak menulis apa pun ke repositori: analisis dijalankan ulang ke folder sementara lalu
setiap berkas dibandingkan dengan `data/processed`. Hasil 20 November 2026: 49 uji lulus, hash cocok, 22 berkas
hasil olahan sama. Hasil 7 Desember 2026 (cabang `revisi-dosen`): 80 uji lulus, hash cocok, hitung ulang sama.

## Menjalankan di VM eksperimen

Lingkungan: Ubuntu 22.04.5, Mininet 2.3.0, Open vSwitch 2.17.12, iperf3 3.9, Python 3.10.12, NetworkX 2.4
(rincian di `REPRODUKSI.md`).

```bash
sudo python3 cli.py build --topo A                      # sifat graf, peta port, failMode
sudo python3 cli.py demo --topo A --scenario A-k1-01    # satu kegagalan, tidak menulis data/raw
sudo mn -c
```

Perintah `run`, `pilot`, `freeze`, `graph`, dan `analyze` menulis data atau gambar; jalankan hanya untuk
mengulang eksperimen sesuai `REPRODUKSI.md`.

## Revisi pembimbing (Desember 2026)

Perubahan pada cabang `revisi-dosen` (di atas commit akhir `17bbed2`):

- **Validasi batas atas.** Kriteria Tabel 3.13 kini diterapkan lengkap: kelebihan permintaan boleh tercatat
  sebagai paket dibuang *atau* sebagai laju diterima yang turun. Penilaian ulang dari bukti tersimpan
  (`cli.py validate --batas-atas-ulang`) menunjukkan tidak ada paket dibuang: laju kirim iperf3 sendiri hanya
  48,2–48,4 Mbit/s dan jumlah paket kirim sama dengan paket terima, sehingga kelebihan permintaan tertahan di
  pengirim. Laporan validasi asli tidak diubah. Uji mekanisme baru: `cli.py validate --mekanisme-batas-atas`.
- **Path/Forwarding.** Aturan pemecah seri ditulis eksplisit di `forwarding.py`; tautan gagal dan pasangan OD
  divalidasi; verifikasi `dump-flows` kini juga menolak baris yang tidak terurai, prioritas lain, aturan ganda,
  dan jumlah baris yang berbeda.
- **Pengukuran.** Penghitung kosong atau menurun (reset) ditolak; waktu baca per switch dicatat di log run
  (`waktu_baca_switch.csv`) tanpa mengubah skema data mentah; `integritas_penghitung.csv` meringkas interval
  sampling dan selisih waktu baca.
- **Skenario.** `m_max` yang tidak terpakai dihapus; jumlah kandidat per kelas divalidasi; opsi enumerasi k = 1
  eksplisit; daftar pelengkap seluruh kombinasi k = 2 (`cli.py freeze --pelengkap-k2`).
- **Analisis.** Kolom `delta_wcll_pct` diganti `delta_wcll_pp` (poin persentase); identitas skenario R_OD minimum
  dicatat; CLF dapat dihitung per skenario saja; modul `sensitivity.py` (`cli.py sensitivitas`).
- **Bukti topologi aktif.** `sudo python3 cli.py topologi-aktif --topo A --scenario A-k2-07` membaca keadaan OVS
  dan Mininet, memeriksanya terhadap definisi, dan menggambar PNG serta SVG (untuk kanvas GNS3) dari keadaan
  terbaca.

Setelah perubahan ini `cli.py analyze` menghasilkan `data/processed` yang identik dengan versi `17bbed2`, kecuali
nama kolom `delta_wcll_pp` dan kolom baru `scenario_r_od_min`; `tools/periksa_ulang.py` lulus.

## Keterlacakan versi

| Commit / tag | Isi | Dipakai untuk |
|---|---|---|
| `4e6113b`, tag `skenario-beku` | Pembekuan 30 skenario kegagalan | Daftar skenario utama |
| `2579ada` | Kode saat 450 run utama | Seluruh baris `data/raw/run_metadata.csv` kolom `commit_kode` |
| `17bbed2` | Commit akhir analisis (Tahap 8–9) | `data/processed`, Gambar 4.2–4.8 versi naskah 27-11-2026 |
| `e7beeaa` (repo publik lama, tanpa riwayat) | Salinan isi `17bbed2` + berkas publikasi | Lampiran naskah 27-11-2026 |
| cabang `revisi-dosen`, tag `skenario-k2-lengkap` | Revisi pembimbing + daftar pelengkap k = 2 | Run pelengkap (commit tercatat per run) dan analisis sensitivitas |

## Penomoran pada komentar kode

Komentar dan nama uji di kode memakai nomor tabel dan persamaan Bab III versi saat eksperimen (commit `2579ada`).
Padanannya pada naskah akhir:

| Di kode | Di naskah akhir | Isi |
|---|---|---|
| Tabel 3.3 (`tabel_3_3.md`) | Tabel 3.5 | Karakteristik Topologi A dan B |
| Tabel 3.4 (`data/pilot/tabel_3_4.csv`) | Tabel 3.6 | Matriks trafik |
| Tabel 3.5 | Tabel 3.7 | Rancangan pemilihan skenario kegagalan |
| Tabel 3.7 | Tabel 3.9 | Struktur modul prototipe |
| Tabel 3.9 (`test_seven_files_of_table_3_9`) | Tabel 3.12 | Skema data hasil eksperimen |
| Tabel 3.10 | Tabel 3.13 | Butir validasi |
| Tabel 3.11 (`tabel_3_11.md`) | Tabel 3.14 | Audit perbandingan terkontrol |
| Persamaan (3.1), (3.2), (3.3) di `analysis.py` | Persamaan (3.4), (3.5), (3.6) | Median antarrepetisi, maksimum per base condition, maksimum per topologi |
| CoV (3.4) | Persamaan (2.11) | Koefisien variasi |
| "Langkah 1–8" di `forwarding.py` | Subbab 3.6.2, langkah 1–8 | Alur Path/Forwarding Module |

## Reproduktibilitas

- Seluruh 450 run utama dijalankan pada commit `2579ada`; riwayat Git lengkap tersedia di repositori ini (lihat
  tabel keterlacakan versi). Modul yang dipakai saat run identik antara `2579ada` dan `17bbed2`.
- `evidence/eksperimen_raw.sha256`, `evidence/eksperimen_logs.sha256`, dan `evidence/failure_scenarios.sha256`
  berisi hash berkas data; periksa dengan `sha256sum -c` (log perlu diekstrak dulu dari `logs/logs_eksperimen.tar.gz`).
- Demo GNS3 membaca kredensial server GNS3 dari konfigurasi lokal pengguna; tidak ada kredensial di repositori ini.
