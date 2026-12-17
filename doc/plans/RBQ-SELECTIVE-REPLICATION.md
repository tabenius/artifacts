# Selective replication with rbq, Dash and R2

**Draft for discussion · 2026-12-17 · Codex proposal**  
**Outcome** — Keep selected work recoverable offline on a low-memory device
over a connection that frequently drops. Explain every transfer and refusal.  
**First decision (Q1)** — Should the first release select an exact Git
snapshot and prove recovery before introducing automatic subscriptions?

## A first journey

A developer selects three repositories and the shared plans on a Chromebook.
The source laptop publishes a new Git revision while the Chromebook is offline.
On reconnect, Dash shows the revision and the estimated cost. The operator
chooses one repository. A local peer disappears halfway through the transfer.
The next run checks local bytes and requests only missing chunks from an
authorized replica. With all networks disabled, the operator restores into a
fresh directory, compares branches and tags and can explain which copy supplied
the data. The live working tree stays untouched.

Start with one repository and one pinned revision. Extend this journey to a
collection only after the single-revision test passes.

## What exists today

- [Repository sync at the reviewed revision](https://github.com/tabenius/rebsync/blob/d8140f58de811620804bfe419bbb979ac0b933fa/crates/rbq-native/src/repository_sync.rs)
  accumulates a remote inventory capped at 10,000 keys before pull filters
  layers. A large unrelated layer can block a small request. The cap is a
  safety limit. Raising it would increase memory pressure.
- [Git layer](https://github.com/tabenius/rebsync/blob/d8140f58de811620804bfe419bbb979ac0b933fa/crates/rbq-native/src/gitlayer.rs)
  records bases, prerequisites and refs. [Layer manifests](https://github.com/tabenius/rebsync/blob/d8140f58de811620804bfe419bbb979ac0b933fa/crates/rbq-native/src/layer.rs)
  have deterministic keys. An exact selection can start there.
- [RebSync #69](https://github.com/tabenius/rebsync/pull/69) and
  [Dash #68](https://github.com/RAGBAZ/ragbaz-dash/pull/68) exercise local
  chunk reuse and branch recovery against emulated R2. Production recovery
  and peak memory on the device remain unverified.
- [Artifact arrivals and watch](https://github.com/tabenius/rebsync/blob/d8140f58de811620804bfe419bbb979ac0b933fa/docs/DASH-CLI.md)
  provide a useful event pattern. A Git publication feed and a durable
  subscription runner still need an explicit contract.

## Model and ownership

| Record | Identity and responsibility |
|---|---|
| Artifact and revision | The owning application supplies stable identity and immutable revision. A path or remote URL can be an alias. |
| Representation and recipe | The exporter describes exact bytes and reconstruction dependencies. A preview, bundle and encrypted copy can differ. |
| Replica | RebSync records backend, namespace, authorized domain, physical failure domain, digest and observation time. |
| Subscription | Device-local desired availability, selector, policy version, allowed sources, destination and budgets. |
| Plan and transfer | rbq pins the resolved revision, manifest digest, required objects and authorized destination. Execution progress persists separately. |
| Receipt | Record the subject, scope, verifier, time and result. Distinguish object integrity, complete local reconstruction and tested restore. |

Use [the provenance envelope](PROVENANCE-ENVELOPE.md) for lineage. Preserve
[content anchors across repositories](PROVENANCE-CROSS-BOUNDARY.md) and
[explicit plan/task bindings](PROVENANCE-ALTITUDES.md). A lineage edge alone
never causes a download. Resolve [attachments](PIECES-EDITOR.md) per viewer.
Receiving a [handoff](HYPOMNEMA-MOVE.md) never starts a successor session.

### Storage boundaries

Keep application exports above the recipe and chunk layer. Resolve physical
placements through local backend configuration. Dash mediates account access
to R2. A laptop and its same-disk object server count as one failure domain.
Deduplicate only inside an authorized domain. Preserve existing source
namespaces and layer keys during migration.

Reuse [transfer intents and verified prefixes](https://github.com/tabenius/rebsync/blob/d8140f58de811620804bfe419bbb979ac0b933fa/docs/transfer-checkpoints.md)
where exact recipes exist. Their experimental local semantics do not provide
remote authorization. A cached receipt alone cannot prove current availability.
Before automatic private cloud uploads, require client-side encryption, key
recovery on a second device and an explicit policy for metadata disclosure.
Refuse a plaintext fallback when encryption is required.

## Operator experience

Proposed CLI syntax, subject to review. Keep existing whole-layer commands.

```sh
rbq repository snapshots --source-id laptop-a --layer git --label project
rbq plan --source-id laptop-a --git-snapshot "$ID" --json
rbq pull --plan "$PLAN_ID"
rbq explain "$PLAN_ID"
rbq subscribe collection:ragbaz-plans --mode metadata
rbq subscriptions
rbq queue
rbq sync --once
```

Show the resolved source, exact revision, base count, missing bytes, temporary
disk estimate, verification level and blocking reasons. Separate unknown costs
from zero. A preview may read authorized metadata but must disclose network
use and never enqueue work. Offline previews use dated cached observations.
Expose the same records as JSON and bounded JSON Lines for automation.

Apply [Dash's shared graph approach](DASH-UX.md) through four saved views.
Library shows what can be discovered. Transfers shows progress, pause, retry
and reasons. Preservation answers what would be lost if a device failed.
Subscriptions previews matches, dependencies, cost and retention before opt-in.
Start with paginated tables, arrow keys and hjkl. Load graphs on demand.
A shared worksheet may offer a selector. Importing it cannot activate a job.

## Planning and execution

1. Resolve an alias or latest once within a source and authorization scope.
   For discovery, page only the selected snapshot prefix. For an exact ID,
   fetch its manifest directly. Reject ambiguous identities. Pin the selection
   so a newer arrival cannot silently change an approved plan.
2. Walk every Git base, including refs-only links, within the authorized source
   and project. Check schema, key, digest, chain limits, cycles, prerequisites
   and cumulative costs. Reject scope changes and unbounded expansion.
3. Stage validated metadata in a private local index. Deduplicate required
   chunks on disk. Check existing bytes by length and digest. Fetch missing
   chunks, validate before atomic publication and publish complete manifests
   base first. Preserve conflicting local objects and report them.
4. Recheck authorization and budgets on resume and before changing source.
   Accept a substitute replica only for the same pinned content within the
   permitted domain. Keep the last known recoverable revision through failure.
5. Verify the Git chain and refs. Report restore-tested only after a real
   isolated restore. Git LFS objects, uncommitted edits and external
   attachments require separate coverage. Never infer their preservation.

## Subscriptions and priorities

Illustrative local policy, with synthetic identifiers and proposed limits.

```yaml
schema: rbq.subscription.v1
id: portable-project
select:
  source: laptop-a
  layer: git
  label: project
mode: latest
destination: private-local
automatic: true
priority: subscribed
allowed_replicas: [local-peer, private-r2]
metered: ask
daily_budget_mib: 100
min_free_mib: 2048
retain_verified: 2
```

Modes progress from observe, metadata and preview to latest recoverable,
bounded history and mirror. Include required reconstruction dependencies.
Leave related conversations, optional attachments and executable actions out
unless independently selected and authorized. Pausing or unsubscribing stops
future work. Pruning requires a separate decision and must protect dependencies.

Store policy versions, per-feed cursors, jobs and reasons in local SQLite.
Commit queued work and cursor advancement together. Deduplicate replayed events
by subscription version, pinned revision and destination. Recover from cursor
gaps by bounded reconciliation. Use jittered backoff and distinguish revoked
access, transient network failures, integrity failures and exhausted budgets.

Apply authorization, encryption, power, disk and network rules first. Then
order eligible work by imminent loss, interactive recovery, sole-copy
preservation, subscriptions, optional history and maintenance. Within a class,
favor completing a recoverable chain and older requests. Age deferred work
without bypassing hard restrictions. Make manual priority changes visible.

For low-memory trials start with one transfer, 50-entry pages, 64 KiB Git
chunks and a 4 MiB SQLite cache. These are tuning hypotheses. Measure peak
memory including Git children, idle memory, scratch space and retransmitted
bytes. Compare scheduled one-shot runs with an idle service on the device.

## Delivery and acceptance

| Stage | Owner | Evidence required |
|---|---|---|
| P0.1 | RebSync | Select one snapshot with more than 10,000 unrelated keys. Trace requests to prove no full-source scan. Reject missing bases and cycles. |
| P0.2 | RebSync and Dash | Interrupt, restart, remove one cached chunk and fetch exactly that chunk. Reject same-size corruption. Restore offline and compare refs and file bytes. |
| P0.3 | RebSync | Persist queue and policy. Replay arrivals, revoke a credential, exhaust a budget and restart. Demonstrate no duplicate job or unauthorized fallback. |
| P0.4 | RebSync and Dash | Recover encrypted private data on a second device. Show failure with a missing key and no plaintext upload. |
| P1 | Dash, Pieces and artifacts | Preview and subscribe to this directory. Change one document. Show provenance, cost and independent offline recovery from a fresh inbox. |

Keep Git as the shared home until the maintainer decides otherwise. Selecting
a Git snapshot may expose the whole repository history. For a plans-only
subscription, export authorized document revisions and a collection manifest
separately. Test that unrelated repository content stays out.

## Open decisions for the maintainer, Claude and Codex

| ID | Question | Codex starting position and trade-off |
|---|---|---|
| Q1 | Exact snapshot or general selector first? | Exact snapshot first. It proves recovery quickly but postpones richer discovery. |
| Q2 | Who owns subscription policy? | Device-local enforcement with optional Dash templates. This tolerates outages but requires explicit reconciliation across devices. |
| Q3 | What does latest mean when verification fails? | Keep the prior verified revision available and surface the failed candidate. This costs extra disk. |
| Q4 | What should the Chromebook fetch by default? | Metadata for authorized collections, explicit opt-in for content. This saves bandwidth but requires preparation for offline use. |
| Q5 | How should the plans collection be distributed? | Start with a paths-only export pinned to a Git commit. Preserve original links and defer Pieces cutover until recovery is proven. |

Reply by question ID with alternatives and a test that would distinguish them.
No maintainer decision or Claude review has been recorded yet.
