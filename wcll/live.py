"""Bukti topologi aktif (koreksi pembimbing hal. 83-85).

Membangun jaringan Mininet seperti pada satu run, menerapkan satu skenario kegagalan, memasang aturan,
lalu membaca keadaan yang benar-benar terpasang dari OVS dan Mininet: switch, host, tautan, nomor port,
status port, kelas HTB (kapasitas aktual), fail-mode, dan aturan penerusan. Hasilnya dibandingkan secara
otomatis dengan definisi topologi, lalu digambar. Gambar dan SVG untuk kanvas GNS3 dibuat HANYA dari
keadaan terbaca (snapshot), bukan dari rancangan; posisi simpul dari YAML hanya dipakai untuk tata letak.

Modul ini tidak menulis ke data/raw dan tidak dipakai dalam perhitungan WCLL.
"""
import json
import re
import subprocess
import time
from pathlib import Path

import networkx as nx

from wcll import failure, forwarding, topology

OFCTL = ["ovs-ofctl", "-O", "OpenFlow13", "--no-names"]


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stdout


def parse_htb_rate(text):
    """Laju kelas HTB dalam Mbit/s dari keluaran `tc class show`, atau None."""
    m = re.search(r"rate (\d+(?:\.\d+)?)([KMG]?)bit", text)
    if not m:
        return None
    scale = {"": 1e-6, "K": 1e-3, "M": 1.0, "G": 1e3}[m.group(2)]
    return float(m.group(1)) * scale


def collect(td, net, ports, failed, paths, unreachable):
    """Baca keadaan aktif dan susun snapshot (dict yang dapat disimpan sebagai JSON)."""
    from wcll.runner import parse_ports_desc, port_is_down

    desc = {sw: parse_ports_desc(_run(OFCTL + ["dump-ports-desc", sw])) for sw in td.switches}
    failed_ids = {topology.link_id(a, b) for a, b in failed}
    links = []
    for link in ports["links"]:
        a_block = desc[link["endpoint_a"]].get(link["ovs_port_a"], "")
        b_block = desc[link["endpoint_b"]].get(link["ovs_port_b"], "")
        links.append({
            "link_id": link["link_id"], "a": link["endpoint_a"], "b": link["endpoint_b"],
            "iface_a": link["iface_a"], "iface_b": link["iface_b"],
            "port_a": link["ovs_port_a"], "port_b": link["ovs_port_b"],
            "port_a_ada": bool(a_block), "port_b_ada": bool(b_block),
            "up_a": bool(a_block) and not port_is_down(a_block), "up_b": bool(b_block) and not port_is_down(b_block),
            "htb_a_mbps": parse_htb_rate(_run(["tc", "class", "show", "dev", link["iface_a"]])),
            "htb_b_mbps": parse_htb_rate(_run(["tc", "class", "show", "dev", link["iface_b"]])),
            "dirancang_gagal": link["link_id"] in failed_ids,
        })
    hosts = []
    for host, info in ports["hosts"].items():
        block = desc[info["switch"]].get(info["ovs_port"], "")
        hosts.append({"host": host, "ip": td.host_ip(host), "switch": info["switch"], "iface_switch": info["iface"],
                      "port": info["ovs_port"], "up": bool(block) and not port_is_down(block),
                      "htb_mbps": parse_htb_rate(_run(["tc", "class", "show", "dev", info["iface"]]))})
    dumps = {sw: _run(OFCTL + ["dump-flows", sw]) for sw in td.switches}
    snapshot = {
        "topologi": td.name, "waktu": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "switch": [{"nama": sw, "fail_mode": topology.get_fail_mode(sw),
                    "jumlah_port": len(desc[sw]), "jumlah_aturan": len(forwarding.flow_lines(dumps[sw]))}
                   for sw in td.switches],
        "host": hosts, "tautan": links, "tautan_gagal": sorted(failed_ids),
        "jalur": paths, "od_terputus": unreachable, "ping": {},
        "ovs_vsctl_show": _run(["ovs-vsctl", "show"]),
        "dump_flows": dumps,
    }
    return snapshot


def ping_pairs(td, net, od_pairs):
    """{od_id: True/False} hasil ping 2 paket; dipakai untuk mencocokkan R_OD graf dengan perilaku nyata."""
    result = {}
    for od in od_pairs:
        reply = net[od["src"]].cmd(f"ping -c 2 -W 2 {td.host_ip(od['dst'])}")
        result[od["id"]] = " 0% packet loss" in reply
    return result


