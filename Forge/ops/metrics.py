"""Local Docker Unix-socket metrics and PID observations; no process mutation."""
import http.client
import json
import os
from pathlib import Path
import socket
import sqlite3
import time
import urllib.parse
import html
from contextlib import contextmanager
from common import STATE, run, now, design

PROJECT = "ragbaz-forge"


class UnixHTTP(http.client.HTTPConnection):
    def __init__(self, path):
        super().__init__("localhost", timeout=10)
        self.path = path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


def endpoint():
    host = os.environ.get("DOCKER_HOST")
    if not host:
        host = run(["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"])
    if not host.startswith("unix://"):
        raise ValueError("Local Unix Docker endpoint required; remote /proc is a different machine")
    return host[7:]


def api(path, socket_path):
    connection = UnixHTTP(socket_path)
    try:
        connection.request("GET", "/v1.41" + path)
        response = connection.getresponse()
        body = response.read(8_000_001)
        if response.status != 200 or len(body) > 8_000_000:
            raise RuntimeError("Docker observation unavailable")
        return json.loads(body)
    finally:
        connection.close()


def inventory(sock=None):
    sock = sock or endpoint()
    query = urllib.parse.urlencode({"all": "true", "filters": json.dumps({
        "label": [f"com.docker.compose.project={PROJECT}"]})})
    return api("/containers/json?" + query, sock)


def containers():
    return [{"id": c["Id"], "name": c["Names"][0].lstrip("/"),
             "service": c["Labels"].get("com.docker.compose.service"),
             "state": c["State"], "status": c["Status"], "image": c["Image"],
             "deployment_root": c["Labels"].get("com.docker.compose.project.working_dir")}
            for c in inventory()]


