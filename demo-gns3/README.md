# Demo progres WCLL di GNS3

Versi kecil yang terlihat di kanvas GNS3: 5 switch OVS dan 4 host dalam node Docker.
**Hasilnya berlabel DEMO dan bukan data Bab 4.** Eksperimen skripsi tetap Mininet/OVS di VM `mininet-lab`.

## Menjalankan

    cd ~/skripsi-gns3
    python3 demo/demo.py jalankan

Ketik angka lalu Enter:

| Pilihan | Skenario | Yang terlihat |
|---|---|---|
| 1 | k = 0, baseline | WCLL sekitar 62%, R_OD 100% |
| 2 | k = 1, s1-s2 gagal | Trafik pindah, WCLL naik ke sekitar 93%, R_OD tetap 100% |
| 3 | k = 1, s2-s5 gagal (bridge) | WCLL turun ke sekitar 31%, tetapi R_OD 50% |
| 4 | k = 2, s1-s2 dan s3-s4 gagal | WCLL sekitar 31%, R_OD 25% |
| q | Keluar | Trafik berhenti, node tetap menyala |

Sesudah selesai: `python3 demo/demo.py berhenti`. `python3 demo/demo.py otomatis` menjalankan semuanya dan menyimpan `demo/hasil/`.

## Yang berbeda dari eksperimen skripsi

| | Demo | Skripsi (Bab 3) |
|---|---|---|
| Node | Docker di GNS3, OVS userspace | Mininet + OVS di VM |
| Topologi | 5 switch, 5 tautan | 8 switch, 8 dan 10 tautan |
| C_e dan laju | 2 Mbit/s, 0,6 Mbit/s per OD | 50 Mbit/s, sesuai pilot |
| Trafik | Generator UDP kecil (`image/udpgen.c`) | iperf3 |
| Kegagalan | `ip link down` di kedua ujung + suspend GNS3 | `configLinkStatus` |
| Pengukuran | Sekali lewat, tanpa repetisi | Sesuai Pilot 3 dan 4 |

Warna tautan: hijau < 33%, kuning 33-67%, jingga 67-90%, merah > 90%, abu-abu putus-putus = gagal.
