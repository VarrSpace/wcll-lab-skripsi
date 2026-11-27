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


def read_switch(sw):
    before = time.time()
    out = subprocess.check_output(OFCTL + ["dump-ports", sw], text=True)
    return (before + time.time()) / 2, parse_dump_ports(out)


def sample_once(switches, ports, run_id, scenario_id):
    readings = {sw: read_switch(sw) for sw in switches}
    rows = []
    for link in ports["links"]:
        a_time, a_stats = readings[link["endpoint_a"]]
        b_time, b_stats = readings[link["endpoint_b"]]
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


def run_window(switches, ports, run_id, scenario_id, window_s, interval_s):
    """Sampel pada awal jendela, tiap interval, dan akhir jendela (jadwal tanpa drift)."""
    start = time.monotonic()
    count = int(round(window_s / interval_s))
    rows = []
    for i in range(count + 1):
        delay = start + i * interval_s - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        rows.extend(sample_once(switches, ports, run_id, scenario_id))
    return rows
