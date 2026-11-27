# Laporan validasi (Tabel 3.10)

Commit: e25a5412c001f94c50422d34939c1cc49e56eb0e

| Topologi | Butir | Status | Angka | Berkas bukti |
|---|---|---|---|---|
| A | Topologi terbangun | LULUS | 8 switch, 8 tautan, 8 host | topo_A_ports.txt |
| A | Mode kegagalan | LULUS | 8 switch secure | failmode_A.txt |
| A | Jalur dan aturan (A-k0) | LULUS | 42 aturan cocok, OD terputus: - | paths_A-k0.json, flows_A-k0.txt |
| A | Keterjangkauan baseline | LULUS | R_OD 100%, ping 8/8 | reachability_A-k0.csv |
| A | Trafik melewati jalur (A-k0) | LULUS | 15 arah terpakai bertambah; tautan gagal tidak bertambah: n/a | link_counter_raw.csv |
| A | Pemetaan port (A-k0) | LULUS | selisih tx/rx maksimum 0.0495% (batas 0.1%) | link_counter_raw.csv |
| A | Jalur dan aturan (A-k1-01) | LULUS | 46 aturan cocok, OD terputus: - | paths_A-k1-01.json, flows_A-k1-01.txt |
| A | Kegagalan tautan (A-k1-01) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_A-k1-01.txt |
| A | R_OD graf cocok ping (A-k1-01) | LULUS | R_OD 100%, ping 8/8 | reachability_A-k1-01.csv |
| A | Trafik melewati jalur (A-k1-01) | LULUS | 14 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| A | Pemetaan port (A-k1-01) | LULUS | selisih tx/rx maksimum 0.0371% (batas 0.1%) | link_counter_raw.csv |
| A | Jalur dan aturan (A-k1-02) | LULUS | 24 aturan cocok, OD terputus: ['OD-3', 'OD-4', 'OD-5'] | paths_A-k1-02.json, flows_A-k1-02.txt |
| A | Kegagalan tautan (A-k1-02) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_A-k1-02.txt |
| A | R_OD graf cocok ping (A-k1-02) | LULUS | R_OD 62.5%, ping 5/8 | reachability_A-k1-02.csv |
| A | Trafik melewati jalur (A-k1-02) | LULUS | 12 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| A | Pemetaan port (A-k1-02) | LULUS | selisih tx/rx maksimum 0.0371% (batas 0.1%) | link_counter_raw.csv |
| A | Counter terhadap iperf3 | LULUS | rasio 1.0302 (target 1.029 +- 0.005) | validation_cases_A.csv |
| A | Aliran tunggal | LULUS | 99.43% dari bw (batas >= 99.0%) | validation_cases_A.csv |
| A | Batas atas beban terbawa | LULUS | terbawa 99.48% pada s1->s2, diterima 48.25 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0 | kasus/A_C50_batas_atas/tc_qdisc.txt |
| A | Kemacetan di tengah jalur | LULUS | terbawa 99.47% pada s2->s1, diterima 48.29 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0 | kasus/A_C50_macet_tengah/tc_qdisc.txt |
| A | Fidelity CPU VM (trafik_tinggi) | LULUS | idle VM minimum 74.23%, laju diterima minimum 99.853%, WCLL 77.171% | cpu_validasi.log |
| A | Fidelity CPU VM (trafik_tinggi_k1) | LULUS | idle VM minimum 80.0%, laju diterima minimum 99.876%, WCLL 96.468% | cpu_validasi.log |
| B | Topologi terbangun | LULUS | 8 switch, 10 tautan, 8 host | topo_B_ports.txt |
| B | Mode kegagalan | LULUS | 8 switch secure | failmode_B.txt |
| B | Jalur dan aturan (B-k0) | LULUS | 42 aturan cocok, OD terputus: - | paths_B-k0.json, flows_B-k0.txt |
| B | Keterjangkauan baseline | LULUS | R_OD 100%, ping 8/8 | reachability_B-k0.csv |
| B | Trafik melewati jalur (B-k0) | LULUS | 15 arah terpakai bertambah; tautan gagal tidak bertambah: n/a | link_counter_raw.csv |
| B | Pemetaan port (B-k0) | LULUS | selisih tx/rx maksimum 0.0371% (batas 0.1%) | link_counter_raw.csv |
| B | Jalur dan aturan (B-k1-01) | LULUS | 46 aturan cocok, OD terputus: - | paths_B-k1-01.json, flows_B-k1-01.txt |
| B | Kegagalan tautan (B-k1-01) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_B-k1-01.txt |
| B | R_OD graf cocok ping (B-k1-01) | LULUS | R_OD 100%, ping 8/8 | reachability_B-k1-01.csv |
| B | Trafik melewati jalur (B-k1-01) | LULUS | 14 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| B | Pemetaan port (B-k1-01) | GAGAL | selisih tx/rx maksimum 0.2229% (batas 0.1%) | link_counter_raw.csv |
| B | Jalur dan aturan (B-k1-02) | LULUS | 46 aturan cocok, OD terputus: - | paths_B-k1-02.json, flows_B-k1-02.txt |
| B | Kegagalan tautan (B-k1-02) | LULUS | penanda: LINK_DOWN, PORT_DOWN | fail_B-k1-02.txt |
| B | R_OD graf cocok ping (B-k1-02) | LULUS | R_OD 100%, ping 8/8 | reachability_B-k1-02.csv |
| B | Trafik melewati jalur (B-k1-02) | LULUS | 14 arah terpakai bertambah; tautan gagal tidak bertambah: True | link_counter_raw.csv |
| B | Pemetaan port (B-k1-02) | LULUS | selisih tx/rx maksimum 0.0247% (batas 0.1%) | link_counter_raw.csv |
| B | Counter terhadap iperf3 | LULUS | rasio 1.0301 (target 1.029 +- 0.005) | validation_cases_B.csv |
| B | Aliran tunggal | LULUS | 99.43% dari bw (batas >= 99.0%) | validation_cases_B.csv |
| B | Batas atas beban terbawa | LULUS | terbawa 99.39% pada s1->s2, diterima 48.26 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0 | kasus/B_C50_batas_atas/tc_qdisc.txt |
| B | Kemacetan di tengah jalur | LULUS | terbawa 99.52% pada s1->s8, diterima 48.31 dari 60.00 Mbit/s, loss iperf3 maks 0.0%, tc dropped 0, tx_dropped OVS 0 | kasus/B_C50_macet_tengah/tc_qdisc.txt |
| B | Fidelity CPU VM (trafik_tinggi) | LULUS | idle VM minimum 74.56%, laju diterima minimum 99.865%, WCLL 77.177% | cpu_validasi.log |
| B | Fidelity CPU VM (trafik_tinggi_k1) | LULUS | idle VM minimum 51.55%, laju diterima minimum 99.839%, WCLL 96.184% | cpu_validasi.log |
| A | Fidelity CPU laptop (trafik_tinggi) | LULUS | idle minimum 20.95%, rerata 36.7%, QEMU maks 139.91% | validation_host.csv |
| A | Fidelity CPU laptop (trafik_tinggi_k1) | LULUS | idle minimum 19.11%, rerata 31.9%, QEMU maks 140.88% | validation_host.csv |
| B | Fidelity CPU laptop (trafik_tinggi) | LULUS | idle minimum 23.17%, rerata 36.2%, QEMU maks 134.86% | validation_host.csv |
| B | Fidelity CPU laptop (trafik_tinggi_k1) | LULUS | idle minimum 2.58%, rerata 28.3%, QEMU maks 138.92% | validation_host.csv |
