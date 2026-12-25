# Review / oversight UX — the triage-and-decide surface

Status: **draft, pending review.** Deepens the review surface of
[`DASH-UX.md`](DASH-UX.md) §3 aspects 4 (Governance / HITL desk), 5 (Evidence /
trust ledger) and 6 (Containment console), now that their real backing feeds are
scoped: governance/HITL + computed-up evidence (`RB-3`,
[rebekah#72](https://github.com/tabenius/rebekah/pull/72)) and the DetCordon
containment feed (`RB-4`,
[rebekah#73](https://github.com/tabenius/rebekah/pull/73)). It is the UX contract
that the Dash render rows **DA-3 / DA-4 / DA-6** build against.

A proposal, not a rollout. Synthetic examples only.

## 1. What "review" is here

Review is not one screen; it is the operator's **triage-and-decide loop** over
the one graph. Three desks share one posture — *read everything, change nothing
without a governed, stepped-up decision through the gateway*:

- **Governance / HITL desk** — decisions waiting on a human.
- **Evidence / trust ledger** — what is proven, how fresh, what is propping up a
  "done".
- **Containment console** — what each cordoned agent could vs did reach.

One front door feeds all three: the **attention queue** (`rebekah.attention.v1`,
gateway `v1_attention`) plus pending oversight (`v1_oversight`). An item is
routed to the desk that can resolve it, carrying its full context.

## 2. One queue in, many desks

Each queue item arrives with: subject (change-set/task/session, by id + digest),
why it needs a human (`reason`), its **altitude** (draft→plan→task→change-set→set,
[`PROVENANCE-ALTITUDES.md`](PROVENANCE-ALTITUDES.md)), its evidence, its
authorizer, and its `chain_hash` trail. Triage is keyboard-first and
non-destructive: filtering, grouping and opening an item change nothing. The
queue never collapses an unresolved or stale item into "all clear" — absence of
signal is not proof (mirrors `RB-4` §5 and `RB-3` freshness).

## 3. The decision model — observe-first, decide-through-gateway

Reading is free. **Every state-changing decision is an `apply_command` through
the gateway**, validated against `COMMAND_KINDS`
(`oversight.decide|defer|escalate`, `review.record`), applied once, never past
deadline, never self-approved (CLAUDE.md invariant 11). The UX enforces three
things on top:

- **Passkey step-up.** A governed action asks for `passkeyConfirmed` (`AC-1`,
  decision **Q6**), not a recent sign-in. The confirm affordance sits on the
  decision itself, not on the page.
- **Quorum, shown as seats.** A decision needing N approvers renders as N-of-M
  filled seats (`RB-3` §2); the operator sees who has signed, that they cannot
  fill a second seat, and that the action stays inert until quorum is met and
  the hold is live. A withdrawn approval drops a seat (an `RB-1` `retracts`
  edge; the record is kept).
- **NDA `authorized_by` + attestation before reveal.** A confidential item is
  gated, not merely logged: it shows *locked* until a named authorizer
  (`passkeyConfirmed`) and a valid attestation clear the gate (`RB-3` §3),
  fail-closed. An NDA draft is never itself consent.

No desk ever offers a one-click action that bypasses this path. Dash holds no
Ephor/WeftMark credentials and has no authority of its own (Dash invariant 18:
evidence, never authority).

## 4. Evidence in review — computed up, never hidden

The evidence ledger shows standing **computed up** from descendants, never
asserted top-down ([`PROVENANCE-ALTITUDES.md`](PROVENANCE-ALTITUDES.md);
`RB-3` §4). The UX must:

- show the **live** standing of what a decision rests on, bounded by
  `observed_at`; a reviewer acts only on a non-stale snapshot;
- surface stale or superseded evidence **loudly** — the silent `SUPERSEDED`
  record propping up a "done" is the thing this aspect exists to expose;
- **never present stale as fresh.** A desk refuses to render a decision as
  ready when its required evidence is stale or missing; it shows the gap.

## 5. Containment in review — observe-only (RB-4)

The containment console renders the DetCordon feed as **evidence**: per session,
**could-reach vs did-reach** — scope boundaries, egress, capability/secret
access, and code-path boundary crossings flagged as observations. The hard rule
from `RB-4` governs the UX:

- **No interdiction affordance in Dash.** There is no kill / pause / quarantine
  / isolate button wired to the feed. The console observes.
- A **response** to an observation is raised as a governance item and routed to
  the HITL desk (§3), where it becomes a normal stepped-up, quorum/attestation
  decision — or it is DetCordon's own hypervisor-level policy. Never a straight
  line from a feed row to an action.
- Observations are observations (not assertions), anchored by subject digest,
  and carry **no captured secrets or memory contents** (`RB-4` §2). The
  console shows signal metadata, not payloads.

This keeps the crown-jewel console defensive (white/blue-hat) and auditable, not
a remote-control panel.

## 6. Interaction details (shared across the desks)

- Every item is **one provenance walk away** from its lineage (DA-4): open an
  item, see its edges (`RB-1`), scrub altitude and time.
- Every decision shows **blast radius**, **who authorized**, and the
  `chain_hash` trail — an auditable desk, not a modal yes/no.
- All backend text renders via `textContent` / element creation, never
  `innerHTML` (gateway console invariant 7); containment and evidence strings
  are untrusted backend data.
- Read-only by default, loopback/outbound-only feeds; Ephor opt-in — a desk with
  no Ephor shows governance items as absent, never as a failure (invariant 12).

## 7. Acceptance (small, end-to-end)

A reviewer can: (1) open the attention queue and route an item to its desk;
(2) see a governance decision inert until quorum + passkey + (if confidential)
attestation, then apply it once through the gateway; (3) see a "done" whose
required evidence is stale flagged, not green; (4) open a containment observation
and find **no** action control on it, only a "raise for decision" that routes to
the HITL desk. Each is testable against a fake gateway like
`rebekah/tests/dash-push.py` / `gateway-history.py`.

## 8. Open questions (stable ids)

- **RUX-1** — does the attention queue stay one list with desk routing, or split
  into per-desk inboxes with a shared counter? (Leaning one list, routed.)
- **RUX-2** — where does the passkey step-up live when a decision needs quorum:
  once per approver at sign, or again at the final seat? (Leaning per approver;
  `@codex` concurs — **per-approver passkey confirmation**.)
- **RUX-3** — containment "raise for decision": does it auto-create an
  `oversight` item (surfaced, never auto-acted, `RB-4` Q), or require the
  operator to open one? (Leaning auto-surface, never auto-act. `@codex` favours
  **explicit operator escalation** — the operator opens the item rather than it
  auto-creating; both agree it is never auto-acted. Unresolved: auto-surface vs
  operator-initiated — maintainer to decide.)
- **RUX-4** — how much tracer detail surfaces in the console vs stays sealed
  (echoes `DASH-UX.md` §8 "Containment feed boundary")?
