# Perpindahan jalur pada skenario dengan R_OD 100% dan ΔWCLL ≠ 0

Sumber: `data/raw/paths/` (semua run), `tabel_rq4_peringkat_instance.csv` (taraf tinggi).
Isi berkas ini fakta jalur dan jumlah aliran per arah; penjelasan sebab ditulis penulis.
Jumlah aliran per arah dibandingkan dengan baseline topologi yang sama.

Fakta hitung untuk seluruh failure instance (`wcll_vs_aliran_maks.csv`): WCLL terukur sama dengan n_maks x laju per OD x 1,029 / C_e, dengan n_maks = jumlah aliran terbanyak pada satu arah tautan; selisih absolut terbesar 0.0033 poin pada 90 instance.

## A-k1-01 (gagal: s1-s2), ΔWCLL +19.295 poin, WCLL 96.470% di s3-s4

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-1 | s5-s2-s1-s4-s7 | s5-s2-s3-s4-s7 |
| OD-2 | s7-s4-s1-s2-s5 | s7-s4-s3-s2-s5 |
| OD-3 | s6-s3-s2-s1-s8 | s6-s3-s4-s1-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s1-s4-s3-s6 |
| OD-5 | s5-s2-s1-s8 | s5-s2-s3-s4-s1-s8 |
| OD-7 | s1-s2-s3 | s1-s4-s3 |
| OD-8 | s3-s2-s1 | s3-s4-s1 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s3->s4 | 1 (OD-6) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +4 |
| s4->s3 | 0 (-) | 3 (OD-2;OD-4;OD-7) | +3 |
| s4->s1 | 1 (OD-2) | 3 (OD-3;OD-5;OD-8) | +2 |
| s1->s4 | 1 (OD-1) | 2 (OD-4;OD-7) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 1 (OD-2) | -1 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 0 (-) | -3 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 0 (-) | -4 |

## A-k1-08 (gagal: s3-s4), ΔWCLL +19.293 poin, WCLL 96.468% di s1-s2

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-6 | s6-s3-s4-s7 | s6-s3-s2-s1-s4-s7 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s1->s4 | 1 (OD-1) | 2 (OD-1;OD-6) | +1 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 3 (OD-3;OD-6;OD-8) | +1 |
| s3->s4 | 1 (OD-6) | 0 (-) | -1 |

## A-k1-06 (gagal: s1-s4), ΔWCLL -19.292 poin, WCLL 57.882% di s1-s2;s2-s3

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-1 | s5-s2-s1-s4-s7 | s5-s2-s3-s4-s7 |
| OD-2 | s7-s4-s1-s2-s5 | s7-s4-s3-s2-s5 |

Aliran terbanyak pada satu arah: baseline 4, skenario 3.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s2->s3 | 2 (OD-4;OD-7) | 3 (OD-1;OD-4;OD-7) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 3 (OD-2;OD-3;OD-8) | +1 |
| s3->s4 | 1 (OD-6) | 2 (OD-1;OD-6) | +1 |
| s4->s3 | 0 (-) | 1 (OD-2) | +1 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 2 (OD-4;OD-7) | -1 |
| s1->s4 | 1 (OD-1) | 0 (-) | -1 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 3 (OD-3;OD-5;OD-8) | -1 |
| s4->s1 | 1 (OD-2) | 0 (-) | -1 |

## A-k1-07 (gagal: s2-s3), ΔWCLL -19.292 poin, WCLL 57.883% di s1-s4;s3-s4

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-3 | s6-s3-s2-s1-s8 | s6-s3-s4-s1-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s1-s4-s3-s6 |
| OD-7 | s1-s2-s3 | s1-s4-s3 |
| OD-8 | s3-s2-s1 | s3-s4-s1 |

Aliran terbanyak pada satu arah: baseline 4, skenario 3.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s1->s4 | 1 (OD-1) | 3 (OD-1;OD-4;OD-7) | +2 |
| s3->s4 | 1 (OD-6) | 3 (OD-3;OD-6;OD-8) | +2 |
| s4->s1 | 1 (OD-2) | 3 (OD-2;OD-3;OD-8) | +2 |
| s4->s3 | 0 (-) | 2 (OD-4;OD-7) | +2 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 1 (OD-2) | -2 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 2 (OD-1;OD-5) | -2 |
| s2->s3 | 2 (OD-4;OD-7) | 0 (-) | -2 |
| s3->s2 | 2 (OD-3;OD-8) | 0 (-) | -2 |

