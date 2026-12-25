# Forge operating tools

Python 3.11+, standard library for operations; `jsonschema` for ontology validation
and tests. Docker access is read-only through its **local Unix socket**. The
existing `forge_ci` uses `gh` and endpoint credential references.

```sh
python3 Forge/ops/install.py
forge capabilities
forge --json status
forge upstream --online
forge upstream                    # cached, no upstream network
forge motd                        # local status + cached upstream
forge motd --online
forge metrics sample
forge metrics history --limit 120
forge metrics graph
forge metrics graph --scope processes --output /private/path/processes.svg
forge ontology
forge ontology --validate Forge/contracts/fleet-inventory.example.json
forge ci observe tabenius/artifacts --workflow forge.yml --commit FULL_SHA
forge --json ci context tabenius/artifacts
forge --json ci context tabenius/artifacts --online
forge completion fish
forge completion bash
```

Global `--json` and `--theme mono` precede the command. Themes and semantic
colour roles come from the fleet's generated `design-system` module. Without
that module output remains plain. `NO_COLOR`, `FORCE_COLOR`, `TERM` and TTY
state follow the fleet colour ladder. JSON and completion are always uncoloured.
The installer installs the command and five skill symlinks, plus completion
files; existing unrelated files are refused. Fish discovers its completion
file. In an existing Bash session source
`~/.local/share/bash-completion/completions/forge`.

## Data and scope

`forge ci context [OWNER/NAME]` is the read-only discovery interface for rbq and
other fleet consumers. It projects the existing endpoint registry as
`ragbaz.forge.context/1`: endpoint IDs, API URLs, dialects and capabilities, plus
the configured local-first preference. It does not expose credential references,
read tokens, contact endpoints or claim health. `--online` additionally reads
the existing repository placement; an unavailable read remains unavailable, not
a replacement destination. This command never dispatches or changes placement.

- `RAGBAZ_FORGE_OPS_STATE`: defaults to `~/.local/state/ragbaz-forge`.
  Private JSON observations and `metrics.sqlite3` live here, outside Git.
- `RAGBAZ_FLEET_ROOT`: source workspace, default
  `/srv/ragbaz/src/vendors/ragbaz/head`.
- `RAGBAZ_DESIGN_ROOT`: optional design-system checkout override.
- `DOCKER_HOST` or the current Docker context selects the Unix endpoint.
  Other-user rootless engines need their own authorized endpoint and separate
  state directory; remote TCP engines are refused because local `/proc` would
  describe the wrong machine. Podman compatibility is not yet qualified.
- `RAGBAZ_FORGE_ENDPOINTS`: existing CI endpoint configuration override.
  The helper reads references, never prints secret values.

The status command reports local Git ancestry, runtime inventory and global
Frog counts. It never fetches or deploys. This is measured progress, not an
invented percent-complete. CI actions use `forge ci`, with their existing
read/write semantics. `forge capabilities` reads the real parser.

Upstream collection queries at most five releases and thirty tags and branches per
configured project. Stable/prerelease flags and name-based canary/beta/RC/staging
hints remain distinct from qualification. Every provider query reports its
availability. Cached observations retain their original timestamps; after a day
they are marked stale. An online request does not upgrade images.

On `kali` / `kali-1`, the current physical location has flaky upstream
connectivity (operator report, 2026-12-02). Reads get two bounded attempts.
Failed provider queries retain their last-good candidates and original timestamps,
marked cached/unverified; current transport availability remains separate.
No retry policy here applies to writes.

## Metrics

Each `metrics sample` persists one sample. CPU and bandwidth rates need a prior
sample of the same identity; resets and missing data remain null. Samples are
retained until the owner archives the SQLite database. Container CPU is percent
of one logical CPU (can exceed 100), memory is cgroup bytes including cache,
network counters are bytes per container network namespace. The graph uses
actual wall-clock spacing; it does not invent earlier history.

Container processes come from Docker's top endpoint and `/proc`; additional
host helpers are selected by explicit executable/script names. Short-lived
processes between samples, inaccessible PIDs and other users' engines are gaps.
Per-process CPU/RSS are available; per-PID network traffic is not. Engine/host
overhead cannot be honestly assigned wholly to Forge. Network namespace totals
include local traffic and must not be interpreted as WAN billing.

For continuous history, schedule the one-shot Python command with the normal
host automation owner. It never opens a window. An SVG is a file, not a request
to open or focus a browser.

## Ontology and workflow

Read [fleet ontology](../../doc/fleet-ontology.md),
[reconciliation plan](../../doc/forge-fleet-plan.md) and
[operating skills](../skills/).
`ontology.json` is the human/agent vocabulary; the inventory JSON Schema is its
typed exchange contract. The example inventory is synthetic, never host evidence.

New plans go in the owning repo's `doc/`; existing `docs/` authorities remain
linked. Plans often become Frog tasks. Frog's model server owns task state,
WeftMark captures command-bound evidence, Nostoi verifies chains, Mneme indexes
OpenCode history, and Hypomnema exports bounded evidence-linked handoffs.
