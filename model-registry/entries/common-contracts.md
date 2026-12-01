# ragbaz-common contracts — reconciled inventory

Status: source-pinned inventory, **not transfer of contract ownership**.
Owner: `tabenius/ragbaz-common` at
`3e61c8933703a9ab7af4989b901f0ef604c3ac0c`.
See [source inventory](../sources/fleet-20261201.json) for exact file hashes
and [reconciliation](../reconciliation.md) for cross-repository decisions.

## Contract families

| Surface | Authoritative owner paths | Identity / scope / qualification |
|---|---|---|
| Component declaration | `schemas/ragbaz.component.schema.json`, `schemas/README.md` | `$id` is `https://ragbaz.cc/schemas/ragbaz.component.schema.json`; accepts `schemaVersion` 0.1.0 and 0.2.0; component ID and repository declaration are metadata, not content digests or access grants |
| Historical component declaration | `schemas/ragbaz.component.schema.0.1.0.reconstructed.json` | Explicitly reconstructed from surviving manifests; required-field lists are inferred. Reference only, not a normative replacement |
| Collection view | `schemas/collection-view.schema.json`, `docs/COLLECTION-VIEW.md` | `$id` `https://ragbaz.cc/schemas/collection-view.schema.json`; instance `ragbaz.collection-view.v1`; source-scoped references, not a global ID allocator |
| Gift projection and signature | `$defs/gift` in collection schema; `docs/GIFT-SIGNATURE.md`, `src/gift-signature.js`, `schemas/gift-signature.v1.vectors.json` | Shape projection plus separately verified `ed25519-jcs-v1` signatures; never infer authority from shape validation |
| Source exchange | `src/content/source-exchange.js`, `docs/SOURCE-EXCHANGE.md` | `ragbaz.source-bundle/v1`, Pieces source v1/v2 bridge; byte-integrity descriptor, not signed release/revision/authorization |
| Fragment | `packages/fragment/schema.json`, `packages/fragment/docs/PROTOCOL.md` | JSON Schema draft-07, `$id` `urn:ragbaz:fragment:0.1`; separate draft/evaluation package, not the general data registry |
| Identity database baseline | `schema.sql`, `PROVENANCE.md` | Product-prefixed fresh-install D1/SQLite-oriented baseline; not a portable interchange schema or automatic migration |
| Editor schema | `src/markdoc-language/schema.js` | Generated from renderer registries; includes JS attribute types/loaders, not a durable JSON Schema or serialized API |
| Bounded CAD scene | `src/cad-study/schema.js` | Executable data validator for `ragbaz.cad-study/v1`; limits and reference checks live in code, not a standalone JSON Schema |

This is the reviewed contract surface, not an exhaustive listing of every
renderer profile or report format in common. No implementation was copied.

## Collection-view invariants

The view distinguishes concrete, aggregate and virtual representations.
Sources have owner-issued IDs; factories/artifacts retain `source_id`.
References are `{source_id, id}` pairs. Names, URL locations, repository
origins and content hashes do not replace those IDs.

Schema bounds: at most 1000 sources, 1000 factories and 10000 artifacts.
Capability fields `stores`, `produces`, `computes` are independently
boolean-or-null: null means unknown, not false. `association_verified` is
an observation field, not evidence that a signature was checked here.

Owner documentation requires unique scoped IDs and resolved references.
Those are consumer semantic checks, not all expressed by this JSON Schema.
A structurally valid view can therefore still require refusal before rendering.
The component manifest schema is also not universally closed to unknown fields;
do not apply rebsync's strict decoding rule to every common model by default.

## Gift signature profile

Signed bytes:

```text
UTF-8("ragbaz.gift.ed25519-jcs-v1\n")
|| restricted-JCS(envelope without "signature")
```

The owner's restricted JCS profile uses safe integers, rejects unsupported
values/lone surrogates, bounds nesting to 32 and message bytes to 256 KiB,
and orders object keys by UTF-16 code units. Keys/signatures use canonical
unpadded base64url and strict Ed25519 verification.

Preserve the owner's reason codes: `malformed`, `unsupported_format`,
`invalid_key`, `not_yet_valid`, `expired`, `not_a_recipient`,
`bad_signature`. Do not replace these with this registry's proposed vocabulary
on the wire. Clock and recipient context are verification inputs.

The owner's documentation lists reasons in an order, but executable checks
interleave them. A mixed-invalid envelope with unknown signature format, empty
recipients and invalid dates returned `unsupported_format`, not `malformed`.
Do not treat the documentation's list as a global precedence ranking.
Owner parity tests must settle precedence for multiply invalid input.

The collection schema's gift projection is intentionally broader than this
signature profile: `issued_at` and `expires_at` are not universally required
by the projection but are required by the verifier. That is a profile boundary,
not permission to accept unsigned or time-unchecked gifts.

The common gift-vector file is byte-identical to rebsync's vendored fixture
at the reconciliation's pinned revision. These are shared expectations across
two implementations, not two competing signature formats.

## Source exchange is a different byte contract

The bundle hashes exact UTF-8 **source only**, preserving CRLF, BOM and Unicode
normalization. It does not hash title/theme or authenticate the sender.
Limits: source 128 KiB, title 200 UTF-16 code units, optional supplied HTML
2 MiB and serialized JSON 3 MiB. Imported v2 HTML is discarded, never trusted
as rendering authority. Lone surrogates are refused.

Host `JSON.parse` accepts duplicate keys; the owner explicitly records that
limitation. There is no canonical envelope identity. Do not silently convert
this bundle into a JCS-signed gift, RBQ recipe or Fragment document.

## Reconciliation disposition

Keep all schemas and implementations at their owner. Artifacts provides this
indexed, source-pinned interpretation. Existing Preservation Atlas renderer
pins remain unchanged: this inventory does not upgrade a renderer, rebuild a
source capsule or assert equivalence of built HTML.
