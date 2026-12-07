"""Result Export Module: skema berkas tetap sesuai Tabel 3.12 Bab III (nomor lama: Tabel 3.9).

Berkas mentah hanya ditambah per baris, tidak pernah ditulis ulang.
"""
import csv
import os
from pathlib import Path

SCHEMA = {
    "run_metadata.csv": ["run_id", "timestamp_mulai", "timestamp_selesai", "topologi", "scenario_id", "k",
                         "tingkat_trafik", "repetisi_ke", "seed", "commit_kode", "warmup_s", "durasi_ukur_s",
                         "interval_sampling_s", "catatan"],
    "failure_scenarios.csv": ["scenario_id", "topologi", "k", "tautan_gagal", "kelas_pemilihan", "alasan", "seed",
                              "tanggal_dibekukan"],
    "link_counter_raw.csv": ["timestamp", "run_id", "scenario_id", "link_id", "endpoint_a", "endpoint_b", "iface_a",
                             "iface_b", "ovs_port_a", "ovs_port_b", "tx_bytes_a", "rx_bytes_a", "tx_bytes_b",
                             "rx_bytes_b", "tx_dropped_a", "tx_dropped_b"],
    "link_utilization.csv": ["run_id", "link_id", "arah", "bitrate_bps", "kapasitas_bps", "utilisasi_pct",
                             "utilisasi_link_pct"],
    "wcll_summary.csv": ["run_id", "scenario_id", "topologi", "k", "tingkat_trafik", "wcll_pct", "link_wcll",
                         "delta_wcll_pp", "jumlah_pelanggaran_ambang"],
    "reachability.csv": ["run_id", "scenario_id", "pasangan_diuji", "pasangan_terjangkau", "r_od_pct",
                         "daftar_pasangan_terputus"],
    "traffic_endpoints.csv": ["run_id", "pasangan_od", "laju_diminta_bps", "laju_diterima_bps", "loss_pct"],
}


def append_rows(directory, filename, rows):
    """Tambah baris ke berkas mentah; kolom harus persis skema."""
    columns = SCHEMA[filename]
    path = Path(directory) / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    new_file = not path.exists()
    with open(path, "a", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="raise")
        if new_file:
            writer.writeheader()
        writer.writerows(rows)
    return path


def write_rows(path, rows, columns):
    """Tulis berkas log pendamping (bukan berkas skema Tabel 3.12), misalnya waktu baca per switch."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    return path


def write_table(path, frame, columns=None):
    """Tulis berkas terolah. Jika nama ada di skema, kolomnya diperiksa."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    columns = columns or SCHEMA.get(path.name) or list(frame.columns)
    if path.name in SCHEMA and list(columns) != SCHEMA[path.name]:
        raise ValueError(f"kolom {path.name} tidak sesuai Tabel 3.12")
    frame.reindex(columns=columns).to_csv(path, index=False)
    return path


def give_back_to_sudo_user(*paths):
    """Berkas yang dibuat lewat sudo dikembalikan ke pengguna pemanggil."""
    uid, gid = os.environ.get("SUDO_UID"), os.environ.get("SUDO_GID")
    if not uid:
        return
    for root in paths:
        root = Path(root)
        if not root.exists():
            continue
        os.chown(root, int(uid), int(gid))
        for base, dirs, files in os.walk(root):
            for name in dirs + files:
                os.chown(os.path.join(base, name), int(uid), int(gid))
