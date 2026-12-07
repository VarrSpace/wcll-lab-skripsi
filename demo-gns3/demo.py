#!/usr/bin/env python3
"""Demo progres WCLL yang terlihat di kanvas GNS3.

Versi kecil dan terpisah dari eksperimen skripsi: 5 switch OVS dan 4 host dalam
node Docker GNS3. Hasilnya berlabel DEMO dan tidak boleh dipakai sebagai data Bab 4,
karena lingkungan penelitian adalah Mininet/OVS di VM mininet-lab.

    python3 demo/demo.py siapkan      # bangun project Demo-WCLL
    python3 demo/demo.py jalankan     # demo interaktif
    python3 demo/demo.py otomatis     # semua skenario, simpan hasil CSV
    python3 demo/demo.py berhenti     # hentikan node
"""
import csv
import json
import os
import re
import select
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "vendor"))
import networkx as nx  # noqa: E402

PROJECT = "Demo-WCLL"
BASE = "http://localhost:3080/v3"
C_MBPS = 2.0     # kecil agar laptop 2 core tetap punya idle; rasio laju/kapasitas yang penting
RATE_MBPS = 0.6
REFRESH_S = 3

SWITCHES = {"s1": (-200, -130), "s2": (120, -130), "s3": (120, 130), "s4": (-200, 130), "s5": (400, -130)}
HOSTS = {"h1": ("s1", -420, -130), "h3": ("s3", 400, 130), "h4": ("s4", -420, 130), "h5": ("s5", 620, -130)}
LINKS = [("s1", "s2"), ("s2", "s3"), ("s3", "s4"), ("s1", "s4"), ("s2", "s5")]
ODS = [("OD-1", "h1", "h4"), ("OD-2", "h1", "h3"), ("OD-3", "h1", "h5"), ("OD-4", "h5", "h4")]
SCENARIOS = {
    "1": ("k = 0, baseline", []),
    "2": ("k = 1, s1-s2 gagal (masih ada jalur lain)", [("s1", "s2")]),
    "3": ("k = 1, s2-s5 gagal (bridge)", [("s2", "s5")]),
    "4": ("k = 2, s1-s2 dan s3-s4 gagal", [("s1", "s2"), ("s3", "s4")]),
}
OFCTL = "ovs-ofctl -O OpenFlow13 --no-names"
PORT_RE = re.compile(r"port\s+(\d+):\s+rx pkts=\S+,\s*bytes=(\S+?),.*?tx pkts=\S+,\s*bytes=(\S+?),", re.DOTALL)
FLOW_RE = re.compile(r"priority=100,ip,in_port=(\d+),nw_src=([\d.]+),nw_dst=([\d.]+)\s+actions=output:(\d+)")


