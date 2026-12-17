# Dash UX prototypes

Clickable prototypes of the Dash operations UI (see `../DASH-UX.md`). Each file is a
self-contained HTML page — open it in a browser, no build. They are snapshots of a
sequence; the newest is also kept live as a published artifact.

Indexed by sequence number + a slug of the main additions that step introduced.

| # | file | main additions |
|---|------|----------------|
| 01 | `01-aspect-shell.html` | the aspect shell — one-graph/many-aspects projection engine; Fleet, Spine, Lineage, Governance, Evidence, Containment (full cordon console), Pieces, Timeline; worksheets (split panes), command palette, drill-and-pivot detail, per-viewer fail-closed resolution, time replay |
| 02 | `02-settings-themes-reconfig.html` | settings: base theme + accessibility/colour-vision themes (Wong-safe + high contrast) via token overrides; 3 verbosity levels; language (en/sv/de); time zone + live clock; legend with keyboard hotkeys (underlined mnemonics); breadcrumbs + back; vertical/horizontal splits with draggable resizer + pane swap + pane picker; a CSS-source ⇄ visual UI profile editor with theme templates; a Board aspect (Frog-projection Kanban, read-only) |
| 03 | `03-lineage-deep.html` | the Lineage aspect made a live provenance canvas: altitude-layered auto-layout (draft→plan→task→change-set→set by tier/ord); pan (drag), zoom (wheel + `+`/`−`), drag-to-move nodes with undo; click a node to focus its ancestry (upward + downward closure, dim the rest); an evidence overlay that colours each node by its **computed-up** rollup (down-as-context, never up-as-proof); a superseded plan + amber-dashed needs-rebinding edge; a per-edge `provenance.edge.v1` inspector (relation/from/to/at/produced_by/authorized_by/chain_hash/attestation) with focus pivots; coupled to the time scrubber (rebind clears, cs-102 greens in replay) |
| 04 | `04-pieces-editor.html` | the Pieces aspect made a real editor (see `../PIECES-EDITOR.md`): open a piece, edit its markdown body in place; a **live resolver** badges every inline ref as you type (🌐 public / 🔓 visible to the piece's audience / 🔒 N narrower / ⚠️ unreconciled downward delta / ⛔ broken / ↗︎ external / 🔗 governed ref); reconcile a narrower ref inline (Match piece / Keep restricted / Decide per viewer, least-privilege default); attach a file that carries **its own** permissions, with the §5.1 non-blocking prompt only on a downward delta; a **view-as** switch (Author/Teammate/NDA/Outsider) driving a per-viewer **fail-closed** preview (locked "Request access" chip, or invisible under NDA); short link `d/<hex>` with opt-out slug; convert-to-conversation with/without NDA and a `shared_to` grant — all governed actions toast the edge they would write |
| 05 | `05-governance-desk.html` | the Governance aspect made a human-in-the-loop decision desk: a triaged, filterable queue (All / Mine to act / Security / Awaiting others / Resolved) with SLA countdowns, quorum indicators and per-viewer redaction of security-scoped items; a review pane per decision showing **why it's gated** (named policy), the exact `apply_command` it would run, its effect + reversible/irreversible flag, the **authorization quorum** (met/pending slots), attached evidence and the provenance chain; act with Approve / Request changes / Hold / Delegate / Reject — **fail-closed per role** (view-only when you lack clearance, with Delegate / switch-role), a two-step confirm on irreversible approvals, quorum that applies only when every slot is met, a scope-conflict **pick** before approving, and an attested **receipt** (authorized_by edge, chain extended, undo for reversible) — governed actions toast the edge; an inline acting-as role switch drives the whole fail-closed demo |
| 06 | `06-spine-board.html` | the Spine aspect made the governed change board (see `../PROVENANCE-ALTITUDES.md` §7): change-sets grouped under their change-set-**set**, with **computed-up** evidence (a set is only as green as its members and never inherits down); per-change-set **merge-readiness** (evidence fresh? PR open?) with the blocker spelled out; the **atomic** release-train gate (ships as one attested edge only when every member is ready **and** set-level e2e is green — "Ship train" otherwise blocked with reasons) contrasted against an **aggregate** set (no set-level gate; members merge independently); ship/merge actions write attested edges (with undo), and the producing session links across to its cordon; two navigation modes — **by set** (gates) and **by state** (active/review/merged lanes); coupled to the time scrubber |

## Conventions

- One file per step; never rewrite an earlier file — add the next number.
- Slug = kebab-case of the step's headline additions.
- Preferences in the prototypes persist to `localStorage` only (per-viewer), never shared.
- These are design prototypes with synthetic data; governed actions toast rather than mutate.

Interim home — like the rest of `doc/plans/`, these live here until a durable store
exists in rbq / rebsync / r2.
