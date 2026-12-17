# Hypomnema Move (MVH v2) — session move semantics

Status: **draft design**, not deployment evidence. Extends the Hypomnema
evacuation format (`docs/HYPOMNEMA.md`, `docs/HYPOMNEMA-LOCAL.md`) from a
one-way "minimal viable handoff" into a **move**: a predecessor session is
quiesced, a Hypomnema is produced, and a successor session recollects it and
resumes — with lineage, authority and integrity made first-class.

Handoff text is a claim, not proof. Nothing here changes that. A move records
*who handed what to whom, why, and under whose authority*; it does not assert
the work was correct.

## 1. Why a move is not a migration

A session is a stateful process bound to a worktree, and evidence binds to a
clean commit. So the natural, cheap, auditable unit to relocate is **not the
process** but the **Hypomnema**: quiesce the predecessor to a consistent
boundary, emit the bundle, germinate a successor from it. True checkpoint/
restore of the live process (CRIU-style) is reserved for the rare session whose
valuable state genuinely cannot be reduced to a commit plus an MVH; it is out of
scope for v2 and flagged as a stretch.

The safe boundary already has a definition in this system: **git-clean +
evidence flushed + no half-written ledger**. A move happens *at* that boundary,
never mid-step.

### Two move modes

| Mode | `move_reason` | `completeness` | Meaning |
|------|---------------|----------------|---------|
| Graceful drain | `graceful_drain` | `full` | Predecessor was asked to wind down at its next checkpoint. It finished the current unit, committed, wrote a full MVH, released its claim. Trustworthy to auto-resume. |
| Abort | `abort` | `partial` | Predecessor was stopped now. It wrote a *partial* MVH (last clean commit + in-flight intent + open questions) and released its claim. The successor must treat resume state as lossy and re-verify. |

Fail-closed rule: if a predecessor cannot write a validatable MVH, the move does
**not** complete — the change set stays claimed and flagged, never silently
dropped. A drain that misses its deadline escalates to an abort.

## 2. Terminology

The project family is Greek memory-and-return (Mneme = memory, Nostoi =
returns, Hypomnema = the written memorandum, Ephor = overseer) with botanical
Latin where coordination meets growth (Sylvae). The move vocabulary should fit
one of those frames rather than invent a third.

### Established terms in the field (for reference)

- **Continuation** — in PL theory, a value capturing "the rest of the
  computation"; the closest formal analogue to "resume where you left off."
- **Checkpoint / restore**, **snapshot** — process/VM state capture (CRIU).
- **Live migration** — relocating a running VM/process.
- **Rehydration / hydrate** — reconstructing live state from a serialized form.
- **Session resumption / resume token** — TLS, OAuth: re-establish a session
  from a compact token rather than a full handshake.
- **Bootstrap / seed** — initializing a new instance from minimal input.
- **Fork / spawn**, and horticultural **graft** (a *scion* joined to a
  *rootstock*).

### Recommended lexicon

Primary recommendation, on-brand with the Greek-memory frame:

- **Hypomnema** (existing) — the memorandum carried across. Keep.
- **Anamnesis** (ἀνάμνησις, *recollection*) — the **successor/germinator
  project** (the role you called "embryo"). Mneme *stores*, Hypomnema *is the
  note*, Anamnesis *recollects it into a living session*. It is precise, has a
  Platonic pedigree (recollection of what was already known), and sits beside
  Mneme/Nostoi without clashing.
- **Lethe** (λήθη, *forgetting*) — optional name for the scrub/redaction/expiry
  subsystem (the deliberate-forgetting counterpart to recollection), which maps
  onto the existing secret-scrubbing and `mneme erase` paths.

If you prefer the botanical frame (fits Sylvae, and your own seed/seedling
instinct), a fully coherent alternative is:

- **seed** — the MVH payload (the minimal germinable state).
- **Seedling** — the successor project/session germinated from the seed.
- **graft / scion / rootstock** — the move operation: the Hypomnema (scion) is
  grafted onto a fresh blank session (rootstock).

The two frames should not be mixed as *names*. A workable split that keeps both
flavours: name the **project** in the memory frame (**Anamnesis**) and borrow
only the **operation verbs** from horticulture (`seed`, `graft`) where they read
more naturally than "recollect" in code and CLI. This document uses the neutral
role words **predecessor** and **successor** in all normative text so the schema
is usable whatever the final names are.

## 3. MVH v2 record (additive)

`schema` becomes `"hypomnema.mvh.v2"`. A v2 receiver MUST still accept
`hypomnema.mvh.v1` (treating the new fields as absent/defaulted). All v1 fields
keep their meaning. New fields:

