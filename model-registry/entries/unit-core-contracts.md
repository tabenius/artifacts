# ragbaz-unit-core contracts — reconciled inventory

Status: source-pinned inventory, **not a new implementation or wire profile**.
Owner: `tabenius/ragbaz-unit-core` at
`04f0894258dc613010591ada8ef8119af5c113ef`.
See [source inventory](../sources/fleet-20261201.json) and
[reconciliation](../reconciliation.md).

## Three separate kinds of contract

1. Rust/Serde protocol and data types (`src/event.rs`, `protocol.rs`,
   `catalog.rs`, `types.rs`, `facts.rs`, `decimal.rs`).
2. Portable Rust capability traits (`BlobReader`, `MachineId`,
   `TransactionalInbox`) with native or memory implementations.
3. WIT ABI contracts (`ragbaz:host@0.1.0`, review-stage
   `ragbaz:inbox@0.1.0`) with separate runtime/provider qualification.

Rust compile success does not imply WIT parse success or runtime conformance.
WIT's canonical ABI is not the durable encoding of any Serde record.

## Inventory and existing reuse

| Surface | Existing behavior | Relationship to artifacts |
|---|---|---|
| `Event`, `EventState`, `ResponseMeta`, `BlobRef` | Event UUID/retry identity, tagged states, arbitrary JSON payload, legacy numeric JSON fields | Reuse as control vocabulary; not signed RBQ receipts or CAS references |
| Protocol frames | `FcToBridge`, `BridgeToFc`, registration request/response | Keep registration secrets host-owned; not model-registry examples or telemetry |
| Catalog | `SyncRequest`, `SyncPage`, `VersionSelector`, `PluginManifest` | Reuse final-page watermark/cursor semantics; mutable `latest*` aliases are not immutable build pins |
| `TypeRegistry` | Minimal Rust type/dependency draft with `core:*` names, including dense arrays | Not a canonical schema compiler, tensor format, Iceberg schema or replacement for this inventory |
| `Fact<T>`, `HostFacts` | Known/unknown/unsupported/denied; legacy conversion refuses invented mandatory facts | Reuse explicit unknowns instead of defining a second capability-facts model |
| Decimal helpers | Opt-in canonical decimal-string codecs for full-width u64/i64 and optional u64 | Do not rewrite legacy Event JSON numbers; negotiate a new DTO/profile explicitly |
| `BlobReader`, `MemoryBlobs` | Digest-scoped stat/range reads, end clamped; bad/empty/out-of-range starts refused | Native path-returning `BlobStore` still exists; use portable reader for host-independent code |
| `MachineId` | Legacy infallible API and additive fallible API; native installation option | Require provider qualification; a method name alone does not establish durable identity |
| `TransactionalInbox` | Scoped transaction boundary, idempotent receipt/state record, pending/replay/ack | Native SQLite implementation exists; artifacts already contains browser adapter evaluation and shared fixture |
| `ragbaz:host@0.1.0` | Entropy, clocks, raw object store, bounded HTTP, identity, capability query | Four existing vendor files were checked against this revision; no second host ABI needed |
| `ragbaz:inbox@0.1.0` | Selected inbox resource with receive/record/replay/pending/acknowledge | Review-stage WIT; parser blocker below prevents claiming WIT qualification |

## Numeric and facts boundaries

Decimal helpers serialize full-width integers as strings; reject JSON numbers,
leading plus/zeros, negative unsigned values, signed negative zero and overflow.
They are opt-in Serde helpers, not an automatic change to all protocol types.
Legacy Event fields and `HostFacts` byte counts still use numeric JSON.
The latter's “below 2^53 in practice” comment is not an enforced range bound.

`Fact::Unknown`, `Unsupported`, `Denied` are distinct data states, not transport
exceptions. A known `false` is not unknown. Likewise, collection-view `null`
cannot reconstruct why a fact is missing. Any projection must document that loss.

## Content references are not interchangeable

Unit `event::BlobRef` has a store enum (`Bridge`/`FalconR2`), optional raw key,
digest and size, without the CAS domain binding/validator.
RBQ `ChunkRef` has validated domain/digest/size and domain-scoped keys.
Only a trusted adapter can map these after verifying digest, size, selected
scope and authority. Do not copy raw keys into component calls.

`BlobReader` clamps a range end; verified RBQ sessions have their own exact
range/credit rules. Preserve those differences rather than promise one
universal read behavior.

## Inbox semantics and parser blocker

The portable trait and fixture preserve receipt+Waiting atomically before
dispatch. Semantically identical duplicates are idempotent; conflicting payloads
fail. Pending/replay bounds are min(limit,100), ordered by local sequence and
canonical UUID respectively. Ack is per selected inbox, not deletion,
publication approval, signature verification or exactly-once side effects.

The fixture uses safe integer values. Full-width JSON parsing for browser
adapters remains a separate codec/qualification question.

**Observed blocker:** `wasm-tools 1.259.0 component wit wit/inbox/inbox.wit`
fails at the method declaration `record: func(...)`: `record` is a reserved
WIT keyword. The artifacts vendored copy is byte-identical and has the same
blocker. Rust tests do not parse this file.

Candidate upstream correction for owner review:

```wit
%record: func(event-uuid: string, state-json: list<u8>) -> result<bool, inbox-error>;
```

Escaping preserves the logical identifier; this is a syntax correction,
not a proposal to rename the method or change its semantics. Apply and validate
at the owner first, then refresh artifacts' exact vendor copy and pin together.
No copy was silently patched in this reconciliation.

## Identity qualification caveat

`OsMachineId::try_get_or_create` adds fallible storage and an installation-only
choice, but legacy `get_or_create` can still return an unsaved random identity.
The trait's default fallible method simply wraps `get_or_create`.
The no-hard-link fallback is check-then-rename for a single writer, and directory
sync errors are ignored. Do not claim universal multi-writer atomic publication
or crash durability on every host based on the trait/docs alone.

These are owner follow-up questions; this registry changes no identity behavior.
