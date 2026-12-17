# doc/plans — drafts and plans (interim home)

This directory is the **owner of drafts and plans** for the suite, for now.

It is a deliberate interim arrangement: until a durable store exists in
**rbq / rebsync / r2**, all cross-cutting design drafts and plans live here in
the `artifacts` repo rather than scattered across the individual tool repos
(WeftMark, mneme, sylvae, …). When the store lands, these move into it and this
directory points at it.

## Contents

| doc | what it is |
|-----|------------|
| `PROVENANCE-ENVELOPE.md` | the shared `provenance.edge.v1` envelope — the common wire shape the others build on |
| `PROVENANCE-CROSS-BOUNDARY.md` | provenance for code that moves between repos / branches off into another project |
| `PROVENANCE-ALTITUDES.md` | draft → plan → task → change set → set ancestry (both §7 decisions resolved) |
| `PIECES-EDITOR.md` | the pieces editor (authoring home for drafts): attachments, inline refs, per-viewer permission resolution, share/convert/NDA |
| `DASH-UX.md` | ground-up Dash UX vision: one-graph/many-aspects projection engine, the aspects, principles, migration |
| `HYPOMNEMA-MOVE.md` | mneme MVH v2 — quiesce-and-handoff session move semantics |
| `RBQ-SELECTIVE-REPLICATION.md` | selective Git recovery, rbq subscriptions, transfer priorities and Dash views |
| `SHARED-CONTEXT.md` | shared preferences and memories for people and agents across user, team and repository scopes |

## Status

All are **drafts pending review**, not settled contracts. They reference each
other by co-located filename within this directory.
