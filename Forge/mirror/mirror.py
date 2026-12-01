#!/usr/bin/env python3
"""Mirror GitHub owners into private repositories on the local Forgejo and,
optionally, archive each mirror as a verified Git bundle in RustFS.

  mirror.py [--owner tabenius --owner RAGBAZ ...] [--only NAME ...]
            [--retry-empty] [--archive] [--jobs 4]

Public sources become Forgejo pull mirrors (Forgejo fetches on its interval).
Private sources are host-pushed: fetched with the host's GitHub credentials,
pushed with per-ref leases, and never overwritten if the destination changed
independently. Every repository yields a ragbaz.forge.mirror-observation/1
document under STATE/observations/. Runs from the state directory
(RAGBAZ_MIRROR_STATE, default ~/.local/state/github-forgejo), which holds the
Forgejo tokens, the credential helper and Git caches; nothing secret is printed.
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE = Path(os.environ.get("RAGBAZ_MIRROR_STATE", Path.home() / ".local/state/github-forgejo"))
FORGE_DIR = Path(os.environ.get("RAGBAZ_FORGE_DIR", HERE.parent))
BASE = os.environ.get("RAGBAZ_FORGE_URL", "http://127.0.0.1:3300")
OWNERS = json.loads(os.environ.get("RAGBAZ_MIRROR_OWNERS",
    '{"tabenius": "mirrors", "RAGBAZ": "RAGBAZ", "RAGBAZ-Social-Governance-AI": "RAGBAZ-Social-Governance-AI"}'))
BUCKET = os.environ.get("RAGBAZ_EVIDENCE_BUCKET", "forge-evidence")
os.umask(0o077)
lfs = STATE / "lfs-tool/usr/bin"
os.environ.update(GIT_TERMINAL_PROMPT="0", FORGE_CREDENTIAL="write",
                  PATH=(str(lfs) + ":" if lfs.is_dir() else "") + os.environ["PATH"])
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def secret(name):
    return (STATE / name).read_text().strip()


def api(method, path, data=None, token_file="write-token"):
    request = urllib.request.Request(BASE + "/api/v1/" + path, method=method,
        data=None if data is None else json.dumps(data).encode(),
        headers={"Authorization": "token " + secret(token_file), "Content-Type": "application/json"})
    with opener.open(request, timeout=3600) as response:
        raw = response.read()
        return json.loads(raw) if raw else {}


def get(path, token_file="write-token"):
    try:
        return api("GET", path, token_file=token_file)
    except urllib.error.HTTPError as error:
        if error.code == 404:
            return None
        raise


def git(*args, cwd=None):
    helper = str(STATE / "credential")
    return subprocess.check_output(["git", "-c", f"credential.{BASE}.helper=",
                                    "-c", f"credential.{BASE}.helper={helper}", *args], cwd=cwd, text=True)


def refs(url):
    return sorted(git("ls-remote", "--refs", "--heads", "--tags", url).splitlines())


def sources(owner):
    me = subprocess.check_output(["gh", "api", "user", "--jq", ".login"], text=True).strip()
    path = "user/repos?affiliation=owner&per_page=100" if owner == me else f"orgs/{owner}/repos?type=all&per_page=100"
    out = subprocess.check_output(["gh", "api", "--paginate", path, "--jq",
                                   ".[] | {name, private, default_branch, size, owner: .owner.login}"], text=True)
    return [json.loads(line) for line in out.splitlines() if line.strip()]


def ensure_owner(dest_owner):
    """Create a private organisation for an organisation's mirrors (needs org-token)."""
    if dest_owner == "mirrors" or get(f"orgs/{dest_owner}", token_file="org-token") is not None:
        return
    api("POST", "orgs", {"username": dest_owner, "visibility": "private",
                         "description": "Private mirrors of github.com/" + dest_owner}, token_file="org-token")


def observation(repo, dest_owner, mode, **fields):
    doc = {"schema": "ragbaz.forge.mirror-observation/1",
           "source": {"forge": "github", "owner": repo["owner"], "name": repo["name"]},
           "destination": {"forge": "fleet-forge", "owner": dest_owner, "name": repo["name"]},
           "mode": mode, "observed_at": now(), **fields}
    path = STATE / "observations" / repo["owner"] / (repo["name"] + ".json")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=2) + "\n")
    tmp.replace(path)
    return doc


