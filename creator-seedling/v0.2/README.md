# RAGBAZ Creator / Seedling v0.2

An offline teaching and authoring prototype built around **three independent contracts**:

- `ragbaz.pane-geometry/v1`: stable pane IDs, layouts (Tall, Mirror Tall, Spiral, Full), focus and binary visibility mask.
- `ragbaz.layer-visibility/v1`: per-pane layer ordering and activation; overlap is opt-in.
- `ragbaz.document-index/v1`: stable document identity, independent of panes and projections.
- `ragbaz.creator-workspace/v2`: compound workspace with theme and migration from `ragbaz.creator-seedling/proposal-v1`.

## Tests

```sh
node --test tests/*.test.mjs
node tools/build.mjs build
node tools/build.mjs verify
```

Initial 54 tests passed in the originating artifact; after review fixes, 59 tests passed locally on 2027-01-02. Tests exercise layouts for 1–12 panes, invalid references, layer duplication and old export migration. The PR workflow is the authoritative repository result; absent checks do not imply success.

## Integration roadmap

See [handoff](docs/HANDOFF.md). `artifacts` retains the executable example and fixtures; `ragbaz-common` will own extracted general-purpose contracts after review of its existing Markdoc system. Pieces will use the read-only viewer before Authorpad and DAW.

The example discusses the Ebba Grön / Thåström / Imperiet context and Steget's piano-led rendition of *Flyktsoda*, but its synthesized teaching miniature is **original**, not a transcription or recording.

**Status:** prototype only. RBQ, Nostoi, Sylvae, Mneme and Hypomnema integration remain proposed; nothing here proves replication, attestation or recovery.

## Source lineage

The ZIP delivered in the original Creator v0.2 conversation contains an offline standalone HTML edition, modular UI, contract tests and handoff. This repository PR is incrementally incorporating the source. Never present incomplete contents as a complete deployment.

## Polyphonic MIDI import (experimental)

The **Import MIDI** action reads local Standard MIDI Files (SMF formats 0/1)
into a separate `kind: music` document using the proposed
`ragbaz.polyphony/v1` representation. It preserves overlapping notes,
tracks, channels, MIDI tick timing, tempo changes, and selected performance
controller data. The imported material appears in a read-only multi-voice
piano-roll pane. The original demonstration remains unchanged.

This is not yet a MIDI performance engine, score transcriber, or lossless MIDI
round-trip. Read [POLYPHONIC-MIDI.md](docs/POLYPHONIC-MIDI.md) for parsing limits,
provenance and unsupported formats. Run `node --test tests/*.test.mjs` to include
polyphonic importer regression tests.

## Browser-first packaging

The artifact is built entirely with JavaScript using Node.js **only at build time**.
`tools/build.mjs` uses Node built-ins to inline the portable ESM contract,
MIDI importer and Creator UI into `creator-offline.html`, then packages a
stable-timestamp, UTF-8 ZIP (stored entries) with SHA-256 manifest and a
byte-for-byte reproducibility verifier. It requires no npm installation,
Python, or native browser plug-in. Run `node tools/build.mjs build` followed
by `node tools/build.mjs verify`; these commands are exercised by CI.

The generated `creator-offline.html` executes in a browser using standard
JavaScript and Web APIs and has no Node runtime dependency. This builder is
an artifact-construction tool, **not** a browser-side capsule-creation API:
future browser-native packaging should use a shared Uint8Array ZIP writer
and Web Crypto instead of Node filesystem and crypto functions.
