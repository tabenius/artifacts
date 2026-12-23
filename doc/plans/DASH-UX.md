# Dash UX — a ground-up redesign for governed agentic orchestration

Status: **vision draft, deliberately provocative.** Written on the premise that we
are willing to throw the current Dash UI away. It proposes a target architecture
and a set of views/aspects/worksheets, the principles that make it future-proof,
and why it should out-class rival agentic orchestration systems. Grounding this
against the *current* Dash/rebekah console is a follow-up (attach `rebekah` to
diff the vision against what ships today).

Interim ownership: `doc/plans/`, artifacts repo, until the rbq/rebsync/r2 store.

## 1. Thesis: Dash is a situation room, not a chat window

Almost every rival agentic orchestration surface is one of two things: a
**transcript** (a prettier chat log of one agent's run) or a **DAG viewer** (boxes
and arrows of steps). Both optimize for *authoring a run and watching it finish*.

That is the wrong center of gravity for what this suite is. Our differentiator is
**governance, provenance, evidence, and containment** — watching and steering a
*standing fleet* of semi-autonomous work that must stay accountable. So Dash's
job is not "write a prompt and watch." It is: **give an operator situational
command over many governed, autonomous threads of work, with full lineage, live
trust, human-in-the-loop as a surface, and the agents treated as processes inside
a cordon.**

Chat is one input method inside that room. It is not the room.

## 2. Architectural core: one graph, many aspects

The single most important decision. **Do not build screens. Build a projection
engine over one model.**

Everything in the suite is already a node or edge in a shared graph:

- nodes: drafts/pieces, plans, tasks, change-sets, change-set sets, sessions/runs,
  evidence, handoffs, decisions, attachments, repos, commits;
- edges: the `provenance.edge.v1` envelope (`refines`, `decomposes`, `realizes`,
  `groups`, `moved_within`, `derived_from`, `grants`, `shared_to`, …).

A **view / aspect is a declarative projection** (a saved query + layout) over that
graph — not a hand-coded page. New entity kinds appear in existing aspects
without a UI rewrite. This is the future-proofing spine: the thing rivals can't
cheaply copy, because they hardcode their screens.

Consequences that fall out for free:
- aspects are **data**, so they're versioned, shareable, and composable;
- a user's custom board is just a set of pinned aspects — a **worksheet**, and a
  worksheet is itself a *piece* (so it's shareable, NDA-able, provenance-tracked
  — see `PIECES-EDITOR.md`);
- everything resolves **per-viewer** (rights) and **per-time** (replay), using the
  exact resolution model from `PIECES-EDITOR.md` §5.

## 3. The aspects (lenses over the one graph)

Each is a projection; the operator pivots between them centered on any node.

1. **Fleet** — *who is working now.* A live roster of active sessions/runs across
   every worker (opencode, sylvae, ollama, claude, codex, human terminal) as
   adapters, never brands in the domain. Columns: scope held (file + semantic
   claim), lease state, current evidence, cost/tokens, risk flags. **Scope
   conflicts are highlighted** (two agents in overlapping semantic scope — the
   WeftMark conflict concept made visible). Rivals show a chat list; this is a
   governed roster.

2. **Spine** — *what work exists and how healthy.* The Change Set spine rebekah
   already aggregates, but **colored by current, computed evidence freshness**,
   not a static status. A change-set whose evidence went `STALE`/`SUPERSEDED`
   visibly degrades. "Counts, not accomplishments."

3. **Lineage** — *where everything came from.* The altitude DAG (draft → plan →
   task → change-set → set) plus cross-boundary moves. Walk ancestry, trace a line
   of code to the draft that proposed it, see evidence flow down as context.
   **This is the crown jewel vs. rivals** — nobody shows provenance well.
   Time-scrub to see the graph as it stood at any past moment.

4. **Governance / HITL desk** — *decisions waiting on a human.* Not a yes/no
   popup — a first-class inbox of pending `apply_command` approvals, altitude
   promotions, NDA countersignatures, security sign-offs. Each item carries full
   context: what's asked, the evidence, the **blast radius**, who authorized the
   request, and the `chain_hash` trail. An auditable decision desk. (DashPusher's
   HITL decisions live here.) Deepened in [`REVIEW-OVERSIGHT-UX.md`](REVIEW-OVERSIGHT-UX.md): observe-first, decide-through-gateway, quorum seats, NDA attestation gate, passkey step-up.

5. **Evidence / trust ledger** — all evidence across the fleet
   (test/ci/review/benchmark/deployment/security/governance), filterable by
   freshness and kind. Surfaces the stale/superseded evidence silently propping up
   a "done."

6. **Containment** — *the cordon console.* The aspect that should set us apart
   hardest, and the one closest to the operator's own expertise: treat each agent
   as a potentially-hostile process inside a cordon. Show, per session, **what it
   could reach vs. what it did reach** — scope boundaries (file/semantic), network
   egress, capability and secret access, code-path boundary crossings. Flag
   traversals and attempts; fail-closed interventions are first-class — enforced
   by the cordon / microVM, surfaced here and decided through governance, not
   wired to a one-click Dash button (see `RB-4`). This is an
   IDS console for agent behavior, fed by the hypervisor-level tracer — the
   defensive, white/blue-hat framing the suite is built for. Its **observe-only**
   discipline (no interdiction affordance in Dash; a response routes to the HITL
   desk) is spelled out in [`REVIEW-OVERSIGHT-UX.md`](REVIEW-OVERSIGHT-UX.md) §5.