```jsonc
{
  "schema": "hypomnema.mvh.v2",

  // --- v1 fields unchanged: project, worktree, branch, goal, state,
  //     open_files, decisions, blockers, next_action, verify,
  //     last_verified_at, dirty, head_sha, hints_for_unknown_agent,
  //     secrets_redacted ---

  "mvh_id": "<sha256 of the canonical MVH with this field omitted>",

  "completeness": "full",            // full | partial  (partial ⇒ abort path)

  "lineage": {
    "predecessor": "<mvh_id>|null",  // the MVH this one continues; null = root
    "origin_session": "sylvae:run/<id>|opencode:session/<id>",
    "successor_hint": "<preallocated successor id>|null",
    "seq": 0,                         // monotone hop counter along a chain
    "move_reason": "graceful_drain",  // graceful_drain|abort|scheduled|rebalance|manual
    "authorized_by": "<gateway apply_command id / actor>|null"
  },

  "expires_at": 0,                    // unix ms; after this, re-verify before auto-resume

  "resume_requirements": {            // what a successor needs to resume; all optional
    "head_sha": "<40-hex>|null",
    "clean_worktree": true,
    "toolchain": ["..."],
    "model_class": "...",
    "network_hosts": ["..."]
  },

  "attestation": {                    // optional; unsigned stays valid for local-only moves
    "sig": "<base64 detached Ed25519 over canonical mvh bytes>",
    "signer_id": "...",
    "backend": "pkcs11|soft"
  },

  // refs upgraded from opaque strings to a typed, role-tagged array (see §4)
  "refs": [
    { "scheme": "handoff", "id": "<mvh_id>", "role": "predecessor" },
    { "scheme": "weftmark", "id": "<change-set id>", "role": "change_set" },
    { "scheme": "mneme", "id": "<hash>", "role": "transcript" }
  ],

  "fragments": [                      // optional context fragments, by hash (see §5)
    { "kind": "tool_runs", "id": "mneme:<hash>", "bytes": 4096, "redacted": true }
  ]
}
```

Notes:

- **`mvh_id`** is the content hash over the canonical JSON (recursively
  key-sorted, compact — `mneme-core::handoff::canonical_bytes`) with `mvh_id`
  itself omitted. It is the stable identity used by `lineage.predecessor`,
  `handoff:` refs and bundle items. A bundle item's existing `mvh_hash` MUST
  equal the referenced MVH's `mvh_id`.
- **`completeness`** records trust, not progress. `partial` is the explicit
  abort signal; a successor resuming a `partial` MVH re-verifies before acting.
- **`lineage`** is the move envelope. `origin_session` ties a move into the
  cross-tool provenance namespace (`sylvae:run/…`, `opencode:session/…`) so the
  same id resolves in WeftMark and Dash. `authorized_by` carries the gateway
  `apply_command` decision id (§6) so authority travels with the record, not a
  side channel.
- **`expires_at`** makes the handoff perishable: `last_verified_at` says when it
  was true, `expires_at` says when to stop trusting it for an *unattended*
  resume.
- **`resume_requirements`** lets a router (Dash) send the move to a successor
  host that can actually resume it, instead of discovering mid-resume that the
  worktree/toolchain/model/network does not match.

## 4. Typed refs

v1 `refs` is an array of opaque strings matching
`^(mneme:[a-f0-9]{8,64}|file:|http:|https:|handoff:).+$`. v2 keeps that pattern
accepted for compatibility but adds the typed form above. Validators still treat
every `id` as an **inert string**: never resolve, fetch or read it. A `role`
realizes the universal-provenance envelope (predecessor | change_set | evidence
| review | claim | task | transcript | knowledge). Recommendation: **drop
`http:`** (plaintext) from accepted schemes, or hold it to the same
loopback-only rule the collector already enforces for endpoints.

## 5. Context fragments carried in a move

Beyond resume state, a move may carry richer context. Every fragment is
**typed, size-bounded, secret-scrubbed, and referenced by hash — never inlined**
(this respects the existing bundle caps and the privacy boundary: plaintext
stays local; the successor pulls a fragment through mneme only if authorized).

| `kind` | Contents | Source |
|--------|----------|--------|
| `decision_log` | *why*, each decision linked to the commit/evidence that settled it | distilled |
| `open_questions` | undecided items, distinct from `blockers` (stuck) | author |
| `tool_runs` | last N runs: status + short excerpt + `tool_call_id` | `history_get_tool_runs` |
| `transcript` | anchors/windows, not bodies | `history_get_context` / `mneme:<hash>` |
| `working_set` | touched files + WeftMark change-set id(s) + **active claim id** | gateway spine |
| `verify_recipe` | commands **plus expected outcome** (green vs red) | extends `verify[]` |
| `governance` | pending Ephor hold id, required-evidence policy, capability scope | gateway |
| `knowledge` | source-attributed concepts/entities/assertions for the goal | `history_get_knowledge` |
| `temporal_cursor` | mneme index generation / `since_ms` watermark | collector |
| `sensitivity` | classification (credentials/PII touched), beyond `secrets_redacted` | scanner |

