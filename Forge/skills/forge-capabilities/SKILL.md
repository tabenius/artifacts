---
name: forge-capabilities
description: Show what RAGBAZ forge_ci can do, explain CI placement and exact-commit verification, or demonstrate Forge CI commands and their effects. Use for questions about operating our local Forge CI.
---
# Forge CI capabilities

Read `../../ops/README.md` relative to this skill directory and `~/Forge.md`.
Run `forge capabilities` (or `python3 ../../ops/forge.py capabilities` from this
directory). It derives commands from the installed `forge_ci` parser.

Explain placement get/set, dispatch, observe, verify and record; name which
commands write. Use `forge ci COMMAND --help` for the actual argument contract.
Give a read-only exact-commit example for the requested repository and workflow.
Resolve HEAD in its own worktree, not the Forge tooling repository by accident.

Report endpoint availability separately from run conclusion. Verification exits
0 for all required runs passed, 1 for a completed non-pass, and 2 for missing,
unavailable, unsupported or ongoing runs. `--target local` avoids the placement
lookup but observation currently still queries both configured providers.

Only run placement set, dispatch or record when that action was requested.
The existing dispatcher depends on GitHub; do not describe it as an offline
dispatcher. Capabilities are supported operations, not granted authority.

Return: concise capability list, read/write effects, exact commands and observed
limits. Do not expose credential files or values.
