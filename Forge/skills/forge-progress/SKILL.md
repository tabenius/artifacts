---
name: forge-progress
description: Report progress and current state of the RAGBAZ Forge, its reconciliation, CI integration and fleet connections. Use when Tobias asks how the Forge is doing or what has been completed.
---
# Forge progress

Read `~/Forge.md`, `../../ops/README.md` and `../../../doc/forge-fleet-plan.md`
relative to this skill directory. Run `forge --json status`.

Separate source ancestry, dirty work, test evidence, deployment identity and
live availability. The status command reads fetched Git refs; it does not fetch.
Show the observation time, unresolved tips and differing deployment roots.
An exited one-shot registration container is not necessarily a failure.

Use plain `frog status --json` and the model-supported task commands. The
coordination counts are fleet-wide, not a Forge completion percentage.
Repository registration may be unsupported by the current model client; report
that limitation rather than switching to the archived database.

For CI, use `forge ci observe OWNER/REPO --workflow WORKFLOW --commit FULL_SHA`.
Read `Forge/ci/SNAPSHOTS.md` for a sanitized snapshot intended for Rebekah/Dash.
WeftMark captures command-bound evidence; Nostoi verifies chains; use Mneme
history only after checking coverage and freshness.

Return: completed with evidence, in progress, blockers, next action. Name
unknowns instead of inferring success from a README or a process existing.
