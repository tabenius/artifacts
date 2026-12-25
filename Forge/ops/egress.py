"""Egress ledger: per-connection rows from Squid (Forge/egress) attributed to
fleet principals by listen port, plus interface counters that measure how much
traffic bypassed the ledger. HTTPS rows are host:port and byte counts only."""
import gzip
import json
import time
from collections import defaultdict
from pathlib import Path

from common import ROOT, STATE, now

LEDGER = Path("/var/log/squid/ragbaz-egress.log")
PRINCIPALS = ROOT / "Forge/egress/principals.json"
SAMPLES = STATE / "egress-interfaces.jsonl"
SKIP_IFACES = ("lo", "docker", "br-", "veth", "virbr", "tailscale")


def principals():
    return {p["port"]: p["name"] for p in json.loads(PRINCIPALS.read_text())["principals"]}


def interfaces():
    out = {}
    for d in sorted(Path("/sys/class/net").iterdir()):
        if d.name.startswith(SKIP_IFACES):
            continue
        stats = d / "statistics"
        out[d.name] = {k: int((stats / f"{k}_bytes").read_text()) for k in ("rx", "tx")}
    return out


def sample():
    """Append one interface-counter observation (physical uplinks only)."""
    row = {"observed_at": now(), "ts": time.time(), "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
           "interfaces": interfaces()}
    SAMPLES.parent.mkdir(parents=True, exist_ok=True)
    with SAMPLES.open("a") as f:
        f.write(json.dumps(row) + "\n")
    return row


def ledger_rows(since):
    files = sorted(LEDGER.parent.glob(LEDGER.name + "*"), key=lambda p: p.stat().st_mtime)
    for path in files:
        if path.stat().st_mtime < since:
            continue
        opener = gzip.open if path.suffix == ".gz" else open
        with opener(path, "rt", errors="replace") as f:
            for line in f:
                parts = line.split()
                if len(parts) < 11:
                    continue
                ts = float(parts[0])
                if ts < since:
                    continue
                url = parts[4]
                if url.startswith("error:transaction-end-before-headers"):
                    continue  # a bare TCP probe (apt-proxy-detect), not a request
                host = url.split("/")[2] if "://" in url else url
                yield {"ts": ts, "port": int(parts[2]), "method": parts[3], "host": host.rsplit(":", 1)[0] if host.endswith(":443") else host,
                       "status": parts[5], "up": int(parts[6]), "down": int(parts[7]), "ms": int(parts[8]), "result": parts[9]}


def interface_delta(since):
    """Bytes on physical uplinks since `since`, summed over same-boot sample pairs."""
    try:
        rows = [json.loads(l) for l in SAMPLES.read_text().splitlines() if l.strip()]
    except FileNotFoundError:
        return None
    rx = tx = 0
    covered_from = None
    for a, b in zip(rows, rows[1:]):
        if b["ts"] < since or a["boot_id"] != b["boot_id"]:
            continue
        covered_from = covered_from or a["observed_at"]
        for name, cur in b["interfaces"].items():
            prev = a["interfaces"].get(name)
            if prev and cur["rx"] >= prev["rx"] and cur["tx"] >= prev["tx"]:
                rx += cur["rx"] - prev["rx"]
                tx += cur["tx"] - prev["tx"]
    return None if covered_from is None else {"rx_bytes": rx, "tx_bytes": tx, "from": covered_from}


def report(hours=24, top=15):
    since = time.time() - hours * 3600
    names = principals()
    by_principal = defaultdict(lambda: {"connections": 0, "down_bytes": 0, "up_bytes": 0})
    by_host = defaultdict(lambda: {"connections": 0, "down_bytes": 0, "up_bytes": 0, "principals": set()})
    first = None
    for r in ledger_rows(since):
        first = first or r["ts"]
        who = names.get(r["port"], f"port-{r['port']}")
        for bucket in (by_principal[who], by_host[r["host"]]):
            bucket["connections"] += 1
            bucket["down_bytes"] += r["down"]
            bucket["up_bytes"] += r["up"]
        by_host[r["host"]]["principals"].add(who)
    total_down = sum(p["down_bytes"] for p in by_principal.values())
    total_up = sum(p["up_bytes"] for p in by_principal.values())
    iface = interface_delta(since)
    coverage = None
    if iface and iface["rx_bytes"]:
        coverage = {"uplink": iface, "ledger_share_of_rx": round(total_down / iface["rx_bytes"], 3),
                    "unattributed_rx_bytes": max(iface["rx_bytes"] - total_down, 0),
                    "note": "uplink counts include TLS/TCP overhead and non-proxied traffic; share is a lower bound on coverage"}
    hosts = sorted(by_host.items(), key=lambda kv: -kv[1]["down_bytes"])[:top]
    return {"schema": "ragbaz.forge.egress-report/1", "observed_at": now(), "window_hours": hours,
            "ledger_first_row": first and time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(first)),
            "totals": {"down_bytes": total_down, "up_bytes": total_up},
            "principals": dict(sorted(by_principal.items(), key=lambda kv: -kv[1]["down_bytes"])),
            "top_hosts": [{"host": h, **{k: v for k, v in d.items() if k != "principals"}, "principals": sorted(d["principals"])}
                          for h, d in hosts],
            "coverage": coverage or "no interface samples in window (run `forge egress sample` on a timer)"}
