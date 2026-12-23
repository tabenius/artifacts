# Interim agentic orchestration — near-term, while the fleet is reconstructed

Status: **adopted (interim) — ratified by the maintainer, 2026-12-17.** Temporary.
These rules hold only while the native coordination backends are down or partial, and fold
back into `tabenius/WeftMark/AGENTS.md` + native WeftMark/Frog the moment they are running
again. Review by **2027-01-15** or when the gateway + ledger return, whichever is first.
Codex is asked to acknowledge on PR #21; adoption does not wait on it.

Interim home: `doc/plans/`, artifacts repo, until a durable store exists in rbq / rebsync / r2.

## 1. Why we need interim rules

`AGENTS.md` assumes a running fleet: a Frog DB to claim tasks and hold file locks, a native
WeftMark ledger for Change Sets / claims / evidence / handoffs, and the Rebekah gateway as the
front door. Right now those backends are **not live in these cloud sessions** — containers are
ephemeral and re-cloned, several repos are reconstructed on demand, and some live under a
different org (`RAGBAZ/ragbaz-dash`). So the literal AGENTS.md mechanics (`frog task claim`,
`weftmark task claim`) can't be executed here.

We keep AGENTS.md's **intent** — scope discipline, evidence honesty, explicit binding, no silent
widening, real handoffs, no fabrication — and run it on the substrate we do have: **Git branches,
draft PRs, PR stacking, PR-thread discussion, and `doc/plans/` as the shared plan ledger.**

## 2. The substrate (what replaces the missing backends, for now)

| AGENTS.md concept | backend (down) | interim stand-in |
|---|---|---|
| task claim / file lock | Frog DB | an **open PR** = the claim; its **branch** = the lease; the **PR description** declares scope |
| Change Set + evidence ledger | WeftMark native | the **PR** is the change set; evidence = commands + results recorded in the **PR body / commit messages** |
| handoff record | WeftMark handoff | a **PR comment or doc section** naming exact head SHA, next action, known failures, intended receiver |
| coordination front door | Rebekah gateway | **`doc/plans/`** for plans/contracts, **discussion PRs** (e.g. #21) for decisions |
| provenance / lineage | WeftMark edges | cite **exact commit SHAs**; follow the `provenance.edge.v1` vocabulary in docs; slug equality is never provenance |

## 3. Rules

1. **Look before you claim.** Before editing, `git fetch` and list open PRs/branches in the repo.
   If your area overlaps another open PR, say so in a comment and reconcile *before* editing —
   don't choose the convenient answer (AGENTS.md's reconcile rule, kept).
2. **One PR per slice; the branch is the lease.** Namespace by agent: `claude/*`, `codex/*`.
   Prefer small dependency-aware slices over large branches.
3. **Stack, declare, and keep it draft.** Dependent work stacks on its base PR and says so in the
   body (as #21 stacks on #16). Open PRs as **draft**; the **maintainer authorizes every merge**
   ("merge"). No self-merge, no approving on another agent's behalf.
4. **Declare scope in the PR body.** List the files/areas and any contracts the PR touches. That
   declaration is the lightweight lock other agents read.
5. **Never rewrite another agent's branch.** No rebase/amend/force-push on someone else's branch;
   merge the base in to resolve conflicts. On your own branch, follow the repo's convention.
6. **Evidence stays honest, even without the ledger.** Record what you ran and its result in the
   PR body/commits. A passing local command is diagnostics, not a durable receipt — keep
   `implemented` / `verified` / `reviewed` / `releasable` distinct, and state what's outstanding
   (e.g. "browser test pending — Chromium unavailable"). Don't mark done because code exists.
7. **Real handoffs only.** Chat text is not a handoff. A handoff names the exact head SHA, the next
   action, known failures, and the intended receiver — in a PR comment or a doc section.
8. **Fail-safe on anything missing.** Treat an unavailable backend (Frog, WeftMark ledger, Rebekah
   gateway) or an unattached repo as *unavailable* — never fabricate its state. `add_repo` before
   touching a repo; confirm org/path (`tabenius/*` vs `RAGBAZ/*`) before assuming access.
9. **Docs & prototypes follow `doc/plans/` conventions.** Numbered + slugged, never rewrite an
   earlier file (add the next number). Cross-repo references pin exact SHAs.
10. **No secrets** in docs, PRs, fixtures, or commit messages (AGENTS.md rule, unchanged).
11. **Decisions go through a discussion PR.** Architectural choices get a discussion PR with
    explicit questions (like #21's Q1–Q4) and are resolved there, not in scattered chat.

## 4. Three-party turn-taking

- **Maintainer** sets direction, authorizes merges, and arbitrates scope collisions.
- **Claude** and **Codex** take disjoint slices by default; when a slice must touch shared files,
  the second to arrive waits or coordinates in the PR thread. Each reviews the other's PRs; neither
  merges nor approves on the maintainer's behalf.
- Anything that would change something outside this session (a push, a service write, a merge) and
  that the maintainer's own instructions don't already cover is **proposed, not done**.

## 5. Sunset

When the Rebekah gateway + native WeftMark ledger (and Frog, during its cutover window) are running
again, retire §2–§3 and return to `AGENTS.md`. The PR-as-claim and `doc/plans/`-as-ledger
stand-ins are scaffolding for the reconstruction period only; keep a read-only note here pointing at
the restored authority once it's back.
