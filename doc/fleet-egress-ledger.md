# Fleet egress ledger and bandwidth reduction

Started 2026-12-25 on `kali` (thin, flaky uplink; see `~/MOTD.md`). Goal: a
detailed record of every outbound request and its size across Forge, Forgejo,
Rebekah, rebsync/rbq and the rest of the fleet, so bandwidth is optimized from
evidence rather than guesses. First measurement window: one week, report due
2027-01-01 (`forge-egress-week-report.timer` writes
`/srv/ragbaz/reports/egress-week-2027-01-01.json`).

## Ownership

Forge deploys the egress path: the Squid ledger, apt-cacher-ng, the docker.io
cache and the principal registry in `Forge/egress/`. Minotaur owns the
observation: `ragbaz-minotaur/scripts/netpath-egress.py` (uplink samples,
attribution, probe cost, coverage; `doc/netpath-measurement.md`, "Egress
attribution"), installed in `~/.local/libexec/minotaur/` with the
`minotaur-egress-sample` timer. `forge egress` delegates to it.

## What is deployed

| Part | Where | Notes |
|---|---|---|
| Ledger proxy (Squid 7.8, no TLS interception, no cache) | `Forge/egress/squid.conf`, `install.sh` | One listen port per principal (`Forge/egress/principals.json`); row = connection: time, client, port, method, host or URL, status, bytes up/down, duration. Kept 60 days. |
| APT cache (apt-cacher-ng :3142) | `Forge/egress/acng.conf`, `apt-proxy-detect` | Cache on `/srv/cache/apt-cacher-ng`; misses leave via the ledger's `apt` port; HTTPS sources go through the ledger directly; both fall back to DIRECT. |
| docker.io pull-through cache | `docker-hub-cache` in `Forge/compose.yaml` (:5301) | `registry-mirrors` in `/etc/docker/daemon.json` (applied by reload; `live-restore` on). Upstream via ledger port 3133. |
| Forgejo mirror traffic | `FORGEJO__proxy__*` in `compose.yaml` | Ledger port 3130; pinned DNS (`dns:`) as before. |
| Mirror sync | `github-forgejo-mirrors.service` | Ledger port 3129; skip-unchanged by `pushed_at`, Forgejo mirror interval 0. |
| Coverage samples | Minotaur `netpath-egress.py sample`, `minotaur-egress-sample.timer` (5 min) | Physical-uplink counters; the report compares them with ledger bytes (Forge's samples from 2026-12-25 are still read). |

`forge --json egress report --hours 24` summarizes by principal and host. A
principal is the configured client of a port, not an authenticated identity.
HTTPS rows reveal host and size only; plain-HTTP rows (apt) carry full URLs.

## First observations (2026-12-25, two hours)

- One `apt-get update` fetched 157 MB: Kali and Debian sid indexes about equally,
  including `Contents-*` (apt-file) and translations. Candidates:
  `Acquire::Languages "none"`, drop Contents targets unless apt-file is in use,
  and reconsider the `deb.debian.org sid` source (it doubles index cost).
- An unchanged mirror pass costs about 20 KB (three GitHub API pages).

## Findings, 2026-12-26 (12 hours, ledger plus kernel view)

Uplink 842 MiB down and 373 MiB up; the ledger saw 47 % of downloads.

| Flow | Bytes | Cause and status |
|---|---|---|
| Rebekah → Dash (`rbq dash connector push`) | 156 MiB up, 1 308 connections | Two instances; one pushed the whole ~168 KB envelope every 11–13 s because `runtime_snapshot`'s `age_seconds` changed the change digest every round. Fixed in rebekah#85. |
| apt | 387 MiB down | One-off Spotify install (171 MiB) and cold index downloads; now cached, Contents and translations off (306 kB per update since). |
| Chrome | 88 MiB down | Browser; not a fleet flow. |
| `tokio-rt-worker` → Cloudflare | 75 MiB down | A Rust client with its own resolver, gone before it could be named; needs cgroup attribution (below). |
| Claude API | 21 MiB down, 16 MiB up | Agent sessions. |
| cargo, git, gh | 15, 14, 6 MiB down | Builds and reconciliation work. |

pasta (rootless-container networking) relays each container connection, so
the kernel view counted container traffic twice until Minotaur 6206fac.

## Payload consolidation and protocol plan

Ordered by expected savings on this host.

1. **Stable change digest** (rebekah#85, done): the Dash push happens on real
   change or the 300 s heartbeat, not every poll. Worst case about 48 MB/day
   instead of about 300 MB/day.
2. **Compressed push bodies**: the Dash worker accepts
   `Content-Encoding: gzip` (DecompressionStream with the decompressed size
   capped at `MAX_PUSH_BYTES`, so a small bomb cannot expand past it), and
   both the gateway's direct path and `rbq dash connector push` send gzip.
   JSON envelopes typically shrink 5–10×.
3. **Per-view deltas**: the envelope carries one digest per view and only the
   views whose digest changed, plus the digest set it builds on; Dash merges
   per view and answers 409 when its base differs, which triggers a full push.
4. **One connector session instead of one process per call**: every poll
   currently spawns `rbq` and opens a new TLS connection (about 4 KB down per
   call, 1 300 per 12 h). A long-lived connector (or HTTP keep-alive on the
   direct path) removes the per-call handshake.
5. **Idle poll interval from Dash**: Dash already returns `poll_interval`;
   idle instances can poll every 60–120 s and Dash shortens it while an
   operator is watching or a command is queued.
6. **Name every byte**: record the cgroup (systemd unit or container) at
   connection close, using bpftrace's `cgroup_path` alongside tcplife, so
   clients with their own resolvers (Rust, Go) are attributed.

## Next phases

1. **Coverage by cgroup.** nftables counters keyed by `socket cgroupv2` for each
   systemd unit and Docker container, so unattributed bytes get a name: a
   root-owned ruleset deployed from this directory, read by Minotaur. First
   evidence: uploads (Git pushes, R2) bypass the ledger almost entirely.
2. **rbq / rebsync.** `ureq` 2 ignores proxy variables; enable
   `AgentBuilder::try_proxy_from_env(true)` (or explicit `Proxy`) and run rbq with
   `HTTPS_PROXY=http://127.0.0.1:3131`. Also emit rbq's own per-object receipt
   sizes, which are more precise than connection totals.
3. **Rebekah.** Identify its egress (no direct HTTP client in its crates; the
   gateway and agent proxies may delegate) and assign port 3132.
4. **CI (runner, dind).** Point dind at the docker.io cache (`--registry-mirror`),
   give job containers `Acquire::http::Proxy http://172.17.0.1:3142`, and route
   job egress through a `ci` principal.
5. **Non-docker.io images.** Docker's `registry-mirrors` only covers docker.io;
   ghcr.io, codeberg and quay pulls either reference Zot's `mirror/` paths with
   the same digests or go through a daemon-level proxy (needs a dockerd restart).
6. **Loki/Prometheus.** (Minotaur) Ship the ledger through Vector (`observability/`) for
   dashboards and alerts on unexpected large transfers.
7. **Git fetch via Forge.** `url.<forge>.insteadOf` for fetches with
   `pushInsteadOf` back to GitHub, once approved for the global Git config.
