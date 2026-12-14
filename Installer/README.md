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
sudo python3 Installer/install.py status       # progress, services, OpenBao, Dash, memory
sudo python3 Installer/install.py resume       # continue where it stopped
sudo python3 Installer/install.py openbao init
sudo python3 Installer/install.py openbao handoff
sudo python3 Installer/install.py dash pair
python3 Installer/install.py --dry-run
python3 Installer/test_install.py
```

| command | does |
|---|---|
| `install` (the default) | install or update; every step is safe to repeat |
| `resume [--redo STEP\|all]` | rerun the last `install` with the same options, skipping finished steps |
| `status` | finished and unfinished steps, the services, OpenBao's seal, Dash pairing, memory per container |
| `openbao status\|init\|unseal\|handoff` | see [OpenBao](#openbao) |
| `dash pair\|status\|cancel` | see [Dash pairing](#dash-pairing) |

## Interruptions and resuming

Each step is journaled in `/var/lib/ragbaz-installer/state.json` (root
only, no secrets). A step is marked *running* before it starts and *done*
after it finishes. Each write is atomic and fsynced. The journal handles
interruptions like this:

- **Ctrl-C, SIGTERM, a closed terminal (SIGHUP), a failed step:** the step
  is recorded as *interrupted* or *failed*, with the reason.
- **A crash, power loss or `kill -9`:** the step stays *running*.
- **Resuming:** `install.py resume` runs every unfinished step again. Steps
  are idempotent, and each one continues from where its work stopped:
  - cargo keeps finished build units;
  - Podman keeps the image layers it already pulled;
  - a clone that was cut short is started again;
  - Forge's first start continues in systemd after the installer stops, and a
    resume only waits for it again.
- **A corrupt journal** is moved aside, never trusted.
- **Two installers at once:** an `flock` stops the second one.

`install.py status` lists what is unfinished and why.

`openbao handoff`, `openbao unseal` and `dash pair` can also be stopped at
any point and run again:
- the handoff journals which shares you have confirmed (never the shares);
- OpenBao remembers the unseal shares already entered;
- rbq keeps a pending Dash pairing.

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

## Memory

The footprint follows `MemTotal` (`--footprint small|standard|large`
overrides it):

| | small (under 6 GiB) | standard (6 to 16 GiB) | large |
|---|---|---|---|
| Forgejo | 512m | 1g | 2g |
| Zot | 256m | 512m | 1g |
| RustFS | 384m | 768m | 2g |
| OpenBao | 256m | 512m | 1g |
| CI runner (capacity) | 1536m (1) | 4g (1) | 12g (2) |
| deploy runner | **off** | 2g | 8g |
| Rebekah | 1536m | 6g | 16g |
| Ollama context | 2048 | 4096 | 8192 |

These are ceilings, not reservations. To keep actual use low:

- **Compose override:** the installer writes `Forge/compose.host.yaml` and
  points `COMPOSE_FILE` in `.env` at it. Forge's own scripts use the same files.
- **Go services:** Forgejo, Zot and OpenBao get `GOMEMLIMIT` at 80% of
  their ceiling, so their garbage collectors return memory early.
- **Forgejo:** issue search uses the database instead of an in-memory bleve
  index; the code indexer is off.
- **Deploy runner:** on a small host it moves to the Compose profile
  `deploy`. Start it when needed with
  `docker compose --profile deploy up -d deploy-runner`, as the forge user.
- **Ollama:**
  - one model loaded at a time and one request at a time;
  - models unloaded after 2 minutes idle;
  - flash attention, with an 8-bit KV cache;
  - all set in Rebekah's `container.env`.
- **Source builds** of rbq use one cargo job on a small host.

Override single limits with `--runner-memory`, `--deploy-runner-memory`,
`--rebekah-memory` and `--deploy-runner on|off`. `status` shows what each
container uses.

On WSL, memory freed inside Linux goes back to Windows only with
`autoMemoryReclaim=gradual` under `[experimental]` in
`%UserProfile%\.wslconfig`. `memory=` and `swap=` under `[wsl2]` set the
VM's size.

Images are pinned by digest (`--rebekah-image`, `--akka-image`).

## OpenBao

OpenBao starts uninitialised and seals on every restart.

1. `install.py openbao init` waits for Forge to be up, then runs Forge's
   `scripts/openbao-init.sh`. That script initialises OpenBao once (three
   shares, two needed), unseals it, and configures kv, transit and
   `auth/forgejo`. Running it again only reconfigures.
2. `install.py openbao handoff` moves the keys off the host. **Run it in a
   terminal of its own:** it shows secrets, and it refuses to run without a
   TTY. Do not run it through a tool that records output. It goes like this:
   - It shows each share once, then clears the screen. Share 1 goes to a
     password manager, share 2 to paper, share 3 to a second place or person.
     You confirm each one with `stored`.
   - It shows the root token the same way.
   - You type two shares back from where you stored them. The installer
     checks them against the init file; nothing is deleted unless two
     *different* shares match.
   - It revokes the root token, if you agree. A new one can be made from the
     shares later.
   - It overwrites `secrets/openbao-init.json`, then deletes it.

   Each confirmation is journaled, so a stopped handoff continues where it left off.
3. `install.py openbao unseal` after each restart:
   - **While the init file exists**, it uses that file.
   - **Afterwards**, it asks for shares with hidden input. If it is
     interrupted, OpenBao keeps the shares already entered, so the next run
     asks only for the rest.

`install.py openbao status` (and `status`) say which step comes next.

## Dash pairing

`install.py dash pair [--dash URL] [--label NAME]` pairs the rbq user with
Dash (default `https://dash.ragbaz.cc`):

- **Settings:** it writes `~rbq-HOST/.config/rbq/dash.env`, then runs
  `rbq dash ensure` in the foreground.
- **Approving:** rbq prints a matching code and an approval link. Check that
  Dash shows the same code, then approve with your passkey.
- **Afterwards:** it enables `rbq-dash-pair.timer`, which renews the
  credential before it expires and finishes a pairing approved later.
- **Ctrl-C, a timeout or a crash** leaves the pending pairing with rbq, and
  `dash pair` continues it. `dash status` lists pending pairings and stored
  credentials (never tokens); `dash cancel` cancels a pairing.

There is no desktop keyring for a service user, so the credential store uses
`RBQ_CREDENTIAL_SEAL=none`. That means owner-only files in a `0700`
directory, **not encrypted at rest**. rbq can also seal credentials with
OpenBao Transit; see rebsync.

## After installing

- **Rebekah's gateway** listens on port 8080 inside its container only;
  `rebekah-run` publishes no host port. Read the first admin password as
  described in Rebekah's `deploy/podman/README.md`.
- **To run a command as a service user:**
  `sudo machinectl shell forge-HOST@ /bin/bash`. The users' login shell is
  `nologin`, so `su` does not work.

## Limits

The installer has been run as a dry run and through its tests (including
resume, journal corruption, locking and handoff checks). It has not yet
completed a real install on each distribution family. Forge's first start
pulls several GiB of images and builds the runner, which takes a while.
