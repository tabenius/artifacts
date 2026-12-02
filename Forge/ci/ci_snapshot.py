#!/usr/bin/env python3
"""Read-only exact-commit CI collection. Run on the trusted Forge host."""
import argparse
import json
import os
import re
import stat
import tempfile
from pathlib import Path
from forge_ci import Forge, MIRROR_OWNERS, endpoints, mirror_of, now, observe_one

SCHEMA = "ragbaz.ci.snapshot/1"
MAX_BYTES = 256 * 1024
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}")
WORKFLOW = re.compile(r"[A-Za-z0-9._-]{1,250}\.ya?ml")
COMMIT = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?")
AV = {"available", "missing", "unsupported", "unavailable"}
ST = {"queued", "in_progress", "completed", "waiting", "pending", "requested", "unknown"}
CO = {"passed", "failed", "cancelled", "skipped", "neutral", "action_required", "stale", "timed_out", "startup_failure", "unknown"}


def targets(value):
    if not isinstance(value, list) or not 1 <= len(value) <= 16:
        raise ValueError("invalid target count")
    result, seen = [], set()
    for entry in value:
        if not isinstance(entry, dict) or set(entry) != {"repository", "workflow", "commit"}:
            raise ValueError("invalid target fields")
        repo, workflow, commit = (entry[key] for key in ("repository", "workflow", "commit"))
        if not isinstance(repo, str) or len(repo.split("/")) != 2 or not all(NAME.fullmatch(v) for v in repo.split("/")):
            raise ValueError("invalid repository")
        if not isinstance(workflow, str) or not WORKFLOW.fullmatch(workflow) or not isinstance(commit, str) or not COMMIT.fullmatch(commit):
            raise ValueError("invalid workflow or commit")
        identity = (repo, workflow, commit)
        if identity in seen:
            raise ValueError("duplicate target")
        seen.add(identity)
        result.append(identity)
    return result


def collect(value, configured, factory=Forge):
    pairs = []
    clients = {}
    started = now()
    for repo, workflow, commit in targets(value):
        owner, name = repo.split("/")
        source = {"forge": "github", "owner": owner, "name": name}
        local = mirror_of(owner, name) if owner in MIRROR_OWNERS else None
        observations = []
        for repository in (source, local):
            if repository is None:
                continue
            forge_id = repository["forge"]
            base = {"schema": "ragbaz.ci.run-observation/1", "repository": repository,
                    "workflow": workflow, "commit": commit, "observed_at": now()}
            if forge_id not in configured:
                observations.append({**base, "availability": "unavailable", "reason": "endpoint not configured"})
                continue
            try:
                if forge_id not in clients:
                    clients[forge_id] = factory(configured[forge_id])
                raw = observe_one(clients[forge_id], repository, workflow, commit)
                availability = raw["availability"]
                if availability not in AV:
                    raise ValueError("availability")
                base["availability"] = availability
                base["observed_at"] = raw["observed_at"]
                if availability == "available":
                    run = raw["run"]
                    if (not isinstance(run["id"], str) or not re.fullmatch(r"[0-9]{1,64}", run["id"])
                            or run["status"] not in ST or not COMMIT.fullmatch(run["commit"])):
                        raise ValueError("run")
                    base["run"] = {k: run[k] for k in ("id", "status", "commit")}
                    if run["status"] == "completed":
                        if run["conclusion"] not in CO:
                            raise ValueError("conclusion")
                        base["run"]["conclusion"] = run["conclusion"]
                else:
                    base["reason"] = "provider observation " + availability
            except (Forge.Unavailable, OSError, ValueError, TypeError, KeyError, AttributeError):
                base.pop("run", None)
                base.update(availability="unavailable", reason="provider observation unavailable")
            observations.append(base)
        pairs.append({"repository": repo, "workflow": workflow, "commit": commit, "observations": observations})
    return {"schema": SCHEMA, "started_at": started, "observed_at": now(), "pairs": pairs}


def read_targets(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ValueError("targets must be a regular file")
        data = stream.read(16385)
    if len(data) > 16384:
        raise ValueError("targets exceed byte budget")
    return json.loads(data)


def write_snapshot(path, report):
    path = Path(path)
    if not path.is_absolute() or path.name != "ci-snapshot.json" or not path.parent.is_dir():
        raise ValueError("use absolute dedicated directory and ci-snapshot.json")
    data = (json.dumps(report, ensure_ascii=True, separators=(",", ":")) + "\n").encode()
    if len(data) > MAX_BYTES:
        raise ValueError("snapshot exceeds byte budget")
    fd, temp = tempfile.mkstemp(prefix=".ci-snapshot-", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("targets")
    parser.add_argument("output")
    args = parser.parse_args()
    try:
        write_snapshot(args.output, collect(read_targets(args.targets), endpoints()))
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        parser.exit(1, "CI snapshot refused: invalid configuration or output\n")


if __name__ == "__main__":
    main()
