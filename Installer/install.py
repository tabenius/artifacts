#!/usr/bin/env python3
"""Install rbq, Forge and Rebekah on one Linux host, each under its own user.

Every component runs as a separate unprivileged, login-less local user with
rootless Podman and systemd user services that linger (run without a login):

    rbq-HOST      rbq peer server (rbq-peer.service); Dash pairing timer
                  installed but not enabled (it needs a person to approve)
    forge-HOST    Forge from this repository (ragbaz-forge.service): Forgejo,
                  runners on ragbaz-akka, Zot, RustFS and OpenBao
    rebekah-HOST  Rebekah (rebekah.service): OpenCode, Ollama, Sylvae, WeftMark

HOST is the short host name in lower case unless --suffix is given.

Supported families (from /etc/os-release ID and ID_LIKE): Debian/Ubuntu,
Fedora/RHEL, openSUSE/SLES and Arch. systemd must be PID 1. Standard library
only; Python 3.8+. Run as root; rerunning keeps users, secrets, volumes and
configuration that already exist.

rbq comes from the first source in --rbq-source that works (default:
binaries, the rbq binaries layer connected to Dash, read from its private R2
restic mirror). See Installer/README.md.

    sudo python3 Installer/install.py --binaries-config /root/rbq-binaries.toml \
        --binaries-env /root/rbq-r2.env --rbq-source binaries,apt,build
    sudo python3 Installer/install.py --rbq-source build --rbq-ref main
    sudo python3 Installer/install.py --rbq-bin ./target/release/rbq
    python3 Installer/install.py --dry-run --rbq-source apt
"""

from __future__ import annotations

import argparse
import os
import pwd
import shlex
import shutil
import socket
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence

REBEKAH_IMAGE = (
    "ghcr.io/tabenius/rebekah@sha256:"
    "2ff9f075734c0b25f6e0e8ea89ad7b97e0bbd7842009877d74f824242fdd41bb"
)
AKKA_IMAGE = (
    "ghcr.io/tabenius/ragbaz-akka@sha256:"
    "2b0e6b02ac6afa2168f31bc43e8c9cf58e3cf228ba2d771936322372e5b5fed3"
)
REPOS = {
    "artifacts": "https://github.com/tabenius/artifacts.git",
    "rebekah": "https://github.com/tabenius/rebekah.git",
    "rebsync": "https://github.com/tabenius/rebsync.git",
}
COMPONENTS = ("rbq", "forge", "rebekah")
# Where rbq comes from, tried in the order given (--rbq-source):
#   binaries  the rbq binaries layer connected to Dash, via its private R2
#             restic mirror (`rbq binaries fetch`); needs --binaries-config
#   apt       the signed APT repository (Debian family)
#   build     a source build of rebsync (rustup in the rbq user's home)
#   path      a built binary given with --rbq-bin
RBQ_SOURCES = ("binaries", "apt", "build", "path")
DEFAULT_RBQ_SOURCES = ("binaries",)
RBQ_TARGET = Path("/usr/local/bin/rbq")
APT_URL = "https://ragbaz.cc/apt"
APT_KEYRING = Path("/usr/share/keyrings/ragbaz-archive-keyring.gpg")
APT_LIST = Path("/etc/apt/sources.list.d/ragbaz.list")
CACHE = Path("/var/cache/ragbaz-installer")
BUILD_PACKAGES = {
    "debian": ("build-essential", "pkg-config"),
    "fedora": ("gcc", "make", "pkgconf-pkg-config"),
    "suse": ("gcc", "make", "pkg-config"),
    "arch": ("base-devel",),
}
SUBID_COUNT = 65536
SUBID_MIN = 100000
# Rebekah's OpenCode and WeftMark service UIDs inside the container.
REBEKAH_WORKSPACE_UIDS = (10002, 10004)


class InstallError(Exception):
    pass


# --------------------------------------------------------------------------
# Distribution


@dataclass(frozen=True)
class Family:
    name: str
    install: Sequence[str]  # argv prefix; packages appended
    refresh: Optional[Sequence[str]]
    query: Sequence[str]  # argv prefix: exit 0 if the package is known
    packages: Sequence[str]
    # Alternatives tried in order; the first package the manager knows wins.
    compose: Sequence[str]


