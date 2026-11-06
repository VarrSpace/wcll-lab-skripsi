"""Failure Scenario Module (Tabel 3.7, Bab 3.5.2).

Kegagalan fail-stop HANYA lewat net.configLinkStatus. Tidak memakai tc/netem.
"""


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
