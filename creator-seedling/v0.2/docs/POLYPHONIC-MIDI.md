# Polyphonic MIDI import / Creator Seedling v0.2

**Experimental reader** for Standard MIDI File formats **0** and **1**. Import never overwrites the original piano exercise, emits a distinct `kind: "music"` Creator document, and gives it its own notation pane. Changes of pane layout never change the imported notes.

## Data contract — `ragbaz.polyphony/v1`

A music document stores JSON in `documents.documents[].content`. The top-level importer output has `source.format`, `source.ppq`, tempo and time-signature maps, ordered tracks, per-track channel events, notes and warnings.

- Notes: `id`, `track`, `channel`, `pitch`, `velocity`, `startTick`, `durationTicks`, `releaseVelocity`; unmatched notes get a warning and `unterminated` flag.
- Overlapping notes with the same pitch and channel are paired FIFO, deterministically. This is a declared import policy, not a reconstruction of actual per-note instrument identity.
- `startTick` and `durationTicks` are integer tick counts; do not quantize or convert to seconds on ingestion. Tempo maps can project them to wall-clock time later.
- Program changes, control changes, and pitch bends are retained as timestamped data. SysEx payloads are **not** retained (warning emitted), so this is not yet a bit-exact round-trip editor.
- Original input digest is stored as SHA-256 `sourceDigest` in the Creator document; the source byte stream itself is not automatically stored or backed up. No RBQ/Nostoi receipt is generated.

## Limits

2 MB maximum input; 128 tracks; 250,000 events; at most 250,000 UTF-16 code units in the resulting document's JSON content. SMPTE time division and SMF format 2 are refused. Unexpected/truncated chunks and invalid running status are errors. No file network access, MIDI device permissions or uploads.

## How to try

Open the Creator and choose **Import MIDI**. A new `notation` pane displays a non-editable polyphonic piano roll and counts; the original piano exercise remains separate. This does **not** yet synthesize imported tracks or convert multiple streams into a musical score. Accompaniment, sustain pedal semantics, tempo-aware playback, voice assignment, deterministic voice stealing, envelope curves and NG-5 soundlet engines belong in the next DAW milestone.

## Tests

```sh
cd creator-seedling/v0.2
node --test tests/*.test.mjs
node tools/build.mjs build
node tools/build.mjs verify
```

The existing offline-build CI workflow validates the parser source, tests, and whether the importer has been inlined into the standalone HTML.

## Planned integration

Move the parser to `ragbaz-common` only after review, with a proper `ragbaz.polyphony/v1` JSON Schema and shared source/projection contracts. Pieces should import as a new document edition, not silently rewrite an existing document. In a future round, RBQ/Seedling can capture both the source MIDI bytes and derived JSON, with explicit provenance and independent restore testing.