The **active claim id** matters: a successor should *re-acquire the same claim*
rather than race for a new one, so the change set is never briefly unowned or
doubly owned across the move.

## 6. Authority: one entry route, fail-closed

A move is a mutation, so it goes through the single authenticated gateway
`apply_command` path, never a direct call to a loopback service. Proposed
command kinds: `session.drain`, `session.abort`, `handoff.push`,
`handoff.resume`. Each is validated against a strict allowlist and id/actor
patterns, applied once (idempotency key), and refused past its deadline.

- The gateway mints a **short-lived, single-use capability token** bound to
  `(change_set_id, command_kind, actor, deadline)`. Neither the producer
  (`mneme evac`/Anamnesis receiver) nor Dash ever holds the reviewer or
  WeftMark write token; `lineage.authorized_by` records the decision id only.
- **Default-deny** on unknown command kinds or ids that do not match the
  pattern.
- Every applied move appends one entry to the audit chain (with its hash):
  visible, not blocking.
- **Fail-closed by construction**: the receiver runs as its own uid behind
  `rebekah-mcp-bridge`, so a compromised tool can only *enqueue* a move, never
  decide or sign one.
- A **two-person rule** applies only to the highest-authority kinds (e.g.
  `session.abort` as a kill-switch, or a policy change) — a second approver, not
  a form — so ordinary drains stay one action.

## 7. Receiver (successor / Anamnesis) contract

On receiving a bundle at `…/api/connector/hypomnema/push`:

1. **Validate** each MVH with the wasm-portable `mneme-core::mvh` validator
   (same code as the producer). Reject on schema failure; never resolve `refs`.
2. **Verify** `mvh_id` against the canonical bytes, and `attestation` if present.
   An unsigned MVH is accepted only for a local-only move.
3. **Check authority** — the `lineage.authorized_by` capability must be valid,
   unexpired, and scoped to this change set and command kind.
4. **Check freshness** — if `expires_at` has passed, do not auto-resume; require
   re-verification.
5. **Germinate** — preallocate the successor id (`successor_hint` if present),
   record a claim on the change set (re-acquiring the predecessor's), and link
   the new session's first evidence back to the predecessor via `lineage`. The
   provenance chain now shows **successor continues predecessor**.
6. For a `partial` (abort) MVH, run `verify` before taking any further action.

## 8. Compatibility and rollout

- v2 is additive; `hypomnema.mvh.v1` stays valid and a v2 receiver defaults the
  new fields. A v1 receiver ignores unknown fields only if its deserializer is
  not `deny_unknown_fields` — note that `mneme-core` currently uses
  `#[serde(deny_unknown_fields)]`, so **v1 binaries will reject v2 records**.
  Gate v2 emission behind a capability the receiver advertises, or bump the
  push endpoint/version so a v1 sink is never handed v2.
- Validation stays in `mneme-core` (wasm32-wasip2 / wasm32-unknown-unknown) so
  Dash validates with the same rules as the producer.

## 9. Correctness items to resolve alongside v2

These are pre-existing and worth fixing as part of unifying the model:

- **`Handoff` vs `Mvh` drift.** `crates/mneme-core/src/handoff.rs::Handoff`
  lacks `branch`, `dirty`, `head_sha`, `hints_for_unknown_agent`,
  `secrets_redacted` that `mvh.rs::Mvh` and `schemas/mvh.schema.json` have. A
  bundle built through the `Handoff` path silently drops fields a receiver
  trusts. Collapse to one source of truth — ideally derive the JSON Schema from
  the Rust type, or make `Handoff` wrap `Mvh`.
- **`last_verified_at` type.** `u64` in `handoff.rs`, `i64` in `mvh.rs`,
  `integer`/`minimum: 0` in the schema. Unify (unsigned millisecond epoch).
- **`refs` `http:` scheme.** Plaintext; see §4.

## 10. Open questions

- Should a move be allowed to carry **more than one** change set (a whole
  working session spanning several change sets), or strictly one MVH per change
  set with the bundle as the grouping unit?
- Where does `expires_at` default come from — a fixed TTL, or derived from the
  volatility of the change set (evidence freshness)?
- Live checkpoint/restore: is there a concrete class of session that justifies
  it, or is quiesce-and-handoff sufficient in practice? Record the first real
  counterexample before building it.
- Naming: confirm **Anamnesis** (memory frame) vs **Seedling** (botanical) for
  the successor project before it acquires a CLI surface.
