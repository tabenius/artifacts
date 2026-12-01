# Provenance and SBOM policy (alpha)

Every deliverable **and every builder** has a payload manifest, CycloneDX
1.6 SBOM, an unsigned in-toto Statement/v1 about the payload manifest,
and a separate detached in-toto statement binding the final ZIP digest
and all three internal evidence files. No circular self-hashing.
The predicate is explicitly RAGBAZ-specific, not a claim of SLSA compliance.
No signing keys or identity assertions are injected into the browser.

The builder's source-input identity covers the committed implementation,
contracts, vendored source capsule, generated dependency lock and installed
derived runtime assets. It is embedded in the bundle and referenced by
each deliverable; this identity is not the final builder binary digest.
The builder's own detached statement records the exact final archive.
The builder SBOM inventories esbuild's actual included package inputs plus
distributed files; the separate build dependency list is the resolved
lock inventory, not a claim every entry is loaded at runtime. Third-party
license comments are retained by esbuild. The uploaded capsule never
selects code execution or supplies authorization. Its Markdoc entry alone
may differ from the installed profile. No arbitrary build scripts run.

WeftMark is a separate trusted host. CI invokes its actual evidence-run
command with a fixed verifier argv, a fresh local ledger and commit-bound
Change Set, then exports and verifies a portable bundle. This is a local
verification observation; the exported chain is unsigned, not a published
or externally witnessed attestation. Do not send private file names,
source archives or credentials to an external evidence service.
No direct remote ledger append, signing, or transparency-log anchoring
is configured. A recipient must pin the expected archive digest or
independently trusted signer outside the archive to establish origin.

## Packaging path

ZIP alpha uses a META-INF payload manifest and exact SHA-256 descriptors
inspired by APK and OCI. It is neither an Android APK nor an OCI layout.
Next: OCI Image Layout (oci-layout, index.json, blobs/sha256), artifact
manifest with explicit media types, and SBOM/provenance referrers. Use ORAS
for independent conformance and distribution; do not execute the payload.
Git bundle preserves refs and objects, not arbitrary working-tree files,
and requires explicit snapshot/tree selection. An APK requires Android's
binary manifest, DEX/native resources, platform signing and validation.
Use Android build tools for a real wrapper; do not rename a ZIP as APK.

The builder source capsule is separately packaged from the exact declared build inputs. Its manifest records each file's classification, size and digest; no Git metadata is necessary to rebuild it. The detached statement identifies the source ZIP, and the builder provenance references that ZIP digest. It does not contain Node/npm binaries or the OS.
