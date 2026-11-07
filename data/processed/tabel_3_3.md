# Tabel 3.3 Karakteristik Topologi A dan Topologi B (terisi)

| Karakteristik | Topologi A | Topologi B | Dikontrol? | Keterangan |
|---|---|---|---|---|
| Jumlah simpul \|V\| | 8 switch | 8 switch | Ya | Simpul berupa switch virtual |
| Jumlah tautan \|E\| | 8 | 10 | Tidak | Variabel perancu |
| Sebaran derajat (min/maks/rerata) | 1/3/2.00 | 2/3/2.50 | Tidak | Sebaran konektivitas |
| Jumlah bridge | 4 (s1-s8;s2-s5;s3-s6;s4-s7) | 0 | Tidak | Tidak seluruh tautan merupakan bridge |
| Keberadaan siklus | Ya (1 siklus basis) | Ya (3 siklus basis) | Ya (syarat) | Syarat terjadinya redistribusi trafik |
| Konektivitas tautan λ(G) | 1 | 2 | Tidak | Jumlah tautan minimum yang memutus graf |
| Jalur saling lepas per pasangan OD | 1–2, rerata 1.25 (OD-1=1, OD-2=1, OD-3=1, OD-4=1, OD-5=1, OD-6=1, OD-7=2, OD-8=2) | 2–2, rerata 2.00 (OD-1=2, OD-2=2, OD-3=2, OD-4=2, OD-5=2, OD-6=2, OD-7=2, OD-8=2) | Tidak | Multiplisitas jalur; variabel perancu |
| Kapasitas per tautan C_e | 50 Mbit/s | 50 Mbit/s | Ya | Dibentuk melalui TCLink |
| Kapasitas agregat | 400 Mbit/s | 500 Mbit/s | Tidak | Variabel perancu |
| Pasangan OD dan matriks trafik | OD-1 h5→h7, OD-2 h7→h5, OD-3 h6→h8, OD-4 h8→h6, OD-5 h5→h8, OD-6 h6→h7, OD-7 h1→h3, OD-8 h3→h1 | Sama dengan Topologi A | Ya | Proporsi laju sama |

Jalur saling lepas untuk seluruh 28 pasangan host: A 1–2, rerata 1.21; B 2–3, rerata 2.07.

Sumber: olahan penulis (NetworkX 2.4, config/topo_*.yaml)