def s3(*args):
    env = dict(os.environ)
    env.pop("AWS_SESSION_TOKEN", None)
    for line in (FORGE_DIR / "secrets/rustfs.env").read_text().splitlines():
        key, _, value = line.partition("=")
        if key == "RUSTFS_ACCESS_KEY":
            env["AWS_ACCESS_KEY_ID"] = value
        elif key == "RUSTFS_SECRET_KEY":
            env["AWS_SECRET_ACCESS_KEY"] = value
    port = os.environ.get("RUSTFS_PORT", "9000")
    return subprocess.run(["aws", "--region", "us-east-1", "--endpoint-url", f"http://127.0.0.1:{port}", *args],
                          env={**env, "AWS_PAGER": ""}, check=True, capture_output=True, text=True).stdout


def archive(dest_owner, name, source_owner):
    """Bundle the mirror's branches and tags from Forgejo's own copy, store it
    content-addressed, and prove it restores."""
    repo_dir = f"/var/lib/gitea/git/repositories/{dest_owner.lower()}/{name.lower()}.git"
    with tempfile.TemporaryDirectory() as work:
        work = Path(work)
        bundle = work / "source.bundle"
        with bundle.open("wb") as out:
            subprocess.run(["docker", "compose", "exec", "-T", "forgejo", "git", f"--git-dir={repo_dir}",
                            "bundle", "create", "-", "HEAD", "--branches", "--tags"],
                           cwd=FORGE_DIR, stdout=out, stderr=subprocess.DEVNULL, check=True)
        data = bundle.read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        uri = f"s3://{BUCKET}/mirrors/{source_owner}/{name}/{digest}.bundle"
        s3("s3", "cp", "--only-show-errors", str(bundle), uri)
        s3("s3", "cp", "--only-show-errors", uri, str(work / "restored.bundle"))
        restored = (work / "restored.bundle").read_bytes() == data
        subprocess.run(["git", "clone", "-q", "--mirror", str(work / "restored.bundle"), str(work / "r.git")], check=True)
        subprocess.run(["git", "-C", str(work / "r.git"), "fsck", "--full", "--no-dangling"], check=True,
                       capture_output=True)
        return {"uri": uri, "sha256": digest, "size": len(data), "restored": restored}