7. **Pieces** — drafts/plans being authored (`PIECES-EDITOR.md`): their share/NDA
   state, attachments, conversion to conversations.

8. **Timeline / replay** — *time as a first-class axis.* Scrub, replay a session,
   and **branch from a past state** — which is exactly the mneme quiesce-and-handoff
   move (`HYPOMNEMA-MOVE.md`) expressed as a UI gesture: fork a new session from a
   handoff point. Rivals have logs; we have replayable, branchable time.

## 4. Modes of navigation & interaction

- **Command palette** — everything addressable by id/ref; keyboard-first.
- **Graph navigation** — spatial walk of the DAG.
- **Worksheets** — the operator composes aspects into a custom board; worksheets
  are pieces (shareable, governed). This is the composability win.
- **Drill / pivot** — click any node, re-center any aspect on it ("lineage of
  *this* change-set", "containment profile of *this* session").
- **Follow / watch** — subscribe to a node; Dash pushes changes (same posture as
  PR subscription).
- **Intervene** — every view offers the *governed* actions available at that node:
  hold, approve, quiesce-and-handoff, re-tension a claim, cut a thread. Actions go
  through the same gateway `apply_command` an agent would use — no privileged
  backdoor.

## 5. Principles (the future-proof spine)

1. **One graph, many aspects.** Views are declarative projections, not screens.
2. **Evidence-first, not status-first.** Everything colored by current, computed
   trust that degrades automatically.
3. **Governance is a surface, not a popup.** HITL is an auditable desk with the
   chain trail.
4. **Containment-native.** Agents are processes inside a cordon; boundary
   behavior is observable and fail-closed.
5. **Time is an axis.** Replay, branch, handoff-fork as ordinary gestures.
6. **Addressable & composable.** Stable refs everywhere; worksheets are
   user-composed, shareable pieces.
7. **Fail-closed, least-privilege UI.** Per-viewer resolution of every node and
   edge (the `PIECES-EDITOR.md` §5 model, applied UI-wide). Uncertainty = hide.
8. **Vendor-neutral.** Workers are adapters; the UX speaks domain concepts
   (session, claim, evidence, decision), never tool brands.
9. **The UI is just a very good governed client.** Anything Dash can do, the
   gateway contract exposes — so it's automatable, scriptable and testable, and
   an agent can drive Dash's own actions.

## 6. Why this out-classes rival agentic orchestration systems

Rivals optimize the *author-a-run* loop and bolt governance on as an afterthought.
Their moatless surface is: a transcript, a task list, maybe a step graph. What
they structurally lack — and what we lead with:

- **Provenance as a navigable first-class lineage**, not a hidden log.
- **Evidence that degrades**, so "done" can't rot silently.
- **HITL as an audited decision desk**, not a modal yes/no.
- **A containment/IDS console** treating agents as cordoned processes — unmatched
  for regulated, security-sensitive, and red-team contexts.
- **One-model/projection composability**, so operators build their own surface and
  the product absorbs new entity kinds without rewrites.

The target customer is not a hobbyist running one agent; it is an operator
governing a standing fleet where accountability and containment are the point.
That is a market rivals have barely entered.

## 7. Migration — strangler, not a literal bonfire

"Throw it away" is the design license, not the rollout plan. Because aspects are
projections over one model, old and new coexist:

1. Stand up the **aspect shell** (projection engine + worksheet host) alongside
   today's console.
2. Port the **Spine** first — it's the most mature surface (rebekah already
   aggregates it) and proves the projection model.
3. Add **Fleet**, **Governance desk**, **Lineage** next (highest differentiation).
4. Add **Containment**, **Timeline/replay**, **Pieces** as their backing feeds
   mature (tracer, mneme move, pieces editor).
5. Retire each legacy screen only once its aspect reaches parity under cross-agent
   dogfood — the same discipline AGENTS.md applies to the Frog cutover.

## 8. Open decisions

- **Organizing metaphor.** The suite already carries weaving (WeftMark: weft/warp)
  and forest (sylvae) imagery; a **loom** reading of the Fleet/Timeline aspects
  (threads of work under tension across a warp of plans and time; the operator
  cuts, splices, re-tensions) is evocative and on-brand. But a metaphor forced
  onto every aspect becomes noise. Recommend: let the loom inform Fleet/Timeline
  visual language only, keep the rest literal.
- **Worksheet query language.** A small declarative DSL over the graph vs. a
  saved-filter builder. Leaning DSL (text, versionable, shareable as a piece).
- **How much of the current console survives step 2** — needs the rebekah
  attach/diff before committing.
- **Containment feed boundary.** How much tracer detail surfaces to a
  non-security operator vs. a dedicated security role (per-viewer resolution helps,
  but the default disclosure needs a decision).
