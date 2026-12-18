# P0 substrate convergence

> Later [registry reconciliation](../../model-registry/reconciliation.md)
> confirms exact vendor equivalence but records an inbox WIT syntax blocker:
> its unescaped `record` method does not parse with wasm-tools 1.259.0.
> Shared-fixture/native tests below must not be read as WIT ABI qualification.

Source observations: unit-core 70eff1d / inbox contract merged 186e334;
RebSync 14636c4; Frog c7d3a78. The unit host WIT and JS provider, inbox WIT
and conformance fixture, and Frog observation fixture are exact vendored
copies, with source revisions in platform-source.lock.json.

## Interfaces

ragbaz:host@0.1.0 is the low-level host boundary: entropy, clocks, raw
object storage, HTTP and identity. The upstream arch-none pilot imports
only ragbaz:host, not WASI. Reuse this rather than introduce another raw
host ABI. The synchronous JS provider reports asynchronous backends
unavailable. The builder's asynchronous IndexedDB adapter is intentionally
not substituted into those synchronous imports. JSPI or explicit async
job mediation is future work.

The higher-level ragbaz:substrate content-read/content-write resource
contract is the correct capability boundary for authorized content access.
content-session.js provides an async JS subset of these semantics using
verified original-byte references, exact ranges and caller credit, staging
with digest/size checked commit and immutable recipe identity. It uses
the existing bounded JSON ChunkRef/BlobRecipe values, not the canonical
WIT ABI; unsupported physical pack placement/publication refuses.
No universal frame size, no arbitrary backend keys or filenames exposed.
The selected in-memory capability is host-owned, not a remote access API.
Reads verify whole material in bounded memory; not zero-copy streaming.
Publication is not durable and no cryptographic attestation is created.

## Browser storage

The IndexedDB implementation deliberately commits source archive, chunks,
recipes and selected root in one transaction. Explicit UI opt-in; replacing
the selected source does not preserve old roots. Restore compares a
verified snapshot to the original archive's reparsed recipe inventory.
Tampering with both bytes and unanchored metadata is not authenticated;
a trusted external digest is still required. No encryption or cross-origin
sharing. Browser storage eviction or cleared profiles can lose all data.
This is the P0 local single-root profile, not a production backup store.
OPFS, multiple roots, eviction protection, remote encrypted mirroring,
quota telemetry and receipts remain separate host extensions.

## Transaction and coordination

BrowserInbox implements the same transaction pattern as unit-core SQLite:
receipt+waiting atomically, conflict on reuse with differing event,
idempotent additive states, bounded pending/replay, explicit sequence
ack and restart replay. The browser profile accepts only already validated
safe-integer JSON objects, refusing unsupported numbers; full-width
transport decoding remains a separate codec. The adapter has no dispatch
authority or remote acknowledgement and is not connected to the builder
job runner. It is tested against unit-core's actual shared fixture.
Frog's D1 plan translation executes the whole approved batch as one host
transaction. Its event mirror identifies events by workspace/remote_id and
its migration checkpoint reconstructs expected state independently.
Do not collapse these into the unit inbox's UUIDs or imply Frog task claims
from a receipt. The vendored Frog fixture is observation-only.
Future adapter: native SQLite or D1 / IndexedDB plans, identical semantic
operation IDs and separately enrolled inboxes. No arbitrary SQL from
an uploaded artifact.

## Offline source capsule

The release set preserves both npm lockfiles and one explicit host cache.
CI extracts both source and cache into independent directories and repeats
npm offline install and byte comparison of builder ZIP. The cache's exact
digest and host are recorded and included in independent WeftMark verifier
output. No Git checkout or global npm cache is needed for this test.
This is a dependency closure for the tested host, not a bootable capsule;
the OS, Node/npm, native build tools and Python WeftMark dependency closure
are not in this package. The Rust component evaluation remains separate.

## Follow-on: retained roots and jobs (alpha)

Database version 2 adds selection and jobs stores without deleting v1 roots.
Legacy selected-source remains readable. New roots are immutable and keyed by
domain, chunk size and original archive digest. At most eight retained roots;
same-domain chunks are reused only when exact bytes agree. A new ingestion
still receives a fresh domain by default. No automatic GC or cross-domain
deduplication. Explicit erase-all refuses while retained jobs exist.

Retained builds are opt-in. The selected root and exact installed builder
source identity are pinned in the event. Job receipt and waiting state are
committed atomically in the same IndexedDB transaction. Web Locks serializes
execution across tabs; unavailable locks refuse. Running state after a crash
can be explicitly resumed under a newly acquired lock. Output and completion
state commit together after digest/inventory verification. Completed results
are reverified on read. Local failures are recorded without private paths;
retries remain bounded. Local inbox changes are never acknowledged remotely.
Erasing jobs erases local event history, not source roots; the sequence
counter is retained. No arbitrary uploaded program or automatic dispatch.
The execution fence is not a distributed lease or a Frog task ownership
claim. Output integrity is not independently authenticated provenance.

This is a local multi-root retention profile, not durable disaster recovery.
There is no encrypted replica, per-root GC or automatic migration of legacy
root IDs. Browser quota and origin eviction remain material.

New roots verify their derived identity at restore. The legacy root ID is an explicit exception. Completed outputs may be retrieved under a newer builder after verifying recorded identities; resuming computation requires the originally pinned builder. A v1 database upgrade is additive and qualified with a real browser fixture. Cross-tab lock contention does not modify job state.

## Reconciled authoring and fleet boundary

The installed Atlas profile accepts exact selected UTF-8 Markdoc manuscript
bytes, creates a deterministic capsule from verified embedded inputs, and can
export that source capsule. It does not import arbitrary code or transfer a
Pieces draft automatically. Dash's /artifact-builder/ shared-origin mount
disables retention and URL ingestion; standalone builds keep opt-in local
retention. This is a conservative host policy, not cryptographic account isolation.
Read sessions reserve aggregate verified-object bytes before reading and release
on end or cancel. The portable substrate report uses the exact pinned common
validator and exposes no paths, credentials, or health claims.

The 0.2 WIT record is now exercised through the portable Rust component
probe (including maximum u64 and absent values). The async content-resource
adapter converts exact WIT values, enforces separate grants and returns bounded
typed errors; synchronous embedding and generated host-resource glue remain
unqualified. Pack, placement, backup and transfer interfaces are not emulated.

## Explicit substrate guarantees (capabilities/1)

The runtime descriptors in `src/capabilities.js` are mandatory for the
builder adapters and exposed in the UI. No generic host may inherit stronger
claims from a storage engine. Limits describe admitted logical payload size
(archive or JSON body as stated), not free capacity; quota can still refuse.

| Substrate | Atomic creation | Durable | Range | Transactions | Max logical payload | Encryption | Recovery |
|---|---|---|---|---|---|---|---|
| VFS | serialized put | no | no | no | configured budget and recipe bound | no | explicit verified snapshot |
| Scoped sessions | immutable staged chunk | no | verified buffered | no | stage budget, chunks ≤64 MiB | no | none |
| IndexedDB source | yes | no | no | source/root/selection | 32 MiB ZIP | no | local verified restore |
| IndexedDB inbox | UUID receipt | no | no | receipt/state/ack | 256 KiB JSON | no | local replay |
| IndexedDB jobs | job receipt | no | no | job/output + inbox | 32 MiB ZIP | no | explicit retry/verified retrieval |

No row promises independent recovery. The origin may be cleared or evicted.

The hosted report marks retained browser substrates unconfigured; standalone retention remains opt-in.
