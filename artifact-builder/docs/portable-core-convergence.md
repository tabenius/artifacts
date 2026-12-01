# Portable core convergence — 2026-12-01

> Historical revision-specific evaluation. See the later
> [contract reconciliation](../../model-registry/reconciliation.md) for
> common/unit-core ownership, additive upstream solutions and remaining gaps.
> In particular, the inbox WIT parser blocker is not detected by Rust tests.

## Actual upstream sources

RebSync `ba28776a5ee6ed92c8f4e097a846a1d74e2676cc` separates rebsync-core (portable semantics) from
rbq-native (filesystem, native sockets, servers, process and keyring).
Core includes MemoryObjectStorage, domain-scoped Cas, BlobRecipe,
pack/placement, receipts, transfer, recovery, evacuation and gift
signature verification. Its default features are empty. The optional
unit-core feature is portable; the SQLite inbox is native. Both browser
wasm and WASI checks are in upstream CI.

ragbaz-unit-core `a3de13c7147959ebf16182ad1f7911bc9eea84ea` provides the control-plane vocabulary:
Event/EventState, ResponseMeta/BlobRef, PluginManifest, SyncPage,
VersionSelector, TypeRegistry, MachineId and CapProbe. Native identity
and SQLite inbox are feature-gated. RebSync currently pins the older
unit revision 84857388b4a25d5455a43e156c5e689f3bdcfa58. This evaluation
uses the latest unit crate directly and leaves the upstream pin unchanged,
so it does not silently introduce two enabled versions of the dependency.

## Actual reuse in this branch

The previous eight RBQ JSON contract/vector files are byte-identical to
latest upstream. Added raw pack, receipt checkpoint, backup/recovery,
evacuation and existing WIT contracts as exact copies. The component
probe calls actual Rust Cas, MemoryObjectStorage, blob::ingest, blob::verify,
BlobRecipe::recipe_id and VersionSelector::is_alias. Its new narrow WIT
API imports the existing substrate fixed-recipe record. CI builds native,
browser-target core and WASI component, then uses Jco to compare the
actual component against the JS VFS, including empty and fragmented blobs.
The existing builder remains JS-first pending qualification and size,
latency, memory and offline compatibility measurements. This is not a
production component replacement. The probe does not publish to a store.

## Architecture / inferred direction

- Semantic plane: immutable content, source/derived/inferred classification,
  contracts, typed dependency graph, recipes and evidence. Native Rust,
  WIT component and independently tested JS implementation.
- Control plane: unit events, catalogue, version selectors and explicit
  capabilities. A mutable alias is never a reproducible build pin.
  Acknowledge receipt before dispatch, idempotency per event UUID,
  persist sequence acknowledgements. Preserve original event payload.
- Host plane: native SQLite inbox or equivalent IndexedDB/OPFS transaction
  adapter; native filesystem or browser storage; host-mediated URL, S3,
  Android SAF, QUIC or IPC. Storage capability facts must be probed,
  not inferred from OS names. MemoryObjectStorage is not durable storage.
- Execution plane: installed build profiles, native or WIT components,
  optional native tools (Git/ORAS/Android build tools); no upload-selected
  executable code or credentials. Signed release/WeftMark evidence separate
  from local verification.

## Contract issues to reconcile upstream, not silently fork

Unit BlobStore::get currently returns PathBuf; that type compiles for wasm
but does not guarantee useful browser filesystem semantics. Add a scoped
reader/range or stream capability rather than require a physical path.
Unit BlobRef contains Bridge/FalconR2 and optional raw key; do not equate
it with RBQ ChunkRef or allow caller-controlled storage keys. Introduce
a mapping through authorized immutable recipe/representation identity.
UnitCaps has mandatory hostname, memory and disk fields; browser and edge
hosts may not know these or be authorized to disclose them. Model unknown,
unsupported, denied separately, and avoid using hardware fingerprint as
installation identity. MachineId native fallback currently ignores write
errors; stable identity requires atomic durable enrollment or explicit
failure. Unit Event payload is untyped JSON and integer fields serialize
as JSON numbers; retain legacy codec, generate a new explicit decimal
u64/i64 profile with validated conversions for JS. SQLite inbox
acknowledgement state is not a signed receipt or cross-system exactly-once
side effect. TypeRegistry is a draft, not a canonical schema compiler.

Adopt upstream WIT resource interfaces for capability-scoped reads,
staging and commit; implement host adapters separately. Keep service
semantics independent of transport. Do not equate Wasm compilation with
browser, Android or offline runtime support. Build source capsules must
include exact Rust sources, cargo lock/cache and toolchain information
if the component becomes a release dependency; no such vendoring or
runtime replacement has occurred in this pilot.

## Pin refresh — 2026-12-01 (evening)

The probe now pins rebsync `38ed3757a126b7a5562c79b05b6fd96961c869c8` and
ragbaz-unit-core `04f0894258dc613010591ada8ef8119af5c113ef`, the current
mains; RebSync pins the same unit revision, so one unit-core version is in
use. The native, browser-wasm, WASI and component-versus-JS gates pass
unchanged. Unit-core `04f0894` adds, additively, the reconciliations listed
above: a durable fallible `MachineId::try_get_or_create`, `HostFacts` with
known/unknown/unsupported/denied facts, `BlobReader` range reads by digest,
and canonical decimal-string codecs for 64-bit integers in JSON.
