#!/usr/bin/env python3
"""Forge operations: capabilities, progress, upstream, MOTD and resource history."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, STATE, now, run, observation, emit, atomic_json
import attention
import egress
import metrics
import upstream

sys.path.insert(0, str(ROOT / "Forge/ci"))
import forge_ci

EFFECTS = {
    "context": "reads configured endpoints without credentials; --online also reads repository placement",
    "placement": "get reads GitHub; set writes local first, then GitHub; enables local Actions when needed",
    "dispatch": "syncs a pull mirror and may dispatch a workflow; requires GitHub reachability",
    "observe": "read-only exact workflow/commit observations from configured forges",
    "verify": "read-only; 0 passed, 1 completed without passing, 2 not observable; defaults to cwd HEAD",
    "record": "appends documents to a local Nostoi chain",
}


def capabilities():
    parser = forge_ci.build_parser()
    sub = next(a for a in parser._actions if isinstance(a, argparse._SubParsersAction))
    return {"schema": "ragbaz.forge.capabilities/1", "observed_at": now(),
            "script": str(ROOT / "Forge/ci/forge_ci.py"),
            "commands": [{"command": name, "effect": EFFECTS[name],
                          "usage": p.format_usage().strip(),
                          "options": [s for a in p._actions for s in a.option_strings]}
                         for name, p in sub.choices.items()],
            "examples": [
                "forge ci placement get tabenius/artifacts",
                "forge ci observe tabenius/artifacts --workflow forge.yml --commit FULL_SHA",
                "forge ci verify tabenius/artifacts --workflow forge.yml --target local",
                "forge ci dispatch tabenius/artifacts --workflow forge.yml",
                "forge ci record --chain /private/forge-ci.jsonl observations.json"],
            "semantics": "Capabilities describe support, not permission. Unavailable is not failed CI."}


def git_progress():
    refs = run(["git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin"], cwd=ROOT).splitlines()
    pending = []
    for ref in refs:
        if ref in ("origin", "origin/HEAD"):
            continue
        count = int(run(["git", "rev-list", "--count", "HEAD.." + ref], cwd=ROOT))
        if count:
            pending.append({"ref": ref, "commits_absent_from_head": count})
    return {"workspace": str(ROOT), "head": run(["git", "rev-parse", "HEAD"], cwd=ROOT),
            "branch": run(["git", "branch", "--show-current"], cwd=ROOT),
            "dirty": bool(run(["git", "status", "--porcelain", "--untracked-files=normal"], cwd=ROOT)),
            "upstream_refs": "locally fetched refs; status never fetches",
            "unmerged": pending,
            "recent": run(["git", "log", "-6", "--format=%h %s"], cwd=ROOT).splitlines()}


def status():
    return {"schema": "ragbaz.forge.progress/1", "observed_at": now(),
            "source": observation(git_progress), "runtime": observation(metrics.containers),
            "coordination": observation(lambda: json.loads(run(["frog", "status", "--json"]))),
            "plan": str(ROOT / "doc/forge-fleet-plan.md"),
            "distinction": "Git merged, tests passed, runtime deployed and healthy are separate observations"}


def motd(online=False):
    state = status()
    cache = upstream.report(online=online)
    tasks = []
    source = state["source"].get("value", {})
    runtime = state["runtime"].get("value", [])
    if source.get("unmerged"):
        tasks.append("Reconcile fetched upstream tips listed by forge status, retaining local adaptations.")
    if source.get("dirty"):
        tasks.append("Review the dirty worktree before recording a release or deploying its revision.")
    roots = {r.get("deployment_root") for r in runtime}
    if len(roots) > 1:
        tasks.append("Unify the recorded deployment root: services currently reference multiple worktrees.")
    if state["runtime"]["availability"] != "available":
        tasks.append("Restore read access to the local container engine before claiming Forge health.")
    tasks.extend([
        "Connect exact-commit CI snapshots to the Rebekah/Dash read surface; retain observation time and unavailable states.",
        "Use Frog for task state, WeftMark for command-bound evidence and Nostoi for chains; publish a Mneme/Hypomnema handoff.",
    ])
    if online:
        tasks.extend([
            "Compare upstream release notes with declared image pins; qualify one candidate at a time.",
            "Refresh Forgejo source/action mirrors and Zot dependency images by reviewed commit/digest.",
            "Replicate verified evidence off-host through an authorized rbq storage scope and test restoration.",
        ])
    else:
        tasks.extend([
            "Before disconnected CI, prove source refs, actions, toolchains and dependency caches are local; pull-through alone is insufficient.",
            "Use explicit local CI observations; forge_ci dispatch still depends on GitHub and is not an offline dispatcher.",
            "Queue outbound evidence with destination and credential references; do not claim remote delivery while disconnected.",
            "Restore a bundle locally and verify its content and Nostoi head against a retained trusted reference.",
        ])
    if cache.get("availability") == "missing" or cache.get("stale"):
        tasks.append("Upstream cache is absent or stale; refresh when online before recommending versions.")
    return {"schema": "ragbaz.forge.motd/1", "observed_at": now(),
            "mode": "online" if online else "offline", "recommendations": tasks,
            "evidence": state, "upstream_freshness": {
                k: cache[k] for k in ("mode", "observed_at", "stale", "age_seconds", "availability") if k in cache}}


def validate_ontology(path):
    from jsonschema import Draft202012Validator, FormatChecker, ValidationError
    schema = json.loads((ROOT / "Forge/contracts/fleet-ontology.v1.schema.json").read_text())
    value = json.loads(Path(path).read_text())
    try:
        Draft202012Validator(schema, format_checker=FormatChecker()).validate(value)
    except ValidationError as e:
        raise ValueError("inventory violates schema") from e
    nodes = {e["id"]: e for e in value["entities"]}
    if len(nodes) != len(value["entities"]):
        raise ValueError("duplicate entity ID")
    for entity in value["entities"]:
        for key in ("owner", "repository", "machine", "principal", "scope", "parent", "authority"):
            if entity.get(key) and entity[key] not in nodes:
                raise ValueError(f"{entity['id']}: dangling {key}")
        if entity["kind"] == "capability":
            if nodes[entity["scope"]]["kind"] != "scope":
                raise ValueError("capability scope must reference a scope")
            if nodes[entity["principal"]]["kind"] not in ("identity", "user"):
                raise ValueError("capability principal must be an identity or user")
        if entity["kind"] == "branch" and nodes[entity["repository"]]["kind"] != "repository":
            raise ValueError("branch repository must reference a repository")
    return {"valid": True, "entities": len(nodes), "schema": value["schema"]}


def parser():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--json", action="store_true", help="machine output without ANSI")
    p.add_argument("--theme", choices=("ragbaz", "ragbaz-night", "ragbaz-white", "mono"), default="ragbaz")
    sub = p.add_subparsers(dest="command", required=True)
    sub.add_parser("capabilities", help="A: actual forge_ci parser and command effects")
    sub.add_parser("status", help="B: source, containers and Frog observations")
    for name in ("upstream", "motd"):
        s = sub.add_parser(name, help="C: upstream candidates" if name == "upstream" else "D: integration priorities")
        s.add_argument("--online", action="store_true", help="refresh upstream APIs (default: cached/offline)")
    m = sub.add_parser("metrics", help="E: sample resources, show history or write SVG")
    actions = m.add_subparsers(dest="action", required=True)
    actions.add_parser("sample", help="one read-only observation, persisted locally")
    h = actions.add_parser("history")
    h.add_argument("--limit", type=int, default=120)
    g = actions.add_parser("graph")
    g.add_argument("--limit", type=int, default=120)
    g.add_argument("--output", type=Path, default=STATE / "metrics.svg")
    g.add_argument("--scope", choices=("containers", "processes"), default="containers")
    eg = sub.add_parser("egress", help="egress ledger: bytes per fleet principal and host, and coverage")
    eg_actions = eg.add_subparsers(dest="action", required=True)
    eg_actions.add_parser("sample", help="append uplink interface counters (for coverage)")
    er = eg_actions.add_parser("report", help="summarize the Squid ledger over a window")
    er.add_argument("--hours", type=float, default=24)
    er.add_argument("--top", type=int, default=15)
    o = sub.add_parser("ontology", help="inspect definitions or validate an inventory")
    o.add_argument("--validate", type=Path)
    a = sub.add_parser("attention", help="F: what needs a person, why, and the safest next action")
    a.add_argument("--no-sites", action="store_true", help="skip the public site probes")
    a.add_argument("--output", type=Path, help="also write the document here for a feed host")
    cred = sub.add_parser("credentials", help="record credential metadata (never values)")
    cred_actions = cred.add_subparsers(dest="action", required=True)
    cred_actions.add_parser("list", help="recorded metadata and the next due date")
    r = cred_actions.add_parser("record", help="record or replace one credential's metadata")
    r.add_argument("--id", required=True)
    r.add_argument("--name")
    r.add_argument("--owner", required=True)
    r.add_argument("--purpose", required=True)
    r.add_argument("--location", help="reference such as openbao:secret/data/cloudflare")
    r.add_argument("--expires", help="ISO date the issuer enforces")
    r.add_argument("--warn-days", type=int, default=14)
    r.add_argument("--rotation-days", type=int)
    v = cred_actions.add_parser("revoke", help="mark one credential revoked, keeping the record")
    v.add_argument("id")
    c = sub.add_parser("completion", help="emit bash or fish completion")
    c.add_argument("shell", choices=("bash", "fish"))
    ci = sub.add_parser("ci", help="invoke forge_ci (writes only on explicit write commands)", add_help=False)
    ci.add_argument("args", nargs=argparse.REMAINDER)
    return p


def candidates(words):
    """Derive contextual completion from the same argparse parsers as execution."""
    current = words[-1] if words else ""
    done = words[:-1]
    p = parser()
    previous_action = None
    positionals = []
    for word in done:
        if previous_action is not None:
            previous_action = None
            continue
        action = p._option_string_actions.get(word)
        if action:
            if action.nargs != 0:
                previous_action = action
            continue
        sub = next((a for a in p._actions if isinstance(a, argparse._SubParsersAction)), None)
        if sub and word in sub.choices:
            p = forge_ci.build_parser() if word == "ci" else sub.choices[word]
            positionals = []
        else:
            positionals.append(word)
    if previous_action:
        options = list(previous_action.choices or [])
    else:
        options = list(p._option_string_actions)
        sub = next((a for a in p._actions if isinstance(a, argparse._SubParsersAction)), None)
        if sub:
            options += list(sub.choices)
        positional_actions = [a for a in p._actions if not a.option_strings and not isinstance(a, argparse._SubParsersAction)]
        if len(positionals) < len(positional_actions):
            options += list(positional_actions[len(positionals)].choices or [])
    return sorted(str(o) for o in options if str(o).startswith(current))


def completion(shell):
    if shell == "bash":
        return """_ragbaz_forge_complete() {
  local IFS=$'\\n'
  COMPREPLY=( $(forge _complete "${COMP_WORDS[@]:1:COMP_CWORD}") )
}
complete -o default -F _ragbaz_forge_complete forge
"""
    return """function __ragbaz_forge_complete
    set -l words (commandline -opc)
    set -e words[1]
    forge _complete $words (commandline -ct)
