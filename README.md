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
| `cli.py`, `wcll/` | Program CLI Python, delapan modul (topology, traffic, failure, forwarding, measurement, runner, analysis, export) | 3.6, 4.1 |
| `config/` | Definisi Topologi A/B (`topo_A.yaml`, `topo_B.yaml`), pasangan OD dan laju (`traffic.yaml`), parameter final (`params.yaml`) | 3.4–3.5, 4.2 |
| `failure_scenarios.csv` | 30 failure instance yang dibekukan (tag `skenario-beku` pada repositori asli) | 3.5.2, Tabel 4.5 |
| `tests/` | 49 uji unit (`python3 -m unittest discover -s tests`) | 3.9.1, 4.1.7 |
| `tools/host_monitor.py` | Pemantau CPU mesin induk saat run | 4.3.2 |
| `tools/periksa_ulang.py` | Uji unit + cek hash + hitung ulang seluruh `data/processed` dari `data/raw` di folder sementara | 4.3.4 |
| `tools/telusur_data.py` | Satu hasil ditelusuri dari `data/raw` (counter) ke `data/processed` dan tabel Bab IV, dihitung ulang dengan rumus Bab III | 3.7.3, 3.8, 4.4 |
| `tools/lihat_jalur.py` | Satu failure instance tanpa VM: jalur sebelum/sesudah, cocok dengan jalur dan dump-flows saat run, hasil terukur | 4.1.5, 4.4 |
| `tools/gambar_bab4.py`, `tools/gambar_bab2_bab3.py` | Pembuat Gambar 4.2–4.8 (dari `data/processed`, `data/pilot`) dan diagram Gambar 2.1–3.3 | Bab II–IV |
| `env/` | Spesifikasi laptop dan VM (`lscpu`, `free`, versi perangkat lunak) | Tabel 3.1, 3.2, 4.1 |
| `data/pilot/` | Data uji pendahuluan Pilot 1–5 (log per run Pilot 4 dalam `pilot4_raw/logs_pilot4.tar.gz`) | 4.2 |
| `data/raw/` | Data mentah 450 run: `run_metadata.csv`, `link_counter_raw.csv`, `traffic_endpoints.csv`, `paths/` | 3.7.3, 4.1.7 |
| `data/processed/` | Hasil olahan: utilisasi, WCLL per run, agregat per instance, base condition, dan topologi, CLF, U_maks, N_θ, R_OD | 4.4–4.6 |
| `evidence/` | Bukti validasi (failMode, dump-flows, port down, pemetaan port, hitung manual WCLL, hash SHA-256) | 4.3 |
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
```

`periksa_ulang.py` tidak menulis apa pun ke repositori: analisis dijalankan ulang ke folder sementara lalu
setiap berkas dibandingkan dengan `data/processed`. Hasil 20 November 2026: 49 uji lulus, hash cocok, 22 berkas
hasil olahan sama.

## Menjalankan di VM eksperimen

Lingkungan: Ubuntu 22.04.5, Mininet 2.3.0, Open vSwitch 2.17.12, iperf3 3.9, Python 3.10.12, NetworkX 2.4
(rincian di `REPRODUKSI.md`).

```bash
sudo python3 cli.py build --topo A                      # sifat graf, peta port, failMode
sudo python3 cli.py demo --topo A --scenario A-k1-01    # satu kegagalan, tidak menulis data/raw
sudo mn -c
```

Perintah `run`, `pilot`, `freeze`, `graph`, dan `analyze` menulis ulang data atau gambar; jalankan hanya untuk
mengulang eksperimen sesuai `REPRODUKSI.md`.

## Penomoran pada komentar kode

Komentar dan nama uji di kode memakai nomor tabel dan persamaan Bab III versi saat eksperimen (commit `2579ada`).
Kode tidak diubah agar tetap sama dengan kode yang menghasilkan data. Padanannya pada naskah akhir:

| Di kode | Di naskah akhir | Isi |
|---|---|---|
| Tabel 3.3 (`tabel_3_3.md`) | Tabel 3.5 | Karakteristik Topologi A dan B |
| Tabel 3.4 (`data/pilot/tabel_3_4.csv`) | Tabel 3.6 | Matriks trafik |
| Tabel 3.5 | Tabel 3.7 | Rancangan pemilihan failure instance |
| Tabel 3.7 | Tabel 3.9 | Struktur modul prototipe |
| Tabel 3.9 (`export.SCHEMA`, `test_seven_files_of_table_3_9`) | Tabel 3.12 | Skema data hasil eksperimen |
| Tabel 3.10 | Tabel 3.13 | Butir validasi |
| Tabel 3.11 (`tabel_3_11.md`) | Tabel 3.14 | Audit perbandingan terkontrol |
| Persamaan (3.1), (3.2), (3.3) di `analysis.py` | Persamaan (3.4), (3.5), (3.6) | Median antarrepetisi, maksimum per base condition, maksimum per topologi |
| CoV (3.4) | Persamaan (2.11) | Koefisien variasi |
| Bab 3.6.1 di `forwarding.py`; "Langkah 1–8" | Subbab 3.6.2, langkah 1–6 | Alur Path/Forwarding Module |

Modul yang dipakai saat run (`topology`, `traffic`, `failure`, `forwarding`, `measurement`, `runner`, `analysis`,
`export`) identik antara commit run `2579ada` dan commit akhir `17bbed2`; sesudah run hanya `report.py`, `demo.py`,
perintah CLI, dan uji yang ditambah.

## Reproduktibilitas

- Seluruh 450 run dijalankan pada commit `2579ada` dari repositori asli; commit akhir `17bbed2`. Riwayat Git asli
  disimpan sebagai bundle di arsip penulis.
- `evidence/eksperimen_raw.sha256`, `evidence/eksperimen_logs.sha256`, dan `evidence/failure_scenarios.sha256`
  berisi hash berkas data; periksa dengan `sha256sum -c` (log perlu diekstrak dulu dari `logs/logs_eksperimen.tar.gz`).
- Demo GNS3 membaca kredensial server GNS3 dari konfigurasi lokal pengguna; tidak ada kredensial di repositori ini.
