# Refusal scenarios — draft acceptance matrix

These are proposed conformance scenarios, **not an implemented test suite**.
Observed owner behavior is pinned to the registry's
[evidence revision](../model-registry/evidence/rebsync-38ed375.md).
Proposed reason strings are not existing owner API codes.

| Scenario | Stage / proposed classification | What evidence must establish |
|---|---|---|
| Chunk domain is uppercase or digest malformed | Decode / `invalid-input` | No storage request dispatched |
| Reference is valid but outside caller-selected domain | Authorization / `permission-denied` | Scope checked before reading; resource existence not leaked |
| CAS write on backend without atomic create or ranges | Pre-dispatch / `unsupported-capability` | No pretend HEAD+PUT atomicity; no publication |
| Existing same-size object has wrong digest | Verify / `integrity-failure` | Not accepted as idempotent success |
| Recipe passes JSON Schema but size/chunk arithmetic fails | Semantic validation / `invalid-input` | Rejected before chunk I/O; no fallback to schema-only validation |
| Recipe has unknown discriminator | Dispatch / `unsupported-version` | Opaque retention, if authorized, is separate from semantic acceptance |
| Receipt has wrong trusted signer or bad signature | Authentication / refusal | No publication; disclosure policy determines external reason |
| Checkpoint identifies valid but different chain/domain | Scope verification / refusal | No successful retained-anchor claim |
| Different receipt wins same immutable sequence slot | Publication / `conflict` | Winning entry remains untouched; no blind overwrite |
| Connection breaks after publication request was sent | Execution / `uncertain` | Reconciliation required; cannot assert rollback or safe blind retry |
| Budget reached before complete listing | Result / `partial` | Continuation and `complete:false`; no complete absence inference |
| Cancellation races with commit | Execution / cancelled or uncertain | Report last confirmed state; cancellation is not rollback |
| Evidence capacity unavailable before protected mutation | Pre-dispatch / `exhausted` | Mutation refused if retained evidence is a prerequisite |
| Receipt history exists, but newest tail unknown | Observation / limited success | Verify exact supplied anchor only; no claim that history is complete |

## Decoder-policy decision still required

Missing `previous` in a receipt is a schema/decoder parity question, not yet a
settled portable refusal. Register the owner's decision and fixtures before
assigning a normative acceptance/refusal outcome.

## Required record for each future test

- Source revision, runtime and backend configuration.
- Exact input digest, operation, selected scope and required capability set.
- Whether dispatch began, whether mutation may have happened, last confirmed stage.
- Expected disposition and reason; sanitized actual outcome.
- Retained evidence references, completeness and reconciliation procedure.

Only mark a row implemented after the owning test and retained evidence exist.
Existing owner errors may require typed adapters; matching diagnostic strings
is not a stable conformance test.
