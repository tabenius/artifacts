# Provenance Envelope (v1) — one shape for every lineage edge

Status: **draft contract.** One envelope, shared by every provenance relation in
the suite: WeftMark change-set/evidence lineage, Hypomnema session moves
(`mneme` / Anamnesis), cross-repository code movement, and the
draft→plan→task→change-set altitude chain. The point is that Dash, WeftMark,
mneme and the gateway all speak the *same* edge shape, so the lineage DAG is
assemblable across tools without per-relation special cases.

A provenance record is a claim about origin and relation. It is **not** proof
that any work was correct. Evidence proves artifacts; provenance only says what
came from what, when, and under whose authority.

## 1. Node reference

Everything a provenance edge points at is named by a **node reference**: a
scheme-qualified, inert string. Validators never resolve, fetch or read it.

```
<scheme>:<id>
```

Reserved schemes (extend centrally, not per-tool):

| scheme | names | example |
|--------|-------|---------|
| `weftmark` | a WeftMark change set, evidence, review, task, plan, draft | `weftmark:cs/7f3a…` |
| `sylvae` | a Sylvae run | `sylvae:run/9f2c1a` |
| `opencode` | an OpenCode session | `opencode:session/s7` |
| `mneme` | a session-history anchor / MVH | `mneme:4b1e…` |
| `handoff` | a Hypomnema MVH by `mvh_id` | `handoff:9c2d…` |
| `repo` | a repository identity (host-independent) | `repo:tabenius/weftmark` |
| `commit` | a commit within a repo | `commit:tabenius/weftmark@80dd75c` |
| `content` | a content digest (path- and commit-independent) | `content:sha256/ab12…` |
| `piece` | a piece in the pieces editor (proposed, see note) | `piece:9f3a2c71` |
| `draft` | a draft body authored upstream (proposed) | `draft:de00` |
| `change-set` | a change set as stored by RS-1 (proposed) | `change-set:cs-102` |