def check(td, snapshot, capacity_mbps, od_pairs):
    """Pemeriksaan otomatis snapshot terhadap definisi topologi: (daftar butir, semua lulus?)."""
    items = []

    def add(name, live, expected, ok=None):
        ok = (live == expected) if ok is None else ok
        items.append({"butir": name, "terbaca": live, "diharapkan": expected, "status": "LULUS" if ok else "GAGAL"})

    add("Jumlah switch", len(snapshot["switch"]), len(td.switches))
    add("Jumlah host", len(snapshot["host"]), len(td.hosts))
    add("Jumlah tautan antar-switch", len(snapshot["tautan"]), len(td.links))
    add("Fail-mode secure", sum(s["fail_mode"] == "secure" for s in snapshot["switch"]), len(td.switches))
    wrong_state = [l["link_id"] for l in snapshot["tautan"]
                   if (l["up_a"] and l["up_b"]) == l["dirancang_gagal"]]
    add("Status port sesuai skenario (gagal = kedua ujung down)", ", ".join(wrong_state) or "semua sesuai",
        "semua sesuai")
    rates = sorted({r for l in snapshot["tautan"] for r in (l["htb_a_mbps"], l["htb_b_mbps"])}, key=str)
    add("Kapasitas HTB tautan antar-switch (Mbit/s)", rates, [float(capacity_mbps)])
    host_shaped = [h["host"] for h in snapshot["host"] if h["htb_mbps"] is not None]
    add("Tautan host-switch tanpa pembatasan", ", ".join(host_shaped) or "tidak ada HTB", "tidak ada HTB")
    live = nx.Graph()
    live.add_nodes_from(s["nama"] for s in snapshot["switch"])
    live.add_edges_from((l["a"], l["b"]) for l in snapshot["tautan"] if l["up_a"] and l["up_b"])
    design = td.graph()
    design.remove_edges_from(tuple(x.split("-")) for x in snapshot["tautan_gagal"])
    add("Komponen terhubung graf aktif", nx.number_connected_components(live),
        nx.number_connected_components(design))
    add("Konektivitas sisi graf aktif", nx.edge_connectivity(live) if nx.is_connected(live) else 0,
        nx.edge_connectivity(design) if nx.is_connected(design) else 0)
    expected_rules = len(forwarding.build_flows(td, _fake_ports(snapshot), od_pairs, snapshot["jalur"]))
    add("Jumlah aturan penerusan", sum(s["jumlah_aturan"] for s in snapshot["switch"]), expected_rules)
    if snapshot.get("ping"):
        mismatch = [od for od, ok in snapshot["ping"].items() if ok == (od in snapshot["od_terputus"])]
        add("Ping sesuai R_OD graf", ", ".join(mismatch) or "semua sesuai", "semua sesuai")
    return items, all(i["status"] == "LULUS" for i in items)


def _fake_ports(snapshot):
    """Bentuk ulang peta port dari snapshot agar build_flows dapat menghitung aturan yang diharapkan."""
    return {"links": [{"endpoint_a": l["a"], "endpoint_b": l["b"], "ovs_port_a": l["port_a"], "ovs_port_b": l["port_b"]}
                      for l in snapshot["tautan"]],
            "hosts": {h["host"]: {"ovs_port": h["port"]} for h in snapshot["host"]}}


def take_snapshot(cfg, name, scenario, out_dir, ping=True):
    """Bangun jaringan, terapkan skenario, baca keadaan, periksa, gambar. Mengembalikan (snapshot, butir)."""
    from wcll.runner import mn_cleanup

    td = cfg.topo(name)
    failed = failure.parse_failed_links(scenario["tautan_gagal"])
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    mn_cleanup()
    net = topology.build_network(td)
    try:
        ports = topology.port_map(td, net)
        topology.assert_secure(td)
        failure.apply_failures(net, failed)
        paths, unreachable = forwarding.compute_paths(td, failed, cfg.od_pairs)
        flows = forwarding.build_flows(td, ports, cfg.od_pairs, paths)
        forwarding.install_flows(td, flows)
        forwarding.verify_flows(td, flows)
        snap = collect(td, net, ports, failed, paths, unreachable)
        if ping:
            snap["ping"] = ping_pairs(td, net, cfg.od_pairs)
    finally:
        try:
            failure.restore_failures(net, failed)
            forwarding.clear_flows(td)
            net.stop()
        finally:
            mn_cleanup()
    snap["scenario_id"] = scenario["scenario_id"]
    items, ok = check(td, snap, td.capacity_mbps, cfg.od_pairs)
    snap["pemeriksaan"] = items
    stem = out_dir / f"topologi_aktif_{scenario['scenario_id']}"
    stem.with_suffix(".json").write_text(json.dumps(snap, indent=1, ensure_ascii=False))
    draw(snap, td.pos, stem.with_suffix(".png"))
    stem.with_suffix(".svg").write_text(to_svg(snap, td.pos))
    lines = [f"Topologi aktif {name}, skenario {scenario['scenario_id']} ({snap['waktu']})", ""]
    lines += [f"{i['status']:6} {i['butir']}: terbaca {i['terbaca']}, diharapkan {i['diharapkan']}" for i in items]
    stem.with_suffix(".txt").write_text("\n".join(lines) + "\n\n" + snap["ovs_vsctl_show"])
    return snap, items, ok


