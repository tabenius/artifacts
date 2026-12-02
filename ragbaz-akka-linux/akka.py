#!/usr/bin/env python3
"""ragbaz-akka: build, run CI for, or serve as a runner for the ragbaz fleet.

Mounts (all modes):
  /source  sources, read-only. Refused when writable unless AKKA_ALLOW_WRITABLE_SOURCE=1.
  /out     writable assembly area for targets, logs, SBOMs and provenance.
  /cache   optional caches (cargo target, npm, uv).

Modes:
  akka build            copy sources, run BUILD_RECIPE, assemble into /out,
                        write SLSA v1 provenance (unsigned) and a source SBOM.
  akka ci [act args]    run the repository's own GitHub Actions workflows with
                        nektos/act on this image (no Docker socket needed).
  akka runner           ephemeral GitHub self-hosted runner (runner target),
                        configured by ACTIONS_RUNNER_INPUT_JITCONFIG.
  akka sbom             print this image's CycloneDX SBOM.
  akka doctor           check mounts and tools, print what this image provides.

Sources (build and ci): SOURCE_KIND=directory (default) copies /source without
VCS metadata, dependencies, build output or secrets; SOURCE_KIND=git clones the
repository mounted at /source at SOURCE_REF; SOURCE_KIND=github clones
SOURCE_REPOSITORY (HTTPS) at SOURCE_REF. PROJECT_SUBDIR selects a subproject.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

HOME = Path("/opt/ragbaz-akka")
SOURCE, OUT, PROJECT = Path("/source"), Path("/out"), Path("/tmp/project")
EXCLUDE = (".git", "node_modules", "target", "reports", "artifacts", "releases", "dist", "__pycache__",
           ".venv", ".wrangler", ".env", "*.env", ".dev.vars", "*.keystore", "*.jks", "*.pem", "*.key")


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def run(*command, **kwargs):
    return subprocess.run(command, check=True, **kwargs)


def require_mounts(need_source=True):
    if need_source:
        if not SOURCE.is_dir():
            sys.exit("akka: mount sources at /source (read-only)")
        if os.access(SOURCE, os.W_OK) and os.environ.get("AKKA_ALLOW_WRITABLE_SOURCE") != "1":
            sys.exit("akka: /source is writable; mount it read-only (or set AKKA_ALLOW_WRITABLE_SOURCE=1)")
    if not OUT.is_dir() or not os.access(OUT, os.W_OK):
        sys.exit("akka: mount a writable directory at /out")
    if (OUT / "provenance.slsa.json").exists():
        sys.exit("akka: /out already holds a finished run; use an empty output directory")


def fetch_sources():
    """Copy or clone sources into the container; return SLSA source facts."""
    if PROJECT.exists():
        sys.exit("akka: refusing to overwrite an existing container workspace")
    kind = os.environ.get("SOURCE_KIND", "directory")
    ref = os.environ.get("SOURCE_REF", "")
    facts = {"kind": kind}
    if kind == "directory":
        shutil.copytree(SOURCE, PROJECT, symlinks=True, ignore=shutil.ignore_patterns(*EXCLUDE))
    elif kind in ("git", "github"):
        repository = str(SOURCE) if kind == "git" else os.environ.get("SOURCE_REPOSITORY", "")
        if kind == "github" and re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository):
            repository = "https://github.com/" + repository
        if kind == "github" and not repository.startswith("https://github.com/"):
            sys.exit("akka: SOURCE_REPOSITORY must be an HTTPS github.com repository")
        if not ref:
            sys.exit("akka: git sources need SOURCE_REF (prefer a full commit)")
        if kind == "git":
            for directory in (SOURCE, SOURCE / ".git"):
                run("git", "config", "--global", "--add", "safe.directory", str(directory))
        run("git", "clone", "--quiet", "--no-hardlinks", "--no-checkout", "--", repository, str(PROJECT))
        run("git", "-C", str(PROJECT), "checkout", "--quiet", "--detach", ref)
        facts.update(repository=repository, ref=ref,
                     commit=subprocess.check_output(["git", "-C", str(PROJECT), "rev-parse", "HEAD"], text=True).strip())
    else:
        sys.exit("akka: SOURCE_KIND must be directory, git or github")
    project = (PROJECT / os.environ.get("PROJECT_SUBDIR", ".")).resolve()
    if not project.is_relative_to(PROJECT) or not project.is_dir():
        sys.exit("akka: PROJECT_SUBDIR must stay inside the sources")
    inventory = {}
    for path in sorted(project.rglob("*")):
        name = str(path.relative_to(project))
        if path.is_symlink():
            inventory[name] = {"symlink": os.readlink(path)}
        elif path.is_file():
            inventory[name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    (OUT / "source-inventory.json").write_text(json.dumps(inventory, indent=2) + "\n")
    facts["inventory_sha256"] = sha256(OUT / "source-inventory.json")
    (OUT / "source.json").write_text(json.dumps(facts, indent=2) + "\n")
    return project, facts


def chown_out():
    uid, gid = int(os.environ.get("OUTPUT_UID", "1000")), int(os.environ.get("OUTPUT_GID", "1000"))
    for path in [OUT, *OUT.rglob("*")]:
        if not path.is_symlink():
            os.chown(path, uid, gid)


def provenance(facts, recipe, started, mode, outcome):
    """An unsigned in-toto Statement with an SLSA v1 provenance predicate."""
    subjects = [{"name": str(p.relative_to(OUT)), "digest": {"sha256": sha256(p)}}
                for p in sorted(OUT.rglob("*")) if p.is_file() and not p.is_symlink()]
    target = os.environ.get("AKKA_TARGET", "core")
    image = os.environ.get("AKKA_IMAGE", "")
    dependencies = []
    if "commit" in facts:
        dependencies.append({"uri": f"git+{facts['repository']}", "digest": {"gitCommit": facts["commit"]}})
    else:
        dependencies.append({"uri": "file:///source", "digest": {"sha256": facts["inventory_sha256"]},
                             "annotations": {"note": "digest of source-inventory.json, not of a commit"}})
    if image.startswith("sha256:"):
        dependencies.append({"uri": f"oci://ragbaz-akka:{target}", "digest": {"sha256": image.removeprefix("sha256:")},
                             "annotations": {"note": "image id as reported by the launcher (AKKA_IMAGE)"}})
    statement = {
        "_type": "https://in-toto.io/Statement/v1",
        "subject": subjects,
        "predicateType": "https://slsa.dev/provenance/v1",
        "predicate": {
            "buildDefinition": {
                "buildType": f"https://ragbaz.cc/akka/{mode}/v1",
                "externalParameters": {
                    "source": {k: facts[k] for k in ("kind", "repository", "ref") if k in facts},
                    "subdir": os.environ.get("PROJECT_SUBDIR", "."),
                    "recipe": recipe,
                },
                "internalParameters": {"target": target, "akkaVersion": os.environ.get("AKKA_VERSION", "")},
                "resolvedDependencies": dependencies,
            },
            "runDetails": {
                "builder": {"id": f"https://ragbaz.cc/akka/{target}"},
                "metadata": {"invocationId": str(uuid.uuid4()), "startedOn": started, "finishedOn": now()},
                "byproducts": [{"name": "outcome", "content": outcome}],
            },
        },
    }
    (OUT / "provenance.slsa.json").write_text(json.dumps(statement, indent=2) + "\n")


def build(argv):
    require_mounts()
    started = now()
    project, facts = fetch_sources()
    recipe = os.environ.get("BUILD_RECIPE", "auto")
    script = Path(recipe) if "/" in recipe else HOME / "recipes" / f"{recipe}.sh"
    if not script.is_file():
        sys.exit(f"akka: no recipe {recipe!r}; available: " + ", ".join(sorted(p.stem for p in (HOME / "recipes").glob("*.sh"))))
    shutil.copytree(HOME / "inventory", OUT / "build-inventory", dirs_exist_ok=True)
    shutil.copy(HOME / "sbom/out/akka.cdx.json", OUT / "builder.cdx.json")
    outcome = "failure"
    try:
        run("/bin/bash", str(script), *argv, cwd=project)
        outcome = "success"
        run("syft", "scan", f"dir:{project}", "-q", "-o", f"cyclonedx-json={OUT / 'source.cdx.json'}")
    finally:
        provenance(facts, str(script), started, "build", outcome)
        chown_out()


def ci(argv):
    """Run the repository's GitHub Actions workflows on this image with act."""
    require_mounts()
    started = now()
    project, facts = fetch_sources()
    if not (project / ".git").exists():
        # act reads commit metadata; record a synthetic snapshot, not a claim.
        run("git", "init", "--quiet", "-b", "akka-snapshot", cwd=project)
        run("git", "add", "-A", cwd=project)
        run("git", "-c", "user.name=akka", "-c", "user.email=akka@invalid", "commit", "--quiet",
            "--no-verify", "-m", "akka snapshot of /source (not an upstream commit)", cwd=project)
    platforms = []
    for label in ("ubuntu-latest", "ubuntu-24.04", "ubuntu-22.04", "self-hosted"):
        platforms += ["-P", f"{label}=-self-hosted"]
    command = ["act", "--action-offline-mode", "--artifact-server-path", str(OUT / "artifacts"),
               "--env", "AKKA=1", *platforms, *(argv or ["push"])]
    secrets = Path("/run/secrets/act.env")
    if secrets.is_file():
        command += ["--secret-file", str(secrets)]
    log = OUT / "ci.log"
    outcome = "failure"
    try:
        with log.open("w") as handle:
            result = subprocess.run(command, cwd=project, stdout=handle, stderr=subprocess.STDOUT)
        outcome = "success" if result.returncode == 0 else f"failure (act exit {result.returncode})"
    finally:
        provenance(facts, " ".join(command), started, "ci", outcome)
        chown_out()
    print(f"akka ci: {outcome}; log in /out/ci.log")
    sys.exit(0 if outcome == "success" else 1)


