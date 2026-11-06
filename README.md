# wcll-lab

Prototipe CLI delapan modul (Tabel 3.7 Bab 3) untuk evaluasi WCLL di Mininet/OVS.

    python3 -m unittest discover -s tests            # uji tanpa root
    sudo python3 cli.py --config-dir config/smoke build --topo S
    sudo python3 cli.py --config-dir config/smoke run --all
    sudo python3 cli.py --config-dir config/smoke analyze

Catatan implementasi:

- ARP dipasang statis (`net.staticArp()`), sehingga flow rule cukup mencocokkan IP.
- Jalur satu pasangan host sama untuk kedua arah, agar flow rule tidak bertentangan.
- OD yang terputus tidak diberi proses iperf3; laju diterima dan loss-nya kosong,
  dan pasangan itu tercatat di reachability.csv.
- Berkas di luar Tabel 3.9: `logs/<run_id>/` (linimasa, mpstat, tc, flows, JSON iperf3),
  `data/raw/paths/`, dan berkas `agregat_*`, `u_maks`, `clf`, `n_theta`,
  `utilisasi_diminta` di `data/processed/`.
