"""Shared bounded observations, private state and fleet terminal rendering."""
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
STATE = Path(os.environ.get("RAGBAZ_FORGE_OPS_STATE",
                           Path.home() / ".local/state/ragbaz-forge"))
FLEET = Path(os.environ.get("RAGBAZ_FLEET_ROOT", "/srv/ragbaz/src/vendors/ragbaz/head"))


def now():
    return datetime.now(timezone.utc).isoformat()


def run(argv, cwd=None, timeout=20):
    p = subprocess.run([str(x) for x in argv], cwd=cwd, text=True,
                       capture_output=True, timeout=timeout)
    if p.returncode:
        # stderr can include credentials or provider-controlled text.
        raise RuntimeError(f"{Path(str(argv[0])).name} exited {p.returncode}")
    return p.stdout.strip()


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".forge-")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(value, f, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def observation(fn):
    try:
        return {"availability": "available", "observed_at": now(), "value": fn()}
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        return {"availability": "unavailable", "observed_at": now(),
                "reason": type(e).__name__}


def design():
    source = Path(os.environ.get("RAGBAZ_DESIGN_ROOT", FLEET / "design-system"))
    source = source / "generated/ragbaz_design.py"
    if not source.is_file():
        return None
    spec = importlib.util.spec_from_file_location("forge_design", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def clean(text):
    """Provider-controlled strings cannot inject terminal controls."""
    return "".join(c if c >= " " or c in "\n\t" else "?" for c in str(text))


def paint(text, role="ink.body", theme="ragbaz"):
    text = clean(text)
    d = design()
    if d is None:
        return text
    mode, color = d.color_mode(theme=theme), d.role(theme, role)
    if mode == "none" or color is None:
        return text
    if mode == "truecolor":
        code = "38;2;" + ";".join(map(str, d.rgb(color)))
    elif mode == "ansi256":
        code = f"38;5;{d.nearest256(color)}"
    else:
        n = d.nearest16(color)
        code = str(30 + n if n < 8 else 90 + n - 8)
    return f"\033[{code}m{text}\033[0m"


def emit(value, args):
    if args.json:
        print(json.dumps(value, indent=2))
    else:
        print(paint("Forge · " + args.command, "ink.emphasis", args.theme))
        lines = human_lines(value, args.command)
        if lines is not None:
            for line in lines:
                print(paint(line, "status.warn" if "unavailable" in line else "ink.body", args.theme))
            return
        # Every field remains readable in mono and when redirected.
        for line in json.dumps(value, indent=2, ensure_ascii=False).splitlines():
            role = "status.warn" if any(w in line for w in
                    ('"unavailable"', '"unknown"', '"missing"', '"stale": true')) else "ink.body"
            print(paint(line, role, args.theme))


def attention_lines(value):
    """Group by severity, worst first, and never print a false all-clear."""
    order = ("action-required", "degraded", "info")
    counts = {s: sum(1 for i in value["items"] if i["severity"] == s) for s in order}
    unchecked = [s for s in value["sources"] if s["availability"] != "available"]
    head = (f'{value["observed_at"]} · '
            + " · ".join(f"{counts[s]} {s.replace('-', ' ')}" for s in order)
            + (f' · {value["new_since_last_visit"]} new since last visit' if value.get("new_since_last_visit") else ""))
    state = ("All configured checks ran." if value["complete"]
             else "Incomplete: " + ", ".join(f'{s["id"]} ({s.get("reason") or "unavailable"})' for s in unchecked))
    lines = [head, state]
    if not value["items"]:
        lines.append("Nothing needs you right now." if value["complete"]
                     else "Nothing was reported, but the feed is incomplete — not an all-clear.")
        return lines
    for severity in order:
        group = [i for i in value["items"] if i["severity"] == severity]
        if not group:
            continue
        lines += ["", severity.replace("-", " ").upper()]
        for entry in group:
            lines.append(f'  {entry["title"]}  [{entry["kind"]}]')
            if entry.get("why"):
                lines.append(f'    why: {entry["why"]}')
            if entry.get("consequence"):
                lines.append(f'    if ignored: {entry["consequence"]}')
            if entry.get("action"):
                lines.append(f'    next: {entry["action"]}')
            meta = [f'{k}: {entry[k]}' for k in ("owner", "source", "first_seen") if entry.get(k)]
            if meta:
                lines.append("    " + " · ".join(meta))
    return lines


def human_lines(value, command):
    if not isinstance(value, dict):
        return None
    if command == "attention" and "items" in value:
        return attention_lines(value)
    if command == "credentials" and "records" in value:
        lines = ["%s · %s" % (value["observed_at"], value.get("note", ""))]
        for r in value["records"]:
            state = "revoked" if r.get("revoked_at") else (r.get("expires_at") or "no expiry recorded")
            lines.append(f'{r["id"]:28} {r.get("owner", "?"):24} {state}')
        return lines if len(lines) > 1 else lines + ["No credential metadata recorded yet."]
    if "recommendations" in value:
        return [f'{value["mode"]} · {value["observed_at"]}'] + [
            f"{i}. {item}" for i, item in enumerate(value["recommendations"], 1)]
    if command == "capabilities" and "commands" in value:
        lines = []
        for c in value["commands"]:
            lines += [c["command"] + " — " + c["effect"], "  " + c["usage"]]
        return lines + ["", *value["examples"], "", value["semantics"]]
    if command == "status" and "source" in value:
        source = value["source"].get("value", {})
        lines = [value["observed_at"],
                 f'Source: {source.get("branch", "unavailable")} @ {source.get("head", "?")}',
                 f'Dirty: {source.get("dirty", "?")}; unmerged fetched tips: {len(source.get("unmerged", []))}']
        lines += [f'  {r["ref"]}: {r["commits_absent_from_head"]} commits' for r in source.get("unmerged", [])]
        for c in value["runtime"].get("value", []):
            lines += [f'{c["service"]:25} {c["status"]}', f'  {c["deployment_root"]}']
        if value["runtime"]["availability"] != "available":
            lines.append("Runtime: unavailable")
        counts = value["coordination"].get("value", {}).get("counts")
        lines += ["Frog fleet counts: " + (json.dumps(counts) if counts else "unavailable"),
                  value["distinction"], "Plan: " + value["plan"]]
        return lines
    if command == "upstream" and "projects" in value:
        lines = [f'{value["mode"]} · observed {value["observed_at"]} · stale={value.get("stale", False)}',
                 "Declared image pins:", *["  " + p for p in value["declared_images"]]]
        for project in value["projects"]:
            lines.append("\n" + project["project"] + " — " + project["source"])
            lines += [f'  {q["kind"]}: {q["availability"]}'
                      + (f'; retaining {q.get("retained_cached_candidates", 0)} cached candidates from {q.get("last_good_at")}'
                         if q["availability"] != "available" else "")
                      for q in project["queries"]]
            for lane in ("stable", "rc", "beta", "alpha", "canary", "staging", "prerelease", "development"):
                candidates = [c for c in project["candidates"] if c["channel"] == lane]
                if candidates:
                    lines.append("  " + lane + ": " + ", ".join(dict.fromkeys(c["name"] for c in candidates[:5])))
        return lines + ["", value["limit"], "Use --json for release notes, commits and per-candidate provenance."]
    if command == "metrics" and "containers" in value:
        def number(n, scale=1):
            return "unknown" if n is None else f"{n / scale:.2f}"
        lines = [value["observed_at"], "Service                              CPU %     MiB    RX KiB/s   TX KiB/s"]
        for c in value["containers"]:
            lines.append(f'{c["name"]:36} {number(c.get("cpu_percent")):>7} '
                         f'{number(c.get("memory_bytes"),1048576):>9} '
                         f'{number(c.get("rx_bytes_per_second"),1024):>10} '
                         f'{number(c.get("tx_bytes_per_second"),1024):>10}')
        lines += ["", "Process                    PID      CPU %   RSS MiB"]
        for p in value["processes"]:
            lines.append(f'{p.get("name", "unavailable"):25} {p["pid"]:7} '
                         f'{number(p.get("cpu_percent")):>8} {number(p.get("rss_bytes"),1048576):>9}')
        return lines + ["", value["network_scope"], *value["gaps"]]
    return None
