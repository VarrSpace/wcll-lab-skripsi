# Panduan reproduksi wcll-lab

Nomor tabel dan subbab Bab III di dokumen ini mengikuti versi saat eksperimen. Padanannya pada naskah akhir
ada di tabel "Penomoran pada komentar kode" dalam `README.md`.

Prototipe CLI delapan modul (Tabel 3.7 Bab 3) untuk evaluasi worst-case link load (WCLL) pada Topologi A dan B
di Mininet/OVS. GNS3 3.1 hanya menjalankan satu VM (`mininet-lab`); topologi, kegagalan, dan pengukuran terjadi
di Mininet/OVS di dalam VM itu.

## Ringkasan perintah

| Perintah | Fungsi | Root |
|---|---|---|
| `python3 -m unittest discover -s tests` | uji unit (80 uji) | tidak |
| `python3 cli.py graph --topo A B` | sifat graf, gambar topologi | tidak |
| `sudo python3 cli.py build --topo A` | bangun topologi, cek failMode dan peta port | ya |
| `sudo python3 cli.py pilot --nomor N [--olah]` | Pilot 1 sampai 5 | ya |
| `python3 cli.py freeze ...` | kandidat dan pembekuan skenario (sudah dibekukan, jangan diulang) | tidak |
| `sudo python3 cli.py validate --topo A B` | validasi Tabel 3.10 | ya |
| `sudo python3 cli.py run --all` | seluruh matriks eksperimen (450 run) | ya |
| `python3 cli.py analyze` | metrik Bab 3.8 dan tabel/grafik Tahap 8 | tidak |
| `sudo python3 cli.py demo --topo A --scenario A-k1-01` | satu run singkat untuk presentasi | ya |
| `python3 cli.py freeze --pelengkap-k2` | daftar pelengkap seluruh kombinasi k = 2 (sekali saja) | tidak |
| `sudo python3 cli.py run --all --cakupan pelengkap` | run pelengkap k = 2 (945 run) | ya |
| `python3 cli.py analyze --cakupan lengkap` | analisis daftar beku + pelengkap ke `data/processed/k2_lengkap` | tidak |
| `python3 cli.py sensitivitas` | analisis sensitivitas dan pemeriksaan tambahan | tidak |
| `python3 cli.py validate --batas-atas-ulang` | penilaian ulang butir batas atas dari bukti tersimpan | tidak |
| `sudo python3 cli.py validate --mekanisme-batas-atas` | uji mekanisme kelebihan permintaan | ya |
| `sudo python3 cli.py topologi-aktif --topo A --scenario ID` | bukti topologi aktif + PNG/SVG | ya |

## Lingkungan yang dipakai

| Komponen | Versi / nilai |
|---|---|
| Mesin induk | Intel Celeron N4020 (2 core), 7,6 GiB RAM, Linux, GNS3 Server 3.1.0a7, uBridge 1.3.2, QEMU/KVM |
| VM | Ubuntu 22.04.5 LTS, 2 vCPU, 4096 MB, kernel 5.15.0-202-generic (lihat catatan kernel) |
| Perangkat lunak VM | Mininet 2.3.0, Open vSwitch 2.17.12, iperf3 3.9, sysstat 12.5.2, iproute2 5.15.0 |
| Python | 3.10.12; networkx 2.4, pandas 1.3.5, numpy 1.21.5, matplotlib 3.5.1, pyyaml 5.4.1 (paket apt) |

Rincian lengkap: `env/spec_host.txt` dan `env/spec_vm.txt`.

**Catatan kernel.** `env/spec_vm.txt` (5 Nov 2026) mencatat kernel 5.15.0-198. Paket kernel 5.15.0-202 terpasang
otomatis oleh unattended-upgrades pada 6 Nov 2026 dan aktif setelah VM dinyalakan ulang. Log CPU Pilot 1
dan Pilot 2 masih mencatat 198; Pilot 3 dan seterusnya, validasi, dan seluruh 450 run eksperimen mencatat 202 (header
`logs/<run_id>/mpstat.log`). Pada 7 Nov 2026, setelah eksperimen, pembaruan otomatis di VM dimatikan
(`unattended-upgrades`, `apt-daily.timer`, `apt-daily-upgrade.timer`) dan spesifikasi direkam ulang di
`env/spec_vm_eksperimen.txt`. Untuk pengulangan, matikan pembaruan otomatis lebih dulu
(langkah 2).

**Commit validasi dan commit eksperimen.** Validasi Tabel 3.10 dijalankan pada commit `5f4b65d`, eksperimen pada
`2579ada`. Perubahan di antara keduanya hanya pada `wcll/runner.py`, `wcll/analysis.py`, dan `cli.py` (catatan
`PERIKSA`, run ulang, pemilihan percobaan). `wcll/measurement.py`, `traffic.py`, `forwarding.py`, `topology.py`,
`failure.py`, dan seluruh `config/` identik (`git diff 5f4b65d 2579ada -- <berkas>` kosong).

