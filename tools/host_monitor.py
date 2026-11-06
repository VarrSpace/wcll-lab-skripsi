#!/usr/bin/env python3
"""Dijalankan di laptop: CPU mesin induk dan proses QEMU per detik, tanpa dependensi."""
import os
import sys
import time

pid, out = sys.argv[1], sys.argv[2]
TICK = os.sysconf("SC_CLK_TCK")


def host():
    v = [int(x) for x in open("/proc/stat").readline().split()[1:]]
    return v[3], sum(v[:8])


def qemu():
    tail = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
    return int(tail[11]) + int(tail[12])


def mem_available_mb():
    for line in open("/proc/meminfo"):
        if line.startswith("MemAvailable"):
            return int(line.split()[1]) // 1024


with open(out, "w", buffering=1) as fh:
    fh.write("epoch,host_idle_pct,qemu_cpu_pct,mem_tersedia_mb\n")
    idle0, total0 = host()
    q0, t0 = qemu(), time.time()
    while True:
        time.sleep(1)
        idle1, total1 = host()
        q1, t1 = qemu(), time.time()
        share = 100 * (idle1 - idle0) / max(1, total1 - total0)
        fh.write(f"{t1:.3f},{share:.2f},{100 * (q1 - q0) / TICK / (t1 - t0):.2f},{mem_available_mb()}\n")
        idle0, total0, q0, t0 = idle1, total1, q1, t1
