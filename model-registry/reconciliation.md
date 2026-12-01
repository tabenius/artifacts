# Cross-repository contract reconciliation — 2026-12-01

This is a documentation/data reconciliation, not a format migration.
Artifacts is the **discovery and evidence index**; canonical definitions remain
with their owning repositories. No source implementation, runtime pin,
renderer release or database was changed.

## Consulted revisions

| Owner | Immutable revision | Coverage |
|---|---|---|
| `tabenius/ragbaz-common` | `3e61c8933703a9ab7af4989b901f0ef604c3ac0c` | Schema directory, Fragment schema, source exchange, gift profile, identity baseline and executable schema modules |
| `tabenius/ragbaz-unit-core` | `04f0894258dc613010591ada8ef8119af5c113ef` | Rust types/traits, host/inbox WIT, inbox fixture, providers and native tests |
| `tabenius/rebsync` | `38ed3757a126b7a5562c79b05b6fd96961c869c8` | Existing registry tranche and vendored gift-vector comparison |
| `tabenius/artifacts` baseline | `49e83f8` | Existing builder vendor copies, evaluation notes and registry drafts |

Common's ordinary local checkout was behind upstream; inspection/tests used a
clean detached worktree at the pinned revision without updating that checkout.
Frog resolved common; unit-core was found on disk but absent from Frog's model
workspace. No registration or task-store change is implied.

## Reconciled ownership map

| Concern | Canonical owner | Artifacts role |
|---|---|---|
| Component manifest, collection view, gift signature/profile/vector | common | Index exact source; preserve separate shape, verification and authority layers |
| Source exchange, Fragment, editor/scene validators, identity SQL | common | Classify each contract; do not merge unlike data/DSL/database schemas |
| Control events/catalog/types, host facts/decimal helpers | unit-core | Reuse existing names and record wire limitations; do not invent parallel models |
| Low-level host ABI and selected inbox contract | unit-core | Reuse exact vendored files; document parser/runtime qualification independently |
| Verified CAS/recipes/receipts/content sessions | rebsync | Keep tagged identity/verification rules; do not reinterpret as unit blob keys or inbox acknowledgements |
| Registry entries, source inventory, refusal crosswalk | artifacts | Comparative documentation/evidence; no authority to alter upstream bytes silently |

## What was already reconciled in executable artifacts

Byte comparisons against unit-core's pinned current revision found **all four**
existing files unchanged:

- `artifact-builder/contracts/vendor/unit/host.wit`
- `artifact-builder/contracts/vendor/unit/host.mjs`
- `artifact-builder/contracts/vendor/unit/inbox.wit`
- `artifact-builder/contracts/vendor/unit/inbox.v1.fixture.json`

The older commits in `platform-source.lock.json` remain valid provenance.
No pin churn is needed merely because a newer repository commit exists.
The registry inventory records current equivalence separately.

Common's gift vector is byte-identical to
rebsync's `contracts/vendor/gift-signature.v1.vectors.json`.
Do not fork the signature format or duplicate another verifier in artifacts.
The Preservation Atlas's qualified renderer/source-capsule pin is a separate
release and remains unchanged.

## Update to earlier convergence issues

The historical `artifact-builder/docs/portable-core-convergence.md` correctly
describes its original revision. At the newer unit-core pin:

| Earlier issue | Current disposition |
|---|---|
| Only path-returning BlobStore | Additive `BlobReader`/`MemoryBlobs` exists; old native API remains |
| Mandatory UnitCaps facts | `HostFacts`/`Fact<T>` exists; use explicit unknown/unsupported/denied |
| Unsaved identity on storage error | Additive fallible API and installation option exists; default/legacy/durability caveats remain |
| Full-width JSON integers | Decimal helpers exist; legacy messages and facts are not automatically converted |
| Transactional inbox abstraction | Portable trait, fixture, native adapter and artifacts browser evaluation already exist |
| Transport-independent inbox WIT | Exists but **does not parse** at this pin; escape reserved method name upstream before qualification |
| Type registry as schema/compiler | Still a minimal draft; do not promote into a universal schema authority |

This addendum supersedes “missing” conclusions only for the specified newer
revision. It does not retroactively qualify earlier builds.

## Open decisions, in priority order

1. **Owner WIT correction:** escape `record` as `%record` in unit-core; add
   parsing checks for both WIT packages, then update the exact artifacts copy
   and source lock. ABI/profile review remains with the owner.
2. **Numeric profiles:** enumerate which existing messages accept safe numeric
   JSON versus canonical decimal strings; preserve old codecs and refusal
   behavior. Do not rewrite signatures or tagged hash preimages.
3. **Identity guarantees:** qualify fallible identity providers; do not rely on
   trait default, ignored directory-sync failure or single-writer fallback for
   strong durability/atomicity requirements.
4. **Schema/semantic parity:** add consumer cases for collection uniqueness and
   reference resolution, gift projection versus signature profile, and decoder
   bounds. Keep the receipt `previous` parity issue from the first tranche open.
5. **Machine-readable registry schema:** review the source inventory format and
   update rules before automating drift enforcement. Inventory hashes alone do
   not implement CI or compatibility proof.
6. **Gift refusal precedence:** common's prose list is more linear than its
   executable checks. Retain mixed-invalid vectors and compare both verifier
   implementations before claiming identical global precedence.

## Checks actually performed

- Source hashes checked against immutable Git file bytes; indexed JSON Schemas
  passed their draft-specific metaschema checks. Unit-core's component manifest
  validated against common's pinned component schema.
- Four exact unit vendor comparisons and common↔rebsync gift-vector comparison:
  all identical.
- Common: 11 selected Node tests passed (collection schema export, gift vectors/
  verification, source exchange). Full common/Fragment/editor suites not run.
  An additional one-off mixed-invalid gift check returned `unsupported_format`
  despite empty recipients/invalid dates; no global malformed-first rule claimed.
- Unit-core: 17 native tests passed with `--all-features --locked`;
  one documentation example ignored. No-default-feature checks passed for both
  `wasm32-wasip2` and `wasm32-unknown-unknown`.
- Unit host WIT parsed with `wasm-tools component wit`; inbox WIT failed with
  the reserved-keyword error recorded in its entry. No instantiated-host or
  browser inbox qualification claimed.
- Artifacts: 2 existing content-session Node tests passed. No renderer rebuild,
  release signing, browser test, database migration or production deployment.

Tools: Node `v24.21.0`, wasm-tools `1.259.0 (7fc33f279 2026-09-10)`,
Rust/Cargo `1.98.1`. Source-file SHA-256 values are retained in the
[machine-readable inventory](sources/fleet-20261201.json).