def runner(argv):
    """Ephemeral, just-in-time GitHub self-hosted runner."""
    home = Path(os.environ.get("RUNNER_HOME", "/opt/actions-runner"))
    if not (home / "run.sh").is_file():
        sys.exit("akka: this image has no GitHub runner; use the runner target")
    # The runner reads ACTIONS_RUNNER_INPUT_JITCONFIG itself; keeping it out of
    # argv keeps it out of /proc/*/cmdline, readable by any process.
    if not os.environ.get("ACTIONS_RUNNER_INPUT_JITCONFIG"):
        sys.exit("akka: set ACTIONS_RUNNER_INPUT_JITCONFIG (from POST /repos/{owner}/{repo}/actions/runners/generate-jitconfig "
                 "with labels [self-hosted, ragbaz-akka]); registration tokens are never stored")
    os.execvp("runuser", ["runuser", "--preserve-environment", "-u", "runner", "--", str(home / "run.sh"), *argv])


def sbom(argv):
    sys.stdout.write((HOME / "sbom/out/akka.cdx.json").read_text())


def doctor(argv):
    report = {
        "schema": "ragbaz.akka.doctor/1",
        "observed_at": now(),
        "target": os.environ.get("AKKA_TARGET"),
        "source": {"mounted": SOURCE.is_dir(), "read_only": SOURCE.is_dir() and not os.access(SOURCE, os.W_OK)},
        "out": {"mounted": OUT.is_dir(), "writable": OUT.is_dir() and os.access(OUT, os.W_OK)},
        "kernel": os.uname().release,
        "runner_availability": "not-assessed",
        "image_digest": os.environ.get("AKKA_IMAGE") if re.fullmatch(r"sha256:[a-f0-9]{64}", os.environ.get("AKKA_IMAGE", "")) else None,
        "tools": dict(line.rstrip("\n").split("\t", 1) for line in (HOME / "inventory/tools.tsv").read_text().splitlines() if "\t" in line),
        "recipes": sorted(p.stem for p in (HOME / "recipes").glob("*.sh")),
    }
    print(json.dumps(report, indent=2))


def main():
    mode, *argv = sys.argv[1:] or ["build"]
    handlers = {"build": build, "ci": ci, "runner": runner, "sbom": sbom, "doctor": doctor}
    if mode in ("-h", "--help", "help"):
        print(__doc__)
        return
    if mode not in handlers:
        sys.exit(f"akka: unknown mode {mode!r}; use one of {', '.join(handlers)}")
    handlers[mode](argv)


if __name__ == "__main__":
    main()
