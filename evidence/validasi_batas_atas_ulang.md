# Penilaian ulang butir batas atas (tanpa run baru)

Sumber: evidence/validation_cases_{A,B}.csv dan evidence/kasus/*/ (iperf3 JSON, tc_qdisc.txt).
Laporan validasi asli (validation_report.md) tidak diubah. Penilaian ulang memakai kriteria Tabel 3.13
secara lengkap: kelebihan permintaan boleh tercatat sebagai paket dibuang ATAU laju diterima yang turun.

| Topologi | Kasus | Status | Diminta | Dikirim | Diterima (Mbit/s) | Paket kirim | Paket terima | tc dropped |
|---|---|---|---|---|---|---|---|---|
| A | aliran_tunggal_bw | LULUS (mekanisme: pengirim tertahan) | 52.5 | 48.283 | 48.215 | 158387 | 158387 | 0 |
| A | batas_atas | LULUS (mekanisme: pengirim tertahan) | 60.0 | 48.341 | 48.272 | 158578 | 158578 | 0 |
| A | macet_tengah | LULUS (mekanisme: pengirim tertahan) | 60.0 | 48.428 | 48.348 | 158862 | 158862 | 0 |
| B | aliran_tunggal_bw | LULUS (mekanisme: pengirim tertahan) | 52.5 | 48.203 | 48.137 | 158124 | 158124 | 0 |
| B | batas_atas | LULUS (mekanisme: pengirim tertahan) | 60.0 | 48.36 | 48.292 | 158639 | 158639 | 0 |
| B | macet_tengah | LULUS (mekanisme: pengirim tertahan) | 60.0 | 48.348 | 48.269 | 158600 | 158600 | 0 |