> **Proposed (`@claude`, 2026-12-25, pending maintainer):** `piece`, `draft` and
> `change-set` are already the node ids of RS-1 (rebsync `docs/PIECES-PLANS-STORE.md`,
> `piece_store.rs`) and `PIECES-EDITOR.md` §2, but were never added here, so a
> strict reader (dash#97) refuses edges that name a piece. Grammar as in RS-1:
> `piece:`/`draft:` 1–128 lowercase hex, `change-set:` 1–128 `[A-Za-z0-9_-]`.
> Open: whether `change-set:` stays distinct from `weftmark:cs/…` or one maps to the other.

`content:` and `repo:`/`commit:` matter for cross-boundary edges (see
`PROVENANCE-CROSS-BOUNDARY.md`): SHAs and paths change across a repository
move, content digests do not.

## 2. The envelope

Every edge is the same object:

```jsonc
{
  "envelope": "provenance.edge.v1",

  "id": "<sha256 of this edge's canonical bytes, with id omitted>",
  "from": "<node ref>",          // the newer / derived / downstream node
  "to":   "<node ref>",          // the older / source / upstream node
  "relation": "realizes",        // see §3
  "at": 0,                       // unix ms the relation was recorded

  "produced_by": {               // who/what asserted this edge
    "kind": "worker",            // worker | ci | human | system
    "id": "<actor/session id>"
  },

  "authorized_by": "<gateway apply_command decision id>|null",
  "chain_hash": "<audit-chain entry hash>|null",

  "attestation": {               // optional detached signature over canonical bytes
    "sig": "<base64 Ed25519>",
    "signer_id": "...",
    "backend": "pkcs11|soft"
  },

  "note": "<=512 chars, optional, inert"
}
```

- `id` is the content hash (canonical JSON: recursively key-sorted, compact,
  `id` omitted). Stable identity; edges reference other edges by it.
- `from`/`to` are node refs (§1). Direction is always **downstream → upstream**
  (newer points at what it came from), matching how `supersedes` already reads
  in WeftMark handoffs.
- `produced_by` reuses WeftMark's `ProducerKind` (worker | ci | human | system).
- `authorized_by` carries the gateway `apply_command` decision id for any edge
  created by a mutation (promotion, graft, supersession). A read-only
  observation (e.g. a git lineage event) may leave it null.
- `chain_hash` ties the edge to the append-only audit chain entry, so an edge is
  never silently inserted.
- `attestation` is optional; required only for edges that cross a trust boundary
  (cross-repo graft, inherited evidence) — see the cross-boundary doc.

## 3. Relation vocabulary

A closed set. Add to it centrally; do not invent per-tool relations.

> **Maintainer decision Q7 (2026-12-23):** this set is adopted. `retracts`,
> `restores`, `promotes`, `instantiates` and `shared_to` are added below;
> `supersedes` is the spelling (never `supersede`). `grants` stays open until a
> case needs it (a lease hand-off, `RB-2`, is a candidate). See the integration
> [board](INTEGRATION-DASH-REBSYNC-REBEKAH.md) §5/§6.

| relation | from → to | meaning | realized today by |
|----------|-----------|---------|-------------------|
| `supersedes` | new → old, same identity | replacement; old marked superseded | handoff `supersede`, evidence `SUPERSEDED` |
| `advances` | new → old, same change set | git lineage move (base/head/branch/rebase) | `LineageEvent` |
| `refines` | plan → draft | structured intent from raw intent | altitude doc |
| `decomposes` | task → plan | a unit of work from a plan | Frog import |
| `realizes` | change set → task | code realization of a task | task↔change binding |
| `groups` | set → change set | an aggregate (epic/release) over members | altitude doc |
| `derived_from` | code B → code A | content extracted/forked across a boundary | cross-boundary doc |
| `absorbed_from` | repo B → repo A | code folded in from another repo | cross-boundary doc |
| `moved_within` | path B → path A, same repo | relocation inside one repo | git lineage |
| `inherits_evidence` | B's evidence ref → A's evidence | sealed evidence carried across a boundary | cross-boundary doc |
| `produced` | evidence → subject | an evidence record about a subject | `EvidenceSubject` |
| `continues` | successor session → predecessor | a Hypomnema move | MVH v2 `lineage` |
| `retracts` | marker → node, same identity | withdrawal; the node is marked retracted, not deleted | CRUD-as-edges delete (board proto 12/13); lease revoke (`RB-2`) |
| `restores` | marker → node, same identity | reinstates a retracted node | CRUD-as-edges undo |
| `promotes` | authority node → observation | a read-only Frog observation promoted to WeftMark authority | Frog → WeftMark promotion (board proto 12) |
| `instantiates` | instance → template | an instance filled from a blank template | bound/sealed template instance (`RS-2`) |
| `shared_to` | share → subject | a recipient grant that references the subject by digest, never its bytes | case share (`ragbaz.arendedelning/v1`); pieces reading link |

## 4. Freshness and supersession

An edge is permanent (append-only) but its *standing* can change. A node carries
a derived standing against its edges:

- `supersedes` / `continues`: the superseded node is not deleted; it is marked
  superseded and excluded from "current" rollups (as evidence `SUPERSEDED`
  already works).
- `inherits_evidence`: inherited evidence is **weaker than local**. It is marked
  `inherited` with its origin, and goes `STALE` when the `content:` digest it
  covered changes on this side — the same staleness machinery as
  `StaleReason.COMMIT_CHANGED`, extended with `CONTENT_DIVERGED`.
- Evidence never flows *up* a derivation edge as proof: a plan's or draft's
  completion is **computed** from its descendants' current evidence, never
  asserted by an edge.

## 5. Authority and integrity

- Any edge created by a mutation goes through the gateway `apply_command`
  (validated, idempotent, deadline-bound), and records `authorized_by` +
  `chain_hash`. Default-deny on unknown relations or malformed node refs.
- An edge that crosses a trust boundary (`derived_from`, `absorbed_from`,
  `inherits_evidence`) MUST carry an `attestation`; an unattested such edge is
  accepted only within a single local trust domain.
- Validation is pure and inert: node refs are strings, never resolved. This is
  the same rule `mneme-core` already applies to MVH refs, and it is what lets
  the validator run anywhere (including wasm in Dash).

## 6. Where it renders

Dash is the only surface that spans repositories and tools, so the assembled
DAG — nodes from several WeftMark instances, mneme anchors, cross-repo edges —
renders there. Each node and edge carries this envelope's fields verbatim, so
the UI needs no per-relation code: it draws `from —relation→ to`, with
`produced_by`, `at`, and the standing from §4.
