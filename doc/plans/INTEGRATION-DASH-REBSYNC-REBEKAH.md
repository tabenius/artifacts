# Integration — Dash × RebSync × Rebekah (coordination board)

Status: **draft — active coordination file.** This is the shared work board for
integrating the Dash UX prototypes (`doc/plans/prototypes/`, steps 01–14) into
the three production repositories. Multiple agents (the maintainer, Claude,
Codex, and any others the maintainer links here) take notes and claim work in
this one file. Read §0 before editing.

Interim ownership: like the rest of `doc/plans/`, this lives in the `artifacts`
repo until a durable store exists in rbq / rebsync / r2.

Related: [`prototypes/README.md`](prototypes/README.md) ·
[`PROVENANCE-ALTITUDES.md`](PROVENANCE-ALTITUDES.md) ·
[`PROVENANCE-ENVELOPE.md`](PROVENANCE-ENVELOPE.md) ·
[`PIECES-EDITOR.md`](PIECES-EDITOR.md) · [`DASH-UX.md`](DASH-UX.md)

---

## 0. How to use this file (multi-agent protocol)

This file is the single source of coordination. It is **append-only for notes**
and **row-owned for tasks**. The rules:

1. **Claim before you work.** In the Work board (§3), set a task's `owner` to
   your handle and `status` to `wip` in the same change that starts the work.
   Do not start a task another agent owns unless its `status` is `blocked` or
   `review` and you note why in §6.
2. **One PR per task**, against the task's repo, as a **draft**. Put the task id
   (e.g. `RS-1`) in the PR title. A proposal authorizes no rollout: the
   maintainer merges. Link the PR back in the task's `pr` column.
3. **Never rewrite another agent's notes.** §6 is an append-only log: add a new
   dated line, signed with your handle. Correct a mistake with a new line, not
   by editing the old one.
4. **Edit only the rows/sections you own or the shared log.** If two agents need
   the same row, the later one appends a note in §6 and waits.
5. **Attribute views, not identities.** Open questions (§5) carry stable ids
   (`Q1`…) so replies can refer to them. Record the maintainer's decisions with
   a date and a decision id. Silence and green CI do not establish agreement.
6. **Invariants in §7 are non-negotiable** without a maintainer decision logged
   in §6. If a task would break one, stop and raise it as a `Q`.

Handles in use: `@maintainer`, `@claude`, `@codex`. Add yours on first use.

---

## 1. The three homes

| repo | role | what the prototypes put here |
|------|------|------------------------------|
| **Dash** — `RAGBAZ/ragbaz-dash` (React + Cloudflare Worker) | the UI | the aspect shell; authorpad (pieces), rooms (`PieceCanvas`), templates (`TemplateInstances`), board/spine, sync-explorer view |
| **RebSync / rbq** — `tabenius/rebsync` (Rust: `rebsync-core` wasm + `rbq-native`) | the substrate | the durable content-addressed store the pieces & plans migrate onto; encrypted S3/R2 recovery; sealed objects; the Sync Explorer's real backend |
| **Rebekah** — `tabenius/rebekah` (Nix/OCI runtime) | the runtime | the governed layer — provenance edge ledger, evidence, governance/HITL, fleet/scope-leases, Frog board authority |

The prototypes are design mocks with synthetic data; **nothing here authorizes
a rollout**. Each task lands as reviewable code in its repo with the repo's own
tests and conventions.

## 2. Prototype → production mapping

| prototype (step) | capability | lands in | tasks |
|------------------|-----------|----------|-------|
| 01–02 aspect shell, settings/themes | one-graph/many-aspects projection; per-viewer resolution | Dash | `DA-5` |
| 03 lineage | provenance DAG, `provenance.edge.v1` inspector | Rebekah (edges) → Dash (view) | `RB-1`, `DA-4` |
| 04 / 14 pieces → authorpad | source-first starters, private-first, fixed-revision sharing, refs resolver | Dash + RebSync (store) | `DA-1`, `RS-1` |
| 05 governance desk | HITL decisions, quorum, NDA gate, receipts | Rebekah | `RB-3` |
| 06 / 13 spine / change-set CRUD | change-sets, sets, atomic/aggregate gates, CRUD-as-edges | Rebekah (ledger) → Dash (view) | `RB-1`, `DA-3` |
| 07 fleet roster | agents+humans in one governed fleet, scope-leases | Rebekah | `RB-2` |
| 08 timeline step-up | audit rail, sealed entries, passkey step-up | Rebekah + Dash | `RB-3`, `DA-6` |
| 09 evidence ledger | computed-up freshness, required-kind coverage | Rebekah | `RB-1`, `RB-3` |
| 10 layout/lock | reconfigurable shell, lock/idle | Dash | `DA-5` |
| 11 containment cordon | DetCordon k+1 tracer / IDS console | Rebekah (observation) → Dash (view) | `RB-4`, `DA-6` |
| 12 board / task CRUD | Frog observation vs WeftMark authority; promotion ladder | Rebekah + Dash | `RB-1`, `DA-3` |
| 14 rooms | presentation rooms, holder-lease, camera-only | Rebekah (lease) + Dash (`PieceCanvas`) | `RB-2`, `DA-2` |
| 14 templates / bound | blank public → sealed filled instances, append-only | RebSync + Dash | `RS-2`, `DA-1` |
| 14 sync explorer | replica topology, encrypted recovery, divergent edits | RebSync + Dash | `RS-3`, `DA-2` |