def sync(repo, retry_empty=False, do_archive=False):
    owner, name = repo["owner"], repo["name"]
    dest_owner = OWNERS[owner]
    src = f"https://github.com/{owner}/{name}.git"
    dst = f"{BASE}/{dest_owner}/{name}.git"
    path = f"repos/{dest_owner}/{name}"
    marker = "Host-synchronized mirror of " + src
    mode = "host-push" if repo["private"] else "pull-mirror"
    info = get(path, token_file="org-token" if dest_owner != "mirrors" else "write-token")
    if info and info.get("mirror") and info.get("empty") and info.get("mirror_updated", "").startswith("0001"):
        # The first fetch never completed (e.g. a migration timeout). Ask the
        # forge to fetch again rather than deleting anything; verify later.
        if retry_empty:
            api("POST", path + "/mirror-sync")
        raise ValueError("pull mirror has never completed a fetch" + ("; resync requested" if retry_empty else ""))
    if info is None:
        if repo["private"]:
            create = "user/repos" if dest_owner == "mirrors" else f"orgs/{dest_owner}/repos"
            info = api("POST", create, {"name": name, "private": True, "default_branch": repo["default_branch"],
                                        "description": marker},
                       token_file="provision-token" if dest_owner == "mirrors" else "org-token")
            # Pushing into a mirror must not run its workflows. Actions stay off
            # until forge_ci placement opts the repository into local CI.
            api("PATCH", path, {"has_actions": False}, token_file="write-token" if dest_owner == "mirrors" else "org-token")
            info["has_actions"] = False
        else:
            info = api("POST", "repos/migrate", {"clone_addr": src, "repo_name": name, "repo_owner": dest_owner,
                                                 "private": True, "mirror": True, "mirror_interval": "8h", "lfs": True},
                       token_file="org-token" if dest_owner != "mirrors" else "write-token")
    if not info["private"]:
        raise ValueError("destination is not private")
    if info["mirror"]:
        mode = "pull-mirror"
        if info["original_url"].lower().removesuffix(".git") != src.lower().removesuffix(".git"):
            raise ValueError("unexpected mirror source")
    else:
        mode = "host-push"
        if info["description"] != marker:
            raise ValueError("unmanaged destination")
        cache = STATE / "git" / owner / (name + ".git") if owner != "tabenius" else STATE / "git" / (name + ".git")
        cache.parent.mkdir(parents=True, exist_ok=True)
        git("init", "--bare", "-q", str(cache))
        git("fetch", "--prune", "--no-tags", src, "+refs/heads/*:refs/heads/*", "+refs/tags/*:refs/tags/*", cwd=cache)
        if git("for-each-ref", "--count=1", cwd=cache).strip():
            git("symbolic-ref", "HEAD", "refs/heads/" + repo["default_branch"], cwd=cache)
            git("-c", "remote.github.url=" + src, "-c", "lfs.url=" + src + "/info/lfs", "lfs", "fetch", "--all", "github", cwd=cache)
            git("-c", "remote.forgejo.url=" + dst, "-c", "lfs.url=" + dst + "/info/lfs", "lfs", "push", "--all", "forgejo", cwd=cache)
        expected = refs(dst)
        receipt = cache / "last-synced-refs"
        previous = receipt.read_text().splitlines() if receipt.exists() else []
        wanted = sorted(git("for-each-ref", "--format=%(objectname)%09%(refname)", "refs/heads", "refs/tags", cwd=cache).splitlines())
        if expected != wanted:
            if expected != previous:
                raise ValueError("destination changed independently; not overwriting")
            before = dict(reversed(line.split("\t")) for line in expected)
            after = dict(reversed(line.split("\t")) for line in wanted)
            changed = sorted(ref for ref in before.keys() | after.keys() if before.get(ref) != after.get(ref))
            git("push", "--atomic", *[f"--force-with-lease={r}:{before.get(r, '')}" for r in changed],
                dst, *[f"{after.get(r, '')}:{r}" for r in changed], cwd=cache)
        if wanted != refs(dst):
            raise ValueError("pushed refs differ")
        tmp = receipt.with_suffix(".tmp")
        tmp.write_text("".join(line + "\n" for line in wanted))
        tmp.replace(receipt)
        if info["default_branch"] != repo["default_branch"] and wanted:
            api("PATCH", path, {"default_branch": repo["default_branch"]},
                token_file="write-token" if dest_owner == "mirrors" else "org-token")
    have = refs(dst)
    if refs(src) != have:
        if info.get("mirror"):
            api("POST", path + "/mirror-sync")  # ask the forge to catch up; verified on the next run
        raise ValueError("source and destination refs differ")
    fields = {"availability": "available", "verified": True, "ref_count": len(have),
              "refs_sha256": hashlib.sha256("".join(line + "\n" for line in have).encode()).hexdigest()}
    if do_archive and have:
        fields["bundle"] = archive(dest_owner, name, owner)
    return observation(repo, dest_owner, mode, **fields)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--owner", action="append", help="GitHub owner (default: all configured)")
    parser.add_argument("--only", action="append", help="limit to these repository names")
    parser.add_argument("--retry-empty", action="store_true", help="ask the forge to fetch again for pull mirrors whose first fetch never completed")
    parser.add_argument("--archive", action="store_true", help="store a verified bundle of each mirror in RustFS")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    owners = args.owner or list(OWNERS)
    repos = []
    for owner in owners:
        if owner not in OWNERS:
            sys.exit(f"mirror: no destination configured for {owner}")
        ensure_owner(OWNERS[owner])
        repos += [r for r in sources(owner) if not args.only or r["name"] in args.only]
    failed = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        jobs = {pool.submit(sync, r, args.retry_empty, args.archive): r for r in repos}
        for job in concurrent.futures.as_completed(jobs):
            repo = jobs[job]
            try:
                doc = job.result()
                print("verified", f"{repo['owner']}/{repo['name']}", "bundle" if "bundle" in doc else "", flush=True)
            except Exception as error:
                failed.append(repo["name"])
                reason = f"{type(error).__name__}: {error}"[:500]
                observation(repo, OWNERS[repo["owner"]], "host-push" if repo["private"] else "pull-mirror",
                            availability="unavailable", reason=reason)
                print("FAILED", f"{repo['owner']}/{repo['name']}", reason, flush=True)
    print(f"mirror: {len(repos) - len(failed)} verified, {len(failed)} failed")
    sys.exit(bool(failed))


if __name__ == "__main__":
    main()