# Gambar -------------------------------------------------------------------------------------------

PATH_COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#9467bd", "#8c564b"]


def _host_pos(pos, sw):
    x, y = pos[sw]
    return (x + (0.55 if x > 0 else -0.55), y + (0.55 if y > 0 else -0.55))


def draw(snapshot, pos, path):
    """PNG dari snapshot: tautan aktif hitam, tautan dengan port down merah putus-putus, nomor port OVS di
    kedua ujung, kapasitas HTB terbaca, dan jalur pasangan switch terpasang berwarna."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    pos = {k: tuple(v) for k, v in pos.items()}
    fig, ax = plt.subplots(figsize=(9, 5))
    for l in snapshot["tautan"]:
        (x1, y1), (x2, y2) = pos[l["a"]], pos[l["b"]]
        up = l["up_a"] and l["up_b"]
        ax.plot([x1, x2], [y1, y2], color="#222222" if up else "#c0392b", lw=2.2 if up else 1.6,
                ls="-" if up else "--", zorder=1)
        for (x, y), (ox, oy), port in (((x1, y1), (x2, y2), l["port_a"]), ((x2, y2), (x1, y1), l["port_b"])):
            ax.text(x + (ox - x) * 0.18, y + (oy - y) * 0.18, str(port), fontsize=7, ha="center", va="center",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="#888888", lw=0.5), zorder=3)
        rate = l["htb_a_mbps"]
        label = f"{rate:g} Mbit/s" if up and rate else ("DOWN" if not up else "?")
        ax.text((x1 + x2) / 2, (y1 + y2) / 2, label, fontsize=6.5, color="#555555" if up else "#c0392b",
                ha="center", va="bottom", zorder=3)
    seen = {}
    for od, sw_path in snapshot["jalur"].items():
        key = tuple(sorted((sw_path[0], sw_path[-1])))
        if key in seen:
            continue
        seen[key] = len(seen)
        color = PATH_COLORS[seen[key] % len(PATH_COLORS)]
        shift = 0.06 * (seen[key] + 1)
        for i, (u, v) in enumerate(zip(sw_path, sw_path[1:])):
            (x1, y1), (x2, y2) = pos[u], pos[v]
            length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 or 1.0
            nx_, ny_ = -(y2 - y1) / length * shift, (x2 - x1) / length * shift  # geser tegak lurus segmen
            ax.plot([x1 + nx_, x2 + nx_], [y1 + ny_, y2 + ny_], color=color, lw=1.3, alpha=0.85, zorder=2,
                    label=f"{sw_path[0]}–{sw_path[-1]}: {'-'.join(sw_path)}" if i == 0 else None)
    for s in snapshot["switch"]:
        x, y = pos[s["nama"]]
        ax.scatter([x], [y], s=900, c="#dfe8f3", edgecolors="#333333", zorder=4)
        ax.text(x, y, s["nama"], ha="center", va="center", fontsize=9, zorder=5)
    for h in snapshot["host"]:
        hx, hy = _host_pos(pos, h["switch"])
        sx, sy = pos[h["switch"]]
        ax.plot([sx, hx], [sy, hy], color="#7f8c8d", lw=1, zorder=1)
        ax.scatter([hx], [hy], s=260, marker="s", c="white", edgecolors="#555555", zorder=4)
        ax.text(hx, hy - 0.22, f"{h['host']}\n{h['ip']}", ha="center", va="top", fontsize=6.5, zorder=5)
    checks = snapshot.get("pemeriksaan", [])
    passed = sum(i["status"] == "LULUS" for i in checks)
    ax.set_title(f"Topologi {snapshot['topologi']} aktif di Mininet/OVS, skenario {snapshot.get('scenario_id', '-')}"
                 f" | gagal: {', '.join(snapshot['tautan_gagal']) or '-'} | OD terputus: "
                 f"{', '.join(snapshot['od_terputus']) or '-'} | pemeriksaan {passed}/{len(checks)} lulus", fontsize=8.5)
    if seen:
        ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.22), ncol=2, fontsize=6.5, frameon=False,
                  title="Jalur terpasang per pasangan switch (dipakai dua arah)", title_fontsize=7)
    ax.axis("off")
    ax.margins(0.15)
    fig.tight_layout()
    fig.savefig(path, dpi=200, bbox_inches="tight")
    plt.close(fig)


def to_svg(snapshot, pos, scale=90, margin=70):
    """SVG mandiri dari snapshot untuk diletakkan sebagai drawing di kanvas project GNS3."""
    pos = {k: tuple(v) for k, v in pos.items()}
    xs = [p[0] for p in pos.values()]
    ys = [p[1] for p in pos.values()]
    minx, maxy = min(xs) - 0.8, max(ys) + 0.8
    width = int((max(xs) - min(xs) + 1.6) * scale + 2 * margin)
    height = int((max(ys) - min(ys) + 1.6) * scale + 2 * margin + 40)

    def p(x, y):
        return margin + (x - minx) * scale, margin + 30 + (maxy - y) * scale

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">',
           f'<rect width="{width}" height="{height}" fill="#ffffff" stroke="#888888"/>',
           f'<text x="10" y="20" font-family="sans-serif" font-size="13">Topologi {snapshot["topologi"]} aktif di '
           f'Mininet/OVS (dalam VM mininet-lab), skenario {snapshot.get("scenario_id", "-")}, {snapshot["waktu"]}</text>']
    for l in snapshot["tautan"]:
        (x1, y1), (x2, y2) = p(*pos[l["a"]]), p(*pos[l["b"]])
        up = l["up_a"] and l["up_b"]
        dash = "" if up else ' stroke-dasharray="6,4"'
        out.append(f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" stroke="{"#222222" if up else "#c0392b"}"'
                   f' stroke-width="3"{dash}/>')
        out.append(f'<text x="{(x1 + x2) / 2:.0f}" y="{(y1 + y2) / 2 - 4:.0f}" font-family="sans-serif" font-size="10" '
                   f'fill="{"#555555" if up else "#c0392b"}" text-anchor="middle">'
                   f'{(str(l["htb_a_mbps"]) + " Mbit/s") if up else "DOWN"}</text>')
    for h in snapshot["host"]:
        (sx, sy), (hx, hy) = p(*pos[h["switch"]]), p(*_host_pos(pos, h["switch"]))
        out.append(f'<line x1="{sx:.0f}" y1="{sy:.0f}" x2="{hx:.0f}" y2="{hy:.0f}" stroke="#7f8c8d" stroke-width="1.5"/>')
        out.append(f'<rect x="{hx - 9:.0f}" y="{hy - 9:.0f}" width="18" height="18" fill="#ffffff" stroke="#555555"/>')
        out.append(f'<text x="{hx:.0f}" y="{hy + 22:.0f}" font-family="sans-serif" font-size="9" text-anchor="middle">'
                   f'{h["host"]} {h["ip"]}</text>')
    for s in snapshot["switch"]:
        x, y = p(*pos[s["nama"]])
        out.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="18" fill="#dfe8f3" stroke="#333333" stroke-width="1.5"/>')
        out.append(f'<text x="{x:.0f}" y="{y + 4:.0f}" font-family="sans-serif" font-size="11" text-anchor="middle">'
                   f'{s["nama"]}</text>')
    checks = snapshot.get("pemeriksaan", [])
    passed = sum(i["status"] == "LULUS" for i in checks)
    out.append(f'<text x="10" y="{height - 10}" font-family="sans-serif" font-size="11">Gagal: '
               f'{", ".join(snapshot["tautan_gagal"]) or "-"}; OD terputus: {", ".join(snapshot["od_terputus"]) or "-"}; '
               f'pemeriksaan otomatis {passed}/{len(checks)} lulus; dibangkitkan wcll/live.py</text>')
    out.append("</svg>")
    return "\n".join(out)
