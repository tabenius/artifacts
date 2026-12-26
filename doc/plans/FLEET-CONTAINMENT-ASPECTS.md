# Fleet & containment aspects — the remaining emission

Status: **draft / scoping record, not an implemented change.** Decisions are the
maintainer's; a proposal alone authorizes no rollout.

## Outcome and the first decision

Two prototype aspects (`doc/plans/prototypes/01-aspect-shell.html`) still have no
truthful backing feed, so Dash cannot build them without inventing data:

- **Fleet** — *who is working now*: the live roster of sessions/runs across the
  governed fleet.
- **Containment** — *the cordon console*: DetCordon's observe-only view of each
  run as a process inside a cordon.

The governing rule for this whole slice is the suite's standing one: **Dash
renders only what Rebekah truthfully emits; a field with no real source is
omitted, never manufactured.** This document maps each aspect's prototype fields
to a real or plannable source, drops the rest, and specifies the gateway view +
Dash projection + shell aspect for what remains. The earlier `spine`
(change-sets) aspect ([dash#108](https://github.com/RAGBAZ/ragbaz-dash/pull/108),
merged) and the vocabulary layer
([dash#110](https://github.com/RAGBAZ/ragbaz-dash/pull/110)) are the rendering
precedent this builds on.

**First decision needed (FC-1):** Fleet needs a *new* bounded roster view emitted
by Rebekah (nothing emits it today). Containment is already scoped — observe-only,
as evidence — in [`rebekah/docs/CONTAINMENT-FEED-SCOPE.md`](https://github.com/tabenius/rebekah/blob/main/docs/CONTAINMENT-FEED-SCOPE.md)
(`RB-4`) but is **not yet implemented**. Approve the two emission contracts below
(or amend them) before any Rebekah code is written.

## Observed behaviour (what exists today)

Cited from `rebekah/nix/gateway.py` and the Dash gateway (`ragbaz-dash/worker/connector.js`):

- Rebekah's gateway emits a fixed set of `/api/v1/*` views, each with the
  `{schema, source: "rebekah-gateway", observed_at, stale}` envelope: `system`,
  `attention`, `change-sets` (`rebekah.change-set-list.v1`), `change-requests`,
  `oversight`, `evidence`, `provenance`, `daily-agenda`, `frog-kanban`,
  `binaries`, `ci-snapshot`, `history`, and `session`.
- `rebekah.session.v1` (`gateway.py` `_serve_v1_session`) is **only the calling
  principal's identity** — `principal`, `auth`, `profile`, `capabilities`. It is
  *not* a roster of running agents. **No fleet-roster view is emitted.**
- **No containment view is emitted.** There is no `/api/v1/containment` route;
  `rebekah.containment.v1` appears only in the `RB-4` scope doc, which states
  plainly "No code here."
- Dash's gateway whitelists exactly those views (`VIEWS` in `worker/connector.js`)
  and projects only bounded, named fields (invariant 11). The shell surfaces five
  aspects today (oversight, frog, spine, evidence, lineage).
- The lease primitive behind fleet scope-leases (`RB-2`,
  [rebekah#70](https://github.com/tabenius/rebekah/pull/70)) and the provenance
  edge ledger (`RB-1`) are merged and available in the runtime, but no bounded
  gateway view projects a fleet roster from them.

## Proposal A — Fleet roster

### A.1 Emission contract (Rebekah, new) — `rebekah.fleet.v1`

A bounded, read-only `/api/v1/fleet` view, same envelope as `attention`:

```
{ "schema": "rebekah.fleet.v1", "source": "rebekah-gateway",
  "observed_at": "<RFC3339 Z>", "stale": false, "count": <n>,
  "items": [ {
    "session_id":  "<run id>",             // identity of this run
    "agent_class": "<e.g. reviewer, author>",
    "state":       "run | paused | blocked | done",
    "change_set":  "<change-set id> | null", // what it is working on, if any
    "lease":       { "holder": "<id>", "generation": <int>,
                     "deadline": "<RFC3339 Z>" } | null, // RB-2 scope lease
    "observation": { "scope_conflict": <bool>, "egress_flag": <bool> },
    "started_at":  "<RFC3339 Z> | null",
    "observed_at": "<RFC3339 Z>"
  } ] }
```

Every item is **observation, not authority**: `state`, `lease` and the
`observation` flags report what the runtime sees; Dash never acts on them.

### A.2 Prototype fields with no truthful source (dropped or deferred)

The prototype's `DATA.sessions` carries fields Rebekah does not emit. Honouring
"never invent data":

| Prototype field | Decision |
|---|---|
| `cost` ("63k tok · $0.15") | **Dropped.** No token/cost accounting is emitted; a fabricated figure would be worse than none. Reopen only if a real meter lands. |
| `blast` ("two sessions in semantic:db-schema") | **Deferred.** This is a derived scope-overlap narrative; emit the raw `scope_conflict` flag + lease holder first, let Dash describe overlaps from leases, not a prose field. |
| `asked_by` | **Kept only if** the run records its requester in the ledger (RB-1 edge). Otherwise omit. Open question FC-2. |

### A.3 Dash side

`fleet` added to `VIEWS` + `GATEWAY_SCHEMAS` (`rebekah.fleet.v1`) +
`project()` (whitelist the fields above, bound items) + `PUSH_SCHEMAS` +
`checkPushedView`, mirroring `change-sets`. A `fleet` shell aspect ("who is
working now") rendered read-only like the spine lens, through the existing
freshness gate (`checkSnapshot`), with its terms in the vocabulary layer.

## Proposal B — Containment (cordon console)

Containment is already scoped by `RB-4`
([`CONTAINMENT-FEED-SCOPE.md`](https://github.com/tabenius/rebekah/blob/main/docs/CONTAINMENT-FEED-SCOPE.md));
this section does **not** restate it (no competing copy) — it adopts it and
specifies only the Dash side and the one open contract choice.

### B.1 What RB-4 fixes (summary, authoritative text in the scope doc)

- DetCordon's k+1 tracer sits one level up from the guest (hypervisor-hidden),
  so observations are out-of-band; no in-guest agent.
- Each signal is a WeftMark **evidence** record, producer `detcordon:tracer/<id>`,
  tagged `observation` never `assertion`, anchored by the guest-run subject
  digest, with a distinct observation id and the run id it observed.
- Carries signal metadata only (boundary crossed, tracer, timestamps, digests);
  **never** captured secrets or memory contents.
- **Observe-only, never interdiction** — the feed triggers no automatic action;
  any response is a separate governed HITL decision (RB-3) or DetCordon's own
  hypervisor policy, out of scope and never reachable from a feed item.

### B.2 Open contract choice (FC-3)

RB-4 leaves one fork: surface containment as **(a)** a dedicated
`rebekah.containment.v1` view, or **(b)** additive items on `rebekah.attention.v1`.
Recommendation: **(a)** a dedicated view — a cordon console wants per-run grouping
(subject digest → the run's crossings) that would distort the flat attention
inbox, and a distinct schema lets Dash role-gate it without filtering attention.
Maintainer to decide.

### B.3 Dash side

If (a): `containment` added to `VIEWS`/`GATEWAY_SCHEMAS`/`project()`/`PUSH_SCHEMAS`/
`checkPushedView` like the others; each item projected to **textContent only**
(invariant 6) — subject digest, producer id, observation id, run id, boundary/kind,
severity, `observed_at`, `observation: true`. A `containment` shell aspect ("the
cordon console"), **role-gated to operator/security** (prototype `canSee`), read-only.

- **Fail-closed / freshness (invariant 17):** unknown issuer, missing required
  evidence, or a stale snapshot → the item is marked `stale`, never fabricated and
  never silently folded into "all clear". Absence of signal is not proof of safety.
- **No write path:** loopback-only, outbound in the Dash push, never a path back
  toward the guest or DetCordon.
- **Decisions through the instance (invariant 18):** a containment item is
  evidence; any response is queued as a governed decision the instance applies —
  Dash never kills, pauses, quarantines, throttles or isolates a guest.

## Invariants this slice must keep

- Observe-only containment; no interdiction inferred from a feed item (user's
  standing DetCordon rule, and RB-4 §4).
- Never invent data: unsourced prototype fields dropped (A.2), gaps shown
  honestly through `checkSnapshot`'s typed reasons (dash#107).
- Gateway reads validate provenance before projecting (invariant 17); only
  projected, bounded fields reach the browser (invariant 11); untrusted data
  rendered through React as textContent (invariant 6).
- Secrets never in the feed, the image, the Nix store, argv or logs.
- Containment role-gated to operator/security; the rest of the fleet view is
  `view`-capability like the other aspects.

## Failure cases & acceptance tests

- Fleet view stale or unreachable → the aspect shows a typed gap ("Fleet is
  stale / not available"), never an empty "nobody working" that reads as safe.
- Containment view with a missing-evidence or unknown-issuer item → that item
  renders `stale`, visibly, and is not counted as clear.
- End-to-end (synthetic): a fixture `rebekah.fleet.v1` with one `run` and one
  `blocked` item renders the roster read-only; a fixture `rebekah.containment.v1`
  with one in-policy and one `crit` (blocked-egress) observation renders both,
  the `crit` flagged, with no action control present.

## Task mapping

| Task | Repo | What |
|---|---|---|
| `RB-FLEET` (new) | rebekah | Emit `rebekah.fleet.v1` bounded roster from RB-1/RB-2 |
| `RB-4` | rebekah | Implement the scoped containment feed (`CONTAINMENT-FEED-SCOPE.md`) |
| `DA-FLEET` (new) | dash | Gateway view + `fleet` shell aspect |
| `DA-6` | dash | Containment console aspect, role-gated (builds on RB-4) |

## Open questions

- **FC-1** — Approve the two emission contracts before Rebekah code? (blocking)
- **FC-2** — Does a run record its requester (`asked_by`) in the RB-1 ledger, or
  is that field dropped?
- **FC-3** — Containment as a dedicated `rebekah.containment.v1` view (recommended)
  or additive attention items?
- **FC-4** — Fleet `state` vocabulary: is `blocked` distinct from `paused` at the
  runtime, or collapse to `run | paused | done`?

## Decisions

_None yet. Record maintainer decisions here with date, decision ID, rationale and
a discussion link._

## Links

- Prototype: `doc/plans/prototypes/01-aspect-shell.html` (fleet, containment)
- UX: `DASH-UX.md` (aspects 1 Fleet, 6 Containment), `REVIEW-OVERSIGHT-UX.md` (RB-4 console)
- Topology: `SUITE-TOPOLOGY.md` (D1/D2 — shared shell, local-first)
- Board: `INTEGRATION-DASH-REBSYNC-REBEKAH.md` (RB-2, RB-4, DA-6)
- Rebekah scope: [`CONTAINMENT-FEED-SCOPE.md`](https://github.com/tabenius/rebekah/blob/main/docs/CONTAINMENT-FEED-SCOPE.md)
- Dash precedent: spine aspect [dash#108](https://github.com/RAGBAZ/ragbaz-dash/pull/108), gap reasons [dash#107](https://github.com/RAGBAZ/ragbaz-dash/pull/107), vocabulary [dash#110](https://github.com/RAGBAZ/ragbaz-dash/pull/110)