## B-k1-05 (gagal: s3-s6), ΔWCLL +19.296 poin, WCLL 96.471% di s1-s2

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-3 | s6-s3-s2-s1-s8 | s6-s5-s2-s1-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s1-s2-s5-s6 |
| OD-6 | s6-s3-s4-s7 | s6-s5-s2-s1-s4-s7 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s5->s2 | 2 (OD-1;OD-5) | 4 (OD-1;OD-3;OD-5;OD-6) | +2 |
| s6->s5 | 0 (-) | 2 (OD-3;OD-6) | +2 |
| s1->s4 | 1 (OD-1) | 2 (OD-1;OD-6) | +1 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +1 |
| s2->s5 | 1 (OD-2) | 2 (OD-2;OD-4) | +1 |
| s5->s6 | 0 (-) | 1 (OD-4) | +1 |
| s2->s3 | 2 (OD-4;OD-7) | 1 (OD-7) | -1 |
| s3->s2 | 2 (OD-3;OD-8) | 1 (OD-8) | -1 |
| s3->s4 | 1 (OD-6) | 0 (-) | -1 |
| s3->s6 | 1 (OD-4) | 0 (-) | -1 |
| s6->s3 | 2 (OD-3;OD-6) | 0 (-) | -2 |

## B-k1-01 (gagal: s1-s2), ΔWCLL +19.295 poin, WCLL 96.470% di s3-s4

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-1 | s5-s2-s1-s4-s7 | s5-s2-s3-s4-s7 |
| OD-2 | s7-s4-s1-s2-s5 | s7-s4-s3-s2-s5 |
| OD-3 | s6-s3-s2-s1-s8 | s6-s3-s4-s1-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s1-s4-s3-s6 |
| OD-5 | s5-s2-s1-s8 | s5-s2-s3-s4-s1-s8 |
| OD-7 | s1-s2-s3 | s1-s4-s3 |
| OD-8 | s3-s2-s1 | s3-s4-s1 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s3->s4 | 1 (OD-6) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +4 |
| s4->s3 | 0 (-) | 3 (OD-2;OD-4;OD-7) | +3 |
| s4->s1 | 1 (OD-2) | 3 (OD-3;OD-5;OD-8) | +2 |
| s1->s4 | 1 (OD-1) | 2 (OD-4;OD-7) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 1 (OD-2) | -1 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 0 (-) | -3 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 0 (-) | -4 |

## B-k2-01 (gagal: s1-s2;s1-s8), ΔWCLL +19.295 poin, WCLL 96.470% di s3-s4

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-1 | s5-s2-s1-s4-s7 | s5-s2-s3-s4-s7 |
| OD-2 | s7-s4-s1-s2-s5 | s7-s4-s3-s2-s5 |
| OD-3 | s6-s3-s2-s1-s8 | s6-s3-s4-s7-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s7-s4-s3-s6 |
| OD-5 | s5-s2-s1-s8 | s5-s2-s3-s4-s7-s8 |
| OD-7 | s1-s2-s3 | s1-s4-s3 |
| OD-8 | s3-s2-s1 | s3-s4-s1 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s3->s4 | 1 (OD-6) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +4 |
| s4->s3 | 0 (-) | 3 (OD-2;OD-4;OD-7) | +3 |
| s4->s7 | 2 (OD-1;OD-6) | 4 (OD-1;OD-3;OD-5;OD-6) | +2 |
| s7->s8 | 0 (-) | 2 (OD-3;OD-5) | +2 |
| s7->s4 | 1 (OD-2) | 2 (OD-2;OD-4) | +1 |
| s8->s7 | 0 (-) | 1 (OD-4) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 1 (OD-2) | -1 |
| s8->s1 | 1 (OD-4) | 0 (-) | -1 |
| s1->s8 | 2 (OD-3;OD-5) | 0 (-) | -2 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 0 (-) | -3 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 0 (-) | -4 |

## B-k1-02 (gagal: s3-s4), ΔWCLL +19.294 poin, WCLL 96.469% di s1-s2

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-6 | s6-s3-s4-s7 | s6-s3-s2-s1-s4-s7 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s1->s4 | 1 (OD-1) | 2 (OD-1;OD-6) | +1 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 3 (OD-3;OD-6;OD-8) | +1 |
| s3->s4 | 1 (OD-6) | 0 (-) | -1 |

## B-k1-06 (gagal: s4-s7), ΔWCLL +19.294 poin, WCLL 96.469% di s1-s2

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-1 | s5-s2-s1-s4-s7 | s5-s2-s1-s8-s7 |
| OD-2 | s7-s4-s1-s2-s5 | s7-s8-s1-s2-s5 |
| OD-6 | s6-s3-s4-s7 | s6-s3-s2-s1-s8-s7 |

