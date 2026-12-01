# Portable model registry

Status: **draft inventory and registration rules**, not an implemented registry,
wire format, or replacement for any owning repository's contracts.

This artifact records how existing models identify and validate data across
native, Android, WASI, browser and Cloudflare hosts. Runtime support requires
conformance evidence; compiling a crate is not proof of backend semantics.

## Authority and provenance

Initial inventory: [rebsync at 9fea4a8](https://github.com/tabenius/rebsync/tree/9fea4a8).
Research: [Portable Data Foundations](https://github.com/tabenius/rebsync/tree/main/docs/research/portable-data-foundations).
That research contains unverified ecosystem claims and explicitly recorded gaps;
it is background, not a normative format specification.

The owning repository's versioned code, schemas and test vectors remain
authoritative. Registry descriptions must not silently change existing IDs,
reinterpret old bytes, invent schema identifiers, or claim deployed support.
See the companion [refusal taxonomy](../refusal-taxonomy/README.md).

## Registration record

Before calling an entry qualified, record all of:

| Field | Required content |
|---|---|
| Owner | Repository, immutable revision, responsible module and symbols |
| Model identifier | Exact existing schema identifier, or explicitly “none” |
| Status | Observed, proposed, or qualified; runtime evidence separately |
| Representation | JSON, raw bytes, framing, or other explicitly versioned encoding |
| Validation | Required fields, unknown-field policy, byte/depth/count/numeric limits |
| Identity | Exact preimage, hash, domain separation, integer widths, byte order |
| Canonicalization | Distinguish identity bytes from accepted transport encodings |
| Dependencies | Referenced models, trust roots, required host capabilities |
| Compatibility | Version dispatch, extension policy, migrations and downgrade refusal |
| Fixtures | Positive/negative vectors, exact input bytes and expected outcomes |
| Evidence | Commands, toolchain, runtime/backend configuration and results |
| Integrity | Schema/vector digests over exact retained files |

The [first evidence tranche](evidence/rebsync-38ed375.md) records four schema
hashes, two owner vector hashes and narrow independent checks. No full
cross-runtime qualification has been established.
Missing fields are explicit qualification blockers, not implied success.

### Source-pinned entries

- [CAS chunk reference v1](entries/cas-chunk.v1.md)
- [Blob recipe v1](entries/blob-recipe.v1.md)
- [Signed receipts and checkpoints v1](entries/receipts.v1.md)
- [ragbaz-common contract families](entries/common-contracts.md)
- [ragbaz-unit-core types, capabilities and WIT](entries/unit-core-contracts.md)

The [cross-repository reconciliation](reconciliation.md) records ownership,
existing exact copies, current blockers and next decisions. Its
[source inventory](sources/fleet-20261201.json) is machine-readable inspection
metadata, not a new owner schema or an implemented drift-checking service.

Entries describe existing owner formats; proposed registry infrastructure
remains separate. These entries use a newer explicitly pinned revision than the
initial inventory below.

## Initial observed inventory

Source paths below are relative to the pinned rebsync revision.

| Model | Existing identifier / representation | Identity and validation seam |
|---|---|---|
| Object key | No schema ID; ASCII string | `storage.rs::ObjectKey::parse`; max 1024 bytes, segments max 255; rejects traversal and empty segments; no content identity |
| Chunk reference | `ChunkRef`, JSON; schema file `cas-chunk.v1.schema.json` | `cas.rs::ChunkRef`; domain 32 lowercase hex, SHA-256 64 lowercase hex, size 1..64 MiB; digest identifies exact content, domain scopes storage |
| Blob recipe | `rbq.blob-recipe.v1`, JSON | `blob.rs::BlobRecipe::{validate,recipe_id,from_json}`; JSON is transport, not identity; max 262144 chunks / 64 MiB encoded recipe |
| Raw pack index | `rbq.raw-pack.v1`, JSON | `pack.rs::RawPackIndex`; tagged identity, same-domain chunks, no duplicates, size sum checked |
| Placement | `rbq.raw-placement.v1`, JSON | `placement.rs::RawPlacement`; checked loose/pack location; hint is not proof of byte availability |
| Transfer intent / prefix | `rbq.transfer-intent.v1`, `rbq.transfer-prefix.v1`, JSON | `transfer.rs`; tagged identities; destination/domain/recipe binding and contiguous-prefix checks |
| Receipt body / signature | `rbq.substrate-receipt.v1`, JSON | `receipt.rs::ReceiptBody::id`, `SignedReceipt::verify`; tagged identity and strict Ed25519 verification against supplied trust root |
| Receipt checkpoint | Inspect `receipt.rs::ReceiptCheckpoint` for exact schema | Externally retained anchor; not proof of newest head, complete history or no forks |
| Stream request / report | `rbq.stream-read.v1`, `rbq.stream-report.v1`; framed JSON plus raw data | `rbq-stream-wire/src/lib.rs`; frame kind + big-endian u32 length; bounded metadata/data/range and verifier state |
| Peer catalog | No standalone schema ID; TOML/YAML config mapped to Serde model | `peer_config.rs`; validates names, pinned HTTPS and token-file references; no connection or content identity derived from serialization |
| Storage capabilities | No standalone schema ID; Rust record | `storage.rs::StorageCapabilities`; describes backend guarantees, not signed proof or a grant |

Module paths except stream wire are `crates/rebsync-core/src/`.
The registry is deliberately partial. Inspect each owning validator before
adding missing limits or promoting an entry.

### Worked identity entry: blob recipe

The existing identity is SHA-256 of this concatenation, not JSON:

1. ASCII `rbq.blob-recipe.v1`, NUL, ASCII `fixed-v1`, NUL.
2. Domain and whole-blob SHA-256 as validated lowercase ASCII hex.
3. Size, fixed chunk size and chunk count, each unsigned big-endian u64.
4. For each chunk in order: SHA-256 as lowercase ASCII hex, then size as
   unsigned big-endian u64.

Validate first. Rechunking may change the recipe ID without changing the
whole-blob digest. Chunk availability and successful reconstruction require
separate verification. Do not normalize or reorder the chunk list.

### Worked identity entry: receipt body

`ReceiptBody::id` hashes the `rbq.substrate-receipt.v1` NUL-terminated tag,
chain ASCII hex, sequence as big-endian u64, predecessor-presence byte and
optional predecessor ASCII hex, subject and evidence ASCII hex, event code
byte, then observed milliseconds as big-endian u64.

Sequence and observed time are bounded to 2^53-1. Genesis and predecessor
constraints are validated before hashing. A signature authenticates a body
against the selected trust root; observed time is a claim, not trusted time.

## Versioning and decoding rules to specify next

- Preserve existing schema identifiers and preimages. New envelopes, URNs or
  codecs need a separate reviewed proposal, not a blanket migration.
- Dispatch by explicit supported version; do not sniff and reinterpret bytes.
- Unknown versions may be retained as opaque bytes within a bounded, separately
  authorized storage path; they cannot be executed or claimed as validated.
- Reject malformed input and exceeded limits before unbounded materialization.
- Unknown-field and numeric policies are per model. Reordered JSON object keys
  alone must not change a model's tagged identity; existing accepted encodings
  must not be rejected merely to impose an invented canonical JSON format.
- Migration is explicit and records source/target schema, byte digests and any
  identity change. No automatic fallback to weaker validation.

## Qualification plan

1. Pin owner revision and register existing formats before proposing new ones.
2. Extract exact schemas and preimages; hash retained schema files.
3. Retain independently checked positive and negative golden vectors.
4. Compare Rust and JavaScript results, then qualify actual WASI/browser hosts.
5. Test unknown versions, duplicate fields, integer overflow, bad hex, truncated
   frames, trailing data, oversized collections and wrong-domain references.
6. Publish runtime/backend evidence separately from format conformance.

No implementation, new dependency or public API is introduced by this artifact.
