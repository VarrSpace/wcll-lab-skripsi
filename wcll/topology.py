"""Topology Module (Tabel 3.7, Bab 3.4).

Definisi YAML -> graf NetworkX -> jaringan Mininet, sifat graf, dan pemetaan
tautan ke antarmuka serta nomor port OVS.
"""
import itertools
import subprocess
from dataclasses import dataclass, field

import networkx as nx
import yaml


def is_todo(value):
    return isinstance(value, str) and value.strip().upper().startswith("TODO")


def link_id(a, b):
    return f"{a}-{b}"


@dataclass
class TopologyDef:
    name: str
    capacity_mbps: object
    switches: list
    hosts: dict  # host -> switch
    links: list = field(default_factory=list)  # (a, b, weight)
    pos: dict = field(default_factory=dict)  # hanya untuk gambar

    @classmethod
    def load(cls, path):
        with open(path) as fh:
            raw = yaml.safe_load(fh)
        links = [(l["a"], l["b"], l.get("weight", 1)) for l in raw.get("links") or []]
        for a, b, w in links:
            if w != 1:
                raise ValueError(f"bobot tautan {a}-{b} = {w}; metode mewajibkan bobot 1")
        return cls(raw["name"], raw.get("capacity_mbps"), raw.get("switches") or [],
                   raw.get("hosts") or {}, links, raw.get("pos") or {})

    def capacity_bps(self):
        if is_todo(self.capacity_mbps) or self.capacity_mbps is None:
            raise ValueError(f"kapasitas topologi {self.name} masih TODO")
        return float(self.capacity_mbps) * 1e6

    def graph(self):
        """Urutan penyisipan mengikuti YAML agar pemecah seri deterministik."""
        g = nx.Graph()
        g.add_nodes_from(self.switches)
        for a, b, w in self.links:
            g.add_edge(a, b, weight=w, link_id=link_id(a, b))
        return g

    def host_ip(self, host):
        return f"10.0.0.{list(self.hosts).index(host) + 1}"

    def host_mac(self, host):
        return f"00:00:00:00:00:{list(self.hosts).index(host) + 1:02x}"


def min_cut_union(g):
    """Gabungan SEMUA potongan tautan minimum.

    Setiap kombinasi lambda(G) tautan diperiksa. nx.minimum_edge_cut tidak dipakai
    karena hanya mengembalikan satu himpunan.
    """
    lam = nx.edge_connectivity(g)
    if lam == 0:
        return lam, [], set()
    cuts = []
    for combo in itertools.combinations(list(g.edges()), lam):
        h = g.copy()
        h.remove_edges_from(combo)
        if not nx.is_connected(h):
            cuts.append(combo)
    members = {g.edges[e]["link_id"] for c in cuts for e in c}
    return lam, [[g.edges[e]["link_id"] for e in c] for c in cuts], members


def bridges(g):
    return {g.edges[e]["link_id"] for e in nx.bridges(g)}


def graph_properties(td, od_pairs=()):
    g = td.graph()
    degrees = [d for _, d in g.degree()]
    lam, cuts, members = min_cut_union(g)
    n_edges = g.number_of_edges()
    disjoint = {}
    for od in od_pairs:
        a, b = td.hosts[od["src"]], td.hosts[od["dst"]]
        disjoint[od["id"]] = len(list(nx.edge_disjoint_paths(g, a, b)))
    return {
        "V": g.number_of_nodes(),
        "E": n_edges,
        "derajat_min": min(degrees),
        "derajat_maks": max(degrees),
        "derajat_rerata": sum(degrees) / len(degrees),
        "bridge": sorted(bridges(g)),
        "jumlah_siklus": len(nx.cycle_basis(g)),
        "lambda": lam,
        "potongan_minimum": cuts,
        "anggota_potongan_minimum": sorted(members),
        "jalur_saling_lepas": disjoint,
        "C_E_1": n_edges,
        "C_E_2": n_edges * (n_edges - 1) // 2,
    }


def all_host_pairs(td):
    """Semua pasangan host tanpa arah, sebagai OD pengukur sifat graf."""
    return [{"id": f"{a}-{b}", "src": a, "dst": b} for a, b in itertools.combinations(td.hosts, 2)]


