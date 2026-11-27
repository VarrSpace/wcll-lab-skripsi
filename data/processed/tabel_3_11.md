# Tabel 3.11 Audit Perbandingan Terkontrol (terisi)

| Parameter | Topologi A | Topologi B | Dikontrol? | Potensi bias | Mitigasi |
|---|---|---|---|---|---|
| Jumlah simpul | 8 | 8 | Ya | Perbedaan ukuran jaringan | Jumlah simpul disamakan |
| Kapasitas per tautan | 50 Mbit/s | 50 Mbit/s | Ya | Perbedaan batas atas utilisasi | Nilai C_e sama untuk seluruh tautan |
| Pasangan OD dan matriks trafik | 8 OD; 3.125/6.25/9.375 Mbit/s per OD | Sama dengan A | Ya | Beban berbeda bukan karena struktur | Pasangan dan proporsi laju sama |
| Mekanisme penerusan | Jalur terpendek (bobot 1) | Jalur terpendek (bobot 1) | Ya | Perbedaan pemecah seri | Aturan pemecah seri NetworkX yang sama dicatat (data/pilot/pilot1_tiebreak.csv) |
| Aturan pemilihan skenario | k=1: 8 (5 kritis, 3 acak); k=2: 5 (2 kritis+kritis, 2 kritis+acak, 1 acak+acak) | k=1: 10 (8 kritis, 2 acak); k=2: 5 (2 kritis+kritis, 2 kritis+acak, 1 acak+acak) | Ya | Skenario lebih ringan pada salah satu topologi | Kelas dan urutan pemilihan sama (m=2, acak+acak=1, seed 20261106); daftar dibekukan |
| Warm-up, jendela, interval sampling, repetisi | warm-up 15 s, jendela 60 s, interval 1 s, 5 repetisi | warm-up 15 s, jendela 60 s, interval 1 s, 5 repetisi | Ya | Variabilitas pengukuran berbeda | Parameter hasil uji pendahuluan sama |
| Kisi ambang θ | 33%, 67%, 80%, 90%, 100% | Sama dengan A | Ya | Ambang berbeda antartopologi | Kisi θ sama |
| Lingkungan komputasi | VM mininet-lab yang sama (2 vCPU, 4096 MB), Mininet 2.3.0, OVS 2.17.12, iperf3 3.9, NetworkX 2.4 | Sama dengan A | Ya | Fidelity berbeda | Perangkat dan versi perangkat lunak sama; idle CPU VM dan laptop dicatat per run |
| Jumlah tautan | 8 | 10 | Tidak | Lebih banyak tautan untuk membagi beban | Selisih 2 tautan dilaporkan pada setiap perbandingan |
| Kapasitas agregat | 400 Mbit/s | 500 Mbit/s | Tidak | WCLL berbeda karena kapasitas total berbeda | Selisih 100 Mbit/s dilaporkan; bahasa asosiasi |
| Multiplisitas jalur | rerata 1.250 jalur lepas per OD | rerata 2.000 | Tidak | Lebih banyak pilihan jalur pascakegagalan | Jalur saling lepas per pasangan OD dilaporkan |

Sumber: olahan penulis
