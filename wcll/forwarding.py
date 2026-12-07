"""Path/Forwarding Module (Tabel 3.7, Bab 3.6.1).

Satu-satunya modul yang mengubah aturan penerusan OVS. Jalur terpendek dihitung
pada G tanpa F_s, pasangan tanpa jalur dicatat dan tidak dipaksakan.

Jalur per pasangan host dihitung sekali pada urutan kanonis (terurut) dan dipakai
untuk kedua arah. Dengan begitu OD h5->h7 dan h7->h5 tidak bisa memilih jalur
berbobot sama yang berbeda dan menghasilkan aturan penerusan yang bertentangan.

Aturan pemilihan ketika beberapa jalur memiliki bobot sama (dibuat eksplisit):
nx.shortest_path(weight="weight") pada NetworkX 2.4 memanggil nx.dijkstra_path, yaitu
Dijkstra satu arah dari switch bernama lebih kecil. Di antara jalur berbobot sama,
yang terpilih adalah jalur yang pertama kali mencapai tujuan menurut urutan tetangga
pada graf, dan urutan tetangga mengikuti urutan tautan pada berkas YAML topologi.
Akibatnya hasil terulang selama versi NetworkX dan urutan YAML sama; mengubah salah
satunya dapat mengubah jalur (lihat wcll/sensitivity.py dan Pilot 1 pemecah seri).
Jalur balik adalah kebalikan jalur maju; ini sah karena graf tak berarah dan bobot simetris.

Urutan langkah (sama dengan Subbab 3.6.2):
 1. baca G dan F_s; 2. validasi F_s dan pasangan OD; 3. bentuk G - F_s;
 4. hitung satu jalur terpendek per pasangan switch dan balik untuk arah sebaliknya;
 5. catat OD tanpa jalur; 6. hapus aturan lama; 7. pasang aturan kedua arah;
 8. baca ulang dump-flows dan cocokkan dengan aturan yang dihitung.
"""
import re
import subprocess

import networkx as nx

OFCTL = ["ovs-ofctl", "-O", "OpenFlow13", "--no-names"]
PRIORITY = 100


def validate_inputs(td, failed, od_pairs):
    """Langkah 2: tolak tautan gagal yang tidak ada di graf, host tak dikenal, dan switch tak dikenal.

    nx.Graph.remove_edges_from diam-diam mengabaikan sisi yang tidak ada; validasi ini mencegah tautan
    salah ketik dianggap gagal padahal tetap aktif. Pada run eksperimen, failure.apply_failures yang
    dipanggil lebih dulu juga menolak tautan yang tidak ada.
    """
    graph = td.graph()
    for item in failed:
        if len(item) != 2:
            raise ValueError(f"tautan gagal tidak valid: {item!r}")
        a, b = item
        if not graph.has_edge(a, b):
            raise ValueError(f"tautan gagal {a}-{b} tidak ada pada topologi {td.name}")
    for od in od_pairs:
        for side in ("src", "dst"):
            host = od[side]
            if host not in td.hosts:
                raise ValueError(f"{od['id']}: host {host} tidak ada pada topologi {td.name}")
            if td.hosts[host] not in graph:
                raise ValueError(f"{od['id']}: switch {td.hosts[host]} tidak ada pada topologi {td.name}")
        if od["src"] == od["dst"]:
            raise ValueError(f"{od['id']}: asal dan tujuan sama")
    return graph


def compute_paths(td, failed, od_pairs):
    """Langkah 1-5. Masukan: topologi, F_s, pasangan OD. Keluaran: {od_id: [switch...]} dan daftar OD terputus.

    Galat: ValueError bila F_s atau pasangan OD tidak valid. OD tanpa jalur tidak menimbulkan galat; OD itu
    dicatat sebagai terputus dan tidak diberi aturan. Cache menyimpan satu jalur per pasangan switch tak
    berurut, sehingga delapan OD hanya memerlukan lima pemanggilan algoritma jalur terpendek.
    """
    active = validate_inputs(td, failed, od_pairs)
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
    """Langkah 6-7: hapus aturan lama lalu pasang aturan baru.

    Prosedur ini dijalankan sebelum trafik dimulai; ini bukan mekanisme pembaruan aturan tanpa gangguan
    pada jaringan yang sedang membawa trafik.
    """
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


def flow_lines(text):
    """Baris aturan pada keluaran dump-flows (baris yang memuat 'cookie=')."""
    return [line for line in text.splitlines() if "cookie=" in line]


def parse_dump_flows(sw, text):
    """Himpunan (switch, in_port, nw_src, nw_dst, out_port) dari aturan berprioritas PRIORITY.

    Untuk pemeriksaan lengkap gunakan parse_dump_flows_strict, yang juga melaporkan aturan yang tidak cocok
    pola, aturan berprioritas lain, dan aturan ganda.
    """
    return {(sw, int(m["in"]), m["src"], m["dst"], int(m["out"]))
            for m in FLOW_RE.finditer(text) if int(m["prio"]) == PRIORITY}


def parse_dump_flows_strict(sw, text):
    """(daftar aturan terurai, daftar masalah). Setiap baris aturan harus terurai dan berprioritas PRIORITY."""
    parsed, problems = [], []
    for line in flow_lines(text):
        m = FLOW_RE.search(line)
        if m is None:
            problems.append(f"{sw}: aturan tidak sesuai pola: {line.strip()}")
            continue
        if int(m["prio"]) != PRIORITY:
            problems.append(f"{sw}: prioritas {m['prio']} bukan {PRIORITY}: {line.strip()}")
        parsed.append((sw, int(m["in"]), m["src"], m["dst"], int(m["out"])))
    seen = set()
    for rule in parsed:
        if rule in seen:
            problems.append(f"{sw}: aturan ganda {rule}")
        seen.add(rule)
    return parsed, problems


def dump_flows(sw):
    return subprocess.check_output(OFCTL + ["dump-flows", sw], text=True)


def compare_flows(expected, dumps):
    """Bandingkan aturan terhitung dengan keluaran dump-flows {switch: teks}; kembalikan daftar masalah.

    Diperiksa: setiap baris aturan terurai, prioritas sama dengan PRIORITY, tidak ada aturan ganda,
    jumlah baris aturan sama dengan jumlah aturan terhitung, dan isi kedua himpunan identik.
    """
    installed, problems, lines = [], [], 0
    for sw, text in dumps.items():
        parsed, issues = parse_dump_flows_strict(sw, text)
        installed += parsed
        problems += issues
        lines += len(flow_lines(text))
    expected = set(expected)
    if lines != len(expected):
        problems.append(f"jumlah baris aturan {lines} tidak sama dengan jumlah aturan terhitung {len(expected)}")
    got = set(installed)
    if got != expected:
        problems.append(f"kurang {sorted(expected - got)}, lebih {sorted(got - expected)}")
    return problems


def verify_flows(td, flows):
    """Langkah 8: tabel aturan harus sama persis dengan aturan yang dihitung."""
    raw = {sw: dump_flows(sw) for sw in td.switches}
    problems = compare_flows(flows, raw)
    if problems:
        raise RuntimeError("dump-flows tidak cocok: " + "; ".join(problems))
    return raw


def clear_flows(td):
    for sw in td.switches:
        subprocess.call(OFCTL + ["del-flows", sw], stderr=subprocess.DEVNULL)
