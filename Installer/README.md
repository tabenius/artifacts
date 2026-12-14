# Installer

`install.py` puts rbq, [Forge](../Forge/README.md) and Rebekah on one Linux
host. Each runs as its own unprivileged, login-less local user with rootless
Podman and systemd user services that keep running without a login (linger):

| user | runs | unit |
|---|---|---|
| `rbq-HOST` | rbq peer server; Dash pairing timer installed, **not** enabled | `rbq-peer.service` |
| `forge-HOST` | Forgejo, runners on ragbaz-akka, Zot, RustFS, OpenBao | `ragbaz-forge.service` |
| `rebekah-HOST` | Rebekah: OpenCode, Ollama, Sylvae, WeftMark | `rebekah.service` |

`HOST` is the short host name in lower case (`--suffix` overrides it), so on
Astrid the users are `rbq-astrid`, `forge-astrid` and `rebekah-astrid`.

Python 3.8+ standard library only. Run it as root. A rerun keeps any users,
secrets, volumes and configuration that already exist.
`--dry-run` prints every step and changes nothing; it works without root.

```sh
sudo python3 Installer/install.py --binaries-config /root/rbq-binaries.toml \
    --binaries-env /root/rbq-r2.env --rbq-source binaries,apt,build
python3 Installer/install.py --dry-run
python3 Installer/test_install.py
```

## Distributions

The family is read from `ID` and `ID_LIKE` in `/etc/os-release`:

| family | examples | package manager | Compose |
|---|---|---|---|
| Debian | Debian, Ubuntu, Kali, Mint, Pop!_OS | apt | `docker-compose-v2`, else `docker-compose`, else `podman-compose` |
| Fedora | Fedora, RHEL, Rocky, Alma, CentOS, Amazon Linux | dnf | `docker-compose`, else `podman-compose` |
| SUSE | openSUSE Leap and Tumbleweed, SLES | zypper | `docker-compose`, else `podman-compose` |
| Arch | Arch, Manjaro, EndeavourOS | pacman | `docker-compose`, else `podman-compose` |

systemd must be PID 1. On WSL, set `[boot] systemd=true` in `/etc/wsl.conf`.
Forge runs under Docker Compose v2 talking to the user's Podman socket;
`podman-compose` is a fallback with weaker `depends_on` support. On any other
distribution, install the packages yourself and pass `--skip-packages`.

## Where rbq comes from

`--rbq-source` is a comma-separated list. The sources are tried in order:
when one fails, the reason is printed and the next is tried. A list with no
usable source is rejected before anything is changed.

| source | what it does | needs |
|---|---|---|
| `binaries` (default) | `rbq binaries fetch --tool rbq` from the rbq binaries layer connected to Dash. Missing objects come from its private R2 restic mirror, and every chunk and the tool digest are checked before anything is written | `--binaries-config` (an rbq config whose `[binaries]` or `[backup]` names that repository and its password file), `--binaries-env` with the R2 credentials (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`), and restic, which the installer installs |
| `apt` | adds `https://ragbaz.cc/apt` (`stable main`) with its signing keyring, then runs `apt-get install rbq` | the Debian family |
| `build` | clones `tabenius/rebsync` at `--rbq-ref` (default `main`) and builds `rebsync-cli` with rustup and cargo **as the rbq user** in its home | a C toolchain, which the installer installs |
| `path` | installs a binary you built | `--rbq-bin` |

Reading the binaries store needs some rbq to start with. That bootstrap rbq is
the first that exists of: `--rbq-bin`, an installed rbq, an APT install
(Debian family), a source build. Objects restored from the mirror go to
`/var/cache/ragbaz-installer/rbq-home`, not to root's home or a service
user's home. `--rbq-version` pins the version fetched from the binaries
store, or installed from APT.

The private bucket name, repository and credentials are never in this
repository. Keep the two files root-only (`0600`).

`binaries`, `build` and `path` install to `/usr/local/bin/rbq`; `apt` installs
`/usr/bin/rbq`. The rbq user's units call `~/.local/bin/rbq`, a link to the
installed binary.

## Sizing

Memory limits follow `MemTotal`; override them with `--runner-memory`,
`--deploy-runner-memory` and `--rebekah-memory`:

| host memory | Forge runner | deploy runner | Rebekah | runner capacity |
|---|---|---|---|---|
| under 6 GiB | 1536m | 768m | 1536m | 1 |
| 6 to 16 GiB | 4g | 2g | 6g | 1 |
| 16 GiB or more | 12g | 8g | 16g | 2 |

On a small host Ollama has room for very small models only. Images are pinned
by digest (`--rebekah-image`, `--akka-image`).

## After installing

- **OpenBao** starts sealed and uninitialised. As `forge-HOST`, run
  `cd ~/artifacts/Forge && scripts/openbao-init.sh && scripts/openbao-unseal.sh`,
  then move the unseal shares off the host (see the Forge README).
- **Dash pairing**: set `RBQ_DASH` in `~rbq-HOST/.config/rbq/dash.env`, then
  as that user run `systemctl --user enable --now rbq-dash-pair.timer`.
  Approving the pairing in Dash is always a person's step.
- **Rebekah's gateway** listens on port 8080 inside its container only;
  `rebekah-run` publishes no host port. Read the first admin password as
  described in Rebekah's `deploy/podman/README.md`.
- To run a command as a service user:
  `sudo machinectl shell forge-HOST@ /bin/bash`. The users' login shell is
  `nologin`, so `su` does not work.

## Limits

The installer has been run as a dry run and through its tests. It has not yet
completed a real install on each distribution family. Forge's first start
pulls several GiB of images and builds the runner, which takes a while.
