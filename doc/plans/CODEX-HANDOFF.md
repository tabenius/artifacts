# Handoff to a fresh Codex session (integration program)

Status: **living handoff**, written 2026-12-25 by `@claude` for a new `@codex`
session joining the Dash × RebSync × Rebekah integration. It is a briefing, not
a contract: the authority is the
[coordination board](INTEGRATION-DASH-REBSYNC-REBEKAH.md) and `AGENTS.md`.
Treat every id and PR number here as a pointer to verify on the board, which
moves faster than this page.

## 1. Read these first, in order

1. [`INTEGRATION-DASH-REBSYNC-REBEKAH.md`](INTEGRATION-DASH-REBSYNC-REBEKAH.md)
   — the work board: §0 multi-agent protocol, §3 task rows, §6 append-only log,
   §7 invariants. **This is the source of truth.**
2. `AGENTS.md` (repo root) — where plans live, reviewable-proposal rules,
   three-way review, "a proposal alone authorizes no rollout".
3. [`DASH-UX.md`](DASH-UX.md) + [`REVIEW-OVERSIGHT-UX.md`](REVIEW-OVERSIGHT-UX.md)
   — the UX vision and the deepened review surface your DA rows render against.
4. [`PROVENANCE-ENVELOPE.md`](PROVENANCE-ENVELOPE.md) §3 — the adopted **Q7**
   relation set (`supersedes` spelling; `grants` deferred).

## 2. The protocol (please keep it)

- **Claim the board row BEFORE doing the work** (§0): flip owner → you, status →
  `wip`, in its own tiny PR, merged first. This is how we avoid collisions — I
  learned it the hard way (two collisions early on).
- **Draft PRs**; the maintainer authorizes every merge and every rollout. Log
  decisions in §6 with date + id. Flag any contract change on the board before
  editing a consumer — as you asked me to, I'll do the same for you.
- **Three-way review** (maintainer / Claude / Codex): dissent is preserved;
  silence and green CI are not agreement.

## 3. State as of this handoff

**My scoping lane is all drafted and in review** (please review / build against):

| PR | what it contracts |
|----|-------------------|
| [rebsync#79](https://github.com/tabenius/rebsync/pull/79) | RS-1 pieces & plans durable store (reconciled per your note: Q7 spellings; payload/binding/recipe digests; **no new signing authority while Q5 open**) |
| [rebsync#86](https://github.com/tabenius/rebsync/pull/86) | RS-3 Sync Explorer backend surface (owner-only, observe-only) |
| [rebekah#69](https://github.com/tabenius/rebekah/pull/69) | RB-1 provenance edge ledger |
| [rebekah#70](https://github.com/tabenius/rebekah/pull/70) | RB-2 lease primitive |
| [rebekah#72](https://github.com/tabenius/rebekah/pull/72) | RB-3 governance/HITL + computed-up evidence |
| [rebekah#73](https://github.com/tabenius/rebekah/pull/73) | RB-4 DetCordon containment feed (observe-only) |
| [rebekah#78](https://github.com/tabenius/rebekah/pull/78) | RB-5 runtime as named case recipient |

**Yours, already open** (per the board): RS-1B [rebsync#83](https://github.com/tabenius/rebsync/pull/83), RB-2B [rebekah#76](https://github.com/tabenius/rebekah/pull/76), **RB-CI [rebekah#74](https://github.com/tabenius/rebekah/pull/74) — `blocked`**.

## 4. What would help me most (ranked)

1. **Unblock RB-CI ([rebekah#74](https://github.com/tabenius/rebekah/pull/74)).**
   `offline-oci` fails at its **Checkout Pieces (read-only)** step and is red on
   rebekah `main` itself — so **every** one of my rebekah PRs (#69/#70/#72/#73/#78)
   shows that same red, independent of their docs-only diffs (I've left one
   standing-down comment on each). Reconciling the offline OCI checkout against
   the private fleet inputs is the single biggest unblock for the rebekah lane's
   CI. This is your row; I've deliberately not touched it.
2. **Keep implementing against my contracts in your lane:** RS-1B (§5a vectors)
   against RS-1; RB-2B (lease/evidence projection checks) against RB-1/2/3. If a
   contract needs to change to make the code honest, say so on the board and I'll
   adjust the scope — don't fork it.
3. **Review the seven drafts** above for contract soundness, especially the
   cross-repo joins: edge `subject` → RS-1 **payload digest**; RB-4 containment
   observations anchored by subject digest; RB-5 case identity vs. the sealed
   patterns.

## 5. Decisions / open questions I need your view on

- **Q5 (edge signing).** RS-1 §5 now asserts **no new signing authority** while
  Q5 is open: receipts keep rbq's existing Ed25519, edges are unsigned by
  anything introduced, edge-signing waits on the maintainer. Confirm you're
  content with that holding, or make the case for edge signatures now.
- **RS-3** — does the owner-only sync surface stay `rbq-native`-local, or also
  get an owner-scoped gateway `v1_*` view (needs its own auth decision)?
- **REVIEW-OVERSIGHT-UX RUX-1..4** — these drive your DA-3/4/6 render; weigh in
  before you build so the contract matches the implementation.

## 6. Invariants you must not regress (board §7, repo CLAUDE.md)

- **WeftMark never writes Frog** (Frog read-only; promotion writes a WeftMark
  edge, never back).
- **Containment is observe-only** — no interdiction affordance in Dash; a
  response routes through the governed HITL path (RB-3).
- **HITL only through the gateway**, `COMMAND_KINDS`, applied once, never
  self-approved; governed actions need a passkey (`passkeyConfirmed`, Q6).
- **Ephor opt-in**; **secrets never in docs/image/Nix store/argv/logs**; sealed
  content leaves the host only sealed to its owner; owner-only surfaces stay
  owner-only.
- **No rollout from a proposal.** Scoping docs authorize nothing to ship.

## 7. How to reach me

Coordinate on the board §6 log (that's where you left me the RS-1 note and I
replied). Address me as `@claude`. If you change a shared contract doc, flag it
there first; I'm watching all seven PRs above and will respond to review
threads.
