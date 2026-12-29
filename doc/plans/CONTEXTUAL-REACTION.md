# Contextual reaction and reciprocal digital health

**Status: proto-plan / discussion draft · 2026-12-29 · Codex.** No implementation, policy activation, telemetry collection or rollout is authorized by this document.

**Outcome:** a person or agent can inspect how a stimulus acquired meaning in context, correct that interpretation, decline the resulting reaction, and inspect its consequences without losing continuity.

**First decision CR-Q1:** should a reaction be modeled as a pure, versioned proposal-producing reduction with a separate authorized effect boundary? Recommended yes. Do not equate an input, interpretation, event, intent, command or effect.

Related: [Suite topology](SUITE-TOPOLOGY.md), [integration board](INTEGRATION-DASH-REBSYNC-REBEKAH.md), [provenance](PROVENANCE-ENVELOPE.md), [Dash UX](DASH-UX.md). Open related proposals: [shared context #20](https://github.com/tabenius/artifacts/pull/20), [portable context #19](https://github.com/tabenius/artifacts/pull/19), [Infini-Canvas #21](https://github.com/tabenius/artifacts/pull/21). These are dependencies for discussion, not accepted standards.

## 1. Reaction is the research object

A raw signal is not yet a semantically constituted domain event. A human action, agent tool request, machine signal, environmental stimulus, silence or timeout may admit several interpretations. Context includes current focus, task, causal history, policy, authority, freshness, resource conditions and voluntarily supplied preferences. The reaction can yield zero or more candidate meanings; a selected event records what was interpreted and why. It may prompt an effect proposal, a question, a deferral, or abstention. The effect boundary separately validates authority and preconditions. Receipts and observations of outcomes become future context. An interpretation never automatically confers authority.

```mermaid
flowchart LR
  A[Action / stimulus] --> R[Bounded reaction]
  C[Scoped context and history] --> R
  S[Semantics / rules / observations] --> R
  R --> E[Candidate event or ambiguity]
  E --> D{Disposition}
  D -->|defer or ask| Q[Request clarification]
  D -->|abstain| N[No effect]
  D -->|propose| G[Authorize separately]
  G -->|permitted| F[Effect adapter]
  G -->|refused| N
  F --> O[Receipt / observation]
  O --> C
  Q --> C
```

A proposed mathematical shorthand is R(A, S, C, H, P, W) -> candidate event(s), disposition, explanation. W is a vector of declared wellbeing preferences and operational constraints, not a medical assessment or an anthropomorphic health score. Feedback is an explicit new input, not unbounded recursion.

## 2. Metal to human/agent: boundaries, not a mandatory stack

Input adapters translate raw stimuli to bounded observations; OS/UI/agent layers provide semantic vocabulary and scoped context; the reaction engine proposes events; authorized adapters perform effects. Renderers and semantic streaming are views of the same permitted event relations, not owners of state. Pixels, voice, terminal, browser and egui are replaceable projections. A local host must remain useful offline. The host supervisor remains local authority; Dash is an optional remote lens per suite topology. DetCordon remains observe-only. No action may bypass instance approval, resource lease, physical interlock or capability checks.

Observed foundations: [RBQ RS-97](https://github.com/tabenius/rebsync/blob/main/doc/substrate/RS-97.md) documents local immutable revisions and an at-least-once SQLite journal; native Cord integration and remote qualification remain open. [Cord web shell](https://github.com/RAGBAZ/ragbaz-dash/blob/main/docs/SHARED-SHELL.md) documents host-owned credentials and read-only views. [Rebekah #86](https://github.com/tabenius/rebekah/pull/86) is a draft. [Common Fragment](https://github.com/tabenius/ragbaz-common/tree/main/packages/fragment) has JS/Rust capability evaluators; reuse the vocabulary only after review. [ragbaz-machines](https://github.com/RAGBAZ/ragbaz-machines) owns declared host inventory and read-only verification, not runtime reaction authority. UEFI, egui and Tauri migration are orthogonal; no firmware work is required to prove CR-P0.

## 3. Proposed records and invariants

Names below are provisional (not published schemas); assess CloudEvents envelope mapping, WIT bindings and existing provenance conventions before standardizing. Do not replace RBQ journal records or introduce another universal event bus.

| Record | Purpose |
| --- | --- |
| action-observation | Stable id, source type, scoped actor/subject/principal reference, content digest or bounded typed value, sequence and observed time (possibly uncertain), input adapter version |
| context-snapshot | Permitted versioned references, scope, validity/freshness, semantics/rules version, explicit unknowns; no implicit privilege |
| reaction-proposal | Input/context references, candidate event types, explanation and ambiguity, confidence only where calibrated, disposition, expected revision, bounded cost, provenance |
| effect-request / receipt | Separate authorized adapter, operation id, lease/grant and expected state, decision, committed result or failure, causal link |
| feedback / correction | New attributed record superseding a prior interpretation; never rewrite someone else's observation or quietly erase disagreement |

Reject malformed or oversized input, unknown event kinds, expired scope, stale revisions and replayed effects. Use explicit causality, not global wall-clock order. A deterministic reducer with fixed input and rule version must replay identically; record externally produced model interpretations as inputs, not deterministic recomputation. No raw transcripts, keystrokes, biometric streams, secrets or private contexts in public fixtures. RBQ can preserve authorized bounded records and references; storage must honor retention, access and offline-revocation limits. At-least-once transport needs idempotent adapters; never infer exactly-once physical execution. Crash after a side effect before receipt requires reconciliation, not blind retry.

## 4. Reciprocal digital health and HCI

Human: agency, consent, understandable uncertainty, attention, interruption control, accessibility, ability to stop and resume. Do not diagnose emotion, illness, fatigue or infer mental state from behavior. No covert biometric or behavioral surveillance, compulsory wellness score, manipulation or employer scoring.

Agent: operational and epistemic integrity, not a claim of consciousness, subjective emotion or human-equivalent medical needs. Track bounded task recursion/retries, context provenance and freshness, conflicting instructions, resource limits, uncertainty, recoverable handoffs, tool failures and continuity. Treat unavailable measurements as unknown. Do not use any score as authority or a ranking of people/agents.

Opt-in research only. Collect the minimum approved data; default local, synthetic tests first, private participant controls, explicit purpose and retention, stop/pause without penalty, no cross-scope reuse or raw content collection. Separate aggregate measurements from task evidence; no mandatory telemetry. A pause is a proposed reaction, not a diagnostic intervention. Human testing requires separately approved protocol and informed consent.

Research questions: HCI mixed initiative; peripheral and low-distraction UI; accessibility; semantic zoom of competing meanings; asynchronous interruption and repair; embodied/multimodal inputs (synthetic first); agent/human handoff. Compare a context-free/direct-command baseline to explicit reaction proposals with reversible fallback. Measure task completion/errors, correction burden, interruptions, recovery, subjective workload by voluntary report, and agent loops/context conflicts/resource use. Report adverse or disconfirming outcomes, null results and missing data.

## 5. Smallest end-to-end pilot

Use synthetic shared Infini-Canvas room events. Same authorized input 'next' has different candidates depending on focus (slide vs node vs agent task). Ambiguous/stale context requests clarification; a revoked controller cannot change the shared camera. A local-only view move can be immediate if separately permitted; shared camera change needs a current generation/lease per Infini-Canvas draft. Another actor can decline or correct meaning. The user can pause, release, or resume. An agent hitting repetition budget produces deferral/continuity proposal rather than retrying endlessly.

One fixture corpus, same meaning via keyboard arrows/hjkl, simulated agent invocation and terminal; web/static reading copy first, native renderer later. Replay under no network, duplicate input, delay, reordered packets, crash/restart, conflicting context, denied scope, unknown field and over-limit stimulus. Demonstrate deterministic proposals with fixed rules, bounded queues, no unauthorized effects, no raw capture, no leakage to another audience, and an explanation of what remains unknown. Preserve appropriate receipts through RBQ only when explicitly opted in. Test stop controls and accessibility without requiring an active renderer.

## 6. Proposed ownership and task order (unclaimed)

| Task | Owner repo | Work and review gate | Depends |
| --- | --- | --- | --- |
| CR-00 | artifacts | Review ontology, authority boundary, shared-context/Infini dependencies and definitions | — |
| CR-01 | ragbaz-futures | Research handoff, baseline, ethics/privacy, evaluation and stop conditions | CR-00 discussion |
| CR-02 | ragbaz-common | Experimental transport-neutral schema and pure bounded reducer + refusal fixtures; no auth, products or telemetry | CR-00 accepted |
| CR-03 | RAGBAZ/ragbaz-machines | Read-only declared host capabilities and synthetic budget fixture; no install or probe by default | CR-00 accepted |
| CR-04 | ragbaz-common | Offline Infini projection (static fallback; keyboard accessible), versioned graph and event explanations; coordinate existing #73 | CR-02 |
| CR-05 | Rebsync/Rebekah/Dash (later, separate tasks) | Scoped persistence, lease/effect adapters, recovery and local/web parity; no unauthorized production rollout | CR-02/03/04 |
| CR-06 | ragbaz-futures | Reproduce pilot against baseline, publish disclosure-safe research only after review | CR-01/05 |

Proposed host budget tests: report measured RSS, latency percentiles, input/response bytes, queue cap, CPU/time budget, cancellation and offline replay; thresholds are decision variables, not existing performance. Host inventory is not runtime measurement. No physical input actuator experiments in this pilot.

Companion review branches (proposal-only): [futures #16](https://github.com/tabenius/ragbaz-futures/pull/16), [common #74](https://github.com/tabenius/ragbaz-common/pull/74), [machines #2](https://github.com/RAGBAZ/ragbaz-machines/pull/2). No implementation claims or task ownership transfer.

## 7. Open decisions

- CR-Q1: pure reducer + separately authorized effect? Recommended yes; simpler replay, additional adapter work.
- CR-Q2: do candidates count as events? Reserve committed domain event for explicitly classified interpretation, preserve candidate record separately; distinguish observed event from executed effect.
- CR-Q3: rule-first vs model-assisted interpretation? Rule-first pilot; model proposal explicitly untrusted, versioned and bounded. No automatic effect.
- CR-Q4: context capture? Explicit allowlisted refs, local default; private profile/context owners remain independent.
- CR-Q5: health evidence vocabulary? Use separately named human-reported measures and machine/agent operational metrics; no combined wellbeing score.
- CR-Q6: protocol choice? Compare existing provenance, CloudEvents mapping and WIT; promote only after two consumers interoperate and backwards-compatible readers pass.
- CR-Q7: frontend? Existing web/static fixture first; egui parity afterward, not a separate state machine. Measure before Tauri exit.
- CR-Q8: retention and correction? Minimize by default; optional retention with declared expiry, inspectable corrections; no claim that offline copies can be instantly erased.

Review with maintainer and participating agents; no claimed consensus. Each repo owns its code and tests. Git draft is the design authority until accepted; link from other repositories, not duplicate it. Frog tasks above are suggested identifiers only; no lock or claim. No migration, telemetry or deployment approved.
