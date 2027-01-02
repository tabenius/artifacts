# Creator v0.2 integration handoff

The central invariant is **layout never owns content**.

- `geometry.panes[].documentId` references `documents.documents[].id`.
- Pane hiding/focus changes never delete a document or layer preferences.
- `layers.panes[paneId]` independently controls visibility, order and explicit overlap.
- Normalized rectangles target DOM, eGUI, Tauri, printable output or spatial canvases.
- Evidence provenance is explicit: `original`, `referenced`, `inferred`, `proposed`.

## Next milestones

1. Reconcile contracts against `ragbaz-common` widgets, Markdoc tags, themes and existing models; add JSON Schema and migration qualification.
2. Pieces read-only viewer; then Authorpad source/preview with real Markdoc parser, anchored annotations and live bold editing.
3. DAW event model and clock scheduling, MIDI, original piano examples, NG-5 soundlets, polyphonic DSP validation.
4. RBQ durable editions and digests, Nostoi/WeftMark lineage, Sylvae environment context, Mneme opt-in export and bounded Hypomnema evacuation. Independent restore testing required.
5. Controlled registration in Pieces/Dash; no arbitrary script execution from imported authoring artifacts.

## Limitations

LocalStorage is convenience persistence, not a recovery receipt. No CRDT, semantic merge or cross-device consistency. Overlays can occlude controls when explicitly enabled. Browser interactions need independent end-to-end testing before production rollout.
