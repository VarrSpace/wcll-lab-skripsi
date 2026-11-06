"""Traffic Module (Tabel 3.7, Bab 3.5.1).

iperf3 UDP laju tetap, satu aliran per OD, port unik, -b selalu eksplisit, JSON.
Hasilnya hanya pengalaman ujung ke ujung, bukan beban per tautan.
"""
import json
import subprocess
import time
from pathlib import Path


def rate_bps(traffic_cfg, level):
    value = traffic_cfg["laju_mbps"][level]
    if isinstance(value, str):
        raise ValueError(f"laju taraf {level} masih TODO")
    return int(float(value) * 1e6)


def demanded_load(paths, demand_bps):
    """Beban diminta per arah tautan: jumlah laju OD yang jalurnya lewat arah itu."""
    totals = {}
    for od_id, path in paths.items():
        for a, b in zip(path, path[1:]):
            totals[(a, b)] = totals.get((a, b), 0.0) + float(demand_bps[od_id])
    return totals


def rate_for_target(target_pct, capacity_mbps, n_max):
    """r = U_target x C_e / n_maks, dalam Mbit/s."""
    return target_pct / 100 * capacity_mbps / n_max


def od_port(traffic_cfg, index):
    return int(traffic_cfg.get("base_port", 5201)) + index


class TrafficRun:
    def __init__(self, net, td, traffic_cfg, level, out_dir, run_id):
        self.net, self.td, self.cfg, self.level = net, td, traffic_cfg, level
        self.out_dir, self.run_id = Path(out_dir), run_id
        self.out_dir.mkdir(parents=True, exist_ok=True)
        self.bps = rate_bps(traffic_cfg, level)
        self.clients, self.servers, self.handles = {}, {}, []

    def _files(self, od):
        safe = od["id"].replace("/", "_")
        return (self.out_dir / f"{self.run_id}_{safe}_client.json",
                self.out_dir / f"{self.run_id}_{safe}_server.json")

    def _spawn(self, host, cmd, path):
        fh = open(path, "w")
        self.handles.append(fh)
        return self.net[host].popen(cmd, stdout=fh, stderr=subprocess.STDOUT)

    def start(self, od_pairs, reachable_ids, duration_s):
        """Server dulu, lalu klien. OD terputus tidak diberi proses iperf3."""
        active = [(i, od) for i, od in enumerate(od_pairs) if od["id"] in reachable_ids]
        for i, od in active:
            port = od_port(self.cfg, i)
            self.servers[od["id"]] = self._spawn(
                od["dst"], ["iperf3", "-s", "-1", "-J", "-p", str(port)], self._files(od)[1])
        time.sleep(0.5)
        for i, od in active:
            port = od_port(self.cfg, i)
            self.clients[od["id"]] = self._spawn(
                od["src"],
                ["iperf3", "-c", self.td.host_ip(od["dst"]), "-p", str(port), "-u",
                 "-b", str(self.bps), "-t", str(duration_s), "--json"],
                self._files(od)[0])

    def stop(self, deadline_s=15):
        """Tunggu klien selesai; yang melewati batas dihentikan dan dicatat."""
        forced = []
        end = time.time() + deadline_s
        for od_id, proc in list(self.clients.items()) + list(self.servers.items()):
            try:
                proc.wait(timeout=max(0.1, end - time.time()))
            except subprocess.TimeoutExpired:
                proc.terminate()
                forced.append(od_id)
                try:
                    proc.wait(timeout=3)
                except subprocess.TimeoutExpired:
                    proc.kill()
        for fh in self.handles:
            fh.close()
        return forced

    def results(self, od_pairs):
        """Baris traffic_endpoints.csv. OD terputus: laju diterima dan loss kosong."""
        rows, problems = [], []
        for od in od_pairs:
            row = {"run_id": self.run_id, "pasangan_od": od["id"], "laju_diminta_bps": self.bps,
                   "laju_diterima_bps": "", "loss_pct": ""}
            if od["id"] in self.clients:
                try:
                    summary = parse_receiver(self._files(od)[1])
                    row["laju_diterima_bps"] = summary["bps"]
                    row["loss_pct"] = summary["loss_pct"]
                except (ValueError, KeyError, OSError) as exc:
                    problems.append(f"{od['id']}: {exc}")
            rows.append(row)
        return rows, problems


def parse_receiver(path):
    """Laju diterima dan loss dari JSON sisi penerima.

    Pada iperf3 3.9, end.sum.bytes di sisi penerima selalu 0 untuk UDP, sehingga
    laju dihitung dari deret interval. Loss diambil dari end.sum.
    """
    with open(path) as fh:
        data = json.load(fh)
    if "error" in data:
        raise ValueError(data["error"])
    intervals = [i["sum"] for i in data["intervals"]]
    if not intervals:
        raise ValueError("JSON penerima tanpa interval")
    elapsed = intervals[-1]["end"] - intervals[0]["start"]
    if elapsed <= 0:
        raise ValueError("durasi penerimaan nol")
    received = sum(i["bytes"] for i in intervals)
    return {"bps": 8 * received / elapsed, "loss_pct": float(data["end"]["sum"]["lost_percent"])}
