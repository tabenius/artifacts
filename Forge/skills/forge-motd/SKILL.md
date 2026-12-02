---
name: forge-motd
description: Give a Forge MOTD and prioritized advice for stitching the local Forge into the RAGBAZ fleet, Rebekah and Dash in offline or online mode.
---
# Forge MOTD

Read `~/Forge.md`, `../../ops/README.md` and `../../../doc/fleet-ontology.md`.
Run `forge motd` for offline/cached priorities, or `forge motd --online` to also
refresh upstream observations. The command writes a private `motd.json` under
the Forge state directory; it does not replace the host's `~/MOTD.md`.

Use current source/runtime evidence to choose the top three useful actions.
Link each to its owning project and acceptance check. Show what is observed
versus proposed. Prefer a short actionable message over repeating every rule.

Online: reconcile source and action mirrors, qualify pinned candidate images,
exchange evidence through explicit rbq scopes, verify off-host restoration.
Offline: prove local action/dependency/toolchain coverage, queue outbound work
with identity, and retain exact commit/digest evidence. Zot pull-through is not
proof that everything needed is cached.

Rebekah owns runtime integration, Dash its authenticated read/control surface,
Frog coordination, WeftMark evidence, Nostoi chains, Mneme history and Hypomnema
handoffs. Check capability support and grants at each boundary; one user's
rootless container, Worker binding and rbq scope are distinct.

Return: mode and as-of time, three priorities, owner and verification command
for each, then the most important unresolved integration fact.