class Api:
    def __init__(self):
        env = json.load(open(Path.home() / ".claude.json"))["mcpServers"]["gns3-mcp"]["env"]
        form = urllib.parse.urlencode({"username": env["GNS3_USER"], "password": env["GNS3_PASSWORD"]}).encode()
        req = urllib.request.Request(BASE + "/access/users/login", form,
                                     {"Content-Type": "application/x-www-form-urlencoded"})
        self.token = json.load(urllib.request.urlopen(req, timeout=30))["access_token"]

    def call(self, method, path, body=None, timeout=120):
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": "Bearer " + self.token, "Content-Type": "application/json"}
        req = urllib.request.Request(BASE + path, data, headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                text = resp.read()
                return json.loads(text) if text else None
        except urllib.error.HTTPError as exc:
            raise SystemExit(f"GNS3 {method} {path}: {exc.code} {exc.read().decode()[:300]}")


def port_tables():
    """Nomor adapter tiap ujung tautan, urut menurut LINKS lalu host."""
    used, ends = {s: 0 for s in SWITCHES}, {}
    for a, b in LINKS:
        ends[(a, b)] = used[a]
        ends[(b, a)] = used[b]
        used[a] += 1
        used[b] += 1
    host_port = {}
    for host, (sw, _, _) in HOSTS.items():
        host_port[host] = used[sw]
        used[sw] += 1
    return ends, host_port, used


def ip_of(host):
    return f"10.0.0.{host[1:]}"


def mac_of(host):
    return f"02:00:00:00:00:0{host[1:]}"


def link_id(a, b):
    return f"{a}-{b}"


class Lab:
    def __init__(self):
        self.api = Api()
        self.project = next((p for p in self.api.call("GET", "/projects") if p["name"] == PROJECT), None)
        if self.project is None:
            raise SystemExit("Project Demo-WCLL belum ada. Jalankan: python3 demo/demo.py siapkan")
        self.pid = self.project["project_id"]
        self.api.call("POST", f"/projects/{self.pid}/open")
        self.refresh()
        self.labels, self.header = {}, None
        self.last_style = {}

    def refresh(self):
        self.nodes = {n["name"]: n for n in self.api.call("GET", f"/projects/{self.pid}/nodes")}
        self.links = {}
        by_id = {n["node_id"]: n["name"] for n in self.nodes.values()}
        for link in self.api.call("GET", f"/projects/{self.pid}/links"):
            names = {by_id[e["node_id"]] for e in link["nodes"]}
            for a, b in LINKS:
                if names == {a, b}:
                    self.links[link_id(a, b)] = link["link_id"]

    def sh(self, name, script, stdin=None, check=True):
        cid = self.nodes[name]["properties"]["container_id"]
        # Tanpa input, stdin ditutup agar docker exec tidak menelan ketikan pada menu demo.
        options = {"input": stdin} if stdin is not None else {"stdin": subprocess.DEVNULL}
        proc = subprocess.run(["docker", "exec", "-i", cid, "sh", "-c", script], text=True, capture_output=True,
                              **options)
        if check and proc.returncode:
            raise RuntimeError(f"{name}: {script[:80]}: {proc.stderr.strip()[:200]}")
        return proc.stdout

    def start_all(self):
        self.api.call("POST", f"/projects/{self.pid}/nodes/start", {})
        for _ in range(60):
            self.refresh()
            if all(n["status"] == "started" for n in self.nodes.values()):
                return
            time.sleep(1)
        raise SystemExit("Node tidak semuanya menyala.")

    def configure(self):
        """Idempoten: OVS secure + OpenFlow13, HTB antar-switch, IP dan ARP statis host."""
        ends, host_port, used = port_tables()
        for sw in SWITCHES:
            for _ in range(30):
                if subprocess.run(["docker", "exec", self.nodes[sw]["properties"]["container_id"], "sh", "-c",
                                   "ovs-vsctl --timeout=2 show"], capture_output=True,
                                  stdin=subprocess.DEVNULL).returncode == 0:
                    break
                time.sleep(1)
            ports = " ".join(
                f"-- add-port br0 eth{i} -- set Interface eth{i} ofport_request={i + 1}" for i in range(used[sw]))
            self.sh(sw, f"ovs-vsctl --if-exists del-br br0; ovs-vsctl add-br br0 -- set bridge br0 datapath_type=netdev "
                        f"protocols=OpenFlow13 fail_mode=secure {ports}")
            script = ""
            for i in range(used[sw]):
                script += f"ip link set eth{i} up; ethtool -K eth{i} tx off rx off >/dev/null 2>&1; "
            for (a, b), port in ends.items():
                if a == sw:
                    script += (f"tc qdisc del dev eth{port} root 2>/dev/null; tc qdisc add dev eth{port} root handle 5: "
                               f"htb default 1; tc class add dev eth{port} parent 5: classid 5:1 htb rate "
                               f"{C_MBPS:g}mbit; ")
            self.sh(sw, script)
        for host in HOSTS:
            neigh = "; ".join(f"ip neigh replace {ip_of(o)} lladdr {mac_of(o)} dev eth0" for o in HOSTS if o != host)
            self.sh(host, f"ip link set eth0 down; ip link set eth0 address {mac_of(host)}; ip link set eth0 up; "
                          f"ip addr flush dev eth0; ip addr add {ip_of(host)}/24 dev eth0; "
                          f"ethtool -K eth0 tx off rx off >/dev/null 2>&1; {neigh}")

    def set_links(self, failed):
        """Ekuivalen link down di kedua ujung, ditambah suspend agar terlihat di kanvas."""
        ends, _, _ = port_tables()
        failed = {tuple(f) for f in failed}
        for a, b in LINKS:
            down = (a, b) in failed
            state = "down" if down else "up"
            self.sh(a, f"ip link set eth{ends[(a, b)]} {state}")
            self.sh(b, f"ip link set eth{ends[(b, a)]} {state}")
            self.api.call("PUT", f"/projects/{self.pid}/links/{self.links[link_id(a, b)]}", {"suspend": down})

    def install_flows(self, paths):
        ends, host_port, _ = port_tables()
        flows = {sw: [] for sw in SWITCHES}
        for od, src, dst in ODS:
            if od not in paths:
                continue
            path = paths[od]
            for s, d, hops in ((src, dst, path), (dst, src, path[::-1])):
                for i, sw in enumerate(hops):
                    in_port = host_port[s] if i == 0 else ends[(sw, hops[i - 1])]
                    out_port = host_port[d] if i == len(hops) - 1 else ends[(sw, hops[i + 1])]
                    flows[sw].append((in_port + 1, ip_of(s), ip_of(d), out_port + 1))
        for sw, rules in flows.items():
            rules = sorted(set(rules))
            text = "".join(f"priority=100,ip,in_port={p},nw_src={s},nw_dst={d},actions=output:{o}\n"
                           for p, s, d, o in rules)
            self.sh(sw, f"{OFCTL} del-flows br0" + (f"; {OFCTL} add-flows br0 -" if rules else ""), stdin=text)
            got = {(int(p), s, d, int(o)) for p, s, d, o in FLOW_RE.findall(self.sh(sw, f"{OFCTL} dump-flows br0"))}
            if got != set(rules):
                raise RuntimeError(f"{sw}: dump-flows tidak cocok dengan jalur terhitung")

    def _running(self, host, pattern):
        """Pola ditulis dengan [u]dpgen agar tidak mencocokkan shell pemanggilnya sendiri."""
        return bool(self.sh(host, f"ps -o args | grep '[u]dpgen {pattern}' || true").strip())

    def _detach(self, host, *args):
        cid = self.nodes[host]["properties"]["container_id"]
        subprocess.run(["docker", "exec", "-d", cid, "udpgen", *args], check=True, capture_output=True,
                       stdin=subprocess.DEVNULL)

    def start_traffic(self, reachable):
        """Generator UDP laju tetap per OD, port unik, laju eksplisit."""
        for i, (od, src, dst) in enumerate(ODS):
            port = str(5201 + i)
            if od not in reachable:
                continue
            if not self._running(dst, f"sink {port}"):
                self._detach(dst, "sink", port)
            if not self._running(src, f"send {ip_of(dst)} {port}"):
                self._detach(src, "send", ip_of(dst), port, str(int(RATE_MBPS * 1e6)))

    def stop_traffic(self):
        for host in HOSTS:
            self.sh(host, "pkill -x udpgen", check=False)

    def counters(self):
        """Counter tx per port, dengan stempel waktu tiap switch."""
        out = {}
        for sw in SWITCHES:
            text = self.sh(sw, f"{OFCTL} dump-ports br0")
            out[sw] = (time.time(), {int(p): int(tx) for p, _, tx in PORT_RE.findall(text) if tx.isdigit()})
        return out

    def utilization(self, before, after):
        ends, _, _ = port_tables()
        result = {}
        for a, b in LINKS:
            directions = {}
            for x, y in ((a, b), (b, a)):
                port = ends[(x, y)] + 1
                t0, c0 = before[x]
                t1, c1 = after[x]
                directions[f"{x}->{y}"] = 8 * (c1[port] - c0[port]) / (t1 - t0) / (C_MBPS * 1e6) * 100
            result[link_id(a, b)] = directions
        return result

    def clear_drawings(self):
        for drawing in self.api.call("GET", f"/projects/{self.pid}/drawings"):
            self.api.call("DELETE", f"/projects/{self.pid}/drawings/{drawing['drawing_id']}")
        self.labels, self.header = {}, None
        self.last_style = {}

    def _svg(self, text, color, size=15, width=320):
        safe = text.replace("&", "&amp;").replace("<", "&lt;")
        return (f'<svg height="{size + 10}" width="{width}"><text fill="{color}" font-family="sans-serif" '
                f'font-size="{size}" font-weight="bold">{safe}</text></svg>')

    def draw(self, scenario, failed, util, wcll, r_od):
        failed_ids = {link_id(*f) for f in failed}
        header = f"DEMO | {scenario} | WCLL {wcll:.1f}% | R_OD {r_od:.0f}%"
        svg = self._svg(header, "#222222", size=17, width=900)
        if self.header is None:
            self.header = self.api.call("POST", f"/projects/{self.pid}/drawings",
                                        {"x": -420, "y": -240, "z": 2, "svg": svg})["drawing_id"]
        else:
            self.api.call("PUT", f"/projects/{self.pid}/drawings/{self.header}", {"svg": svg})
        for a, b in LINKS:
            lid = link_id(a, b)
            down = lid in failed_ids
            value = max(util[lid].values()) if util else 0.0
            color = "#8a8a8a" if down else color_for(value)
            style = {"color": color, "width": 2 if down else 5, "type": 2 if down else 1}
            if self.last_style.get(lid) != style:
                self.api.call("PUT", f"/projects/{self.pid}/links/{self.links[lid]}", {"link_style": style})
                self.last_style[lid] = style
            text = "GAGAL" if down else f"{value:.0f}%"
            svg = self._svg(text, "#555555" if down else color, width=80)
            if lid not in self.labels:
                x = (SWITCHES[a][0] + SWITCHES[b][0]) / 2 + 12
                y = (SWITCHES[a][1] + SWITCHES[b][1]) / 2 - 8
                self.labels[lid] = self.api.call("POST", f"/projects/{self.pid}/drawings",
                                                 {"x": int(x), "y": int(y), "z": 2, "svg": svg})["drawing_id"]
            else:
                self.api.call("PUT", f"/projects/{self.pid}/drawings/{self.labels[lid]}", {"svg": svg})


def color_for(value):
    if value > 90:
        return "#c62828"
    if value > 67:
        return "#ef6c00"
    if value > 33:
        return "#b8960c"
    return "#2e7d32"


def compute_paths(failed):
    g = nx.Graph()
    g.add_nodes_from(SWITCHES)
    g.add_edges_from(LINKS)
    g.remove_edges_from(failed)
    paths, lost = {}, []
    for od, src, dst in ODS:
        a, b = HOSTS[src][0], HOSTS[dst][0]
        try:
            paths[od] = nx.shortest_path(g, a, b)
        except nx.NetworkXNoPath:
            lost.append(od)
    return paths, lost


def apply_scenario(lab, key):
    name, failed = SCENARIOS[key]
    lab.set_links(failed)
    paths, lost = compute_paths(failed)
    lab.install_flows(paths)
    lab.start_traffic(set(paths))
    r_od = (len(ODS) - len(lost)) / len(ODS) * 100
    return name, failed, paths, lost, r_od


def worst(util):
    best_value, best_arah = -1.0, ""
    for directions in util.values():
        for arah, value in directions.items():
            if value > best_value:
                best_value, best_arah = value, arah
    return best_value, best_arah


def render(name, failed, paths, lost, r_od, util):
    failed_ids = {link_id(*f) for f in failed}
    wcll, arah = worst(util) if util else (0.0, "-")
    lines = ["\033[2J\033[H", "DEMO PROGRES WCLL  (bukan data penelitian)", "=" * 60, f"Skenario : {name}",
             f"WCLL     : {wcll:5.1f} %   pada {arah}", f"R_OD     : {r_od:5.1f} %"
             + (f"   terputus: {', '.join(lost)}" if lost else ""), "", "Utilisasi per tautan (maksimum dua arah):"]
    for a, b in LINKS:
        lid = link_id(a, b)
        if lid in failed_ids:
            lines.append(f"  {lid:6s} GAGAL")
        else:
            value = max(util[lid].values()) if util else 0.0
            lines.append(f"  {lid:6s} {value:5.1f} % " + "#" * int(min(value, 100) / 2.5))
    lines += ["", "Jalur per OD:"]
    for od, src, dst in ODS:
        lines.append(f"  {od} {src}->{dst}: " + ("-".join(paths[od]) if od in paths else "TERPUTUS"))
    lines += ["", "Pilih: " + "  ".join(f"[{k}] {v[0]}" for k, v in SCENARIOS.items()), "       [q] keluar", "> "]
    sys.stdout.write("\n".join(lines))
    sys.stdout.flush()


def cmd_siapkan():
    api = Api()
    project = next((p for p in api.call("GET", "/projects") if p["name"] == PROJECT), None)
    if project is None:
        project = api.call("POST", "/projects", {"name": PROJECT, "auto_close": False})
    pid = project["project_id"]
    api.call("POST", f"/projects/{pid}/open")
    api.call("PUT", f"/projects/{pid}", {"auto_close": False})
    templates = {t["name"]: t["template_id"] for t in api.call("GET", "/templates")}
    nodes = {n["name"]: n for n in api.call("GET", f"/projects/{pid}/nodes")}
    for name in nodes:
        if name not in SWITCHES and name not in HOSTS:
            api.call("DELETE", f"/projects/{pid}/nodes/{nodes[name]['node_id']}")
    nodes = {n["name"]: n for n in api.call("GET", f"/projects/{pid}/nodes")}
    for name, (x, y) in SWITCHES.items():
        if name not in nodes:
            nodes[name] = api.call("POST", f"/projects/{pid}/templates/{templates['demo-switch']}",
                                   {"x": x, "y": y, "name": name, "compute_id": "local"})
    for name, (_, x, y) in HOSTS.items():
        if name not in nodes:
            nodes[name] = api.call("POST", f"/projects/{pid}/templates/{templates['demo-host']}",
                                   {"x": x, "y": y, "name": name, "compute_id": "local"})
    ends, host_port, _ = port_tables()
    existing = api.call("GET", f"/projects/{pid}/links")
    if not existing:
        for a, b in LINKS:
            api.call("POST", f"/projects/{pid}/links", {"nodes": [
                {"node_id": nodes[a]["node_id"], "adapter_number": ends[(a, b)], "port_number": 0},
                {"node_id": nodes[b]["node_id"], "adapter_number": ends[(b, a)], "port_number": 0}]})
        for host, (sw, _, _) in HOSTS.items():
            api.call("POST", f"/projects/{pid}/links", {"nodes": [
                {"node_id": nodes[sw]["node_id"], "adapter_number": host_port[host], "port_number": 0},
                {"node_id": nodes[host]["node_id"], "adapter_number": 0, "port_number": 0}]})
    print(f"Project {PROJECT}: {len(nodes)} node, {len(LINKS) + len(HOSTS)} tautan.")


def prepare():
    lab = Lab()
    lab.start_all()
    lab.configure()
    lab.clear_drawings()
    return lab


def cmd_jalankan():
    lab = prepare()
    key = "1"
    name, failed, paths, lost, r_od = apply_scenario(lab, key)
    before = lab.counters()
    util = {}
    try:
        while True:
            render(name, failed, paths, lost, r_od, util)
            ready, _, _ = select.select([sys.stdin], [], [], REFRESH_S)
            if ready:
                line = sys.stdin.readline()
                choice = line.strip().lower()
                if choice == "q" or not line:  # EOF diperlakukan sebagai keluar
                    break
                if choice in SCENARIOS:
                    key = choice
                    name, failed, paths, lost, r_od = apply_scenario(lab, key)
                    util = {}
                    before = lab.counters()
                continue
            after = lab.counters()
            util = lab.utilization(before, after)
            before = after
            lab.draw(name, failed, util, worst(util)[0], r_od)
    finally:
        lab.stop_traffic()
        print("\nTrafik dihentikan. Node tetap menyala; matikan dengan: python3 demo/demo.py berhenti")


def cpu_idle():
    def read():
        values = [int(x) for x in open("/proc/stat").readline().split()[1:]]
        return values[3], sum(values[:8])
    i0, t0 = read()
    time.sleep(1)
    i1, t1 = read()
    return 100 * (i1 - i0) / max(1, t1 - t0)


def cmd_otomatis(settle=6, window=15):
    lab = prepare()
    out = ROOT / "hasil"
    out.mkdir(exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    rows = []
    for key, (label, _) in SCENARIOS.items():
        name, failed, paths, lost, r_od = apply_scenario(lab, key)
        time.sleep(settle)
        before = lab.counters()
        time.sleep(window)
        after = lab.counters()
        util = lab.utilization(before, after)
        wcll, arah = worst(util)
        lab.draw(name, failed, util, wcll, r_od)
        idle = cpu_idle()
        print(f"{name}: WCLL {wcll:.1f}% ({arah}), R_OD {r_od:.0f}%, idle laptop {idle:.0f}%", flush=True)
        print("  jalur:", {k: "-".join(v) for k, v in paths.items()}, "terputus:", lost, flush=True)
        rows.append({"label": "DEMO, bukan data penelitian", "skenario": name, "k": len(failed),
                     "tautan_gagal": ";".join(link_id(*f) for f in failed), "wcll_pct": round(wcll, 2),
                     "arah_wcll": arah, "r_od_pct": r_od, "od_terputus": ";".join(lost),
                     **{f"util_{k}_pct": round(max(v.values()), 2) for k, v in util.items()},
                     "idle_laptop_pct": round(idle, 1)})
        if key != list(SCENARIOS)[-1] and "--tahan" in sys.argv:
            input("Enter untuk skenario berikutnya... ")
    lab.stop_traffic()
    path = out / f"hasil_demo_{stamp}.csv"
    with open(path, "w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print("Tersimpan:", path)


def cmd_berhenti():
    lab = Lab()
    lab.stop_traffic()
    lab.api.call("POST", f"/projects/{lab.pid}/nodes/stop", {})
    print("Node Demo-WCLL dihentikan.")


def main():
    commands = {"siapkan": cmd_siapkan, "jalankan": cmd_jalankan, "otomatis": cmd_otomatis, "berhenti": cmd_berhenti}
    if len(sys.argv) < 2 or sys.argv[1] not in commands:
        raise SystemExit(__doc__)
    commands[sys.argv[1]]()


if __name__ == "__main__":
    main()