FAMILIES: Dict[str, Family] = {
    "debian": Family(
        "debian",
        install=("apt-get", "install", "-y", "-q", "--no-install-recommends"),
        refresh=("apt-get", "update", "-q"),
        query=("apt-cache", "show"),
        packages=(
            "podman", "uidmap", "passt", "slirp4netns", "fuse-overlayfs", "acl",
            "git", "openssl", "curl", "ca-certificates", "dbus-user-session", "systemd-container",
        ),
        compose=("docker-compose-v2", "docker-compose", "podman-compose"),
    ),
    "fedora": Family(
        "fedora",
        install=("dnf", "install", "-y", "-q"),
        refresh=None,
        query=("dnf", "info", "-q"),
        packages=(
            "podman", "shadow-utils", "passt", "slirp4netns", "fuse-overlayfs",
            "acl", "git", "openssl", "curl", "ca-certificates", "util-linux",
        ),
        compose=("docker-compose", "podman-compose"),
    ),
    "suse": Family(
        "suse",
        install=("zypper", "--non-interactive", "install", "--no-recommends"),
        refresh=("zypper", "--non-interactive", "refresh"),
        query=("zypper", "--non-interactive", "info"),
        packages=(
            "podman", "shadow", "passt", "slirp4netns", "fuse-overlayfs", "acl",
            "git", "openssl", "curl", "ca-certificates", "util-linux", "systemd-container",
        ),
        compose=("docker-compose", "podman-compose"),
    ),
    "arch": Family(
        "arch",
        install=("pacman", "-S", "--needed", "--noconfirm"),
        refresh=("pacman", "-Sy", "--noconfirm"),
        query=("pacman", "-Si"),
        packages=(
            "podman", "shadow", "passt", "slirp4netns", "fuse-overlayfs", "acl",
            "git", "openssl", "curl", "ca-certificates", "util-linux",
        ),
        compose=("docker-compose", "podman-compose"),
    ),
}

FAMILY_IDS = {
    "debian": ("debian", "ubuntu", "linuxmint", "pop", "kali", "raspbian", "elementary", "zorin"),
    "fedora": ("fedora", "rhel", "centos", "rocky", "almalinux", "ol", "amzn"),
    "suse": ("opensuse", "opensuse-leap", "opensuse-tumbleweed", "sles", "suse", "sled"),
    "arch": ("arch", "manjaro", "endeavouros", "garuda", "artix"),
}


def parse_os_release(text: str) -> Dict[str, str]:
    values: Dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        try:
            parts = shlex.split(value)
        except ValueError:
            parts = [value]
        values[key] = parts[0] if parts else ""
    return values


def detect_family(os_release: Dict[str, str]) -> Optional[Family]:
    ids = [os_release.get("ID", "").lower()]
    ids += os_release.get("ID_LIKE", "").lower().split()
    for candidate in ids:
        if candidate.startswith("opensuse"):
            return FAMILIES["suse"]
        for family, members in FAMILY_IDS.items():
            if candidate in members:
                return FAMILIES[family]
    return None


# --------------------------------------------------------------------------
# Pure helpers (tested)


def next_subid_range(text: str, count: int = SUBID_COUNT) -> int:
    """First start above every range in an /etc/subuid-style file."""
    end = SUBID_MIN
    for line in text.splitlines():
        parts = line.strip().split(":")
        if len(parts) != 3:
            continue
        try:
            end = max(end, int(parts[1]) + int(parts[2]))
        except ValueError:
            continue
    return end


def has_subids(text: str, user: str) -> bool:
    return any(line.split(":", 1)[0] == user for line in text.splitlines())


def set_env_lines(text: str, values: Dict[str, str]) -> str:
    """Set KEY=VALUE lines in a dotenv file, keeping every other line."""
    lines = [
        line for line in text.splitlines()
        if line.split("=", 1)[0].strip() not in values
    ]
    lines += [f"{key}={value}" for key, value in values.items()]
    return "\n".join(lines) + "\n"


def parse_sources(text: str) -> List[str]:
    sources = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [source for source in sources if source not in RBQ_SOURCES]
    if unknown or not sources:
        raise ValueError(f"unknown rbq sources: {', '.join(unknown) or '(none)'}")
    return list(dict.fromkeys(sources))


def parse_env_file(text: str) -> Dict[str, str]:
    """KEY=VALUE lines (optionally `export`ed and quoted); comments skipped."""
    values: Dict[str, str] = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, _, value = line.partition("=")
        key = key.strip()
        if not key.replace("_", "").isalnum():
            continue
        try:
            parts = shlex.split(value)
        except ValueError:
            parts = [value]
        values[key] = parts[0] if parts else ""
    return values