end
complete -c forge -f -a '(__ragbaz_forge_complete)'
"""


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] == "_complete":
        print("\n".join(candidates(argv[1:])))
        return 0
    # Pass help/options through before argparse tries to consume the CI tail.
    prefix = 0
    while prefix < len(argv):
        if argv[prefix] == "--json":
            prefix += 1
        elif argv[prefix] == "--theme" and prefix + 1 < len(argv):
            prefix += 2
        else:
            break
    if prefix < len(argv) and argv[prefix] == "ci":
        return subprocess.call([sys.executable, str(ROOT / "Forge/ci/forge_ci.py"), *argv[prefix + 1:]])
    p = parser()
    args = p.parse_args(argv)
    try:
        if args.command == "ci":
            return subprocess.call([sys.executable, str(ROOT / "Forge/ci/forge_ci.py"), *args.args])
        if args.command == "completion":
            print(completion(args.shell), end="")
            return 0
        if args.command == "capabilities":
            value = capabilities()
        elif args.command == "status":
            value = status()
        elif args.command == "upstream":
            value = upstream.report(args.online)
        elif args.command == "attention":
            value = attention.check(include_sites=not args.no_sites)
            if args.output:
                atomic_json(args.output, value)
        elif args.command == "credentials":
            if args.action == "list":
                value = {"schema": "ragbaz.forge.credentials/1", "observed_at": now(),
                         "records": attention.credential_records(),
                         "note": "Metadata only; values stay with the issuer or in OpenBao KV."}
            elif args.action == "record":
                value = attention.record_credential({
                    "id": args.id, "name": args.name, "owner": args.owner,
                    "purpose": args.purpose, "location": args.location,
                    "expires_at": args.expires, "warn_days": args.warn_days,
                    "rotation_days": args.rotation_days})
            else:
                value = attention.revoke_credential(args.id)
        elif args.command == "motd":
            value = motd(args.online)
            atomic_json(STATE / "motd.json", value)
        elif args.command == "ontology":
            value = (validate_ontology(args.validate) if args.validate else
                     json.loads((ROOT / "Forge/ops/ontology.json").read_text()))
        elif args.command == "egress":
            value = egress.sample() if args.action == "sample" else egress.report(args.hours, args.top)
        elif args.action == "sample":
            value = metrics.sample()
        else:
            if not 1 <= args.limit <= 10000:
                p.error("--limit must be 1..10000")
            rows = metrics.history(args.limit)
            value = rows if args.action == "history" else metrics.graph(args.output, rows, args.scope)
        emit(value, args)
        return 0
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, ImportError) as e:
        emit({"availability": "unavailable", "reason": type(e).__name__}, args)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
