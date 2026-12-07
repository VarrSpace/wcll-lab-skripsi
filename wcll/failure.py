"""Failure Scenario Module (Tabel 3.7, Bab 3.5.2).

Kegagalan fail-stop HANYA lewat net.configLinkStatus. Tidak memakai tc/netem.
Daftar skenario disusun dengan aturan tertulis dan seed; tidak melihat hasil eksperimen.
"""
import itertools
import random

from wcll import topology

SCENARIO_COLUMNS = ["scenario_id", "topologi", "k", "tautan_gagal", "kelas_pemilihan", "alasan", "seed",
                    "tanggal_dibekukan"]


def critical_links(td, top_links):
    """{link_id: [alasan...]} untuk bridge, gabungan semua potongan minimum, dan tautan tertinggi baseline."""
    graph = td.graph()
    lam, _, members = topology.min_cut_union(graph)
    reasons = {}
    for link in topology.bridges(graph):
        reasons.setdefault(link, []).append("bridge")
    for link in members:
        reasons.setdefault(link, []).append(f"anggota potongan minimum (lambda = {lam})")
    for link in top_links:
        reasons.setdefault(link, []).append("utilisasi tertinggi pada baseline")
    return reasons


def _order(td):
    return [topology.link_id(a, b) for a, b, _ in td.links]


def build_candidates(td, top_links, seed, k1_seluruh_tautan=False):
    """Kandidat skenario berurutan. Tiap kelas k = 2 diacak sekali, sehingga m kecil adalah awalan dari m besar.

    Masukan: definisi topologi, tautan berutilisasi tertinggi baseline, dan seed.
    Proses: k = 1 memuat seluruh tautan kritis ditambah tautan non-kritis acak sebanyak jumlah tautan kritis
    (atau seluruhnya bila lebih sedikit). Dengan k1_seluruh_tautan=True, k = 1 memuat setiap tautan secara
    eksplisit tanpa pengacakan. Pada Topologi A dan B kedua aturan menghasilkan himpunan yang sama karena tautan
    non-kritis lebih sedikit daripada tautan kritis (lihat k1_coverage).
    Keluaran: baris kandidat dengan kolom 'urutan_kelas'; m dipilih saat pembekuan. Setiap topologi memakai
    generator random.Random(seed) yang baru dan langkah yang sama.
    """
    rng = random.Random(seed)
    reasons = critical_links(td, top_links)
    links = _order(td)
    critical = [l for l in links if l in reasons]
    others = [l for l in links if l not in reasons]
    chosen = rng.sample(others, min(len(critical), len(others)))
    if k1_seluruh_tautan:
        chosen = [l for l in others]  # enumerasi eksplisit; generator tetap dipanggil agar urutan k = 2 sama
    rows = [{"scenario_id": f"{td.name}-k0", "topologi": td.name, "k": 0, "tautan_gagal": "–", "kelas_pemilihan": "–",
             "alasan": "Baseline", "seed": "–", "urutan_kelas": 0}]
    number = 0
    for link in critical:
        number += 1
        rows.append({"scenario_id": f"{td.name}-k1-{number:02d}", "topologi": td.name, "k": 1, "tautan_gagal": link,
                     "kelas_pemilihan": "kritis", "alasan": "; ".join(reasons[link]), "seed": seed, "urutan_kelas": number})
    for index, link in enumerate(chosen, 1):
        number += 1
        rows.append({"scenario_id": f"{td.name}-k1-{number:02d}", "topologi": td.name, "k": 1, "tautan_gagal": link,
                     "kelas_pemilihan": "nonkritis" if k1_seluruh_tautan else "acak",
                     "alasan": "tautan non-kritis" if k1_seluruh_tautan else "tautan acak non-kritis",
                     "seed": seed, "urutan_kelas": index})
    classes = (("kritis+kritis", list(itertools.combinations(critical, 2))),
               ("kritis+acak", list(itertools.product(critical, others))),
               ("acak+acak", list(itertools.combinations(others, 2))))
    for name, pairs in classes:
        rng.shuffle(pairs)
        for index, pair in enumerate(pairs, 1):
            first = "; ".join(reasons.get(pair[0], ["tautan acak non-kritis"]))
            second = "; ".join(reasons.get(pair[1], ["tautan acak non-kritis"]))
            rows.append({"scenario_id": "", "topologi": td.name, "k": 2, "tautan_gagal": ";".join(pair),
                         "kelas_pemilihan": name, "alasan": f"{pair[0]}: {first} | {pair[1]}: {second}", "seed": seed,
                         "urutan_kelas": index})
    return rows