## Mengulang dari VM bersih

1. **VM di GNS3.** Buat project GNS3, satu node QEMU Ubuntu 22.04 cloud image (2 vCPU, 4096 MB, disk 20 GB,
   cloud-init untuk user dan kunci SSH) yang tersambung ke node NAT. Alternatif lebih cepat: impor portable
   project GNS3 yang diekspor dari lingkungan ini (lihat paket reproduktibilitas).
2. **Paket dan pembekuan versi.**

   ```bash
   sudo apt update
   sudo apt install -y mininet openvswitch-switch iperf3 sysstat git \
        python3-networkx python3-pandas python3-matplotlib python3-yaml
   sudo systemctl disable --now unattended-upgrades apt-daily-upgrade.timer
   ```

   Bandingkan versi dengan tabel di atas (`mn --version`, `ovs-vsctl --version`, `iperf3 --version`).
3. **Kode.** Salin repositori ini, lalu periksa hash daftar skenario dan jalankan uji unit:

   ```bash
   git clone https://github.com/VarrSpace/wcll-lab-skripsi.git ~/wcll-lab && cd ~/wcll-lab
   tar xzf logs/logs_eksperimen.tar.gz       # log per run, bila diperlukan
   sha256sum -c evidence/failure_scenarios.sha256
   python3 -m unittest discover -s tests
   ```

   Repositori ini memuat isi commit akhir `17bbed2` tanpa riwayat Git. Commit `8b73d27` ("parameter final hasil
   pilot"), tag `skenario-beku` (commit `4e6113b`), commit validasi `5f4b65d`, dan commit eksperimen `2579ada`
   tercatat pada riwayat Git asli yang disimpan sebagai bundle di arsip penulis.

4. **Uji asap (opsional).** Segitiga kecil, tidak menyentuh data penelitian:

   ```bash
   sudo python3 cli.py --config-dir config/smoke run --all
   python3 cli.py --config-dir config/smoke analyze
   ```

5. **Validasi.** `sudo python3 cli.py validate --topo A B`, lalu periksa `evidence/validation_report.md`.
6. **Eksperimen penuh** (sekitar 11,6 jam: 450 run x sekitar 93 s). Jalankan terlepas dari terminal agar tetap
   berjalan saat SSH terputus:

   ```bash
   sudo setsid nohup python3 cli.py run --all > logs/eksperimen.log 2>&1 &
   ```

   `run --all` menolak berjalan bila kode belum di-commit atau tag `skenario-beku` tidak ada. Bila terhenti,
   jalankan perintah yang sama; run yang sudah selesai tidak diulang. Run dengan catatan `PERIKSA` diulang
   sekali, run `GAGAL` sampai tiga percobaan (`_a2`, `_a3`).
7. **Analisis.** `python3 cli.py analyze`.
8. **Demo.** `sudo python3 cli.py demo --topo A --scenario A-k1-01`, lalu skenario bridge
   `sudo python3 cli.py demo --topo A --scenario A-k1-02`.

### Syarat fidelity selama pengukuran

Hasil pengukuran sensitif terhadap beban CPU mesin induk (temuan validasi: browser terbuka menurunkan WCLL
k=1 tertinggi dari 96,47% menjadi sekitar 70%). Selama run:

- tutup browser, Zoom, dan aplikasi berat lain di laptop; sambungkan charger;
- jalankan GNS3 Server 3.1 terpisah dari GUI (menutup GUI yang menjalankan server mematikan VM);
- jangan menjalankan perintah lain di VM;
- catat idle CPU laptop dengan `tools/host_monitor.py` (di laptop), lalu gabungkan per run seperti
  `evidence/eksperimen_fidelity.csv`.

Pengaman otomatis: run diberi `PERIKSA` bila laju diterima iperf3 < 99,8% atau utilisasi per arah menyimpang
> 0,1 poin dari permintaan x 1,029 / C_e.

## Menelusuri angka ke run, skenario, dan commit

- Setiap baris `data/raw/run_metadata.csv` memuat `run_id`, `scenario_id`, taraf, repetisi, `commit_kode`
  (seluruh eksperimen: `2579ada`), dan timestamp.
- `run_id` = `<scenario_id>_<taraf>_r<repetisi>`; log run ada di `logs/<run_id>/` (linimasa, mpstat, tc,
  flows, port map, JSON iperf3). Hash setiap berkas log: `evidence/eksperimen_logs.sha256`.
- Rantai angka: `data/raw/link_counter_raw.csv` → `data/processed/link_utilization.csv` (per arah dan tautan) →
  `wcll_summary.csv` (per run) → `agregat_failure_instance.csv` (median 5 repetisi) →
  `agregat_base_condition.csv` (maks antar-instance) → `agregat_topologi.csv`.
- Contoh hitungan manual: `evidence/cek_manual_wcll.md`.

## Berkas keluaran

| Lokasi | Isi |
|---|---|
| `data/raw/` | tiga CSV Tabel 3.9 mentah + `paths/<run_id>.json` (jalur dan OD terputus) |
| `data/processed/` | tiga CSV Tabel 3.9 olahan, `agregat_*`, `u_maks`, `clf`, `n_theta`, `utilisasi_diminta`, `tabel_rq2/3/4_*`, `tabel_3_3.md`, `tabel_3_11.md`, `temuan.md`, `perpindahan_jalur_od.csv`, `aliran_per_arah.csv`, `wcll_vs_aliran_maks.csv`, `jalur_tafsir.md` |
| `figures/` | topologi, Pilot 3 dan 5, `rq2_*`, `rq3_*`, `rq4_*` |
| `evidence/` | validasi Tabel 3.10, tautan kritis, kandidat dan hash skenario, fidelity eksperimen, cek manual |
| `data/pilot/` | data mentah dan olahan Pilot 1 sampai 5 |

## Paket reproduktibilitas (lampiran)

- `env/spec_host.txt`, `env/spec_vm.txt` (+ catatan kernel di atas)
- `config/*.yaml` final, commit `8b73d27` "parameter final hasil pilot"
- `failure_scenarios.csv`, tag `skenario-beku` (commit `4e6113b`), SHA-256 `6a9f1c5c…e473`
- CSV Tabel 3.9 mentah dan olahan, log setiap run (atau hash-nya), `evidence/validation_report.md`
- Ekspor portable project GNS3 (File → Export portable project, termasuk image VM), dilakukan dari GUI
- Bundle git repositori: `git bundle create wcll-lab.bundle --all`
- Catatan prompt yang diberikan ke Claude di setiap tahap

## Catatan implementasi

- ARP dipasang statis (`net.staticArp()`), sehingga flow rule cukup mencocokkan IP.
- Jalur satu pasangan host sama untuk kedua arah, agar flow rule tidak bertentangan.
- OD yang terputus tidak diberi proses iperf3; laju diterima dan loss-nya kosong, dan pasangan itu tercatat di
  `reachability.csv`.
- Instance WCLL, CLF, dan peringkat ΔWCLL memperlakukan nilai dalam 0,05 poin (`toleransi_seri_pct`) sebagai
  seri.
- `cli.py demo` memakai metode yang sama dengan run eksperimen, tetapi jendela lebih pendek dan tidak menulis ke
  `data/raw`.

## Run pelengkap seluruh kombinasi k = 2 (revisi pembimbing, Desember 2026)

Daftar beku (`failure_scenarios.csv`) tidak diubah. Kombinasi dua tautan yang belum diuji ditulis ke daftar
terpisah dan diberi tag sendiri, lalu dijalankan dengan parameter final yang sama (`config/params.yaml` tidak
diubah): 63 skenario × 3 taraf × 5 pengulangan = 945 run, ±93 s per run, sehingga ±24–25 jam waktu VM.

```bash
python3 cli.py freeze --pelengkap-k2           # menulis failure_scenarios_k2_lengkap.csv (sekali saja)
git add failure_scenarios_k2_lengkap.csv && git commit -m "Daftar pelengkap seluruh kombinasi k = 2"
git tag -a skenario-k2-lengkap -m "Daftar pelengkap k = 2 (63 skenario)"
# di VM, sesi diam, browser dan Zoom di laptop ditutup (lihat Syarat fidelity):
sudo python3 cli.py run --all --cakupan pelengkap > logs/pelengkap_k2.log 2>&1   # dapat dilanjutkan bila terputus
python3 cli.py analyze                         # daftar beku -> data/processed (tidak berubah)
python3 cli.py analyze --cakupan lengkap       # beku + pelengkap -> data/processed/k2_lengkap
sudo python3 cli.py validate --mekanisme-batas-atas   # evidence/kasus_mekanisme/
sudo python3 cli.py topologi-aktif --topo A --scenario A-k2-07   # evidence/topologi_aktif/
```

Run pelengkap mencatat commit cabang revisi di `commit_kode`, sehingga dapat dibedakan dari 450 run utama
(`2579ada`). Hasil analitis untuk kombinasi yang sama sudah tersedia di
`data/processed/sensitivitas/k2_lengkap_analitis.csv` dan dapat dibandingkan langsung dengan hasil terukur.
