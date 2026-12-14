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

Afterwards, and to continue after an interruption or a crash:

    sudo python3 Installer/install.py status
    sudo python3 Installer/install.py resume
    sudo python3 Installer/install.py openbao init|handoff|unseal|status
    sudo python3 Installer/install.py dash pair|status|cancel
"""

from __future__ import annotations

import argparse
import fcntl
import getpass
import hashlib
import json
import os
import pwd
import shlex
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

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
            "jq", "podman-docker",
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
            "jq", "podman-docker",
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
            "jq", "podman-docker",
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
            "jq", "podman-docker",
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
    """Memory limits for one host. Limits are ceilings, not reservations: the
    Go services also get GOMEMLIMIT so their collectors return memory early."""
    runner: str
    deploy_runner: str
    rebekah: str
    runner_capacity: int
    forgejo: str = "1g"
    zot: str = "512m"
    rustfs: str = "768m"
    openbao: str = "512m"
    deploy_runner_enabled: bool = True
    ollama_context: int = 4096
    footprint: str = "standard"


def sizes_for(mem_bytes: int, footprint: Optional[str] = None) -> Sizes:
    """The footprint for this host's memory, unless one is named."""
    gib = mem_bytes / 2**30
    footprint = footprint or ("small" if gib < 6 else "standard" if gib < 16 else "large")
    if footprint == "small":
        # No deploy runner: deploys are rare, and each runner costs memory idle.
        return Sizes("1536m", "768m", "1536m", 1, forgejo="512m", zot="256m",
                     rustfs="384m", openbao="256m", deploy_runner_enabled=False,
                     ollama_context=2048, footprint="small")
    if footprint == "standard":
        return Sizes("4g", "2g", "6g", 1)
    if footprint == "large":
        return Sizes("12g", "8g", "16g", 2, forgejo="2g", zot="1g", rustfs="2g",
                     openbao="1g", ollama_context=8192, footprint="large")
    raise ValueError(f"unknown footprint: {footprint}")


def size_bytes(text: str) -> int:
    """Compose-style sizes: 512m, 1.5g, 1536m, 4096k, 1073741824."""
    text = text.strip().lower().rstrip("b")
    units = {"k": 2**10, "m": 2**20, "g": 2**30}
    if text and text[-1] in units:
        return int(float(text[:-1]) * units[text[-1]])
    return int(text)


def go_memlimit(limit: str) -> str:
    """GOMEMLIMIT at 80% of a container limit, leaving room for non-heap memory."""
    return f"{size_bytes(limit) * 8 // 10 // 2**20}MiB"


FORGE_OVERRIDE = "compose.host.yaml"


def forge_override(sizes: Sizes) -> str:
    """A Compose override for this host: memory ceilings, Go memory targets,
    lighter Forgejo indexing, and the deploy runner off on small hosts."""
    def service(name: str, limit: str, go: bool, extra_env: Sequence[str] = ()) -> List[str]:
        lines = [f"  {name}:", f"    mem_limit: {limit}"]
        env = ([f"GOMEMLIMIT: {go_memlimit(limit)}"] if go else []) + list(extra_env)
        if env:
            lines.append("    environment:")
            lines += [f"      {item}" for item in env]
        return lines

    lines = [
        "# Written by Installer/install.py for this host; rerun it to change.",
        f"# Footprint: {sizes.footprint}. Compose reads it through COMPOSE_FILE in .env.",
        "services:",
    ]
    lines += service("forgejo", sizes.forgejo, True, [
        # The database indexer instead of bleve keeps issue search out of memory.
        'FORGEJO__indexer__ISSUE_INDEXER_TYPE: "db"',
        'FORGEJO__indexer__REPO_INDEXER_ENABLED: "false"',
        'FORGEJO__cache__ADAPTER: "memory"',
        'FORGEJO__cache__ITEM_TTL: "10m"',
    ])
    lines += service("zot", sizes.zot, True)
    lines += service("rustfs", sizes.rustfs, False)
    lines += service("openbao", sizes.openbao, True)
    lines += ["  runner:", f"    mem_limit: {sizes.runner}"]
    lines += ["  deploy-runner:", f"    mem_limit: {sizes.deploy_runner}"]
    if not sizes.deploy_runner_enabled:
        # Only started with --profile deploy (or COMPOSE_PROFILES=deploy).
        lines += ['    profiles: ["deploy"]', "  deploy-runner-register:", '    profiles: ["deploy"]']
    return "\n".join(lines) + "\n"


def ollama_env(sizes: Sizes) -> str:
    """Container settings that keep Ollama to one small loaded model."""
    return (
        "# Written by Installer/install.py: keep Ollama's memory small.\n"
        "OLLAMA_MAX_LOADED_MODELS=1\n"
        "OLLAMA_NUM_PARALLEL=1\n"
        "OLLAMA_KEEP_ALIVE=2m\n"
        f"OLLAMA_CONTEXT_LENGTH={sizes.ollama_context}\n"
        "OLLAMA_FLASH_ATTENTION=1\n"
        "OLLAMA_KV_CACHE_TYPE=q8_0\n"
    )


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
Environment=PODMAN_COMPOSE_WARNING_LOGS=false
# COMPOSE_FILE in .env adds the host override (memory limits, footprint).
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
# Journal: resume after an interruption, a crash or a failed step


STATE_DIR = Path(os.environ.get("RAGBAZ_INSTALLER_STATE", "/var/lib/ragbaz-installer"))


class Interrupted(InstallError):
    pass


