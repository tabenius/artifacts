# The Preservation Atlas

An offline-first RAGBAZ Markdoc field guide, with eight interactive laboratories
on content identity, physical placement, backup and recovery evidence,
independent failure domains, disaster evacuation, streaming, forensic chains
and portable contracts.

All data are synthetic. The application does not access actual repositories,
credentials or personal files. No telemetry or remote service is required.
The source is [atlas.md](atlas.md); the production renderer and educational
models are maintained in [ragbaz-common](https://github.com/tabenius/ragbaz-common).

## Run

After the generated files are present, serve the repository directory over
HTTP on localhost (or HTTPS for remote hosting):

```sh
python3 -m http.server 8080
```

Open http://localhost:8080/preservation-atlas/ . The scope-local service worker
installs the exact public asset set and enables offline reload. No GitHub
Pages or DNS configuration is implied by storing the files in this repository.

## Reproducible release

- Source: `tabenius/ragbaz-common@0ecfa7e34b3a94dc4efd8c4d03f409f73ccb1083`
- Qualified upstream build: https://github.com/tabenius/ragbaz-common/actions/runs/46612671098
- Release identity: `dad47d24a591006e48dca5a3edceb2908637ad3d6ad4956fc703aba794aebae3`
- Upstream ZIP SHA-256: `464506978dcb46e6888a548710894bf77c6aee4f2ac70d62f780ca6679f1476f`

To regenerate, check out the pinned common commit, install its locked Node
dependencies with `npm ci`, and run
`node scripts/build-preservation.mjs --output /absolute/path/to/artifacts/preservation-atlas`
from that checkout. The repository workflow reproduces the pinned release,
checks the manifest and all file digests, and commits only generated public
assets. Source changes must be reconciled upstream and explicitly repinned.

The release manifest is an unsigned build identity record, not an attestation.
The upstream code is GPL-3.0-or-later; its license is preserved here.
