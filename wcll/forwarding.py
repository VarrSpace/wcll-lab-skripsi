"""Path/Forwarding Module (Tabel 3.7, Bab 3.6.1).

Satu-satunya modul yang mengubah aturan penerusan OVS. Jalur terpendek dihitung
pada G tanpa F_s, pasangan tanpa jalur dicatat dan tidak dipaksakan.

Jalur per pasangan host dihitung sekali pada urutan kanonis (terurut) dan dipakai
untuk kedua arah. Dengan begitu OD h5->h7 dan h7->h5 tidak bisa memilih jalur
berbiaya sama yang berbeda dan menghasilkan flow rule yang bertentangan.
"""
import re
import subprocess

import networkx as nx

OFCTL = ["ovs-ofctl", "-O", "OpenFlow13", "--no-names"]
PRIORITY = 100


def compute_paths(td, failed, od_pairs):
    """Langkah 1-5: kembalikan {od_id: [switch...]} dan daftar OD terputus."""
    active = td.graph()
    active.remove_edges_from(failed)
    cache = {}
    paths, unreachable = {}, []
    for od in od_pairs:
        a, b = td.hosts[od["src"]], td.hosts[od["dst"]]
        key = tuple(sorted((a, b)))
        if key not in cache:
            try:
                cache[key] = nx.shortest_path(active, key[0], key[1], weight="weight")
            except nx.NetworkXNoPath:
                cache[key] = None
        path = cache[key]
        if path is None:
            unreachable.append(od["id"])
        else:
            paths[od["id"]] = list(path) if a == key[0] else list(reversed(path))
    return paths, unreachable


def build_flows(td, ports, od_pairs, paths):
    """Aturan kedua arah: (switch, in_port, nw_src, nw_dst, out_port)."""
    next_port = {}
    for link in ports["links"]:
        next_port[(link["endpoint_a"], link["endpoint_b"])] = link["ovs_port_a"]
        next_port[(link["endpoint_b"], link["endpoint_a"])] = link["ovs_port_b"]
    flows = set()
    for od in od_pairs:
        if od["id"] not in paths:
            continue
        path = paths[od["id"]]
        for src, dst, hops in ((od["src"], od["dst"], path), (od["dst"], od["src"], path[::-1])):
            src_ip, dst_ip = td.host_ip(src), td.host_ip(dst)
            for i, sw in enumerate(hops):
                in_port = ports["hosts"][src]["ovs_port"] if i == 0 else next_port[(sw, hops[i - 1])]
                out_port = ports["hosts"][dst]["ovs_port"] if i == len(hops) - 1 else next_port[(sw, hops[i + 1])]
                flows.add((sw, in_port, src_ip, dst_ip, out_port))
    return sorted(flows)


def _flow_spec(flow):
    _, in_port, src, dst, out_port = flow
    return f"priority={PRIORITY},ip,in_port={in_port},nw_src={src},nw_dst={dst},actions=output:{out_port}"


def install_flows(td, flows):
    """Langkah 6-7: hapus aturan lama lalu pasang aturan baru."""
    from wcll.topology import assert_secure

    assert_secure(td)
    for sw in td.switches:
        subprocess.check_call(OFCTL + ["del-flows", sw])
    for flow in flows:
        subprocess.check_call(OFCTL + ["add-flow", flow[0], _flow_spec(flow)])


FLOW_RE = re.compile(
    r"priority=(?P<prio>\d+),ip,in_port=(?P<in>\d+),nw_src=(?P<src>[\d.]+),nw_dst=(?P<dst>[\d.]+)"
    r"\s+actions=output:(?P<out>\d+)"
)


def parse_dump_flows(sw, text):
    return {(sw, int(m["in"]), m["src"], m["dst"], int(m["out"])) for m in FLOW_RE.finditer(text)}


def dump_flows(sw):
    return subprocess.check_output(OFCTL + ["dump-flows", sw], text=True)


def verify_flows(td, flows):
    """Langkah 8: tabel aturan harus sama persis dengan aturan yang dihitung."""
    installed, raw = set(), {}
    for sw in td.switches:
        raw[sw] = dump_flows(sw)
        installed |= parse_dump_flows(sw, raw[sw])
    expected = set(flows)
    if installed != expected:
        raise RuntimeError(
            f"dump-flows tidak cocok: kurang {sorted(expected - installed)}, lebih {sorted(installed - expected)}"
        )
    return raw


def clear_flows(td):
    for sw in td.switches:
        subprocess.call(OFCTL + ["del-flows", sw], stderr=subprocess.DEVNULL)