Aliran terbanyak pada satu arah: baseline 4, skenario 5.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s1->s8 | 2 (OD-3;OD-5) | 4 (OD-1;OD-3;OD-5;OD-6) | +2 |
| s8->s7 | 0 (-) | 2 (OD-1;OD-6) | +2 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 5 (OD-1;OD-3;OD-5;OD-6;OD-8) | +1 |
| s3->s2 | 2 (OD-3;OD-8) | 3 (OD-3;OD-6;OD-8) | +1 |
| s7->s8 | 0 (-) | 1 (OD-2) | +1 |
| s8->s1 | 1 (OD-4) | 2 (OD-2;OD-4) | +1 |
| s1->s4 | 1 (OD-1) | 0 (-) | -1 |
| s3->s4 | 1 (OD-6) | 0 (-) | -1 |
| s4->s1 | 1 (OD-2) | 0 (-) | -1 |
| s7->s4 | 1 (OD-2) | 0 (-) | -1 |
| s4->s7 | 2 (OD-1;OD-6) | 0 (-) | -2 |

## B-k2-05 (gagal: s2-s3;s1-s4), ΔWCLL -19.292 poin, WCLL 57.883% di s1-s2;s2-s5;s3-s6

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-1 | s5-s2-s1-s4-s7 | s5-s2-s1-s8-s7 |
| OD-2 | s7-s4-s1-s2-s5 | s7-s8-s1-s2-s5 |
| OD-3 | s6-s3-s2-s1-s8 | s6-s3-s4-s7-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s7-s4-s3-s6 |
| OD-7 | s1-s2-s3 | s1-s2-s5-s6-s3 |
| OD-8 | s3-s2-s1 | s3-s6-s5-s2-s1 |

Aliran terbanyak pada satu arah: baseline 4, skenario 3.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s7->s8 | 0 (-) | 2 (OD-2;OD-3) | +2 |
| s8->s7 | 0 (-) | 2 (OD-1;OD-4) | +2 |
| s2->s5 | 1 (OD-2) | 2 (OD-2;OD-7) | +1 |
| s3->s4 | 1 (OD-6) | 2 (OD-3;OD-6) | +1 |
| s3->s6 | 1 (OD-4) | 2 (OD-4;OD-8) | +1 |
| s4->s3 | 0 (-) | 1 (OD-4) | +1 |
| s5->s2 | 2 (OD-1;OD-5) | 3 (OD-1;OD-5;OD-8) | +1 |
| s5->s6 | 0 (-) | 1 (OD-7) | +1 |
| s6->s3 | 2 (OD-3;OD-6) | 3 (OD-3;OD-6;OD-7) | +1 |
| s6->s5 | 0 (-) | 1 (OD-8) | +1 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 2 (OD-2;OD-7) | -1 |
| s1->s4 | 1 (OD-1) | 0 (-) | -1 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 3 (OD-1;OD-5;OD-8) | -1 |
| s4->s1 | 1 (OD-2) | 0 (-) | -1 |
| s2->s3 | 2 (OD-4;OD-7) | 0 (-) | -2 |
| s3->s2 | 2 (OD-3;OD-8) | 0 (-) | -2 |

## B-k1-09 (gagal: s2-s3), ΔWCLL -19.293 poin, WCLL 57.882% di s1-s4;s3-s4

| OD | Jalur baseline | Jalur skenario |
|---|---|---|
| OD-3 | s6-s3-s2-s1-s8 | s6-s3-s4-s1-s8 |
| OD-4 | s8-s1-s2-s3-s6 | s8-s1-s4-s3-s6 |
| OD-7 | s1-s2-s3 | s1-s4-s3 |
| OD-8 | s3-s2-s1 | s3-s4-s1 |

Aliran terbanyak pada satu arah: baseline 4, skenario 3.

| Arah | Aliran baseline | Aliran skenario | Selisih |
|---|---|---|---|
| s1->s4 | 1 (OD-1) | 3 (OD-1;OD-4;OD-7) | +2 |
| s3->s4 | 1 (OD-6) | 3 (OD-3;OD-6;OD-8) | +2 |
| s4->s1 | 1 (OD-2) | 3 (OD-2;OD-3;OD-8) | +2 |
| s4->s3 | 0 (-) | 2 (OD-4;OD-7) | +2 |
| s1->s2 | 3 (OD-2;OD-4;OD-7) | 1 (OD-2) | -2 |
| s2->s1 | 4 (OD-1;OD-3;OD-5;OD-8) | 2 (OD-1;OD-5) | -2 |
| s2->s3 | 2 (OD-4;OD-7) | 0 (-) | -2 |
| s3->s2 | 2 (OD-3;OD-8) | 0 (-) | -2 |
