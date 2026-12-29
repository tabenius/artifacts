# Seedling: portable Hypomnema evacuation capsule and Pieces→Authorpad→DAW roadmap

**Status: design handoff and local prototype (2026-12-29); no live adapter claimed.**

## Portable artifact
A prototype ZIP containing proposed JSON Schema, SHA-256 file inventory, offline verifier/packer, Markdoc tag draft, offline Pieces viewer with live Markdown/bold preview, and research notes has been prepared as a conversation artifact. The ZIP is not stored in GitHub by this document.

## Core integrations
- RBQ: content identity, optional replicas, read-back receipts and recovery drills.
- Nostoi: append-only chain and predecessor references; no proof of semantic correctness.
- Sylvae: environment/topology/build reproducibility provenance.
- Mneme: selected opt-in memory export with disclosure and redaction.
- Hypomnema: evacuation inventory, resumability, destination acknowledgement, missing/withheld content.

## Work allocation
1. **artifacts**: maintain Seedling capsule schema, verifier fixtures, snapshot/evacuation evidence and offline examples. Confirm existing artifact / provenance conventions first.
2. **ragbaz-common**: shared Markdoc custom-tag registration, safe rendering, source map, theme tokens, hierarchy and DAW panel widgets.
3. **ragbaz-futures**: Authorpad UX, DAW soundlet dictionaries and time-series research before implementation.
4. **Pieces/Dash**: first read-only viewer, then Authorpad editing, then DAW transport and sound editing.

## Ordered priorities
P0 Pieces Viewer with side-by-side Markdoc draft and evidence overlays; P1 Authorpad with realtime bold/source synchronization and tracked editions; P1 DAW with clip timelines, notation and offline audio engine; P2 wavelet dictionary filter with per-voice ADSR/cutoff/resonance modulation; P2/P3 reverb, flute simulation, vocoder, echo, timestretch, formant analysis, ARIMA/LSTM/RNN; separate Interludium editor for 3–14h mean and 24h periodic hypotheses.

## Soundlet research caution
Mexican-hat/Ricker wavelets are overlapping broad bandpass atoms, not ordinary ideal spectral bands. Weighted sums need gain normalization, DC handling and a precise analysis/synthesis or FIR model. Benchmark against SOS biquads, test stability/aliasing/CPU, never treat model generation as validated DSP.

## Interludium
Unknown empirical mean for durations in [3h,14h]. Under uniform distribution assumption only, E[d]=8.5h. If μ=αk·24h, αk=17/48; α and k cannot independently be identified without a constraint. For clock time spanning midnight, use circular statistics.

## Acceptance gates
- Dry-run default for any evacuation; no ambient scanning of credentials, mail or memory.
- Manifest content hash verified; remote durability claims require independent receipt plus restore qualification.
- Explicit observed/derived/inferred/proposed labels.
- Sandbox, bounded parsing, no executable markup in read-only viewers.
- New edition for changed records; report conflicts/chain forks explicitly.

See the user's generated Seedling v0.1 artifact bundle for concrete draft files; this plan intentionally does not claim that those source files have been merged here.
