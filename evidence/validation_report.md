# Laporan validasi (Tabel 3.10)

Commit: 5f4b65d0558db4147a1166fe2ac4e3d50ce4a77a

| Topologi | Butir | Status | Angka | Berkas bukti |
|---|---|---|---|---|
| A | Topologi terbangun | LULUS | 8 switch, 8 tautan, 8 host | topo_A_ports.txt |
| A | Mode kegagalan | LULUS | 8 switch secure | failmode_A.txt |
| A | Jalur dan aturan (A-k0) | LULUS | 42 aturan cocok, OD terputus: - | paths_A-k0.json, flows_A-k0.txt |
| A | Keterjangkauan baseline | LULUS | R_OD 100%, ping 8/8 | reachability_A-k0.csv |
| A | Simpangan utilisasi (A-k0) | LULUS | simpangan maksimum 0.006 poin (batas 0.1) | link_counter_raw.csv |
| A | Trafik melewati jalur (A-k0) | LULUS | 15 arah terpakai bertambah; tautan gagal tidak bertambah: n/a | link_counter_raw.csv |
| A | Jalur dan aturan (A-k1-01) | LULUS | 46 aturan cocok, OD terputus: - | paths_A-k1-01.json, flows_A-k1-01.txt |
| A | Kegagalan tautan (A-k1-01) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_A-k1-01.txt |
| A | R_OD graf cocok ping (A-k1-01) | LULUS | R_OD 100%, ping 8/8 | reachability_A-k1-01.csv |
| A | Simpangan utilisasi (A-k1-01) | LULUS | simpangan maksimum 0.016 poin (batas 0.1) | link_counter_raw.csv |
| A | Trafik melewati jalur (A-k1-01) | LULUS | 14 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| A | Jalur dan aturan (A-k1-02) | LULUS | 24 aturan cocok, OD terputus: ['OD-3', 'OD-4', 'OD-5'] | paths_A-k1-02.json, flows_A-k1-02.txt |
| A | Kegagalan tautan (A-k1-02) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_A-k1-02.txt |
| A | R_OD graf cocok ping (A-k1-02) | LULUS | R_OD 62.5%, ping 5/8 | reachability_A-k1-02.csv |
| A | Simpangan utilisasi (A-k1-02) | LULUS | simpangan maksimum 0.001 poin (batas 0.1) | link_counter_raw.csv |
| A | Trafik melewati jalur (A-k1-02) | LULUS | 12 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| A | Counter terhadap iperf3 | LULUS | rasio 1.0301 (target 1.029 +- 0.005) | validation_cases_A.csv |
| A | Aliran tunggal | LULUS | 99.26% dari bw (batas >= 99.0%) | validation_cases_A.csv |
| A | Batas atas beban terbawa | SEBAGIAN | terbawa 99.44% pada s2->s3, diterima 48.27 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0; paket dibuang tidak tercatat | kasus/A_C50_batas_atas/tc_qdisc.txt |
| A | Kemacetan di tengah jalur | SEBAGIAN | terbawa 99.63% pada s1->s8, diterima 48.35 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0; paket dibuang tidak tercatat | kasus/A_C50_macet_tengah/tc_qdisc.txt |
| A | Fidelity CPU VM (trafik_tinggi) | LULUS | idle VM minimum 75.95%, laju diterima minimum 99.867%, WCLL 77.177% (hitungan 77.175%, selisih 0.002 poin) | cpu_validasi.log |
| A | Fidelity CPU VM (trafik_tinggi_k1) | LULUS | idle VM minimum 75.14%, laju diterima minimum 99.867%, WCLL 96.472% (hitungan 96.469%, selisih 0.003 poin) | cpu_validasi.log |
| B | Topologi terbangun | LULUS | 8 switch, 10 tautan, 8 host | topo_B_ports.txt |
| B | Mode kegagalan | LULUS | 8 switch secure | failmode_B.txt |
| B | Jalur dan aturan (B-k0) | LULUS | 42 aturan cocok, OD terputus: - | paths_B-k0.json, flows_B-k0.txt |
| B | Keterjangkauan baseline | LULUS | R_OD 100%, ping 8/8 | reachability_B-k0.csv |
| B | Simpangan utilisasi (B-k0) | LULUS | simpangan maksimum 0.001 poin (batas 0.1) | link_counter_raw.csv |
| B | Trafik melewati jalur (B-k0) | LULUS | 15 arah terpakai bertambah; tautan gagal tidak bertambah: n/a | link_counter_raw.csv |
| B | Jalur dan aturan (B-k1-01) | LULUS | 46 aturan cocok, OD terputus: - | paths_B-k1-01.json, flows_B-k1-01.txt |
| B | Kegagalan tautan (B-k1-01) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_B-k1-01.txt |
| B | R_OD graf cocok ping (B-k1-01) | LULUS | R_OD 100%, ping 8/8 | reachability_B-k1-01.csv |
| B | Simpangan utilisasi (B-k1-01) | LULUS | simpangan maksimum 0.001 poin (batas 0.1) | link_counter_raw.csv |
| B | Trafik melewati jalur (B-k1-01) | LULUS | 14 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| B | Jalur dan aturan (B-k1-02) | LULUS | 46 aturan cocok, OD terputus: - | paths_B-k1-02.json, flows_B-k1-02.txt |
| B | Kegagalan tautan (B-k1-02) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_B-k1-02.txt |
| B | R_OD graf cocok ping (B-k1-02) | LULUS | R_OD 100%, ping 8/8 | reachability_B-k1-02.csv |
| B | Simpangan utilisasi (B-k1-02) | LULUS | simpangan maksimum 0.002 poin (batas 0.1) | link_counter_raw.csv |
| B | Trafik melewati jalur (B-k1-02) | LULUS | 14 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| B | Counter terhadap iperf3 | LULUS | rasio 1.0301 (target 1.029 +- 0.005) | validation_cases_B.csv |
| B | Aliran tunggal | LULUS | 99.05% dari bw (batas >= 99.0%) | validation_cases_B.csv |
| B | Batas atas beban terbawa | SEBAGIAN | terbawa 99.50% pada s1->s2, diterima 48.29 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0; paket dibuang tidak tercatat | kasus/B_C50_batas_atas/tc_qdisc.txt |
| B | Kemacetan di tengah jalur | SEBAGIAN | terbawa 99.44% pada s1->s8, diterima 48.27 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0; paket dibuang tidak tercatat | kasus/B_C50_macet_tengah/tc_qdisc.txt |
| B | Fidelity CPU VM (trafik_tinggi) | LULUS | idle VM minimum 74.23%, laju diterima minimum 99.863%, WCLL 77.17% (hitungan 77.175%, selisih 0.005 poin) | cpu_validasi.log |
| B | Fidelity CPU VM (trafik_tinggi_k1) | LULUS | idle VM minimum 80.72%, laju diterima minimum 99.855%, WCLL 96.464% (hitungan 96.469%, selisih 0.005 poin) | cpu_validasi.log |
| A | Fidelity CPU laptop (trafik_tinggi) | LULUS | idle minimum 24.31%, rerata 41.2%, QEMU maks 127.92% | validation_host.csv |
| A | Fidelity CPU laptop (trafik_tinggi_k1) | LULUS | idle minimum 13.54%, rerata 18.1%, QEMU maks 160.9% | validation_host.csv |
| B | Fidelity CPU laptop (trafik_tinggi) | LULUS | idle minimum 22.92%, rerata 34.0%, QEMU maks 135.87% | validation_host.csv |
| B | Fidelity CPU laptop (trafik_tinggi_k1) | LULUS | idle minimum 21.83%, rerata 34.6%, QEMU maks 135.92% | validation_host.csv |
| A | Pemetaan port (A-k0) | LULUS | saat diam: selisih tx/rx maksimum 0.00000%, 0 byte (batas 0.1%) | pemetaan_A-k0.csv |
| A | Pemetaan port (A-k1-01) | LULUS | saat diam: selisih tx/rx maksimum 0.00000%, 0 byte (batas 0.1%) | pemetaan_A-k1-01.csv |
| A | Pemetaan port (A-k1-02) | LULUS | saat diam: selisih tx/rx maksimum 0.00000%, 0 byte (batas 0.1%) | pemetaan_A-k1-02.csv |
| B | Pemetaan port (B-k0) | LULUS | saat diam: selisih tx/rx maksimum 0.00000%, 0 byte (batas 0.1%) | pemetaan_B-k0.csv |
| B | Pemetaan port (B-k1-01) | LULUS | saat diam: selisih tx/rx maksimum 0.00000%, 0 byte (batas 0.1%) | pemetaan_B-k1-01.csv |
| B | Pemetaan port (B-k1-02) | LULUS | saat diam: selisih tx/rx maksimum 0.00000%, 0 byte (batas 0.1%) | pemetaan_B-k1-02.csv |
