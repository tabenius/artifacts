# RAGBAZ Trace Heap — cross-fleet tracing contract (proposal, 2026-12-29)

Goal: a Claude-trace-like hierarchical trace viewer for RBQ, Minotaur, Falcon and Cord, also usable as an Infini-Canvas layer. **No live integration is claimed by this document.**

## Established bases
- RBQ: portable `rebsync-core`, native host, receipts and recovery evidence, optional dependencies, offline operation. See `tabenius/rebsync`.
- Minotaur: typed dependency graph IR, worker observations, append-only network-path records and Nostoi-oriented evidence. See `tabenius/minotaur`.
- Falcon/Cord: adapters require source-owner verification of their actual APIs before code integration. Do not equate illustrative events with deployed functionality.
- OpenTelemetry and W3C `traceparent` are interoperability bridges; journal and evidence persist independently.

## Contract: `ragbaz.trace/v1` (experimental)
Every immutable JSONL span carries `schema`, 32-hex `trace_id`, 16-hex `span_id`, optional `parent_span_id`, `service`, `operation`, `start_unix_ns` decimal string, optional `end_unix_ns`, `status`, `capture`, optional bounded typed `attributes`, `events`, `links`, and `evidence` references. Missing parents are expected in partial replication. Clock drift is not hidden.

Default capture level is **metadata only**. Never collect prompts, raw email bodies, credentials, command arguments, response payloads, or network URLs with secrets without explicit scoped opt-in. Before content capture, design authorization/redaction, quota, retention, access control, and revocation/deletion. Evidence references may carry RBQ digests/receipts, Nostoi chain heads and WeftMark references; a digest alone never establishes remote durability.

## Operations to instrument first
| Owner | Root spans | Children |
|---|---|---|
| RBQ | `preservation.snapshot`, `peer.sync`, `artifact.restore` | `transfer`, `receipt.verify`, `storage.fsck` |
| Minotaur | `health.observe`, `repair.evaluate` | `probe`, `dependency.resolve`, `repair.attempt`, `health.verify` |
| Falcon | `object.discover`, `mail.ingest` | `metadata.enumerate`, `download`, `storage.commit` |
| Cord | `workspace.task`, `agent.turn` | `tool.invoke`, `terminal.exec`, `artifact.produce` |

## Implementation order / acceptance
1. Define schema fixtures and hostile-input tests. Reconcile naming with `ragbaz-unit-core`, `ragbaz-common`, and existing OTLP instrumentation.
2. RBQ core typed event + optional native append-only journal; bounded size and crash recovery; no remote export needed to operate. Verify byte-level JSONL import/export and that disabled tracing has negligible effect.
3. Minotaur observation and repair events use trace context; record policy outcome and evidence, not private probe output.
4. Falcon metadata pipeline and Cord agent/command entrypoints propagate context. Confirm repository ownership before writing adapters.
5. Viewer in Pieces/Dash Infini-Canvas: expandable hierarchy, timeline/waterfall, graph overlays, filtering, receipts, provenance; label real/simulated/inferred.
6. OTLP bridge and optional transport via RBQ; disconnected peers resume without losing the durable cursor, dedupe idempotently; reordering/clock skew tests.
7. Replay only in a sandbox and only for explicitly provided inputs; default viewer is read-only.

Prototype produced in ChatGPT session: a JSON Schema, JSONL sample, offline validator and single-file browser viewer. Importing the prototype into the repositories and CI is future work, not a completed deploy.