def select_scenarios(candidates, m, random_random=1, freeze_date=""):
    """Ambil seluruh k = 0 dan k = 1, lalu m per kelas kritis untuk k = 2, dan `random_random` untuk acak+acak.

    Kelas dengan kandidat lebih sedikit daripada target ditolak (ValueError), sehingga jumlah skenario terpilih
    selalu sama dengan rancangan. Kelas kosong dengan target 0 diperbolehkan.
    """
    available = {}
    for row in candidates:
        if row["k"] == 2:
            key = (row["topologi"], row["kelas_pemilihan"])
            available[key] = available.get(key, 0) + 1
    for topo in sorted({row["topologi"] for row in candidates}):
        for name in ("kritis+kritis", "kritis+acak", "acak+acak"):
            need = random_random if name == "acak+acak" else m
            have = available.get((topo, name), 0)
            if have < need:
                raise ValueError(f"Topologi {topo}, kelas {name}: kandidat {have} < target {need}")
    selected, counter = [], {}
    for row in candidates:
        if row["k"] == 2:
            limit = random_random if row["kelas_pemilihan"] == "acak+acak" else m
            if row["urutan_kelas"] > limit:
                continue
            counter[row["topologi"]] = counter.get(row["topologi"], 0) + 1
            row = dict(row, scenario_id=f"{row['topologi']}-k2-{counter[row['topologi']]:02d}")
        selected.append({c: (row.get(c, freeze_date) if c != "tanggal_dibekukan" else (freeze_date if row["k"] else "–"))
                         for c in SCENARIO_COLUMNS})
    return selected


def k1_coverage(td, rows):
    """(tautan yang diuji pada k = 1, tautan yang tidak diuji) untuk memeriksa enumerasi k = 1."""
    links = _order(td)
    tested = {r["tautan_gagal"] for r in rows if str(r["k"]) == "1" and r["topologi"] == td.name}
    return [l for l in links if l in tested], [l for l in links if l not in tested]


# Nama kelas di data (dibekukan) dan nama yang dipakai di naskah.
KELAS_NASKAH = {"kritis+kritis": "kritis–kritis", "kritis+acak": "kritis–nonkritis", "acak+acak": "nonkritis–nonkritis",
                "enumerasi": "enumerasi pelengkap"}


def complete_k2(td, frozen_rows, freeze_date=""):
    """Daftar pelengkap: seluruh kombinasi dua tautan yang belum ada di daftar beku (permintaan pembimbing).

    Daftar beku tidak diubah. Nomor melanjutkan nomor k = 2 daftar beku, misalnya A-k2-06 dst., agar base
    condition k = 2 dapat dianalisis sebagai enumerasi lengkap.
    """
    frozen = [r for r in frozen_rows if r["topologi"] == td.name and str(r["k"]) == "2"]
    done = {frozenset(r["tautan_gagal"].split(";")) for r in frozen}
    number = len(frozen)
    rows = []
    for a, b in itertools.combinations(_order(td), 2):
        if frozenset((a, b)) in done:
            continue
        number += 1
        rows.append({"scenario_id": f"{td.name}-k2-{number:02d}", "topologi": td.name, "k": 2,
                     "tautan_gagal": f"{a};{b}", "kelas_pemilihan": "enumerasi",
                     "alasan": "pelengkap seluruh kombinasi k = 2", "seed": "–", "tanggal_dibekukan": freeze_date})
    return rows


def parse_failed_links(text):
    """'s1-s2;s3-s4' -> [('s1','s2'), ('s3','s4')]; '', '-', '–' -> []."""
    if text is None or str(text).strip() in ("", "-", "–", "nan"):
        return []
    return [tuple(item.strip().split("-")) for item in str(text).split(";") if item.strip()]


def _interface_states(net, a, b):
    states = {}
    for link in net.linksBetween(net[a], net[b]):
        for intf in (link.intf1, link.intf2):
            states[intf.name] = bool(intf.isUp())
    return states


def apply_failures(net, failed):
    """Link down; kembalikan status antarmuka dari sisi Mininet."""
    states = {}
    for a, b in failed:
        net.configLinkStatus(a, b, "down")
        current = _interface_states(net, a, b)
        if not current or any(current.values()):
            raise RuntimeError(f"tautan {a}-{b} tidak berhasil diputus: {current}")
        states.update(current)
    return states


def restore_failures(net, failed):
    for a, b in failed:
        net.configLinkStatus(a, b, "up")
