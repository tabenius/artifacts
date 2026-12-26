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
| `REVIEW-OVERSIGHT-UX.md` | deepens the review surface (`DASH-UX.md` §3 aspects 4/5/6): triage-and-decide over governance/HITL (RB-3), computed-up evidence, and the observe-only containment console (RB-4); the UX contract DA-3/4/6 render against |
| `HYPOMNEMA-MOVE.md` | mneme MVH v2 — quiesce-and-handoff session move semantics |
| `INTERIM-ORCHESTRATION.md` | temporary three-party coordination rules (PR-as-claim, doc/plans-as-ledger) while the fleet backends are down; folds back into AGENTS.md |
| `CODEX-HANDOFF.md` | living briefing for a fresh `@codex` session joining the integration: what to read, the claim-first protocol, current state, what unblocks `@claude` (esp. RB-CI), and the open questions needing Codex's view |
| `SUITE-TOPOLOGY.md` | host / instance / type model — one machine running several instance types, a thin per-host supervisor, shared chrome vs Dash-unique orchestration |
| `INTEGRATION-DASH-REBSYNC-REBEKAH.md` | **active coordination board** for integrating the Dash prototypes (01–14) into the three production repos (RebSync substrate → Rebekah runtime → Dash UI, interleaved); multi-agent work board, task ids, invariants and shared log |
| `THEMING-RECONCILIATION.md` | one skin system for the suite: reconciles the four incompatible "theme" shapes (Dash chrome palette, shared operator `--ragbaz-theme-*`, Pieces presentation meta-documents, dialogdoc typography themes) into a shared `ragbaz.skin.v1` (palette + palette-driven backdrop + optional document template), homed in `ragbaz-common`; resolves the Dash background-texture + custom-skin + share-by-URL/download request inside the no-third-party CSP |

## Status

All are **drafts pending review**, not settled contracts. They reference each
other by co-located filename within this directory.