def process(pid, scope):
    try:
        base = Path("/proc") / str(pid)
        text = (base / "stat").read_text()
        # comm can contain spaces and parentheses.
        fields = text[text.rfind(")") + 2:].split()
        return {"pid": int(pid), "scope": scope, "name": (base / "comm").read_text().strip(),
                "start_ticks": int(fields[19]),
                "cpu_seconds": (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK"),
                "rss_bytes": int(fields[21]) * os.sysconf("SC_PAGE_SIZE"),
                "uid": base.stat().st_uid, "availability": "available"}
    except (OSError, ValueError, IndexError):
        return {"pid": int(pid), "scope": scope, "availability": "unavailable"}


def rate(current, previous, dt):
    if previous is None or dt <= 0 or current < previous:
        return None
    return (current - previous) / dt


@contextmanager
def database(path=None):
    path = Path(path or STATE / "metrics.sqlite3")
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    db = sqlite3.connect(path)
    os.chmod(path, 0o600)
    db.execute("CREATE TABLE IF NOT EXISTS samples (id INTEGER PRIMARY KEY, ts REAL NOT NULL, body TEXT NOT NULL)")
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def sample(db_path=None):
    ts = time.time()
    value = {"schema": "ragbaz.forge.metrics/1", "observed_at": now(), "timestamp": ts,
             "machine": socket.gethostname(), "observer_uid": os.getuid(),
             "boot_id": Path("/proc/sys/kernel/random/boot_id").read_text().strip(),
             "containers": [], "processes": [], "gaps": [],
             "network_scope": "container network namespace; never per-PID bandwidth",
             "cpu_unit": "percent of one logical CPU; may exceed 100",
             "memory_unit": "bytes; container cgroup usage includes cache, PID RSS can double-count shared pages"}
    seen = set()
    try:
        sock = endpoint()
        for c in inventory(sock):
            scope = c["Id"]
            row = {"id": scope, "name": c["Names"][0].lstrip("/"), "state": c["State"]}
            if c["State"] != "running":
                row["availability"] = "unavailable"
                value["containers"].append(row)
                continue
            try:
                stats = api(f"/containers/{scope}/stats?stream=false&one-shot=true", sock)
                row.update(availability="available",
                           cpu_seconds=stats["cpu_stats"]["cpu_usage"]["total_usage"] / 1e9,
                           memory_bytes=stats["memory_stats"].get("usage"),
                           rx_bytes=sum(n["rx_bytes"] for n in stats.get("networks", {}).values()) if "networks" in stats else None,
                           tx_bytes=sum(n["tx_bytes"] for n in stats.get("networks", {}).values()) if "networks" in stats else None)
                top = api(f"/containers/{scope}/top?ps_args=-eo%20pid", sock)
                index = top["Titles"].index("PID")
                for fields in top["Processes"]:
                    pid = int(fields[index])
                    seen.add(pid)
                    value["processes"].append(process(pid, scope))
            except (OSError, ValueError, KeyError, RuntimeError, http.client.HTTPException):
                row["availability"] = "unavailable"
                value["gaps"].append("container stats/top unavailable: " + scope[:12])
            value["containers"].append(row)
    except (OSError, ValueError, RuntimeError, http.client.HTTPException) as e:
        value["gaps"].append("Docker inventory unavailable: " + type(e).__name__)
    # Explicit executable/script identities, not arbitrary substring matches.
    helpers = {"forge_ci.py", "ci_snapshot.py", "runner_observation.py", "akka.py",
               "forgejo", "forgejo-runner", "rustfs", "zot", "zot-linux-amd64"}
    for base in Path("/proc").iterdir():
        if not base.name.isdigit() or int(base.name) in seen:
            continue
        try:
            argv = (base / "cmdline").read_bytes().split(b"\0")
            names = [Path(a.decode(errors="replace")).name for a in argv[:2]]
            is_forge_script = any(
                b"/Forge/" in a and Path(a.decode(errors="replace")).name in
                {"mirror.py", "ci_outputs.py", "oci_outputs.py", "forge.py"} for a in argv[:2])
            if not set(names) & helpers and not is_forge_script:
                continue
            value["processes"].append(process(int(base.name), "host"))
        except OSError:
            continue
    value["gaps"].append("Other-user rootless engines, exited short-lived helpers and inaccessible /proc are not fully observable")
    with database(db_path) as db:
        last = db.execute("SELECT body FROM samples ORDER BY id DESC LIMIT 1").fetchone()
        previous = json.loads(last[0]) if last else {}
        dt = ts - previous.get("timestamp", ts)
        same_machine = (previous.get("machine") == value["machine"]
                        and previous.get("boot_id") == value["boot_id"])
        for kind in ("containers", "processes"):
            def identity(r):
                return r.get("id") if kind == "containers" else (r["pid"], r.get("start_ticks"), r["scope"])
            old = {identity(r): r for r in previous.get(kind, [])} if same_machine else {}
            for r in value[kind]:
                before = old.get(identity(r), {})
                cpu = (rate(r["cpu_seconds"], before.get("cpu_seconds"), dt)
                       if r.get("availability") == "available" else None)
                r["cpu_percent"] = None if cpu is None else cpu * 100
                if kind == "containers":
                    for direction in ("rx", "tx"):
                        current = r.get(direction + "_bytes")
                        r[direction + "_bytes_per_second"] = (
                            None if current is None else rate(current, before.get(direction + "_bytes"), dt))
        value["interval_seconds"] = dt if last else None
        db.execute("INSERT INTO samples(ts,body) VALUES (?,?)", (ts, json.dumps(value)))
    return value


def history(limit=120, db_path=None):
    with database(db_path) as db:
        rows = db.execute("SELECT body FROM samples ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [json.loads(row[0]) for row in reversed(rows)]


def graph(path, rows, scope="containers"):
    """Time-scaled SVG with separate service series; missing samples break lines."""
    d = design()
    colors = d.THEMES["ragbaz"] if d else {}
    roles = ["ink.link", "status.ok", "status.warn", "status.error", "delta.moved", "ink.body"]
    metrics = [("cpu_percent", "CPU (% of one CPU)"),
               ("memory_bytes" if scope == "containers" else "rss_bytes", "Memory (MiB)")]
    if scope == "containers":
        metrics += [("rx_bytes_per_second", "Receive (KiB/s)"),
                    ("tx_bytes_per_second", "Transmit (KiB/s)")]
    def label(c):
        return c["name"] if scope == "containers" else f'{c.get("name", "unknown")} PID {c["pid"]} start {c.get("start_ticks", "?")}'
    names = sorted({label(c) for r in rows for c in r[scope]})
    legend_y = 105 + len(metrics) * 180
    height = legend_y + ((len(names) + 1) // 2) * 20 + 90
    start = rows[0]["timestamp"] if rows else 0
    span = max(1, rows[-1]["timestamp"] - start) if rows else 1
    esc = html.escape
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="{height}" viewBox="0 0 1000 {height}">',
           '<title>Forge resource observations over time</title>',
           f'<rect width="1000" height="{height}" fill="{colors.get("surface.page", "white")}"/>',
           f'<g font-family="monospace" font-size="12" fill="{colors.get("ink.body", "black")}">',
           f'<text x="50" y="25">Forge: {scope} resource history; network attribution is container-only</text>']
    if len(rows) < 2:
        svg.append('<text x="50" y="50">Insufficient history: collect at least two samples.</text>')
    for panel, (key, title) in enumerate(metrics):
        top = 85 + panel * 180
        scale = 1048576 if key in ("memory_bytes", "rss_bytes") else 1024 if "bytes_per_second" in key else 1
        vals = [c[key] / scale for r in rows for c in r[scope] if c.get(key) is not None]
        high = max(vals, default=1) or 1
        svg.append(f'<text x="50" y="{top-10}">{title}; range 0–{high:.2f}</text>')
        svg.append(f'<path d="M 75 {top} V {top+120} H 950" fill="none" stroke="currentColor"/>')
        for i, name in enumerate(names):
            color = colors.get(roles[i % len(roles)], "black")
            points = []
            def flush():
                if points:
                    svg.append(f'<polyline points="{" ".join(points)}" fill="none" stroke="{color}" stroke-width="2"/>')
                    points.clear()
            for r in rows:
                c = next((c for c in r[scope] if label(c) == name), {})
                v = c.get(key)
                if v is None:
                    flush()
                    continue
                x = 75 + 875 * (r["timestamp"] - start) / span
                y = top + 120 - 120 * (v / scale) / high
                points.append(f"{x:.2f},{y:.2f}")
            flush()
    for i, name in enumerate(names):
        color = colors.get(roles[i % len(roles)], "black")
        svg.append(f'<text x="{50+(i%2)*460}" y="{legend_y+(i//2)*20}" fill="{color}">{esc(name)}</text>')
    window = (rows[0]["observed_at"] + " → " + rows[-1]["observed_at"]) if rows else "No samples"
    svg += [f'<text x="50" y="{height-30}">{esc(window)}</text>',
            f'<text x="50" y="{height-10}">X axis: elapsed wall-clock time; gaps unknown; counters reset on restart.</text>', '</g></svg>']
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text("\n".join(svg))
    return {"graph": str(Path(path).resolve()), "samples": len(rows), "window": window}
