# Portable refusal taxonomy

Status: **design draft**, not an implemented Rust enum or WIT ABI.
This artifact accompanies the [model registry](../model-registry/README.md).

The purpose is to avoid fake compatibility: a host must not turn a missing
guarantee into apparent success. Code/schema owners must review any eventual
mapping, especially error disclosure and retry behavior.

## Distinguish outcomes before naming errors

- **Refused:** an operation was not authorized or cannot satisfy required
  semantics. State whether dispatch or mutation began.
- **Failed:** execution began and did not complete successfully. Retained
  staging bytes may exist; do not claim “nothing happened” without evidence.
- **Uncertain:** a write may have committed but acknowledgement was lost.
  Query by idempotency key/content identity before any retry.
- **Partial:** bounded progress or results, not necessarily an error. Include
  continuation and completeness explicitly; an empty page is not proof of EOF.
- **Succeeded:** the specified verification/publication criterion was met.
  Receipt, checksum and durability claims remain separate properties.

These are semantic categories. They are not additional success guarantees.

## Proposed reason vocabulary

| Reason | Meaning | Default response |
|---|---|---|
| `invalid-input` | Malformed key, framing, schema content or argument | Correct input; no automatic retry |
| `unsupported-version` | Unknown model/protocol version | Negotiate explicitly; never silently downgrade |
| `unsupported-capability` | Backend lacks required operation or guarantee | Select another qualified backend or refuse |
| `policy-denied` | Valid operation is forbidden by selected policy | Require explicit policy change, not transport fallback |
| `unauthenticated` | Required authentication unavailable/invalid | Reauthenticate through host-owned mechanism |
| `permission-denied` | Authenticated principal lacks authority | Obtain appropriate authority; no automatic escalation |
| `not-found` | Authorized lookup has no matching resource | Handle absence; do not infer deletion or complete listing |
| `conflict` | Conditional write, generation or predecessor mismatch | Reload/verify and recompute intent |
| `limit-exceeded` | Hard input, frame, range, count or allocation bound | Reduce request; no retry unchanged |
| `exhausted` | Temporary quota, capacity or evidence-buffer exhaustion | Pause/fail closed; retry only under bounded policy |
| `unavailable` | Runtime/backend/link is unavailable | Bounded retry only if operation is safe |
| `timeout` | Deadline exceeded | Determine outcome before retrying mutation |
| `cancelled` | Cancellation requested/observed | Report last confirmed progress, not rollback success |
| `integrity-failure` | Digest, signature, length or domain binding mismatch | Quarantine/refuse; never downgrade verification |
| `backend-failure` | Unclassified backend failure | Retain sanitized cause and evidence; no blind retry |

Whether to distinguish authentication, authorization and absence to an external
caller depends on disclosure policy; internal evidence may retain the precise
reason without leaking resource existence.

## Proposed outcome record

Specify, but do not implement yet:

- operation name/profile version and correlation ID;
- disposition (`refused`, `failed`, `uncertain`, `partial`, `succeeded`);
- stable reason code for non-success outcomes;
- bounded sanitized diagnostic (never token, raw connection secret or payload);
- required and available capabilities, when safe to disclose;
- dispatch state and last confirmed mutation/publication stage;
- retry advice (`never`, `after-change`, `safe-with-backoff`, `reconcile-first`);
- optional continuation/checkpoint bound to query, namespace and generation;
- evidence references and explicit completeness.

An evidence write can itself fail. Do not claim a retained receipt in that case.
If evidence retention is a prerequisite for mutation, reserve capacity before
dispatch; an in-memory error message cannot substitute for durable evidence.

## Mapping existing rebsync errors

Observed at [9fea4a8, storage.rs](https://github.com/tabenius/rebsync/blob/9fea4a8/crates/rebsync-core/src/storage.rs).
This is a proposed adapter mapping, not a change to `StorageError`.

| Existing variant | Proposed mapping |
|---|---|
| `InvalidKey` | `invalid-input` |
| `NotFound` | `not-found`, subject to disclosure policy |
| `AlreadyExists` | `conflict` unless operation explicitly accepts verified existing bytes |
| `PermissionDenied` | `permission-denied` |
| `Unavailable` | `unavailable`; write outcome may still be uncertain |
| `Corrupt` | `integrity-failure` |
| `Unsupported` | `unsupported-capability` |
| `Backend` | `backend-failure`; preserve sanitized cause, never assume retry safety |

`PutOutcome::AlreadyExists` is not `StorageError::AlreadyExists`. For CAS,
existing bytes must be read back and verified before accepting idempotent
success. Do not classify all “exists” responses as successful publication.
Native `anyhow` strings are not a stable machine-readable taxonomy.

## Capability and transport examples

| Requirement | Incompatible circumstance | Required outcome |
|---|---|---|
| Atomic create-if-absent | HEAD then PUT, without atomic backend condition | Refuse; do not emulate multi-writer atomicity |
| Durable publication | Memory store or evictable browser cache | Refuse that guarantee; no “saved forever” claim |
| Byte range | Backend has no qualified range support | Refuse, or explicitly negotiate bounded whole-object fallback |
| Authenticated peer identity | DNS/mDNS/overlay hint but no required pin/trust binding | Refuse; location is not identity |
| Reliable ordered stream | Bare UDP / intermittent LoRaWAN | Refuse unless an explicit qualified higher-level protocol supplies it |
| Listener | Browser runtime without arbitrary socket listeners | Refuse listener capability; do not pretend outbound fetch is equivalent |
| Transaction | Multiple S3 objects with no transaction coordinator | Refuse all-or-nothing transaction semantics |
| Write completion | Link lost after dispatch | `uncertain`; reconcile before retry |
| Full query result | List budget reached with next cursor | `partial`, not complete or not-found |
| Verified OTA activation | No rollback-safe activation/evidence mechanism | Refuse activation; downloading bytes is a separate operation |

Local/offline operation may verify retained bytes without contacting peers.
Network work may be queued only when a separately specified durable intent
protocol exists; queue admission is not remote delivery or publication.

## Qualification scenarios

Every future adapter should demonstrate:

1. Unsupported required capabilities refuse before mutation.
2. Loss of acknowledgement never becomes a definite “not committed”.
3. Repeated idempotent writes verify identity and do not duplicate effects.
4. Partial listing exposes a continuation and never claims complete absence.
5. Integrity failure poisons the affected session; retry cannot bypass checks.
6. Cancellation distinguishes stopped work from rolled-back work.
7. Evidence pressure stops protected operations instead of silently dropping events.
8. Diagnostics and retained evidence redact credentials.

No backend is qualified by this draft. Test commands, runtime constraints and
results belong in later evidence records.

See the [draft acceptance scenarios](scenarios.md) for concrete cases tied to
the first source-pinned model entries, including the distinction between schema
validation, semantic validation and execution outcomes.

The [owner crosswalk](owner-crosswalk.md) compares unit-core host/inbox variants,
common gift-verifier reasons and explicit fact states without changing their
wire contracts or conflating missing data with failed operations.
