# Fleet egress ledger and bandwidth reduction

Started 2026-12-25 on `kali` (thin, flaky uplink; see `~/MOTD.md`). Goal: a
detailed record of every outbound request and its size across Forge, Forgejo,
Rebekah, rebsync/rbq and the rest of the fleet, so bandwidth is optimized from
evidence rather than guesses. First measurement window: one week, report due
2027-01-01 (`forge-egress-week-report.timer` writes
`/srv/ragbaz/reports/egress-week-2027-01-01.json`).

## What is deployed

| Part | Where | Notes |
|---|---|---|
| Ledger proxy (Squid 7.8, no TLS interception, no cache) | `Forge/egress/squid.conf`, `install.sh` | One listen port per principal (`Forge/egress/principals.json`); row = connection: time, client, port, method, host or URL, status, bytes up/down, duration. Kept 60 days. |
| APT cache (apt-cacher-ng :3142) | `Forge/egress/acng.conf`, `apt-proxy-detect` | Cache on `/srv/cache/apt-cacher-ng`; misses leave via the ledger's `apt` port; HTTPS sources go through the ledger directly; both fall back to DIRECT. |
| docker.io pull-through cache | `docker-hub-cache` in `Forge/compose.yaml` (:5301) | `registry-mirrors` in `/etc/docker/daemon.json` (applied by reload; `live-restore` on). Upstream via ledger port 3133. |
| Forgejo mirror traffic | `FORGEJO__proxy__*` in `compose.yaml` | Ledger port 3130; pinned DNS (`dns:`) as before. |
| Mirror sync | `github-forgejo-mirrors.service` | Ledger port 3129; skip-unchanged by `pushed_at`, Forgejo mirror interval 0. |
| Coverage samples | `forge egress sample`, `forge-egress-sample.timer` (5 min) | Physical-uplink counters; `forge egress report` compares them with ledger bytes. |

`forge --json egress report --hours 24` summarizes by principal and host. A
principal is the configured client of a port, not an authenticated identity.
HTTPS rows reveal host and size only; plain-HTTP rows (apt) carry full URLs.

## First observations (2026-12-25, two hours)

- One `apt-get update` fetched 157 MB: Kali and Debian sid indexes about equally,
  including `Contents-*` (apt-file) and translations. Candidates:
  `Acquire::Languages "none"`, drop Contents targets unless apt-file is in use,
  and reconsider the `deb.debian.org sid` source (it doubles index cost).
- An unchanged mirror pass costs about 20 KB (three GitHub API pages).

## Next phases

1. **Coverage by cgroup.** nftables counters keyed by `socket cgroupv2` for each
   systemd unit and Docker container, so unattributed bytes get a name. Needs a
   root-owned ruleset in this directory and a reader in `forge egress`.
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
6. **Loki/Prometheus.** Ship the ledger through Vector (`observability/`) for
   dashboards and alerts on unexpected large transfers.
7. **Git fetch via Forge.** `url.<forge>.insteadOf` for fetches with
   `pushInsteadOf` back to GitHub, once approved for the global Git config.
