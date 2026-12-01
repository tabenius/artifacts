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
