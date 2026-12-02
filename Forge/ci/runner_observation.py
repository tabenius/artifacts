#!/usr/bin/env python3
"""Read only first-page Akka-labelled runner observations; no registration."""
import argparse
import json
from forge_ci import Forge, endpoints, now
from ci_snapshot import NAME

LABELS = {"akka", "ragbaz-akka"}


def observe_runners(forge, repo):
    base = {"schema": "ragbaz.akka.runner-observation/1", "repository": repo,
            "observed_at": now(), "coverage": "first-page-only"}
    dialect = forge.endpoint["dialect"]
    if dialect not in ("github", "forgejo"):
        return {**base, "availability": "unsupported"}
    path = f"repos/{repo['owner']}/{repo['name']}/actions/runners"
    try:
        if dialect == "github":
            raw = forge.call("GET", path + "?per_page=100")
            rows = raw["runners"]
        else:
            rows = forge.call("GET", path + "?limit=100&visible=true", expect_list=True)
        if not isinstance(rows, list) or len(rows) > 100:
            raise ValueError("runner page")
        counts = {"idle": 0, "busy": 0, "offline": 0, "unknown": 0}
        for item in rows:
            labels = item["labels"]
            if not isinstance(labels, list) or len(labels) > 256:
                raise ValueError("labels")
            if dialect == "github":
                labels = [x["name"] for x in labels]
            if any(not isinstance(x, str) for x in labels):
                raise ValueError("label")
            if not LABELS.intersection(labels):
                continue
            status = item.get("status")
            if dialect == "github":
                state = ("offline" if status == "offline" else
                         "busy" if status == "online" and item.get("busy") is True else
                         "idle" if status == "online" and item.get("busy") is False else "unknown")
            else:
                state = {"idle": "idle", "active": "busy", "offline": "offline"}.get(status, "unknown") if isinstance(status, str) else "unknown"
            counts[state] += 1
        return {**base, "availability": "available", "counts": counts}
    except (Forge.Unavailable, OSError, ValueError, TypeError, KeyError, AttributeError):
        return {**base, "availability": "unavailable"}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forge", choices=("github", "fleet-forge"))
    parser.add_argument("repository")
    args = parser.parse_args()
    parts = args.repository.split("/")
    if len(parts) != 2 or not all(NAME.fullmatch(x) for x in parts):
        parser.error("use explicit OWNER/NAME")
    repo = {"forge": args.forge, "owner": parts[0], "name": parts[1]}
    config = endpoints()
    if args.forge not in config:
        parser.exit(1, "runner observation: endpoint not configured\n")
    print(json.dumps(observe_runners(Forge(config[args.forge]), repo), indent=2))


if __name__ == "__main__":
    main()
