# Provenance altitudes — drafts, plans, tasks, change sets

Status: **draft design, both §7 decisions resolved; still draft pending review.**
How intent at different altitudes relates as provenance: a draft is refined into
a plan, a plan is decomposed into tasks, a task is realized by a change set, and
change sets may be grouped into a set (epic/release). Uses the shared
`PROVENANCE-ENVELOPE.md` (co-located in this directory). Advice, not yet settled
contract.

Ownership: this and the other design docs in `doc/plans/` are owned by the
`artifacts` repo for now — the interim home for drafts and plans until a durable
store exists in rbq / rebsync / r2. See `doc/plans/README.md`.

## 1. The altitudes

| altitude | what it is | trust | lifecycle |
|----------|------------|-------|-----------|
| **Draft** | raw intent: an idea, a prompt, a proposal, often agent- or externally-authored | **untrusted** (treat like historical transcript text) | upstream; not governed |
| **Plan** | structured, accepted intent, decomposed into work | governed (reviewed/accepted) | the first WeftMark-native governed artifact |
| **Task** | a committed unit of work | governed | binds to a change set |
| **Change Set** | the code realization (existing `ChangeSet`) | governed | `planned→active→review→merged→closed` |
| **Change-Set Set** | first-class grouping over change sets (epic/release); `binding: aggregate` (default) or `atomic` | governed | §7.1 |

## 2. Edges (all in the shared envelope)

```
plan        refines      draft          (plan → draft)
task        decomposes   plan           (task → plan)
change set  realizes     task           (change set → task)
set         groups       change set     (set → change set)
```

All four are **downstream → upstream** and are **many-to-many**: a plan may
refine several drafts, a task decompose several plans, a change set realize
several tasks, a set group many change sets. The ancestry is a DAG, not a tree.
Do not add per-altitude parent fields; these are ordinary envelope edges with the
relations above.

## 3. Drafts stay upstream; WeftMark stores the edge

A draft's **body** lives where it was authored (sylvae / opencode / Frog / a
human note). WeftMark stores only the `refines` edge from the plan to a
`<scheme>:<id>` node ref for the draft — not the draft text. Rationale:

- Drafts are untrusted intent; keeping their text out of the governed ledger
  keeps the untrusted-content boundary clean (same posture mneme takes with
  historical transcripts).
- The plan is the first governed artifact: promoting a draft to a plan is a
  **fail-closed event** through the gateway `apply_command`
  (`altitude.promote`), recording `authorized_by` + `chain_hash`. Promotion is
  where a human (or a governed agent) accepts the intent.

## 4. Binding is explicit, never inferred

Every altitude edge records the authorizing actor and an identity/content hash,
exactly as Frog already refuses slug-equality as import provenance. A `realizes`
edge between a task and a change set is written when the binding is made, not
derived from a matching title. This is the integrity teeth: the DAG cannot be
back-filled by guesswork.

## 5. Evidence flows down as context, not up as proof

This is the load-bearing rule. Evidence attaches at the altitude where it is
produced (almost always the change set) and is **computed upward**, never
asserted upward:

- A change set's standing comes from its own evidence (existing behavior).
- A task's "done" is **derived** from its realizing change sets' *current*
  evidence. The task asserts nothing on its own.
- A plan's progress is derived from its tasks; a draft's is meaningless (it is
  intent, not work).
- A set's readiness is derived from its grouped change sets.

So "the plan is complete" is always a rollup over descendants' current evidence,
and it degrades automatically when a descendant's evidence goes `STALE` or
`SUPERSEDED`. This matches WeftMark's "counts, not accomplishments" and mneme's
"a recorded claim is not proof."

## 6. Supersession propagates by policy, not cascade

Reuse the existing `supersede` / `SUPERSEDED` machinery at every altitude:

- Superseding a plan does **not** auto-abandon its tasks/change sets. Their
  `decomposes`/`realizes` edges to the old plan are marked *needs-rebinding*, and
  a governed decision (`apply_command`) re-parents them to the new plan or closes
  them.
- A superseded draft leaves its plan intact (the plan is already governed); the
  `refines` edge simply points at a superseded node.
- No silent cascades: every re-parent or close is an authorized, chain-recorded
  event.

## 7. Decisions (resolved)

### 7.1 A change-set set is first-class — but set-level evidence is optional and sparse

A set is a first-class entity for **everyone** (stable id, membership, optional
lifecycle). Whether it carries *its own* evidence depends on one flag, because
the answer is "sometimes yes, mostly no":

```
set.binding = aggregate | atomic        # default: aggregate
```

The discriminator is **do the members ship atomically?**

- **`aggregate` (the majority).** A convenience grouping: a sprint, "the three
  fixes for one reviewer", a board column, a label. Members are independent;
  evidence lives per member; the set is a *lens* — a filter and a status rollup,
  nothing more. A set never carries its own evidence here.
- **`atomic` (the minority).** Members ship together and the set has evidence
  that **no single member can produce**:
  - a **release/train** — integration/e2e across all members, a security
    sign-off on the *combined* surface, the deployment of the *assembled*
    artifact, a release attestation/SBOM;
  - a **coordinated migration** (schema + code + backfill) where each member is
    individually unsafe and only "all applied, migrates clean" is real;
  - a **split refactor** where "builds/passes with the whole stack applied" is
    true of the union, not of any member in isolation.

Non-inheritance holds, exactly as elsewhere in this model: set-level evidence
never substitutes for member evidence, and member evidence never satisfies a
set-level gate.

**Data model vs. surface — kept deliberately different:**

- *Data model:* reuse the existing `Evidence` object with `SubjectKind` extended
  to `change_set_set`. Set-level evidence is always **permitted**; it is only ever
  **required** for `atomic` sets, by policy. One flag, no second entity type, no
  new evidence machinery.
- *Tools / GUI:* progressive disclosure driven by `binding`. An `aggregate` set
  shows only a rollup (worst-of-members) and offers **no** set-evidence
  affordance — surfacing one would just invite a faked green. An `atomic` set
  gets a distinct set-level evidence panel and a real ship-gate, shown
  *separately* from the member rollup so neither masquerades as the other. On the
  CLI, `weftmark set evidence …` errors on an `aggregate` set ("this set is an
  aggregate; attach evidence to a member") — the refusal teaches the model.

First-class in the data model for all; evidence surface exposed only where
`binding: atomic`.

### 7.2 Native in WeftMark; Frog is one source among several — resolved

Drafts/plans are modelled natively in WeftMark via this envelope. Frog is **one
draft/plan source among several** (the other shipped source today is the native
`weft-task-v0` plan importer); its existing provenance-binding becomes the
`refines` / `decomposes` edges. Extending Frog upward to *own* drafts was
rejected — it would tie the altitude model to one planning tool, which the
envelope exists to avoid.

Note on Frog self-sourcing: Frog is wired **read-only** (snapshot → receipt →
projection → promote), with an explicit loop guard — WeftMark-origin Frog tasks
cannot be re-imported — and no write-back path (`AGENTS.md`: "Never write Frog's
database directly from WeftMark"). So a Frog database tracking any project,
Frog's own development included, can be a plan *source* via import; it can never
become a two-way loop.

## 8. Naming

Keep the altitude relations **technical** (`refines`, `decomposes`, `realizes`,
`groups`). The suite already carries two metaphor frames — memory (Anamnesis, for
session recollection) and botanical (graft/transplant, for code movement). A
third metaphor for altitudes would be noise; plain relation names read best in
the DAG and in code.