def _raise_interrupted(signum, _frame):
    raise Interrupted(f"stopped by signal {signal.Signals(signum).name}")


class Journal:
    """Which steps finished, kept in STATE_DIR/state.json (root-only).

    Each step is marked "running" before it starts and "done" after, with
    atomic writes. A step left "running" (crash, power loss, kill -9) or
    "failed"/"interrupted" runs again on resume; every step is safe to repeat.
    Only one installer runs at a time (an flock on STATE_DIR/lock). No secret
    is ever written here.
    """

    def __init__(self, directory: Path = STATE_DIR, dry_run: bool = False):
        self.directory = directory
        self.dry_run = dry_run
        self.path = directory / "state.json"
        self.state: Dict = {"version": 1, "argv": [], "steps": {}, "notes": {}}
        self._lock = None
        if self.path.exists():
            try:
                self.state.update(json.loads(self.path.read_text()))
            except (OSError, ValueError):
                # A torn or corrupt journal is kept aside, never trusted.
                if not dry_run:
                    os.replace(self.path, self.path.with_suffix(f".corrupt.{int(time.time())}"))

    def lock(self) -> None:
        if self.dry_run:
            return
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        handle = open(self.directory / "lock", "a")
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            handle.close()
            raise InstallError(f"another installer is running (lock: {self.directory / 'lock'})")
        self._lock = handle

    def save(self) -> None:
        if self.dry_run:
            return
        self.directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        temporary = self.path.with_name(f".state.{os.getpid()}.json")
        fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as handle:
            json.dump(self.state, handle, indent=2, sort_keys=True)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, self.path)

    def status(self, name: str) -> Optional[str]:
        return self.state["steps"].get(name, {}).get("status")

    def mark(self, name: str, status: str, detail: str = "") -> None:
        entry = {"status": status, "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        if detail:
            entry["detail"] = detail[:500]
        self.state["steps"][name] = entry
        self.save()

    def note(self, key: str, value) -> None:
        self.state["notes"][key] = value
        self.save()

    def run(self, name: str, action: Callable[[], None], resume: bool) -> None:
        if resume and self.status(name) == "done":
            print(f"   [done] {name}")
            return
        print(f"   [step] {name}")
        self.mark(name, "running")
        try:
            action()
        except Interrupted as error:
            self.mark(name, "interrupted", str(error))
            raise
        except KeyboardInterrupt:
            self.mark(name, "interrupted", "Ctrl-C")
            raise Interrupted("cancelled (Ctrl-C)")
        except InstallError as error:
            self.mark(name, "failed", str(error))
            raise
        except Exception as error:  # a bug or an OS error: still resumable
            self.mark(name, "failed", f"{type(error).__name__}: {error}")
            raise InstallError(f"{name}: {type(error).__name__}: {error}") from error
        self.mark(name, "done")

    def unfinished(self) -> List[str]:
        return [name for name, entry in self.state["steps"].items()
                if entry.get("status") != "done"]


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
    wait_minutes: int = 90

    def user(self, component: str) -> str:
        return f"{component}-{self.suffix}"


Step = Tuple[str, Callable[[], None]]


def install_packages(host: Host, family: Family) -> None:
    if family.refresh:
        host.run(family.refresh)
    compose = next((p for p in family.compose if host.ok([*family.query, p])), None)
    if compose is None:
        print(f"   warning: none of {', '.join(family.compose)} is available; "
              "Forge needs Docker Compose v2 or podman-compose", file=sys.stderr)
    available = [p for p in family.packages if host.ok([*family.query, p])]
    missing = sorted(set(family.packages) - set(available))
    if missing:
        print(f"   warning: not in this distribution's repositories: {', '.join(missing)}",
              file=sys.stderr)
    host.run([*family.install, *available, *([compose] if compose else [])])
    # podman-docker's `docker` prints a notice on every call; Forge's scripts
    # call `docker compose`, so keep their output readable.
    host.write(Path("/etc/containers/nodocker"), "", None, 0o644)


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
    host.run(["curl", "-fsSL", "--retry", "3", "-o", str(keyring),
              f"{APT_URL}/ragbaz-archive-keyring.gpg"])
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
        user.run("sh", "-c", "curl --proto '=https' --tlsv1.2 -sSf --retry 3 https://sh.rustup.rs"
                 " | sh -s -- -y -q --profile minimal --no-modify-path")
    checkout = user.home / "src/rebsync-build"
    if host.dry_run or not (checkout / ".git").exists():
        # A clone cut short leaves a directory without .git: start it again.
        user.run("rm", "-rf", str(checkout))
        user.run("git", "clone", "-q", "--depth", "1", "--branch", plan.rbq_ref,
                 REPOS["rebsync"], str(checkout))
    else:
        user.run("git", "-C", str(checkout), "fetch", "-q", "--depth", "1", "origin", plan.rbq_ref)
        user.run("git", "-C", str(checkout), "checkout", "-q", "--detach", "FETCH_HEAD")
    path = f"PATH={cargo_home}/bin:/usr/local/bin:/usr/bin:/bin"
    # One job on a small host: a parallel release build can use several GiB.
    jobs = "1" if plan.sizes.footprint == "small" else str(os.cpu_count() or 2)
    # Cargo keeps finished units, so an interrupted build continues where it stopped.
    user.run("env", path, "nice", "cargo", "build", "--release", "--locked", "-j", jobs,
             "-p", "rebsync-cli", cwd=checkout)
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
    # root's or a service user's rbq home; a later run reuses them.
    home = CACHE / "rbq-home"
    fetched = CACHE / f"rbq.fetched.{os.getpid()}"
    host.run(["mkdir", "-p", "-m", "0700", str(home)])
    for stale in CACHE.glob("rbq.fetched.*") if not host.dry_run else ():
        stale.unlink()  # left by an earlier run that stopped part-way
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
        except Interrupted:
            raise
        except InstallError as error:
            failures.append(f"{source}: {error}")
            print(f"   {source} did not work: {error}", file=sys.stderr)
            continue
        host.run([str(path), "--version"], check=False, quiet=True)
        print(f"   rbq installed from {source}: {path}")
        return path
    raise InstallError("no rbq source worked:\n  " + "\n  ".join(failures) +
                       "\n  (try --rbq-source binaries,apt,build)")


def installed_rbq() -> Path:
    for candidate in (RBQ_TARGET, Path("/usr/bin/rbq")):
        if os.access(candidate, os.X_OK):
            return candidate
    return RBQ_TARGET


def rbq_steps(host: Host, plan: Plan) -> List[Step]:
    user = User(host, plan.user("rbq"))
    home = lambda: user.home  # noqa: E731 (resolved once the user exists)

    def binary() -> None:
        provide_rbq(host, plan, user)

    def units() -> None:
        target = installed_rbq()
        src = user.sparse_clone(REPOS["rebsync"], "src/rebsync", ["examples/systemd"])
        unit_dir = home() / ".config/systemd/user"
        user.run("mkdir", "-p", str(unit_dir), str(home() / ".config/rbq"), str(home() / ".local/bin"))
        user.run("ln", "-sfn", str(target), str(home() / ".local/bin/rbq"))
        for name in ("rbq-peer.service", "rbq-dash-pair.service", "rbq-dash-pair.timer"):
            user.run("install", "-m", "0644", str(src / "examples/systemd" / name), str(unit_dir / name))
        dash_env = home() / ".config/rbq/dash.env"
        current = dash_env.read_text() if dash_env.exists() else ""
        defaults = {"RBQ_DASH": DEFAULT_DASH, "RBQ_DASH_LABEL": f"{user.name}@{socket.gethostname()}",
                    "RBQ_CREDENTIAL_SEAL": "none"}
        if not current:
            host.write(dash_env, dash_env_text(defaults), user.name, 0o600)
        user.systemctl("daemon-reload")

    def start() -> None:
        user.systemctl("enable", "--now", "rbq-peer.service")

    return [
        (f"{user.name}:user", user.create),
        (f"{user.name}:binary", binary),
        (f"{user.name}:units", units),
        (f"{user.name}:start", start),
    ]


def forge_dir(host: Host, plan: Plan) -> Path:
    return User(host, plan.user("forge")).home / "artifacts/Forge"


def forge_steps(host: Host, plan: Plan) -> List[Step]:
    user = User(host, plan.user("forge"))

    def checkout() -> None:
        user.systemctl("enable", "--now", "podman.socket")
        user.sparse_clone(REPOS["artifacts"], "artifacts", ["Forge"])

    def secrets() -> None:
        forge = forge_dir(host, plan)
        user.run("env", "FORGE_ENGINE=podman", "scripts/setup.sh", cwd=forge)
        # The runner's env_file list includes it even with no mirror read token.
        user.run("sh", "-c", "umask 077 && touch secrets/runner-read.env", cwd=forge)

    def config() -> None:
        forge = forge_dir(host, plan)
        compose = find_compose() if not host.dry_run else ["/usr/bin/docker-compose"]
        if compose is None:
            raise InstallError("no Docker Compose v2 or podman-compose found after installing packages")
        host.write(forge / FORGE_OVERRIDE, forge_override(plan.sizes), user.name, 0o644)
        env_path = forge / ".env"
        current = env_path.read_text() if env_path.exists() else ""
        values = {
            "COMPOSE_FILE": f"compose.yaml:{FORGE_OVERRIDE}",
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

    def start() -> None:
        user.systemctl("enable", "ragbaz-forge.service")
        # Started without blocking: the first start pulls images and builds
        # the runner. It goes on in systemd if this installer is interrupted;
        # a resume only waits again.
        user.systemctl("start", "--no-block", "ragbaz-forge.service")
        wait_active(host, user, "ragbaz-forge.service", plan.wait_minutes)

    return [
        (f"{user.name}:user", user.create),
        (f"{user.name}:checkout", checkout),
        (f"{user.name}:secrets", secrets),
        (f"{user.name}:config", config),
        (f"{user.name}:start", start),
    ]


def wait_active(host: Host, user: "User", unit: str, minutes: int) -> None:
    if host.dry_run:
        print(f"   (wait for {unit} to become active, up to {minutes} min)")
        return
    deadline = time.monotonic() + minutes * 60
    last_report = 0.0
    while True:
        state = user.run("systemctl", "--user", "is-active", unit, check=False,
                         quiet=True).stdout.strip()
        if state == "active":
            print(f"   {unit}: active")
            return
        if state in ("failed", "inactive"):
            raise InstallError(f"{unit} is {state}; see: journalctl --user -u {unit} "
                               f"(as {user.name}), then resume")
        now = time.monotonic()
        if now > deadline:
            raise InstallError(f"{unit} still {state} after {minutes} min; it keeps starting "
                               "in the background, resume to wait again")
        if now - last_report > 60:
            last_report = now
            running = user.run("podman", "ps", "--format", "{{.Names}}", check=False,
                               quiet=True).stdout.split()
            print(f"   {unit}: {state}; containers up: {', '.join(running) or 'none yet'}",
                  flush=True)
        time.sleep(5)


def rebekah_steps(host: Host, plan: Plan) -> List[Step]:
    user = User(host, plan.user("rebekah"))

    def files() -> None:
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
        env_path = config / "rebekah.env"
        current = env_path.read_text() if env_path.exists() else ""
        host.write(env_path, set_env_lines(current, {
            "REBEKAH_NAME": "rebekah",
            "REBEKAH_IMAGE": plan.rebekah_image,
            "REBEKAH_WORKSPACE": str(workspace),
            "REBEKAH_MEMORY": plan.sizes.rebekah,
        }), user.name, 0o600)
        container_env = config / "container.env"
        current = container_env.read_text() if container_env.exists() else ""
        ollama = parse_env_file(ollama_env(plan.sizes))
        host.write(container_env, set_env_lines(current, ollama), user.name, 0o600)

    def workspace() -> None:
        path = user.home / "workspace"
        if host.dry_run or not (path / ".git").exists():
            user.run("git", "init", "-q", str(path))
        if host.dry_run or not user.run("git", "-C", str(path), "rev-parse", "--verify", "HEAD",
                                        check=False, quiet=True).returncode == 0:
            user.run("git", "-C", str(path), "-c", f"user.name={user.name}",
                     "-c", f"user.email={user.name}@localhost",
                     "commit", "-q", "--allow-empty", "-m", "init")
        user.run("chmod", "-R", "go-rwx", str(path))
        acl = ",".join(f"u:{uid}:rwX" for uid in REBEKAH_WORKSPACE_UIDS) + ",m::rwX"
        user.run("podman", "unshare", "setfacl", "-R", "-m", acl, str(path))
        user.run("podman", "unshare", "setfacl", "-R", "-d", "-m", acl, str(path))

    def image() -> None:
        # Podman keeps layers it already has, so a cut-off pull continues.
        for attempt in range(3):
            result = user.run("podman", "pull", "-q", plan.rebekah_image, check=False, quiet=True)
            if result.returncode == 0:
                return
            print(f"   pull failed (attempt {attempt + 1} of 3); retrying", file=sys.stderr)
            time.sleep(10 * (attempt + 1))
        raise InstallError(f"could not pull {plan.rebekah_image}")

    def start() -> None:
        user.systemctl("daemon-reload")
        user.systemctl("enable", "--now", "rebekah.service")

    return [
        (f"{user.name}:user", user.create),
        (f"{user.name}:files", files),
        (f"{user.name}:workspace", workspace),
        (f"{user.name}:image", image),
        (f"{user.name}:start", start),
    ]


# --------------------------------------------------------------------------
# OpenBao: status, init, unseal and handing the keys off the host


SHARE_PLACES = (
    "your password manager (for example Proton Pass)",
    "paper, kept offline",
    "a second place or a second person you trust",
)


def openbao_api(host: Host, plan: Plan) -> str:
    env_path = forge_dir(host, plan) / ".env"
    values = parse_env_file(env_path.read_text()) if env_path.exists() else {}
    return f"http://127.0.0.1:{values.get('OPENBAO_PORT', '8200')}/v1"


def http_json(method: str, url: str, body: Optional[Dict] = None,
              token: Optional[str] = None, timeout: float = 30) -> Dict:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(url, data=data, method=method)
    request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("X-Vault-Token", token)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            text = response.read().decode()
    except urllib.error.HTTPError as error:
        raise InstallError(f"OpenBao answered {error.code} for {method} {url.rsplit('/v1', 1)[-1]}")
    except (urllib.error.URLError, OSError) as error:
        raise InstallError(f"OpenBao is not reachable ({error}); is ragbaz-forge.service up?")
    return json.loads(text) if text.strip() else {}


def seal_status(host: Host, plan: Plan) -> Dict:
    return http_json("GET", openbao_api(host, plan) + "/sys/seal-status")


def init_file(host: Host, plan: Plan) -> Path:
    return forge_dir(host, plan) / "secrets/openbao-init.json"


def openbao_status(host: Host, plan: Plan, journal: Journal) -> None:
    if host.dry_run:
        print("openbao: (status is read from its API on a real run)")
        return
    try:
        status = seal_status(host, plan)
    except InstallError as error:
        print(f"openbao: {error}")
        return
    if not status.get("initialized"):
        print("openbao: not initialised. Next: install.py openbao init")
        return
    if status.get("sealed"):
        print(f"openbao: sealed ({status.get('progress', 0)} of {status.get('t', 2)} shares "
              "entered). Next: install.py openbao unseal")
    else:
        print("openbao: unsealed")
    handoff = journal.state["notes"].get("openbao_handoff", {})
    if init_file(host, plan).exists():
        stored = len(handoff.get("shares_stored", []))
        print(f"openbao: the unseal shares and root token are still on this host "
              f"({stored} of 3 shares confirmed stored elsewhere). Next: install.py openbao handoff")
    elif handoff.get("file_deleted"):
        print("openbao: the shares live off this host; unsealing asks for two of them")


def openbao_init(host: Host, plan: Plan, journal: Journal) -> None:
    user = User(host, plan.user("forge"))
    forge = forge_dir(host, plan)
    wait_active(host, user, "ragbaz-forge.service", plan.wait_minutes)
    # The script is idempotent: it initialises once, then (re)configures.
    journal.run("openbao:init", lambda: user.run("scripts/openbao-init.sh", cwd=forge), resume=False)
    print("\nOpenBao is initialised and unsealed. Its three unseal shares and root token are in\n"
          f"  {init_file(host, plan)}\n"
          "which protects nothing while it sits next to the data. Next:\n"
          "  install.py openbao handoff     (in a terminal of its own; it shows secrets)")


def openbao_unseal(host: Host, plan: Plan, journal: Journal) -> None:
    api = openbao_api(host, plan)
    status = seal_status(host, plan)
    if not status.get("initialized"):
        raise InstallError("OpenBao is not initialised: install.py openbao init")
    if not status.get("sealed"):
        print("openbao: already unsealed")
        return
    path = init_file(host, plan)
    if path.exists():
        keys = json.loads(path.read_text())["keys_base64"]
        for key in keys:
            status = http_json("PUT", api + "/sys/unseal", {"key": key})
            if not status.get("sealed"):
                break
    else:
        require_tty("unseal")
        # OpenBao remembers shares already entered, so an interrupted unseal
        # continues: only the missing ones are asked for.
        while status.get("sealed"):
            needed = status.get("t", 2) - status.get("progress", 0)
            share = getpass.getpass(f"unseal share ({needed} more needed; input hidden): ").strip()
            if not share:
                raise InstallError("no share entered; OpenBao keeps the ones already given")
            status = http_json("PUT", api + "/sys/unseal", {"key": share})
    if status.get("sealed"):
        raise InstallError("OpenBao is still sealed")
    journal.note("openbao_last_unsealed", time.strftime("%Y-%m-%dT%H:%M:%S%z"))
    print("openbao: unsealed")


def require_tty(what: str) -> None:
    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise InstallError(f"{what} needs an interactive terminal. Run it in a terminal of its own "
                           "(not through a tool or log that records output): secrets are shown "
                           "or typed there")


def clear_screen() -> None:
    sys.stdout.write("\033[2J\033[3J\033[H")
    sys.stdout.flush()


def share_digest(share: str) -> str:
    return hashlib.sha256(share.strip().encode()).hexdigest()


def matching_shares(typed: Sequence[str], keys: Sequence[str]) -> int:
    """How many distinct stored shares the typed ones match exactly."""
    wanted = {share_digest(key): index for index, key in enumerate(keys)}
    return len({wanted[d] for d in (share_digest(t) for t in typed) if d in wanted})


def openbao_handoff(host: Host, plan: Plan, journal: Journal) -> None:
    """Move the unseal shares and root token off the host, one confirmed step
    at a time. Progress (never a secret) is journaled, so it can stop anywhere
    and continue later."""
    path = init_file(host, plan)
    notes = journal.state["notes"].setdefault("openbao_handoff", {})
    if not path.exists():
        print("openbao: no init file on this host; nothing to hand off")
        return
    require_tty("handoff")
    init = json.loads(path.read_text())
    keys = init["keys_base64"]
    stored = notes.setdefault("shares_stored", [])

    print("Each unseal share goes to a different place. Two of the three open OpenBao.\n"
          "Stop at any point (Ctrl-C); the next run continues with what is left.\n")
    for index, key in enumerate(keys):
        if index in stored:
            print(f"share {index + 1}: already stored ({SHARE_PLACES[index]})")
            continue
        input(f"Press Enter to show share {index + 1} of 3, for {SHARE_PLACES[index]}... ")
        print(f"\n    share {index + 1}:  {key}\n")
        answer = input("Store it there, then type 'stored' (anything else stops): ").strip()
        clear_screen()
        if answer != "stored":
            raise InstallError(f"stopped before share {index + 1} was stored; run handoff again")
        stored.append(index)
        journal.save()

    if not notes.get("root_token_stored"):
        input("Press Enter to show the root token, for your password manager... ")
        print(f"\n    root token:  {init['root_token']}\n")
        answer = input("Store it, then type 'stored' (anything else stops): ").strip()
        clear_screen()
        if answer != "stored":
            raise InstallError("stopped before the root token was stored; run handoff again")
        notes["root_token_stored"] = True
        journal.save()

    if not notes.get("verified"):
        print("Check: type two of the shares back from where you stored them (input hidden).")
        typed = [getpass.getpass(f"share from storage, {n} of 2: ") for n in (1, 2)]
        if matching_shares(typed, keys) < 2:
            raise InstallError("those are not two different stored shares; nothing was deleted. "
                               "Check your copies and run handoff again")
        notes["verified"] = True
        journal.save()
        print("Both match.")

    if not notes.get("root_token_revoked"):
        answer = input("Revoke the root token now? You can make a new one from the shares later "
                       "(bao operator generate-root). [Y/n] ").strip().lower()
        if answer in ("", "y", "yes"):
            api = openbao_api(host, plan)
            try:
                http_json("POST", api + "/auth/token/revoke-self", {}, token=init["root_token"])
            except InstallError as error:
                if "403" not in str(error):  # 403: already revoked by an earlier run
                    raise
            notes["root_token_revoked"] = True
            journal.save()
            print("Root token revoked.")

    # Overwrite, then remove, so no readable copy stays behind on this host.
    size = path.stat().st_size
    with open(path, "r+b") as handle:
        handle.write(os.urandom(size))
        handle.flush()
        os.fsync(handle.fileno())
    path.unlink()
    notes["file_deleted"] = True
    journal.save()
    print(f"Deleted {path}. After a restart, unseal with: install.py openbao unseal")


# --------------------------------------------------------------------------
# Dash pairing for rbq


DEFAULT_DASH = "https://dash.ragbaz.cc"


def dash_env_text(values: Dict[str, str]) -> str:
    return ("# Settings for rbq-dash-pair.service (written by Installer/install.py).\n"
            "# none: owner-only files, not encrypted at rest (no desktop keyring here).\n"
            + set_env_lines("", values))


def rbq_dash(user: "User", *args: str, check: bool = True) -> subprocess.CompletedProcess:
    store = user.home / ".config/rbq/credentials"
    env_path = user.home / ".config/rbq/dash.env"
    values = parse_env_file(env_path.read_text()) if env_path.exists() else {}
    env = [f"RBQ_CREDENTIAL_STORE={store}"] + [f"{k}={v}" for k, v in values.items()]
    return user.run("env", *env, str(user.home / ".local/bin/rbq"), "dash", *args, check=check)


def dash_pair(host: Host, plan: Plan, journal: Journal, dash: Optional[str],
              label: Optional[str], timeout: int) -> None:
    user = User(host, plan.user("rbq"))
    env_path = user.home / ".config/rbq/dash.env"
    current = env_path.read_text() if env_path.exists() else ""
    values = parse_env_file(current)
    values.setdefault("RBQ_CREDENTIAL_SEAL", "none")
    values["RBQ_DASH"] = dash or values.get("RBQ_DASH") or DEFAULT_DASH
    values["RBQ_DASH_LABEL"] = label or values.get("RBQ_DASH_LABEL") or \
        f"{user.name}@{socket.gethostname()}"
    host.write(env_path, set_env_lines(current, values), user.name, 0o600)
    user.run("mkdir", "-p", "-m", "0700", str(user.home / ".config/rbq/credentials"))
    print(f"Pairing {values['RBQ_DASH_LABEL']} with {values['RBQ_DASH']}.\n"
          "rbq prints a matching code and an approval link. Open the link, check that Dash shows\n"
          "the same code, and approve with your passkey. Ctrl-C is safe: the pending pairing\n"
          "is kept, and running this again continues it.\n")
    journal.note("dash", {"dash": values["RBQ_DASH"], "label": values["RBQ_DASH_LABEL"],
                          "state": "awaiting approval", "at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    try:
        result = rbq_dash(user, "ensure", "--timeout", str(timeout), check=False)
    except KeyboardInterrupt:
        raise Interrupted("cancelled; the pairing is still pending: run `install.py dash pair` again")
    # The timer keeps the device paired, and finishes a pairing approved later.
    user.systemctl("enable", "--now", "rbq-dash-pair.timer")
    if result.returncode == 0:
        journal.note("dash", {**journal.state["notes"]["dash"], "state": "paired"})
        print("Paired. rbq-dash-pair.timer renews the credential before it expires.")
    elif result.returncode == 2:
        print("Still awaiting approval. Approve it in Dash, then run `install.py dash pair` again;\n"
              "rbq-dash-pair.timer also picks it up within a day.")
    else:
        raise InstallError(f"rbq dash ensure failed ({result.returncode}); see the output above. "
                           "`install.py dash status` shows what is pending")


def dash_status(host: Host, plan: Plan) -> None:
    user = User(host, plan.user("rbq"))
    print("pending pairings:")
    rbq_dash(user, "pending", check=False)
    print("credentials:")
    rbq_dash(user, "credentials", check=False)


def dash_cancel(host: Host, plan: Plan, pairing: Optional[str]) -> None:
    user = User(host, plan.user("rbq"))
    rbq_dash(user, "cancel", *([pairing] if pairing else []))


# --------------------------------------------------------------------------
# Status


def is_wsl() -> bool:
    try:
        return "microsoft" in Path("/proc/version").read_text().lower()
    except OSError:
        return False


def memory_report(host: Host, plan: Plan) -> None:
    meminfo = Path("/proc/meminfo").read_text() if Path("/proc/meminfo").exists() else ""
    fields = {line.split(":")[0]: int(line.split()[1]) for line in meminfo.splitlines()
              if len(line.split()) >= 2 and line.split()[1].isdigit()}
    total = fields.get("MemTotal", 0) // 1024
    available = fields.get("MemAvailable", 0) // 1024
    print(f"memory: {available} MiB available of {total} MiB "
          f"(footprint {plan.sizes.footprint})")
    for component in plan.components:
        user = User(host, plan.user(component))
        try:
            user.uid
        except KeyError:
            continue
        result = user.run("podman", "stats", "--no-stream", "--format",
                          "{{.Name}} {{.MemUsage}}", check=False, quiet=True)
        for line in (result.stdout or "").splitlines():
            print(f"   {user.name}: {line}")


def show_status(host: Host, plan: Plan, journal: Journal) -> None:
    unfinished = journal.unfinished()
    if journal.state["steps"]:
        print(f"install: {len(journal.state['steps']) - len(unfinished)} steps done"
              + (f"; unfinished: {', '.join(unfinished)}. Next: install.py resume" if unfinished else ""))
        for name in unfinished:
            entry = journal.state["steps"][name]
            print(f"   {name}: {entry['status']} at {entry['at']}"
                  + (f": {entry['detail']}" if entry.get("detail") else ""))
    else:
        print("install: not started")
    for component in plan.components:
        user = User(host, plan.user(component))
        try:
            user.uid
        except KeyError:
            print(f"-- {user.name}: not created")
            continue
        print(f"-- {user.name}")
        user.run("systemctl", "--user", "--no-pager", "--plain", "--no-legend", "list-units",
                 "--type=service,socket,timer", "--state=active,activating,failed",
                 "rbq*", "ragbaz*", "rebekah*", "podman*", check=False)
    if "forge" in plan.components:
        openbao_status(host, plan, journal)
    if "rbq" in plan.components:
        dash = journal.state["notes"].get("dash")
        print(f"dash: {dash['state']} ({dash['label']} at {dash['dash']})" if dash
              else "dash: not paired. Next: install.py dash pair")
    memory_report(host, plan)
    if is_wsl():
        print("WSL: memory the Linux side frees goes back to Windows only with\n"
              "  [experimental] autoMemoryReclaim=gradual in %UserProfile%\\.wslconfig;\n"
              "  [wsl2] memory=… and swap=… there raise or cap the VM's total.")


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


SUBCOMMANDS = ("install", "resume", "status", "openbao", "dash")


def add_plan_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--components", default=",".join(COMPONENTS),
                        help="comma-separated subset of: " + ", ".join(COMPONENTS))
    parser.add_argument("--suffix", default=default_suffix(socket.gethostname()),
                        help="user name suffix (default: short host name)")
    parser.add_argument("--footprint", choices=("small", "standard", "large"),
                        help="memory profile (default: from this host's memory)")
    parser.add_argument("--dry-run", action="store_true", help="print, change nothing")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    commands = parser.add_subparsers(dest="command")

    install = commands.add_parser("install", help="install or update (the default)")
    add_plan_options(install)
    install.add_argument("--rbq-source", default=",".join(DEFAULT_RBQ_SOURCES),
                         help="where rbq comes from, tried in order: comma-separated "
                              "subset of " + ", ".join(RBQ_SOURCES) + " (default: binaries)")
    install.add_argument("--binaries-config", type=Path,
                         help="rbq config naming the private R2 restic repository of the "
                              "binaries layer connected to Dash (source: binaries)")
    install.add_argument("--binaries-env", type=Path,
                         help="KEY=VALUE file with that repository's R2 credentials, "
                              "e.g. AWS_ACCESS_KEY_ID and AWS_SECRET_ACCESS_KEY")
    install.add_argument("--rbq-version", help="rbq version to fetch or install (default: newest)")
    install.add_argument("--rbq-ref", default="main", help="rebsync branch or tag to build")
    install.add_argument("--rbq-bin", type=Path,
                         help="built rbq binary (source: path; also used to read the binaries store)")
    install.add_argument("--rebekah-image", default=REBEKAH_IMAGE)
    install.add_argument("--akka-image", default=AKKA_IMAGE)
    install.add_argument("--runner-memory")
    install.add_argument("--deploy-runner-memory")
    install.add_argument("--rebekah-memory")
    install.add_argument("--deploy-runner", choices=("on", "off"),
                         help="run Forge's deploy runner (default: off on small hosts)")
    install.add_argument("--wait-minutes", type=int, default=90,
                         help="how long to wait for Forge's first start")
    install.add_argument("--forge-public", action="store_true",
                         help="allow browsing Forge without signing in")
    install.add_argument("--skip-packages", action="store_true",
                         help="do not use the package manager (unsupported distributions)")
    install.add_argument("--resume", action="store_true",
                         help="skip steps an earlier run finished")

    resume = commands.add_parser("resume", help="continue the last install where it stopped")
    resume.add_argument("--redo", action="append", default=[], metavar="STEP",
                        help="run this finished step again (repeatable; 'all' for every step)")
    resume.add_argument("--dry-run", action="store_true")

    status = commands.add_parser("status", help="progress, services, OpenBao, Dash and memory")
    add_plan_options(status)

    openbao = commands.add_parser("openbao", help="initialise, unseal, hand off keys")
    add_plan_options(openbao)
    openbao.add_argument("action", choices=("status", "init", "unseal", "handoff"))

    dash = commands.add_parser("dash", help="pair rbq with Dash")
    add_plan_options(dash)
    dash.add_argument("action", choices=("pair", "status", "cancel"))
    dash.add_argument("--dash", help=f"Dash origin (default: {DEFAULT_DASH})")
    dash.add_argument("--label", help="how this device appears in Dash")
    dash.add_argument("--timeout", type=int, default=900,
                      help="seconds to wait for approval in this run")
    dash.add_argument("--pairing", help="pairing id to cancel (default: rbq decides)")
    return parser


def normalise_argv(argv: Sequence[str]) -> List[str]:
    """`install.py --flags` means `install.py install --flags`."""
    argv = list(argv)
    if not argv or (argv[0] not in SUBCOMMANDS and argv[0] not in ("-h", "--help")):
        argv.insert(0, "install")
    return argv


def plan_from(args: argparse.Namespace, parser: argparse.ArgumentParser) -> Plan:
    components = [c.strip() for c in args.components.split(",") if c.strip()]
    unknown = sorted(set(components) - set(COMPONENTS))
    if unknown:
        parser.error(f"unknown components: {', '.join(unknown)}")
    meminfo = Path("/proc/meminfo").read_text() if Path("/proc/meminfo").exists() else ""
    sizes = sizes_for(mem_total_bytes(meminfo), args.footprint)
    sizes.runner = getattr(args, "runner_memory", None) or sizes.runner
    sizes.deploy_runner = getattr(args, "deploy_runner_memory", None) or sizes.deploy_runner
    sizes.rebekah = getattr(args, "rebekah_memory", None) or sizes.rebekah
    if getattr(args, "deploy_runner", None):
        sizes.deploy_runner_enabled = args.deploy_runner == "on"
    plan = Plan(suffix=args.suffix, components=components, rbq_bin=None, sizes=sizes)
    if args.command == "install":
        try:
            rbq_sources = parse_sources(args.rbq_source)
        except ValueError as error:
            parser.error(str(error))
        if args.rbq_bin and args.rbq_source == ",".join(DEFAULT_RBQ_SOURCES):
            rbq_sources = ["path"]  # an explicit binary with the default source means: use it
        plan.rbq_bin = args.rbq_bin
        plan.rbq_sources = rbq_sources
        plan.rbq_ref = args.rbq_ref
        plan.rbq_version = args.rbq_version
        plan.binaries_config = args.binaries_config
        plan.binaries_env = args.binaries_env
        plan.rebekah_image = args.rebekah_image
        plan.akka_image = args.akka_image
        plan.forge_require_signin = not args.forge_public
        plan.wait_minutes = args.wait_minutes
    os_release = Path("/etc/os-release")
    plan.family = detect_family(parse_os_release(os_release.read_text())) if os_release.exists() else None
    return plan


def run_install(host: Host, plan: Plan, journal: Journal, args: argparse.Namespace,
                argv: Sequence[str]) -> None:
    print(f"rbq sources: {', '.join(plan.rbq_sources)}")
    if "rbq" in plan.components and not usable_sources(plan):
        raise InstallError(
            "none of the rbq sources can work here: binaries needs --binaries-config "
            "(the private R2 repository of the Dash-connected binaries layer), apt needs "
            "the Debian family, path needs --rbq-bin; or add build")
    s = plan.sizes
    print(f"users: {', '.join(plan.user(c) for c in plan.components)}; footprint {s.footprint}: "
          f"runner {s.runner}, deploy runner {s.deploy_runner if s.deploy_runner_enabled else 'off'}, "
          f"rebekah {s.rebekah}, forgejo {s.forgejo}, zot {s.zot}, rustfs {s.rustfs}, openbao {s.openbao}")
    if not args.resume:
        # A new install: remember how it was asked for, for `resume`.
        journal.state["argv"] = [a for a in argv if a not in ("--dry-run", "--resume")]
        journal.state["steps"] = {}
        journal.save()
    steps: List[Step] = []
    if not args.skip_packages:
        if plan.family is None:
            raise InstallError("unsupported distribution; install podman, passt or slirp4netns, "
                               "uidmap/shadow, acl, git, jq, openssl, curl and docker-compose v2 "
                               "yourself, then rerun with --skip-packages")
        steps.append(("packages", lambda: install_packages(host, plan.family)))
    makers = {"rbq": rbq_steps, "forge": forge_steps, "rebekah": rebekah_steps}
    for component in COMPONENTS:
        if component in plan.components:
            steps += makers[component](host, plan)
    host.say("steps" + (" (resuming)" if args.resume else ""))
    for name, action in steps:
        journal.run(name, action, resume=args.resume)
    host.say("done")
    show_status(host, plan, journal)
    print()
    if "forge" in plan.components:
        print("Next for OpenBao:  install.py openbao init, then install.py openbao handoff")
    if "rbq" in plan.components:
        print("Next for Dash:     install.py dash pair")


def main(argv: Optional[Sequence[str]] = None) -> int:
    argv = normalise_argv(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    args = parser.parse_args(argv)
    journal = Journal(STATE_DIR, dry_run=args.dry_run)

    if args.command == "resume":
        saved = journal.state.get("argv")
        if not saved:
            print("install.py: nothing to resume (no earlier install recorded in "
                  f"{journal.path})", file=sys.stderr)
            return 1
        redo = set(args.redo)
        if "all" in redo:
            journal.state["steps"] = {}
        for name in redo - {"all"}:
            journal.state["steps"].pop(name, None)
        argv = [*saved, "--resume"] + (["--dry-run"] if args.dry_run else [])
        args = parser.parse_args(argv)
        print(f"resuming: install.py {' '.join(shlex.quote(a) for a in saved[1:])}")

    plan = plan_from(args, parser)
    host = Host(dry_run=args.dry_run)
    previous = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGHUP)}
    for sig in previous:
        signal.signal(sig, _raise_interrupted)
    try:
        preflight(host)
        journal.lock()
        if args.command == "install":
            run_install(host, plan, journal, args, argv)
        elif args.command == "status":
            show_status(host, plan, journal)
        elif args.command == "openbao":
            {"status": openbao_status, "init": openbao_init, "unseal": openbao_unseal,
             "handoff": openbao_handoff}[args.action](host, plan, journal)
        elif args.command == "dash":
            if args.action == "pair":
                dash_pair(host, plan, journal, args.dash, args.label, args.timeout)
            elif args.action == "status":
                dash_status(host, plan)
            else:
                dash_cancel(host, plan, args.pairing)
    except (Interrupted, KeyboardInterrupt) as error:
        reason = str(error) or "cancelled (Ctrl-C)"
        print(f"\ninstall.py: {reason}. Nothing finished is lost; continue with: "
              f"install.py {'resume' if args.command == 'install' else ' '.join(argv[:2])}",
              file=sys.stderr)
        return 130
    except InstallError as error:
        hint = "\n(continue with: install.py resume)" if args.command == "install" else ""
        print(f"install.py: {error}{hint}", file=sys.stderr)
        return 1
    finally:
        for sig, handler in previous.items():
            signal.signal(sig, handler)
    return 0


if __name__ == "__main__":
    sys.exit(main())