def draw_topology(td, path):
    """Gambar topologi; bridge ditandai agar terbaca tanpa warna (garis putus-putus)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    g = td.graph()
    pos = {k: tuple(v) for k, v in td.pos.items()} or nx.spring_layout(g, seed=1)
    bridge_edges = {tuple(sorted(e)) for e in nx.bridges(g)}
    solid = [e for e in g.edges() if tuple(sorted(e)) not in bridge_edges]
    dashed = [e for e in g.edges() if tuple(sorted(e)) in bridge_edges]
    fig, ax = plt.subplots(figsize=(7, 3.6))
    nx.draw_networkx_edges(g, pos, edgelist=solid, ax=ax, width=2, edge_color="#333333")
    nx.draw_networkx_edges(g, pos, edgelist=dashed, ax=ax, width=2, edge_color="#b03030", style="dashed")
    nx.draw_networkx_nodes(g, pos, ax=ax, node_size=800, node_color="#dfe8f3", edgecolors="#333333")
    nx.draw_networkx_labels(g, pos, ax=ax, font_size=10)
    ax.set_title(f"Topologi {td.name}: |V| = {g.number_of_nodes()}, |E| = {g.number_of_edges()}, "
                 f"bridge = {len(bridge_edges)} (garis putus-putus)", fontsize=10)
    ax.axis("off")
    ax.margins(0.12)
    fig.tight_layout()
    fig.savefig(path, dpi=200)
    plt.close(fig)


def build_network(td):
    """Mininet: controller=None, OVS secure + OpenFlow13.

    bw = C_e hanya pada tautan antar-switch; tautan host-switch tanpa bw.
    """
    from mininet.link import TCLink
    from mininet.net import Mininet
    from mininet.node import OVSSwitch

    capacity = td.capacity_mbps
    if is_todo(capacity) or capacity is None:
        raise ValueError(f"kapasitas topologi {td.name} masih TODO")
    net = Mininet(controller=None, switch=OVSSwitch, link=TCLink, build=False)
    for sw in td.switches:
        net.addSwitch(sw, cls=OVSSwitch, failMode="secure", protocols="OpenFlow13")
    for host, sw in td.hosts.items():
        net.addHost(host, ip=td.host_ip(host) + "/24", mac=td.host_mac(host))
        net.addLink(host, sw)
    for a, b, _ in td.links:
        net.addLink(a, b, bw=float(capacity))
    net.build()
    net.start()
    net.staticArp()  # ARP tidak diteruskan flow rule; lihat README
    return net


def _ofport(iface):
    out = subprocess.check_output(["ovs-vsctl", "get", "Interface", iface, "ofport"], text=True)
    return int(out.strip())


def port_map(td, net):
    """Peta tautan logis -> antarmuka -> nomor port OVS yang benar-benar terpasang."""
    links = []
    for a, b, _ in td.links:
        found = net.linksBetween(net[a], net[b])
        if len(found) != 1:
            raise RuntimeError(f"tautan {a}-{b}: ditemukan {len(found)} tautan Mininet")
        link = found[0]
        intf_a, intf_b = (link.intf1, link.intf2) if link.intf1.node.name == a else (link.intf2, link.intf1)
        links.append({
            "link_id": link_id(a, b), "endpoint_a": a, "endpoint_b": b,
            "iface_a": intf_a.name, "iface_b": intf_b.name,
            "ovs_port_a": _ofport(intf_a.name), "ovs_port_b": _ofport(intf_b.name),
        })
    host_ports = {}
    for host, sw in td.hosts.items():
        found = net.linksBetween(net[host], net[sw])
        link = found[0]
        intf = link.intf1 if link.intf1.node.name == sw else link.intf2
        host_ports[host] = {"switch": sw, "iface": intf.name, "ovs_port": _ofport(intf.name)}
    return {"links": links, "hosts": host_ports}


def get_fail_mode(sw):
    return subprocess.check_output(["ovs-vsctl", "get-fail-mode", sw], text=True).strip()


def assert_secure(td):
    for sw in td.switches:
        mode = get_fail_mode(sw)
        if mode != "secure":
            raise RuntimeError(f"{sw}: fail-mode '{mode}', seharusnya secure")
