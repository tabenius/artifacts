# Browser artifact builder alpha

The VFS uses RBQ's domain-scoped CAS and fixed-v1 recipe identity, including
the original canonical preimage and upstream vectors. It stores verified
immutable chunks in memory; no persistent store, encryption, durability,
signature, receipt-chain append or authority is implied. A new VFS has a
fresh domain. Logical paths are portable ASCII, case-fold collision checked.
ZIP uses the installed zip.js library, CRC checking, bounded stream output
and a restrictive regular-file profile. These are host quotas, not
universal contract constraints. Never execute uploaded code in the builder.

Vendor copies are pinned to merged RebSync 34fcd146. Transfer, raw placement
and receipt schemas are included for interoperability, not claims that the
browser implements durable placement or authenticated transfer.

## Rebuild and run

From the repository root or extracted builder-source-capsule.zip:

```sh
npm ci --prefix preservation-atlas/source-capsule --omit=optional --ignore-scripts
npm ci --prefix artifact-builder --ignore-scripts
npm run build --prefix artifact-builder
python3 -m http.server 8080 --directory artifact-builder/dist
```

Open http://localhost:8080/ . The browser does not need Node. The builder
includes the libraries in its bundle; it can work offline after its scoped
service worker installs. The embedded example is an inert ZIP blob.
See [provenance policy](docs/provenance.md) for evidence files and limitations.

Both source capsules have detached digest statements. The verification command checks the exact builder and deliverable archives, source capsules and the linkage from deliverable to builder source identity. The builder's compiled archive digest is distinct from its source-input identity. CI attempts exact reconstruction from a source ZIP without a Git checkout.
