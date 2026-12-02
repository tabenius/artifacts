"""Bounded upstream release/branch observations, with explicit offline caching."""
import json
import http.client
import re
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from common import ROOT, STATE, now, atomic_json

CONFIG = ROOT / "Forge/ops/upstreams.json"


def channel(name, prerelease=False):
    name = name.lower()
    for label, pattern in [
        ("canary", r"canary|nightly|rolling|dev"),
        ("staging", r"staging"),
        ("beta", r"beta"),
        ("alpha", r"alpha"),
        ("rc", r"(?:^|[.\-_])rc\d*"),
    ]:
        if re.search(pattern, name):
            return label
    return "prerelease" if prerelease else "stable"


def get(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": "ragbaz-forge-ops/1", "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as response:
        raw = response.read(2_000_001)
    if len(raw) > 2_000_000:
        raise ValueError("response budget")
    rows = json.loads(raw)
    if not isinstance(rows, list) or not all(isinstance(x, dict) for x in rows):
        raise ValueError("provider list expected")
    return rows


def pins():
    text = (ROOT / "Forge/compose.yaml").read_text()
    runner = (ROOT / "Forge/runner/Dockerfile").read_text()
    return sorted(set(re.findall(r"(?:image:\s*|FROM\s+)([^\s]+)", text + "\n" + runner)))


READ_ERRORS = (OSError, ValueError, urllib.error.URLError, TypeError, http.client.HTTPException)


def read_with_retry(url):
    """Two bounded attempts for idempotent reads; never replay a write."""
    for attempt in (1, 2):
        try:
            return get(url), attempt
        except READ_ERRORS:
            if attempt == 2:
                raise


def collect_one(config):
    out = {"project": config["project"], "source": config["web"],
           "observed_at": now(), "queries": [], "candidates": []}
    for kind in ("releases", "tags", "branches"):
        limit = 5 if kind == "releases" else 30
        url = config["api"].rstrip("/") + "/" + kind + f"?limit={limit}&per_page={limit}"
        try:
            rows, attempts = read_with_retry(url)
            out["queries"].append({"kind": kind, "availability": "available",
                                   "count": len(rows), "limit": limit, "attempts": attempts,
                                   "bounded_first_page": True, "observed_at": now()})
            for row in rows[:limit]:
                if row.get("draft"):
                    continue
                name = row.get("tag_name") if kind == "releases" else row.get("name")
                if not isinstance(name, str):
                    continue
                lane = channel(name, row.get("prerelease", False))
                if kind == "branches":
                    lane = lane if lane != "stable" else "development"
                out["candidates"].append({
                    "name": name, "channel": lane, "kind": kind,
                    "commit": ((row.get("commit") or {}).get("sha") or (row.get("commit") or {}).get("id"))
                              if isinstance(row.get("commit"), dict) else None,
                    "published_at": row.get("published_at"),
                    "url": row.get("html_url") or config["web"],
                    "notes": str(row.get("body") or "")[:4000] if kind == "releases" else "",
                    "observed_at": now(), "cached": False,
                })
        except READ_ERRORS as e:
            out["queries"].append({"kind": kind, "availability": "unavailable",
                                   "reason": type(e).__name__, "attempts": 2, "observed_at": now()})
    return out


def report(online=False):
    path = STATE / "upstream.json"
    previous = json.loads(path.read_text()) if path.exists() else None
    if online:
        configs = json.loads(CONFIG.read_text())
        with ThreadPoolExecutor(max_workers=4) as pool:
            projects = list(pool.map(collect_one, configs))
        old_projects = {p["project"]: p for p in (previous or {}).get("projects", [])}
        for project in projects:
            old_project = old_projects.get(project["project"], {})
            for query in project["queries"]:
                if query["availability"] != "available":
                    retained = [dict(c, cached=True, observed_at=c.get("observed_at", old_project["observed_at"]))
                                for c in old_project.get("candidates", [])
                                if c["kind"] == query["kind"]]
                    project["candidates"].extend(retained)
                    query["retained_cached_candidates"] = len(retained)
                    old_query = next((q for q in old_project.get("queries", [])
                                      if q["kind"] == query["kind"]), {})
                    query["last_good_at"] = old_query.get("last_good_at") or (
                        old_query.get("observed_at", old_project.get("observed_at"))
                        if old_query.get("availability") == "available" else None)
        old = {}
        for project in (previous or {}).get("projects", []):
            for c in project["candidates"]:
                old[(project["project"], c["kind"], c["name"])] = c.get("commit")
        for project in projects:
            for c in project["candidates"]:
                key = (project["project"], c["kind"], c["name"])
                c["change"] = ("cached-unverified" if c.get("cached") else
                               "first-observation" if previous is None else
                               "new" if key not in old else
                               "changed" if old[key] != c.get("commit") else "unchanged")
        value = {"schema": "ragbaz.forge.upstream/1", "observed_at": now(),
                 "projects": projects, "declared_images": pins(),
                 "limit": "first 5 releases and 30 tags/branches; candidate classification is not qualification"}
        value["partial"] = any(q["availability"] != "available" for p in projects for q in p["queries"])
        value["stale"] = any(
            (datetime.now(timezone.utc) - datetime.fromisoformat(c["observed_at"])).total_seconds() > 86400
            for p in projects for c in p["candidates"])
        # Failed reads retain prior candidates with original per-source times.
        if previous is not None or any(q["availability"] == "available" for p in projects for q in p["queries"]):
            atomic_json(path, value)
        return {**value, "mode": "online"}
    if previous is None:
        return {"availability": "missing", "mode": "offline",
                "reason": "No cached upstream observation; use forge upstream --online"}
    age = (datetime.now(timezone.utc) - datetime.fromisoformat(previous["observed_at"])).total_seconds()
    candidate_ages = [
        (datetime.now(timezone.utc) - datetime.fromisoformat(c.get("observed_at", p["observed_at"]))).total_seconds()
        for p in previous.get("projects", []) for c in p["candidates"]]
    return {**previous, "mode": "offline", "age_seconds": round(age),
            "stale": max([age, *candidate_ages]) > 86400,
            "freshness": "cached, not a live check; per-candidate timestamps retain last-good age"}