def apt_source_line() -> str:
    return f"deb [signed-by={APT_KEYRING}] {APT_URL} stable main\n"


def default_suffix(hostname: str) -> str:
    short = hostname.split(".", 1)[0].lower()
    cleaned = "".join(c if c.isalnum() or c == "-" else "-" for c in short).strip("-")
    return cleaned or "host"


def mem_total_bytes(meminfo: str) -> int:
    for line in meminfo.splitlines():
        if line.startswith("MemTotal:"):
            return int(line.split()[1]) * 1024
    return 0


@dataclass
class Sizes:
    runner: str
    deploy_runner: str
    rebekah: str
    runner_capacity: int


def sizes_for(mem_bytes: int) -> Sizes:
    """Memory limits that leave room for everything on this host."""
    gib = mem_bytes / 2**30
    if gib < 6:
        return Sizes("1536m", "768m", "1536m", 1)
    if gib < 16:
        return Sizes("4g", "2g", "6g", 1)
    return Sizes("12g", "8g", "16g", 2)


def forge_unit(forge_dir: Path, compose: Sequence[str]) -> str:
    command = " ".join(shlex.quote(part) for part in compose)
    return f"""# Forge (tabenius/artifacts Forge/) under rootless Podman. Installed by
# Installer/install.py; rerun it rather than editing this file.
[Unit]
Description=ragbaz forge (Forgejo, runners, Zot, RustFS, OpenBao)
Requires=podman.socket
After=podman.socket network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
WorkingDirectory={forge_dir}
Environment=DOCKER_HOST=unix://%t/podman/podman.sock
ExecStart={command} up -d --build --remove-orphans
ExecStop={command} stop
TimeoutStartSec=90min

[Install]
WantedBy=default.target
"""


def find_compose(which=shutil.which, exists=os.path.exists) -> Optional[List[str]]:
    """Docker Compose v2 (talking to the Podman socket), else podman-compose."""
    for path in (
        "/usr/libexec/docker/cli-plugins/docker-compose",
        "/usr/lib/docker/cli-plugins/docker-compose",
        "/usr/local/lib/docker/cli-plugins/docker-compose",
    ):
        if exists(path):
            return [path]
    standalone = which("docker-compose")
    if standalone:
        return [standalone]
    podman_compose = which("podman-compose")
    if podman_compose:
        return [podman_compose]
    return None


def find_nologin(exists=os.path.exists) -> str:
    for path in ("/usr/sbin/nologin", "/sbin/nologin", "/usr/bin/nologin"):
        if exists(path):
            return path
    return "/bin/false"


# --------------------------------------------------------------------------
# Execution


