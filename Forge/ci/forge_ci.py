#!/usr/bin/env python3
"""Choose where CI runs (GitHub, the local forge, or both), dispatch local runs
and observe runs on either forge. Every document printed conforms to
../contracts/forge-ci.v1.schema.json. Standard library only.

  forge_ci.py placement get OWNER/NAME
  forge_ci.py placement set OWNER/NAME github|local|both
  forge_ci.py dispatch OWNER/NAME [--workflow ci.yml] [--branch main]
  forge_ci.py observe OWNER/NAME [--workflow ci.yml] [--commit SHA]
  forge_ci.py verify OWNER/NAME [--workflow ci.yml] [--commit SHA] [--wait SECONDS]
  forge_ci.py record --chain PATH [FILE|-]

verify exits 0 only when every forge the placement names has a completed,
passed run for the commit (default: HEAD of the current directory); 1 when a
run completed without passing; 2 when CI is not observable yet (missing,
unavailable, unsupported or still running). Frog build targets and WeftMark
evidence runs execute it, so they stay the only writers of their records.
record appends contract documents (one, or a JSON list) to a nostoi chain.

The placement is stored as the RAGBAZ_CI Actions variable on both forges, so
one workflow file gates its jobs the same way everywhere (see README).
Credentials come from each endpoint's credential_ref and never appear in output.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
VARIABLE = "RAGBAZ_CI"
TARGETS = ("github", "local", "both")
# GitHub owner -> owner of its mirrors on the local forge.
MIRROR_OWNERS = json.loads(os.environ.get("RAGBAZ_MIRROR_OWNERS",
    '{"tabenius": "mirrors", "RAGBAZ": "RAGBAZ", "RAGBAZ-Social-Governance-AI": "RAGBAZ-Social-Governance-AI"}'))
STATUS = {  # provider status -> contract run_status
    "queued": "queued", "waiting": "waiting", "pending": "pending", "requested": "requested",
    "in_progress": "in_progress", "running": "in_progress", "blocked": "waiting",
    "completed": "completed", "success": "completed", "failure": "completed", "cancelled": "completed",
    "skipped": "completed",
}
CONCLUSION = {
    "success": "passed", "failure": "failed", "cancelled": "cancelled", "skipped": "skipped",
    "neutral": "neutral", "action_required": "action_required", "stale": "stale",
    "timed_out": "timed_out", "startup_failure": "startup_failure",
}


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def endpoints():
    return {e["id"]: e for e in json.loads(Path(os.environ.get("RAGBAZ_FORGE_ENDPOINTS", HERE / "endpoints.json")).read_text())}


class Forge:
    """A thin client for one endpoint. Raises Unavailable for transport or access failures."""

    class Unavailable(Exception):
        pass

    def __init__(self, endpoint):
        self.endpoint = endpoint
        self.github = endpoint["dialect"] == "github"
        self._token = None
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}) if not self.github else urllib.request.ProxyHandler())

    def token(self):
        if self._token is None:
            kind, _, where = self.endpoint.get("credential_ref", "").partition(":")
            try:
                if kind == "gh-cli":
                    self._token = subprocess.check_output(
                        ["gh", "auth", "token", "--hostname", where],
                        text=True, stderr=subprocess.DEVNULL, timeout=15).strip()
                elif kind == "file":
                    self._token = Path(os.path.expanduser(where)).read_text().strip()
                elif kind == "env":
                    self._token = os.environ[where].strip()
                else:
                    raise self.Unavailable("credential source unsupported")
            except (OSError, KeyError, ValueError, subprocess.SubprocessError):
                raise self.Unavailable("credential unavailable") from None
            if not self._token or any(ord(ch) < 33 or ord(ch) > 126 for ch in self._token):
                self._token = None
                raise self.Unavailable("credential unavailable")
        return self._token

    def call(self, method, path, body=None, ok_missing=False, expect_list=False):
        request = urllib.request.Request(
            self.endpoint["api_url"].rstrip("/") + "/" + path.lstrip("/"), method=method,
            data=None if body is None else json.dumps(body).encode(),
            headers={"Authorization": ("Bearer " if self.github else "token ") + self.token(),
                     "Accept": "application/vnd.github+json" if self.github else "application/json",
                     "Content-Type": "application/json", "User-Agent": "ragbaz-forge-ci/1"})
        try:
            with self.opener.open(request, timeout=60) as response:
                raw = response.read(8 * 1024 * 1024 + 1)
                if len(raw) > 8 * 1024 * 1024:
                    raise self.Unavailable("forge response exceeds byte budget")
                try:
                    value = json.loads(raw) if raw else {}
                except (ValueError, RecursionError):
                    raise self.Unavailable("invalid forge response") from None
                if not isinstance(value, list if expect_list else dict):
                    raise self.Unavailable("invalid forge response")
                return value
        except urllib.error.HTTPError as error:
            if ok_missing and error.code == 404:
                return None
            raise self.Unavailable(f"{method} {path}: HTTP {error.code}") from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise self.Unavailable(f"{method} {path}: {type(error).__name__}") from None

    def variable(self, owner, name):
        value = self.call("GET", f"repos/{owner}/{name}/actions/variables/{VARIABLE}", ok_missing=True)
        return None if value is None else value.get("value", value.get("data"))

    def set_variable(self, owner, name, value):
        path = f"repos/{owner}/{name}/actions/variables"
        if self.github:
            if self.variable(owner, name) is None:
                self.call("POST", path, {"name": VARIABLE, "value": value})
            else:
                self.call("PATCH", f"{path}/{VARIABLE}", {"name": VARIABLE, "value": value})
        else:
            method = "POST" if self.variable(owner, name) is None else "PUT"
            self.call(method, f"{path}/{VARIABLE}", {"value": value, **({} if method == "POST" else {"name": VARIABLE})})


def split(full):
    owner, _, name = full.partition("/")
    if not owner or not name:
        sys.exit("forge_ci: use OWNER/NAME")
    return owner, name


def mirror_of(owner, name):
    if owner not in MIRROR_OWNERS:
        sys.exit(f"forge_ci: no local mirror owner configured for {owner}")
    return {"forge": "fleet-forge", "owner": MIRROR_OWNERS[owner], "name": name}


def placement_doc(owner, name, target):
    doc = {"schema": "ragbaz.ci.placement/1", "repository": {"forge": "github", "owner": owner, "name": name},
           "target": target, "updated_at": now(), "set_by": "forge_ci"}
    if target != "github":
        doc["local"] = mirror_of(owner, name)
    return doc


def placement(args):
    owner, name = split(args.repository)
    forges = endpoints()
    github, local = Forge(forges["github"]), Forge(forges["fleet-forge"])
    if args.action == "get":
        target = github.variable(owner, name) or "github"
        if target not in TARGETS:
            sys.exit(f"forge_ci: {VARIABLE}={target!r} on GitHub is not one of {TARGETS}")
        return placement_doc(owner, name, target)
    target = args.target
    mirror = mirror_of(owner, name)
    info = local.call("GET", f"repos/{mirror['owner']}/{name}", ok_missing=True)
    if info is None:
        sys.exit(f"forge_ci: no local mirror {mirror['owner']}/{name}; mirror it first")
    # Local first: a failed local write must not leave GitHub saying "local".
    # Actions must be on for the mirror's variables API to exist.
    if target != "github" and not info.get("has_actions"):
        local.call("PATCH", f"repos/{mirror['owner']}/{name}", {"has_actions": True})
    if target != "github" or info.get("has_actions"):
        local.set_variable(mirror["owner"], name, target)
    github.set_variable(owner, name, target)
    return placement_doc(owner, name, target)


def context(args):
    """Public discovery projection: no credential values/references or writes."""
    registry = endpoints()
    visible = []
    for key in ("fleet-forge", "github"):
        if key not in registry:
            continue
        endpoint = registry[key]
        url = endpoint["api_url"]
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname
                or parsed.username or parsed.password or parsed.query or parsed.fragment):
            raise ValueError("invalid configured endpoint URL")
        visible.append({"id": key, "api_url": url, "dialect": endpoint["dialect"],
                        "capabilities": endpoint.get("capabilities", {})})
    result = {"schema": "ragbaz.forge.context/1", "observed_at": now(),
              "source": str(Path(os.environ.get("RAGBAZ_FORGE_ENDPOINTS", HERE / "endpoints.json"))),
              "endpoints": visible, "placement": {"state": "not_queried"},
              "default_target": "local" if "fleet-forge" in registry else
                                "github" if "github" in registry else None,
              "default_reason": "configured local endpoint first, then configured GitHub; not a health check",
              "authority": "discovery only; not permission to dispatch"}
    if args.online:
        if not args.repository:
            raise ValueError("--online needs OWNER/NAME")
        try:
            doc = placement(args)
            result["placement"] = {"state": "observed", "document": doc}
        except Forge.Unavailable:
            result["placement"] = {"state": "unavailable"}
    return result


def dispatch(args):
    owner, name = split(args.repository)
    forges = endpoints()
    github, local = Forge(forges["github"]), Forge(forges["fleet-forge"])
    target = github.variable(owner, name) or "github"
    if target == "github":
        sys.exit(f"forge_ci: placement of {owner}/{name} is github; set local or both first")
    mirror = mirror_of(owner, name)
    want = github.call("GET", f"repos/{owner}/{name}/branches/{args.branch}")["commit"]["sha"]
    info = local.call("GET", f"repos/{mirror['owner']}/{name}")
    deadline = time.monotonic() + args.sync_timeout
    while True:
        have = local.call("GET", f"repos/{mirror['owner']}/{name}/branches/{args.branch}")["commit"]["id"]
        if have == want:
            break
        if not info.get("mirror"):
            sys.exit(f"forge_ci: host-pushed mirror is at {have[:12]}, GitHub at {want[:12]}; run the mirror sync first")
        if time.monotonic() > deadline:
            sys.exit(f"forge_ci: mirror did not reach {want[:12]} within {args.sync_timeout}s")
        local.call("POST", f"repos/{mirror['owner']}/{name}/mirror-sync")
        time.sleep(5)
    # A pull-mirror sync emits a push event, which already starts the workflow.
    # Only dispatch when no run for this commit appears.
    reason = "manual"
    for _ in range(6):
        if observe_one(local, mirror, args.workflow, want)["availability"] == "available":
            reason = "mirror-sync"
            break
        time.sleep(5)
    if reason == "manual":
        local.call("POST", f"repos/{mirror['owner']}/{name}/actions/workflows/{args.workflow}/dispatches",
                   {"ref": args.branch, "inputs": {}})
    return {"schema": "ragbaz.ci.dispatch/1", "dispatch_id": str(uuid.uuid4()), "repository": mirror,
            "workflow": args.workflow, "ref": f"refs/heads/{args.branch}", "commit": want, "inputs": {},
            "reason": reason, "requested_at": now(), "requested_by": "forge_ci"}


def observe_one(forge, repository, workflow, commit):
    doc = {"schema": "ragbaz.ci.run-observation/1", "repository": repository, "workflow": workflow, "observed_at": now()}
    if commit:
        if not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", commit):
            raise ValueError("expected full commit digest")
        doc["commit"] = commit
    if not forge.endpoint["capabilities"]["workflow_runs"]:
        return {**doc, "availability": "unsupported", "reason": "forge has no workflow runs"}
    owner, name = repository["owner"], repository["name"]
    try:
        if forge.github:
            query = urllib.parse.urlencode({k: v for k, v in {"head_sha": commit, "per_page": 30}.items() if v})
            runs = forge.call("GET", f"repos/{owner}/{name}/actions/workflows/{workflow}/runs?{query}", ok_missing=True)
            runs = [] if runs is None else runs.get("workflow_runs", [])
        else:
            runs = forge.call("GET", f"repos/{owner}/{name}/actions/runs?limit=30", ok_missing=True)
            runs = [] if runs is None else (runs.get("workflow_runs") or runs.get("entries") or [])
    except Forge.Unavailable as error:
        return {**doc, "availability": "unavailable", "reason": str(error)}
    if (not isinstance(runs, list) or len(runs) > 30 or
            any(not isinstance(r, dict) or type(r.get("id")) not in (int, str)
                or not re.fullmatch(r"[0-9]{1,64}", str(r["id"])) for r in runs)):
        return {**doc, "availability": "unavailable", "reason": "invalid provider run list"}
    if not forge.github:
        # Exact filename, not a suffix (e.g. other-ci.yml != ci.yml).
        runs = [r for r in runs
                if isinstance(r.get("workflow_id") or r.get("path"), str)
                and (r.get("workflow_id") or r.get("path")).split("@")[0].rsplit("/", 1)[-1] == workflow
                and (not commit or r.get("head_sha", r.get("commit_sha")) == commit)]
    if not runs:
        return {**doc, "availability": "missing", "reason": "no run of this workflow" + (" for this commit" if commit else "")}
    raw = max(runs, key=lambda r: int(r["id"]))
    observed = raw.get("head_sha", raw.get("commit_sha"))
    if not isinstance(observed, str) or not re.fullmatch(r"[a-f0-9]{40}(?:[a-f0-9]{24})?", observed):
        return {**doc, "availability": "unavailable", "reason": "invalid provider commit"}
    raw_status = raw.get("status")
    status = STATUS.get(raw_status, "unknown") if isinstance(raw_status, str) else "unknown"
    run = {"id": str(raw["id"]), "status": status, "commit": raw.get("head_sha", raw.get("commit_sha"))}
    if status == "completed":
        conclusion = raw.get("conclusion") or (raw_status if isinstance(raw_status, str) and raw_status in CONCLUSION else None)
        run["conclusion"] = CONCLUSION.get(conclusion, "unknown") if isinstance(conclusion, str) else "unknown"
    for key, field in (("event", "event"), ("web_url", "html_url"), ("started_at", "run_started_at"), ("completed_at", "updated_at")):
        value = raw.get(field) or (raw.get("started") if key == "started_at" else None)
        if value and key in ("started_at", "completed_at"):
            if key == "completed_at" and status != "completed":
                continue
            try:
                parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
                if parsed.tzinfo is None:
                    continue
                value = parsed.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            except (ValueError, AttributeError, OverflowError):
                continue
        if isinstance(value, str) and 0 < len(value) <= (64 if key == "event" else 2048):
            if key == "web_url" and not re.fullmatch(r"https?://[^\s@]+", value):
                continue
            run[key] = value
    # Keep the requested commit distinct from the provider's observed commit.
    # An unexpected result is visible to the widget, not a match by assertion.
    return {**doc, "availability": "available", "run": run}


def observe(args):
    owner, name = split(args.repository)
    forges = endpoints()
    out = [observe_one(Forge(forges["github"]), {"forge": "github", "owner": owner, "name": name}, args.workflow, args.commit)]
    if owner in MIRROR_OWNERS:
        out.append(observe_one(Forge(forges["fleet-forge"]), mirror_of(owner, name), args.workflow, args.commit))
    return out


def head_commit():
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError, subprocess.CalledProcessError):
        sys.exit("forge_ci: no --commit and the current directory is not a Git worktree")


def verify(args):
    owner, name = split(args.repository)
    args.commit = args.commit or head_commit()
    forges = endpoints()
    target = args.target or Forge(forges["github"]).variable(owner, name) or "github"
    required = {"github": ["github"], "local": ["fleet-forge"], "both": ["github", "fleet-forge"]}[target]
    deadline = time.monotonic() + args.wait
    while True:
        found = [o for o in observe(args) if o["repository"]["forge"] in required]
        runs = [o.get("run", {}) for o in found]
        settled = all(o["availability"] == "available" and r.get("status") == "completed" for o, r in zip(found, runs))
        if settled or time.monotonic() >= deadline:
            break
        time.sleep(15)
    if settled and all(r.get("conclusion") == "passed" for r in runs):
        code = 0
    elif any(r.get("status") == "completed" and r.get("conclusion") != "passed" for r in runs):
        code = 1
    else:
        code = 2
    return found, code


def record(args):
    """Append contract documents to a nostoi chain, validated when jsonschema is available."""
    raw = sys.stdin.read() if args.document == "-" else Path(args.document).read_text()
    docs = json.loads(raw)
    docs = docs if isinstance(docs, list) else [docs]
    try:
        from jsonschema import Draft202012Validator
        schema = json.loads((HERE.parent / "contracts/forge-ci.v1.schema.json").read_text())
        validator = Draft202012Validator(schema)
    except ImportError:
        validator = None
    appended = []
    for doc in docs:
        if validator is not None:
            errors = [e.message for e in validator.iter_errors(doc)]
            if errors:
                sys.exit(f"forge_ci: refusing to record an invalid {doc.get('schema')}: {errors[0]}")
        repo = doc.get("repository") or doc.get("source") or {}
        subject = f"{repo.get('forge')}:{repo.get('owner')}/{repo.get('name')}"
        commit = doc.get("commit") or doc.get("run", {}).get("commit")
        if commit:
            subject += "@" + commit[:12]
        subprocess.run(["nostoi", "append", args.chain, "--kind", doc["schema"], "--actor", "forge_ci",
                        "--subject", subject, "--body", "-"], input=json.dumps(doc), text=True, check=True,
                       stdout=subprocess.DEVNULL)
        appended.append({"kind": doc["schema"], "subject": subject})
    return appended


def build_parser():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("context", help="read-only endpoint discovery; optional online placement read")
    c.add_argument("repository", nargs="?")
    c.add_argument("--online", action="store_true")
    c.set_defaults(action="get")
    p = sub.add_parser("placement")
    p.add_argument("action", choices=["get", "set"])
    p.add_argument("repository")
    p.add_argument("target", nargs="?", choices=TARGETS)
    d = sub.add_parser("dispatch")
    d.add_argument("repository")
    d.add_argument("--workflow", default="ci.yml")
    d.add_argument("--branch", default="main")
    d.add_argument("--sync-timeout", type=int, default=600)
    o = sub.add_parser("observe")
    o.add_argument("repository")
    o.add_argument("--workflow", default="ci.yml")
    o.add_argument("--commit")
    v = sub.add_parser("verify")
    v.add_argument("repository")
    v.add_argument("--workflow", default="ci.yml")
    v.add_argument("--commit")
    v.add_argument("--target", choices=TARGETS, help="override the stored placement")
    v.add_argument("--wait", type=int, default=0, help="seconds to wait for runs to complete")
    r = sub.add_parser("record")
    r.add_argument("--chain", required=True)
    r.add_argument("document", nargs="?", default="-")
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()
    if args.command == "placement" and args.action == "set" and not args.target:
        parser.error("placement set needs a target")
    try:
        if args.command == "verify":
            result, code = verify(args)
            print(json.dumps(result, indent=2))
            sys.exit(code)
        result = {"context": context, "placement": placement, "dispatch": dispatch, "observe": observe, "record": record}[args.command](args)
    except Forge.Unavailable as error:
        sys.exit(f"forge_ci: forge unavailable: {error}")
    except ValueError:
        parser.error("invalid observation input")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
