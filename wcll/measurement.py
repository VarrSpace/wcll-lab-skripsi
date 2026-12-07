"""Measurement Module (Tabel 3.7, Bab 3.7.3).

Hanya membaca counter byte port OVS lewat dump-ports dan tidak mengubah keadaan
jaringan. Stempel waktu diambil di sisi pengambil sampel.
"""
import re
import subprocess
import time

OFCTL = ["ovs-ofctl", "-O", "OpenFlow13", "--no-names"]

PORT_RE = re.compile(
    r"port\s+(?P<port>\d+):\s+rx pkts=\S+,\s*bytes=(?P<rx>\S+?),\s*drop=\S+?,.*?"
    r"tx pkts=\S+,\s*bytes=(?P<tx>\S+?),\s*drop=(?P<txdrop>\S+?),",
    re.DOTALL,
)


def _number(text):
    return int(text) if text.isdigit() else None


def parse_dump_ports(text):
    """{nomor_port: {tx_bytes, rx_bytes, tx_dropped}}; port LOCAL diabaikan."""
    stats = {}
    for m in PORT_RE.finditer(text):
        stats[int(m["port"])] = {
            "tx_bytes": _number(m["tx"]), "rx_bytes": _number(m["rx"]),
            "tx_dropped": _number(m["txdrop"]),
        }
    return stats


def read_switch(sw, timing=None):
    """(waktu tengah pembacaan, statistik port). Bila timing diberikan, waktu mulai dan selesai dicatat."""
    before = time.time()
    out = subprocess.check_output(OFCTL + ["dump-ports", sw], text=True)
    after = time.time()
    if timing is not None:
        timing.append({"switch": sw, "t_mulai": f"{before:.6f}", "t_selesai": f"{after:.6f}"})
    return (before + after) / 2, parse_dump_ports(out)


def sample_once(switches, ports, run_id, scenario_id, timing=None):
    """Satu sampel penghitung untuk seluruh tautan antar-switch.

    Switch dibaca berurutan, sehingga waktu baca antar-switch berselisih puluhan milidetik. Stempel waktu
    baris tautan adalah rerata waktu baca kedua switch ujungnya; waktu baca per switch dicatat terpisah
    (timing) tanpa mengubah skema link_counter_raw.csv. Port yang hilang atau penghitung yang tidak
    terbaca menimbulkan galat, sehingga run dicatat GAGAL dan tidak diam-diam memakai nilai kosong.
    """
    readings = {sw: read_switch(sw, timing) for sw in switches}
    rows = []
    for link in ports["links"]:
        a_time, a_stats = readings[link["endpoint_a"]]
        b_time, b_stats = readings[link["endpoint_b"]]
        missing = [f"{sw}:{port}" for sw, port, stats in ((link["endpoint_a"], link["ovs_port_a"], a_stats),
                                                         (link["endpoint_b"], link["ovs_port_b"], b_stats))
                   if port not in stats or stats[port]["tx_bytes"] is None]
        if missing:
            raise RuntimeError(f"penghitung port tidak terbaca: {', '.join(missing)}")
        a, b = a_stats[link["ovs_port_a"]], b_stats[link["ovs_port_b"]]
        rows.append({
            "timestamp": f"{(a_time + b_time) / 2:.6f}", "run_id": run_id, "scenario_id": scenario_id,
            "link_id": link["link_id"], "endpoint_a": link["endpoint_a"], "endpoint_b": link["endpoint_b"],
            "iface_a": link["iface_a"], "iface_b": link["iface_b"],
            "ovs_port_a": link["ovs_port_a"], "ovs_port_b": link["ovs_port_b"],
            "tx_bytes_a": a["tx_bytes"], "rx_bytes_a": a["rx_bytes"],
            "tx_bytes_b": b["tx_bytes"], "rx_bytes_b": b["rx_bytes"],
            "tx_dropped_a": a["tx_dropped"], "tx_dropped_b": b["tx_dropped"],
        })
    return rows


def run_window(switches, ports, run_id, scenario_id, window_s, interval_s, timing=None):
    """Sampel pada awal jendela, tiap interval, dan akhir jendela (jadwal tanpa drift).

    Utilisasi dihitung dari stempel waktu aktual sampel pertama dan terakhir, bukan dari interval nominal,
    sehingga keterlambatan jadwal tidak menggeser hasil. timing (opsional) menerima waktu baca per switch.
    """
    start = time.monotonic()
    count = int(round(window_s / interval_s))
    rows = []
    for i in range(count + 1):
        delay = start + i * interval_s - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        part = [] if timing is not None else None
        rows.extend(sample_once(switches, ports, run_id, scenario_id, part))
        if timing is not None:
            timing.extend(dict(r, sampel=i) for r in part)
    return rows