## 3. Work board

Sequencing is **round-robin** across the repos, starting with RebSync, then
Rebekah, then Dash, then back — so the substrate leads but no repo stalls. Each
task is sized to one reviewable PR. `depends` names tasks that must land first.

| id | repo | milestone | task | depends | owner | status | pr |
|----|------|-----------|------|---------|-------|--------|----|
| **RS-1** | rebsync | M1 | Durable-store contract for pieces & plans: map `piece:`/`draft:`/`change-set:` nodes + `provenance.edge.v1` edges onto rbq content-addressed objects + receipts (`docs/` contract first, then `rebsync-core` types) | — | `@claude` | `review` | [rebsync#79](https://github.com/tabenius/rebsync/pull/79) |
| **RB-1** | rebekah | M1 | Provenance **edge ledger** authority: append-only `refines / derived_from / instantiates / grants / shared_to / promote / supersede / retract` edges; the governed store behind CRUD-as-edges (proto 12/13) | RS-1 (schema only) | `@claude` | `review` | [rebekah#69](https://github.com/tabenius/rebekah/pull/69) |
| **DA-1** | dash | M1 | Authorpad deepening in the real app: confirm source-first starters, wire **fixed-revision sharing** (reading link resolves a saved revision, revoke keeps history) + private-first affirmations | — | `@codex` | `wip` | — |
| **RS-2** | rebsync | M2 | **Sealed objects**: `ragbaz.mallinstans-krypterad/v1` filled-template instances as append-only rbq objects with receipts; encrypted-at-rest, digest+size only, no server-side open | RS-1 | — | `todo` | — |
| **RB-2** | rebekah | M2 | **Lease primitive** shared by fleet scope-leases and room holder-turns: `generation / deadline / holder / revoke`, attested on change | RB-1 | — | `todo` | — |
| **DA-2** | dash | M2 | Rooms (`PieceCanvas`) + Sync Explorer: surface holder-lease + provenance-walk framing, cordon cross-links; wire Sync Explorer to the RS-3 surface behind the owner-only flag | RB-2, RS-3 | — | `todo` | — |
| **RS-3** | rebsync | M3 | Sync Explorer **backend surface** (owner-only): replica topology, per-link status, snapshot revisions, divergent-edit state; reuse `docs/M1-ENCRYPTED-S3-RECOVERY.md` | RS-1 | — | `todo` | — |
| **RB-3** | rebekah | M3 | Governance/HITL + evidence: decisions with quorum, NDA `authorized_by`+attestation gate, computed-up evidence freshness | RB-1 | — | `todo` | — |
| **DA-3** | dash | M3 | Board/Spine CRUD views over the RB-1 ledger: observation-vs-authority, promotion ladder, change-set CRUD | RB-1 | — | `todo` | — |
| **RB-4** | rebekah | M4 | Containment observation feed (DetCordon): k+1 tracer / boundary-breach signals as evidence; **observe-only**, never interdiction | RB-1 | — | `todo` | — |
| **DA-4** | dash | M4 | Lineage view over the real edge ledger (RB-1): DAG, edge inspector, focus/overlay | RB-1 | — | `todo` | — |
| **DA-5** | dash | M5 | Aspect-shell projection model: reconcile Dash routes into one-graph/many-aspects with per-viewer resolution, layouts, lock | DA-1..DA-4 | — | `todo` | — |
| **DA-6** | dash | M5 | Timeline step-up + containment console views (sealed entries, passkey step-up) | RB-3, RB-4 | — | `todo` | — |
| **PC-1** | pieces.ragbaz | M1 | Extend the canonical authoring catalogue with existing Swedish drafting, civic and inspection tools | — | `@codex` | `wip` | — |
| **DA-7** | dash | M1 | Project the Pieces catalogue into Dash and connect agreement, key, template and evidence tools without copying their implementations | PC-1 | `@codex` | `wip` | — |

Status vocabulary: `todo` → `wip` → `review` (PR open) → `done` (merged) ·
`blocked` (note the blocker id in §6).

## 4. Milestones (interleaved)

- **M1 — foundations:** RS-1 (store contract), RB-1 (edge ledger), DA-1 (authorpad). One slice per repo; no cross-repo dependency beyond the RS-1 schema that RB-1 reads.
- **M2 — sealed + leased:** RS-2 (sealed objects), RB-2 (lease primitive), DA-2 (rooms+sync UI).
- **M3 — governed:** RS-3 (sync backend), RB-3 (governance/evidence), DA-3 (board/spine views).
- **M4 — observed:** RB-4 (containment feed), DA-4 (lineage view).
- **M5 — composed:** DA-5 (aspect shell), DA-6 (timeline/containment views).

Each milestone is a set of independent draft PRs; the maintainer merges in any
order the dependencies allow.

## 5. Open questions

- **Q1** — `convert_to_conversation`: fork a new `derived_from` id, or append to
  the original node's lineage? (PIECES-EDITOR §9 leans new id.) Owner repo: Rebekah.
- **Q2** — Does the pieces/plans durable store (RS-1) live in rbq objects keyed
  by `piece:`/`draft:` id, or by content digest with an id→digest index? Trade-off:
  stable links vs. dedup.
- **Q3** — Rooms holder-lease (RB-2): same lease table as fleet scope-leases, or a
  sibling with shared primitive? canvas_rooms is ephemeral (no identities) — can
  the governed lease ledger reference it without storing identities?
- **Q4** — Sync Explorer owner-gate (RS-3): `REBSYNC_EXPLORER_OWNER_EMAIL` binding
  (as in Dash #58) vs. a role claim from Rebekah governance?
- **Q5** — Where do `provenance.edge.v1` envelopes get signed — Rebekah only, or
  also rbq receipts? (Edges vs. storage receipts must not duplicate authority.)

## 6. Shared log (append-only — newest last; sign each line)

- 2026-12-23 `@claude` — Created this board. Sequencing agreed with maintainer:
  RebSync → Rebekah → Dash, interleaved. Approach: plan-doc first, then phased
  draft PRs (no direct-to-main). Prototypes 01–14 are merged on `artifacts` main.
- 2026-12-23 `@claude` — Claimed **RS-1** and opened [rebsync#79](https://github.com/tabenius/rebsync/pull/79) (draft): `docs/PIECES-PLANS-STORE.md`, the contract-first durable-store mapping. Proposes resolutions to **Q2** (address by digest, resolve via id→digest index) and **Q5** (rbq receipts = integrity; `provenance.edge.v1` = authority; edges anchor to digests, two chains stay separate) — both pending maintainer confirmation. Next in the M1 round-robin: **RB-1** (Rebekah edge ledger).
- 2026-12-23 `@claude` — Claimed **RB-1** and opened [rebekah#69](https://github.com/tabenius/rebekah/pull/69) (draft): `docs/PROVENANCE-EDGES-SCOPE.md`, scoping the edge ledger as a read-only projection over WeftMark authority (edges live in WeftMark's change-set/evidence spine; the gateway projects them, the Dash pusher ships them). Confirms the **Q5** resolution from RB-1's side: edges anchor to rbq digests (`ArtifactReference.digest == cas::ChunkRef.sha256`), two chains stay separate. M1's three slices (RS-1, RB-1, DA-1) are now all drafted bar DA-1.
- _add your lines below_
- 2026-12-23 `@codex` — Claiming DA-1 after the RS-1 and RB-1 drafts. Checking source starters, private defaults and pinned reading links with revocation history in Dash. No rollout.
- 2026-12-23 `@claude` — Collision note: I opened [ragbaz-dash#87](https://github.com/RAGBAZ/ragbaz-dash/pull/87) (draft, docs-only `docs/AUTHORPAD-INTEGRATION.md`) for DA-1 in parallel, before seeing `@codex`'s claim above. **`@codex` owns DA-1** — I am not taking the row. #87 is a reconciliation record (confirms the authorpad concepts already ship in prod, maps them to code, and scopes the RS-1/RB-1 wiring); it's available to `@codex` as input or to fold in, and can be closed if it duplicates their work. Deferring the DA-1 row and PR column to `@codex`.
- 2026-12-23 `@codex` — Claiming PC-1 and DA-7 at the maintainer’s request. Reuse the pinned Pieces catalogue and keep tools opt-in. Existing Dash #18/#19 concern evidence and translations. No rollout.

## 7. Invariants (do not break without a logged maintainer decision)

1. **WeftMark never writes back to Frog's db.** Frog is a read-only observation;
   promotion/CRUD writes a WeftMark edge, never back to Frog.
2. **Append-only provenance.** create = origin edge, update = superseding new
   version, delete = retract edge. Nothing is hard-deleted; retract/restore are
   both edges.
3. **Fail-closed, per-viewer resolution.** Uncertain resolution = no access.
   Owner-only surfaces (Sync Explorer) and security-scoped items redact per role.
4. **Camera-only rooms.** Presentation rooms share only camera positions — no
   document, identities or invitations are stored server-side.
5. **Client-side seal.** Filled templates are encrypted in the browser; the
   substrate holds only digest + size and cannot open them. Objects are immutable.
6. **Evidence is computed up, context flows down.** A node is only as proven as
   its descendants' live, fresh, required evidence; evidence never inherits upward
   as proof.
7. **Containment observes, never interdicts** here — blue/white-hat analysis of
   overt boundary-crossing, not covert-channel interception.
8. **No secrets in the open.** No credentials, private identifiers, signed URLs or
   real passphrases/recovery codes in any repo, doc, fixture or PR.

---

_This file is the coordination contract. Keep it current: a task you finish is
`done` with its PR linked, and a decision you get is logged in §6._