@dataclass
class Host:
    dry_run: bool = False
    log: List[str] = field(default_factory=list)

    def say(self, message: str) -> None:
        print(f"\n== {message}", flush=True)

    def run(self, argv: Sequence[str], check: bool = True, quiet: bool = False,
            input_text: Optional[str] = None, shown: Optional[str] = None,
            env: Optional[Dict[str, str]] = None) -> subprocess.CompletedProcess:
        line = " ".join(shlex.quote(a) for a in argv)
        shown = shown or f"$ {line}"
        self.log.append(shown)
        if self.dry_run:
            print(f"   {shown}")
            return subprocess.CompletedProcess(argv, 0, "", "")
        result = subprocess.run(
            list(argv), text=True, input=input_text, env=env,
            stdout=subprocess.PIPE if quiet else None,
            stderr=subprocess.PIPE if quiet else None,
        )
        if check and result.returncode != 0:
            detail = (result.stderr or "").strip() if quiet else ""
            raise InstallError(f"failed ({result.returncode}): {shown}\n{detail}".rstrip())
        return result

    def ok(self, argv: Sequence[str]) -> bool:
        if self.dry_run:
            return True
        return subprocess.run(list(argv), stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0

    def write(self, path: Path, text: str, owner: Optional[str], mode: int,
              keep: bool = False) -> None:
        if keep and path.exists():
            return
        self.log.append(f"write {path} ({oct(mode)}, {owner})")
        if self.dry_run:
            print(f"   write {path} mode {oct(mode)} owner {owner}")
            return
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(f".{path.name}.install")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
        with os.fdopen(fd, "w") as handle:
            handle.write(text)
        os.chmod(temporary, mode)
        if owner:
            account = pwd.getpwnam(owner)
            os.chown(temporary, account.pw_uid, account.pw_gid)
        os.replace(temporary, path)


class User:
    """A login-less service user whose commands run in its systemd session."""

    def __init__(self, host: Host, name: str):
        self.host = host
        self.name = name

    @property
    def home(self) -> Path:
        if self.host.dry_run:
            try:
                return Path(pwd.getpwnam(self.name).pw_dir)
            except KeyError:
                return Path("/home") / self.name
        return Path(pwd.getpwnam(self.name).pw_dir)

    @property
    def uid(self) -> int:
        try:
            return pwd.getpwnam(self.name).pw_uid
        except KeyError:
            if self.host.dry_run:
                return 0
            raise

    def env(self) -> List[str]:
        runtime = f"/run/user/{self.uid}"
        return [
            f"HOME={self.home}", f"USER={self.name}", f"LOGNAME={self.name}",
            "PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "LANG=C.UTF-8",
            f"XDG_RUNTIME_DIR={runtime}",
            f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus",
            f"DOCKER_HOST=unix://{runtime}/podman/podman.sock",
        ]

    def run(self, *argv: str, cwd: Optional[Path] = None, check: bool = True,
            quiet: bool = False) -> subprocess.CompletedProcess:
        where = str(cwd or self.home)
        script = 'cd "$1" && shift && exec "$@"'
        command = " ".join(shlex.quote(a) for a in argv)
        return self.host.run(
            ["runuser", "-u", self.name, "--", "env", "-i", *self.env(),
             "sh", "-c", script, "sh", where, *argv],
            check=check, quiet=quiet, shown=f"[{self.name}] {where}$ {command}",
        )

    def systemctl(self, *args: str, check: bool = True) -> None:
        self.run("systemctl", "--user", *args, check=check)

    def create(self) -> None:
        h = self.host
        try:
            pwd.getpwnam(self.name)
        except KeyError:
            h.run(["useradd", "--create-home", "--user-group", "--shell", find_nologin(),
                   "--comment", f"service: {self.name}", self.name])
        if not h.dry_run:
            os.chmod(self.home, 0o750)
        for path, flag in (("/etc/subuid", "--add-subuids"), ("/etc/subgid", "--add-subgids")):
            text = Path(path).read_text() if Path(path).exists() else ""
            if has_subids(text, self.name):
                continue
            start = next_subid_range(text)
            span = f"{start}-{start + SUBID_COUNT - 1}"
            if not h.ok(["usermod", flag, span, self.name]):
                # Older shadow without --add-subuids: append the range directly.
                h.write(Path(path), text + f"{self.name}:{start}:{SUBID_COUNT}\n", None, 0o644)
        h.run(["loginctl", "enable-linger", self.name])
        if h.dry_run:
            return
        bus = Path(f"/run/user/{self.uid}/bus")
        deadline = time.monotonic() + 30
        while not bus.exists():
            if time.monotonic() > deadline:
                raise InstallError(f"the systemd user manager for {self.name} did not start")
            time.sleep(0.2)
        self.run("podman", "system", "migrate", check=False, quiet=True)

    def sparse_clone(self, url: str, dest: str, paths: Iterable[str]) -> Path:
        target = self.home / dest
        if not (target / ".git").exists():
            self.run("git", "clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", url, dest)
        else:
            self.run("git", "-C", dest, "pull", "-q", "--ff-only", check=False)
        self.run("git", "-C", dest, "sparse-checkout", "set", *paths)
        return target


# --------------------------------------------------------------------------
# Components


@dataclass
class Plan:
    suffix: str
    components: Sequence[str]
    rbq_bin: Optional[Path]
    sizes: Sizes
    rbq_sources: Sequence[str] = DEFAULT_RBQ_SOURCES
    rbq_ref: str = "main"
    binaries_config: Optional[Path] = None
    binaries_env: Optional[Path] = None
    rbq_version: Optional[str] = None
    family: Optional[Family] = None
    rebekah_image: str = REBEKAH_IMAGE
    akka_image: str = AKKA_IMAGE
    forge_require_signin: bool = True

    def user(self, component: str) -> str:
        return f"{component}-{self.suffix}"


def install_packages(host: Host, family: Family) -> None:
    host.say(f"packages ({family.name})")
    if family.refresh:
        host.run(family.refresh)
    compose = next((p for p in family.compose if host.ok([*family.query, p])), None)
    if compose is None:
        print(f"   warning: none of {', '.join(family.compose)} is available; "
              "Forge needs Docker Compose v2 or podman-compose", file=sys.stderr)
    packages = list(family.packages) + ([compose] if compose else [])
    host.run([*family.install, *packages])


class SourceUnavailable(InstallError):
    """This rbq source cannot be used here; the next one may be."""


def install_family_packages(host: Host, plan: Plan, packages: Sequence[str]) -> None:
    if plan.family is None:
        raise SourceUnavailable(f"install {', '.join(packages)} yourself (unsupported distribution)")
    host.run([*plan.family.install, *packages])


def rbq_from_path(host: Host, plan: Plan, user: "User") -> Path:
    if plan.rbq_bin is None:
        raise SourceUnavailable("no --rbq-bin given")
    if not host.dry_run and not os.access(plan.rbq_bin, os.X_OK):
        raise SourceUnavailable(f"not executable: {plan.rbq_bin}")
    host.run(["install", "-m", "0755", str(plan.rbq_bin), str(RBQ_TARGET)])
    return RBQ_TARGET


def rbq_from_apt(host: Host, plan: Plan, user: "User") -> Path:
    if plan.family is None or plan.family.name != "debian":
        raise SourceUnavailable("the APT repository serves the Debian family only")
    keyring = CACHE / "ragbaz-archive-keyring.gpg"
    host.run(["mkdir", "-p", str(CACHE)])
    host.run(["curl", "-fsSL", "-o", str(keyring), f"{APT_URL}/ragbaz-archive-keyring.gpg"])
    host.run(["install", "-m", "0644", str(keyring), str(APT_KEYRING)])
    host.write(APT_LIST, apt_source_line(), None, 0o644)
    host.run(["apt-get", "update", "-q"])
    package = f"rbq={plan.rbq_version}" if plan.rbq_version else "rbq"
    host.run(["apt-get", "install", "-y", "-q", package])
    return Path("/usr/bin/rbq")


def rbq_from_build(host: Host, plan: Plan, user: "User") -> Path:
    install_family_packages(host, plan, [*BUILD_PACKAGES.get(
        plan.family.name if plan.family else "", ()), "git", "curl", "ca-certificates"])
    cargo_home = user.home / ".cargo"
    if host.dry_run or not (cargo_home / "bin/cargo").exists():
        user.run("sh", "-c", "curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs"
                 " | sh -s -- -y -q --profile minimal --no-modify-path")
    checkout = user.home / "src/rebsync-build"
    if host.dry_run or not (checkout / ".git").exists():
        user.run("git", "clone", "-q", "--depth", "1", "--branch", plan.rbq_ref,
                 REPOS["rebsync"], str(checkout))
    else:
        user.run("git", "-C", str(checkout), "fetch", "-q", "--depth", "1", "origin", plan.rbq_ref)
        user.run("git", "-C", str(checkout), "checkout", "-q", "--detach", "FETCH_HEAD")
    path = f"PATH={cargo_home}/bin:/usr/local/bin:/usr/bin:/bin"
    user.run("env", path, "cargo", "build", "--release", "--locked", "-p", "rebsync-cli",
             cwd=checkout)
    host.run(["install", "-m", "0755", str(checkout / "target/release/rbq"), str(RBQ_TARGET)])
    return RBQ_TARGET


def bootstrap_rbq(host: Host, plan: Plan, user: "User") -> Path:
    """Any working rbq, to read the binaries store with."""
    if plan.rbq_bin and (host.dry_run or os.access(plan.rbq_bin, os.X_OK)):
        return plan.rbq_bin
    for candidate in (RBQ_TARGET, Path("/usr/bin/rbq")):
        if os.access(candidate, os.X_OK):
            return candidate
    found = shutil.which("rbq")
    if found:
        return Path(found)
    print("   no rbq yet to read the binaries store with; bootstrapping one")
    try:
        return rbq_from_apt(host, plan, user)
    except InstallError as error:
        print(f"   bootstrap from apt: {error}")
    return rbq_from_build(host, plan, user)


def rbq_from_binaries(host: Host, plan: Plan, user: "User") -> Path:
    config = plan.binaries_config
    if config is None:
        raise SourceUnavailable("needs --binaries-config (an rbq config whose [binaries] or "
                                "[backup] names the private R2 restic repository)")
    if not host.dry_run and not config.is_file():
        raise SourceUnavailable(f"no such file: {config}")
    env = dict(os.environ)
    if plan.binaries_env:
        if not host.dry_run and not plan.binaries_env.is_file():
            raise SourceUnavailable(f"no such file: {plan.binaries_env}")
        if not host.dry_run:
            env.update(parse_env_file(plan.binaries_env.read_text()))
    if not shutil.which("restic") or host.dry_run:
        install_family_packages(host, plan, ["restic"])
    bootstrap = bootstrap_rbq(host, plan, user)
    # Objects restored from the mirror stay in the installer's cache, not in
    # root's or a service user's rbq home.
    home = CACHE / "rbq-home"
    fetched = CACHE / f"rbq.fetched.{os.getpid()}"
    host.run(["mkdir", "-p", "-m", "0700", str(home)])
    env["HOME"] = str(home)
    argv = [str(bootstrap), "binaries", "fetch", "--config", str(config),
            "--tool", "rbq", "--into", str(fetched)]
    if plan.rbq_version:
        argv += ["--version", plan.rbq_version]
    try:
        host.run(argv, env=env)
        host.run(["install", "-m", "0755", str(fetched), str(RBQ_TARGET)])
    finally:
        if not host.dry_run and fetched.exists():
            fetched.unlink()
    return RBQ_TARGET


RBQ_PROVIDERS = {
    "binaries": rbq_from_binaries,
    "apt": rbq_from_apt,
    "build": rbq_from_build,
    "path": rbq_from_path,
}


def usable_sources(plan: Plan) -> List[str]:
    """The sources worth trying, judged before anything is changed."""
    usable = []
    for source in plan.rbq_sources:
        if source == "binaries" and plan.binaries_config is None:
            continue
        if source == "apt" and (plan.family is None or plan.family.name != "debian"):
            continue
        if source == "path" and plan.rbq_bin is None:
            continue
        usable.append(source)
    return usable


def provide_rbq(host: Host, plan: Plan, user: "User") -> Path:
    """Try each rbq source in order; report every one that did not work."""
    failures = []
    for source in plan.rbq_sources:
        print(f"   rbq source: {source}")
        try:
            path = RBQ_PROVIDERS[source](host, plan, user)
        except InstallError as error:
            failures.append(f"{source}: {error}")
            print(f"   {source} did not work: {error}", file=sys.stderr)
            continue
        host.run([str(path), "--version"], check=False, quiet=True)
        print(f"   rbq installed from {source}: {path}")
        return path
    raise InstallError("no rbq source worked:\n  " + "\n  ".join(failures) +
                       "\n  (try --rbq-source binaries,apt,build)")


def install_rbq(host: Host, plan: Plan) -> None:
    user = User(host, plan.user("rbq"))
    host.say(f"{user.name}: rbq peer server")
    user.create()
    target = provide_rbq(host, plan, user)
    src = user.sparse_clone(REPOS["rebsync"], "src/rebsync", ["examples/systemd"])
    units = user.home / ".config/systemd/user"
    user.run("mkdir", "-p", str(units), str(user.home / ".config/rbq"), str(user.home / ".local/bin"))
    user.run("ln", "-sfn", str(target), str(user.home / ".local/bin/rbq"))
    for name in ("rbq-peer.service", "rbq-dash-pair.service", "rbq-dash-pair.timer"):
        user.run("install", "-m", "0644", str(src / "examples/systemd" / name), str(units / name))
    dash_env = user.home / ".config/rbq/dash.env"
    if host.dry_run or not dash_env.exists():
        user.run("install", "-m", "0600", str(src / "examples/systemd/rbq-dash.env"), str(dash_env))
    user.systemctl("daemon-reload")
    user.systemctl("enable", "--now", "rbq-peer.service")


def install_forge(host: Host, plan: Plan) -> None:
    user = User(host, plan.user("forge"))
    host.say(f"{user.name}: Forge")
    compose = find_compose() if not host.dry_run else ["/usr/bin/docker-compose"]
    if compose is None:
        raise InstallError("no Docker Compose v2 or podman-compose found after installing packages")
    user.create()
    user.systemctl("enable", "--now", "podman.socket")
    repo = user.sparse_clone(REPOS["artifacts"], "artifacts", ["Forge"])
    forge = repo / "Forge"
    user.run("env", "FORGE_ENGINE=podman", "scripts/setup.sh", cwd=forge)
    # The runner's env_file list includes it even with no mirror read token.
    user.run("sh", "-c", "umask 077 && touch secrets/runner-read.env", cwd=forge)
    env_path = forge / ".env"
    current = env_path.read_text() if env_path.exists() else ""
    values = {
        "AKKA_IMAGE": plan.akka_image,
        "RUNNER_CAPACITY": str(plan.sizes.runner_capacity),
        "RUNNER_MEMORY": plan.sizes.runner,
        "DEPLOY_RUNNER_MEMORY": plan.sizes.deploy_runner,
        "FORGE_REQUIRE_SIGNIN": "true" if plan.forge_require_signin else "false",
    }
    host.write(env_path, set_env_lines(current, values), user.name, 0o600)
    host.write(user.home / ".config/systemd/user/ragbaz-forge.service",
               forge_unit(forge, compose), user.name, 0o644)
    user.systemctl("daemon-reload")
    # The first start pulls images and builds the runner on akka.
    user.systemctl("enable", "--now", "ragbaz-forge.service")


def install_rebekah(host: Host, plan: Plan) -> None:
    user = User(host, plan.user("rebekah"))
    host.say(f"{user.name}: Rebekah")
    user.create()
    src = user.sparse_clone(REPOS["rebekah"], "src/rebekah", ["deploy", "tools"])
    bin_dir = user.home / "bin"
    units = user.home / ".config/systemd/user"
    config = user.home / ".config/rebekah"
    user.run("mkdir", "-p", str(bin_dir), str(units), str(config))
    for name in ("rebekah-run", "rebekah-ab"):
        user.run("install", "-m", "0755", str(src / "deploy/podman" / name), str(bin_dir / name))
    user.run("install", "-m", "0644", str(src / "deploy/podman/rebekah.service"),
             str(units / "rebekah.service"))
    workspace = user.home / "workspace"
    host.write(config / "rebekah.env", (
        "REBEKAH_NAME=rebekah\n"
        f"REBEKAH_IMAGE={plan.rebekah_image}\n"
        f"REBEKAH_WORKSPACE={workspace}\n"
        f"REBEKAH_MEMORY={plan.sizes.rebekah}\n"
    ), user.name, 0o600, keep=True)
    if host.dry_run or not (workspace / ".git").exists():
        user.run("git", "init", "-q", str(workspace))
        user.run("git", "-C", str(workspace), "-c", f"user.name={user.name}",
                 "-c", f"user.email={user.name}@localhost",
                 "commit", "-q", "--allow-empty", "-m", "init")
    user.run("chmod", "-R", "go-rwx", str(workspace))
    acl = ",".join(f"u:{uid}:rwX" for uid in REBEKAH_WORKSPACE_UIDS) + ",m::rwX"
    user.run("podman", "unshare", "setfacl", "-R", "-m", acl, str(workspace))
    user.run("podman", "unshare", "setfacl", "-R", "-d", "-m", acl, str(workspace))
    user.run("podman", "pull", "-q", plan.rebekah_image, quiet=True)
    user.systemctl("daemon-reload")
    user.systemctl("enable", "--now", "rebekah.service")


def report(host: Host, plan: Plan) -> None:
    host.say("status")
    for component in plan.components:
        user = User(host, plan.user(component))
        print(f"-- {user.name}")
        user.run("systemctl", "--user", "--no-pager", "--plain", "list-units",
                 "--type=service,socket", "--state=active,activating,failed", check=False)
    if "forge" in plan.components:
        print(f"\nOpenBao is sealed and uninitialised. As {plan.user('forge')}:\n"
              "  cd ~/artifacts/Forge && scripts/openbao-init.sh && scripts/openbao-unseal.sh")
    if "rbq" in plan.components:
        print(f"Dash pairing: set RBQ_DASH in ~{plan.user('rbq')}/.config/rbq/dash.env, then\n"
              "  systemctl --user enable --now rbq-dash-pair.timer   (as that user)")


# --------------------------------------------------------------------------


def preflight(host: Host) -> None:
    if host.dry_run:
        return
    if os.geteuid() != 0:
        raise InstallError("run as root (sudo), or pass --dry-run")
    comm = Path("/proc/1/comm").read_text().strip() if Path("/proc/1/comm").exists() else ""
    if comm != "systemd":
        raise InstallError(f"systemd must be PID 1 (found {comm or 'unknown'}); "
                           "on WSL set [boot] systemd=true in /etc/wsl.conf")
    if not Path("/sys/fs/cgroup/cgroup.controllers").exists():
        print("   warning: cgroup v2 is not mounted; Podman memory limits will not apply",
              file=sys.stderr)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--components", default=",".join(COMPONENTS),
                        help="comma-separated subset of: " + ", ".join(COMPONENTS))
    parser.add_argument("--suffix", default=default_suffix(socket.gethostname()),
                        help="user name suffix (default: short host name)")
    parser.add_argument("--rbq-source", default=",".join(DEFAULT_RBQ_SOURCES),
                        help="where rbq comes from, tried in order: comma-separated "
                             "subset of " + ", ".join(RBQ_SOURCES) + " (default: binaries)")
    parser.add_argument("--binaries-config", type=Path,
                        help="rbq config naming the private R2 restic repository of the "
                             "binaries layer connected to Dash (source: binaries)")
    parser.add_argument("--binaries-env", type=Path,
                        help="KEY=VALUE file with that repository's R2 credentials, "
                             "e.g. AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY")
    parser.add_argument("--rbq-version", help="rbq version to fetch or install (default: newest)")
    parser.add_argument("--rbq-ref", default="main", help="rebsync branch or tag to build")
    parser.add_argument("--rbq-bin", type=Path,
                        help="built rbq binary (source: path; also used to read the binaries store)")
    parser.add_argument("--rebekah-image", default=REBEKAH_IMAGE)
    parser.add_argument("--akka-image", default=AKKA_IMAGE)
    parser.add_argument("--runner-memory")
    parser.add_argument("--deploy-runner-memory")
    parser.add_argument("--rebekah-memory")
    parser.add_argument("--forge-public", action="store_true",
                        help="allow browsing Forge without signing in")
    parser.add_argument("--skip-packages", action="store_true",
                        help="do not use the package manager (unsupported distributions)")
    parser.add_argument("--dry-run", action="store_true", help="print, change nothing")
    args = parser.parse_args(argv)

    try:
        rbq_sources = parse_sources(args.rbq_source)
    except ValueError as error:
        parser.error(str(error))
    if args.rbq_bin and "path" not in rbq_sources and args.rbq_source == ",".join(DEFAULT_RBQ_SOURCES):
        rbq_sources = ["path"]  # an explicit binary with the default source means: use it
    components = [c.strip() for c in args.components.split(",") if c.strip()]
    unknown = sorted(set(components) - set(COMPONENTS))
    if unknown:
        parser.error(f"unknown components: {', '.join(unknown)}")

    meminfo = Path("/proc/meminfo").read_text() if Path("/proc/meminfo").exists() else ""
    sizes = sizes_for(mem_total_bytes(meminfo))
    sizes.runner = args.runner_memory or sizes.runner
    sizes.deploy_runner = args.deploy_runner_memory or sizes.deploy_runner
    sizes.rebekah = args.rebekah_memory or sizes.rebekah

    plan = Plan(
        suffix=args.suffix, components=components, rbq_bin=args.rbq_bin, sizes=sizes,
        rebekah_image=args.rebekah_image, akka_image=args.akka_image,
        rbq_sources=rbq_sources, rbq_ref=args.rbq_ref, rbq_version=args.rbq_version,
        binaries_config=args.binaries_config, binaries_env=args.binaries_env,
        forge_require_signin=not args.forge_public,
    )
    host = Host(dry_run=args.dry_run)
    try:
        preflight(host)
        os_release = Path("/etc/os-release")
        family = detect_family(parse_os_release(os_release.read_text())) if os_release.exists() else None
        plan.family = family
        print(f"rbq sources: {', '.join(plan.rbq_sources)}")
        if "rbq" in components and not usable_sources(plan):
            raise InstallError(
                "none of the rbq sources can work here: binaries needs --binaries-config "
                "(the private R2 repository of the Dash-connected binaries layer), apt needs "
                "the Debian family, path needs --rbq-bin; or add build")
        print(f"users: {', '.join(plan.user(c) for c in components)}; memory: runner {sizes.runner}, "
              f"deploy runner {sizes.deploy_runner}, rebekah {sizes.rebekah}")
        if args.skip_packages:
            pass
        elif family is None:
            raise InstallError("unsupported distribution; install podman, passt or slirp4netns, "
                               "uidmap/shadow, acl, git, openssl, curl and docker-compose v2 "
                               "yourself, then rerun with --skip-packages")
        else:
            install_packages(host, family)
        steps = {"rbq": install_rbq, "forge": install_forge, "rebekah": install_rebekah}
        for component in COMPONENTS:
            if component in components:
                steps[component](host, plan)
        report(host, plan)
    except InstallError as error:
        print(f"install.py: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
