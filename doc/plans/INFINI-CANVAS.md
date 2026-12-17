# Infini-canvas · a portable graph inside a document

**Discussion draft · 17 December 2026 · Codex**  
**Outcome** — A reader can inspect a diagram offline, explore the same data in Pieces, then bring it to a shared display without giving anyone implicit editing rights.  
**Q1** — Can the existing Cytoscape adapter plus a static export meet our first needs? Start there and measure before adopting a second runtime.

[Read the two-map example](infini-fleet/README.md) · [Proposed Markdoc source](infini-fleet/fleet.mdoc) · [Portable data](infini-fleet/fleet.json) · [Interactive download](infini-fleet/fleet.html)

## M1 · A piece that travels

The example pairs a storage and data-model view with a product vocabulary and responsibility view. The repository table distinguishes namespace, metaphor, functional role and stewardship. Grouping is editorial. Only the Git lane represents a tested transfer path, using emulated R2. Other flows are proposals.

The export contains two authored SVG posters, a text directory, a JSON fixture and a self-contained HTML projection. Download the HTML and open it locally. Try switching views, selecting Mneme, following its repository link, moving a card, panning with arrows or hjkl, zooming and resetting. A reload forgets movement. No remote script, font or graph fetch is required. The HTML embeds a snapshot and uses a small SVG controller. It does not import untrusted files.

The fixture uses zero-based view indexes, world coordinates, stable IDs within each view, node cards and labeled edges. It illustrates the proposed tag. A production Pieces importer, automatic poster generation, cross-view identity mapping and shared input are later milestones. Preserve the Markdown reading copy for clients with no plugin. Test parity by comparing IDs, edge endpoints, descriptions and repository links. A static export must still work when scripts and networking are disabled.

## Build on the existing renderer

The [ragbaz-common lazy loader](https://github.com/tabenius/ragbaz-common/blob/0340a1f47acaa90eb737fdef3f87f0175e076137/demo/markdoc-ragbaz/lazy-visualizations.js) already selects a [Cytoscape adapter](https://github.com/tabenius/ragbaz-common/blob/0340a1f47acaa90eb737fdef3f87f0175e076137/demo/markdoc-ragbaz/visualization-graph.js) for node and edge records. Keep existing tags and reading copies valid. Extend the shared normalization and lifecycle layer. [Pieces](https://github.com/tabenius/pieces.ragbaz/blob/f3189ee020ddc88578d030508b3b6210df28c0d8/README.md) should qualify a renderer pin, own editing and attachment rights, and keep public reading copies script-free. Dash can host an authorized interactive projection.

### Component shortlist

Observed upstream releases in December 2026 review. These are selection signals, not dependency pins or promises of future support.

| Module and release evidence | Choice and cost |
|---|---|
| [Cytoscape.js v3.35.1](https://github.com/cytoscape/cytoscape.js/releases/tag/v3.35.1) · MIT | Default interactive adapter. [Presets, layouts and events](https://js.cytoscape.org/) fit the current code. Keep detailed cards in one accessible inspector. |
| [ELK.js 0.12.2](https://github.com/kieler/elkjs/releases/tag/0.12.2) | Optional [worker layout](https://github.com/kieler/elkjs) for layered diagrams with ports and crossings. Budget worker startup and review bundled ELK license notices before shipping. |
| [D3 hierarchy v3.1.3](https://github.com/d3/d3-hierarchy/releases/tag/v3.1.3) · ISC | [Tree layout](https://d3js.org/d3-hierarchy/tree) supplies coordinates for rooted trees. Preserve secondary parents in a DAG. |
| [React Flow / xyflow](https://github.com/xyflow/xyflow/releases) · MIT | [Custom node editor](https://reactflow.dev/) candidate for rich authoring. Keep framework dependencies out of the reader. |
| [Sigma.js 4.1.1](https://github.com/jacomyal/sigma.js/releases) · MIT | [WebGL rendering](https://www.sigmajs.org/) for large exploratory networks only after device trials. Provide a CPU fallback. |

Before each adoption record the tested commit, license inventory, compressed bytes, peak memory, accessible controls and cancellation behavior. Use the same fixtures for comparison. Retain the ability to replace engines by keeping the document free of runtime-specific objects, executable options and persisted library state.

## Portable input and transformations

- **Document** chooses one source per view. A fenced inline block holds small JSON or CSV. A package-relative attachment or content-addressed internal blob carries larger data. A remote source names a registered provider, version and expected digest or freshness policy. Keep credentials and signed URLs out of documents. A private embed follows [Pieces attachment rights](PIECES-EDITOR.md), even when its parent is public.
- **Normalize** into versioned nodes, edges, groups and optional asset references. Use stable IDs, explicit direction, typed relations, optional finite weights, separate display names, descriptions, aliases, metaphor and role. Preserve parallel edges and self-loops where declared. Keep author positions, viewport hints and ephemeral selection in separate view records. Bind a saved layout to its graph digest.
- **Import** node/edge JSON first, then CSV edge lists, dense adjacency matrices and sparse COO/CSR. Require ordered node IDs, index base, direction, missing-value convention and duplicate policy. For example, with IDs A,B and zero-based indexes, matrix [[null,0],[2,null]] equals COO [(0,1,0),(1,0,2)] and CSR offsets [0,1,2], columns [1,0], weights [0,2]. Zero is a real weight. Validate dimensions, index ranges, monotone offsets and terminal count before allocation. Never densify sparse data. Reject ambiguous asymmetry in undirected mode. Later adapters may handle GraphML or GEXF with external entities disabled.
- **Transform** through registered, versioned adapters with declared input and output types, resource limits, diagnostics and a receipt linking input digest, parameters, adapter revision and output digest. Transliteration keeps original text and language tags. It must not merge identities. Treat document-supplied code and arbitrary dynamic imports as invalid.
- **Resolve** locally when practical. A proposed authenticated Worker endpoint accepts a provider ID, permitted object reference, revision, desired representation and bounded slice. Resolve server-side allowlisted destinations only. Recheck access, redirects, size, decompression, media type and digest. Return an authorized subgraph, coordinates or safe poster with a cursor and provenance. Key caches by audience, grants revision and source digest. No private counts, previews or labels after denial. Never send local data to a service without authorization. Offline clients retain permitted pinned copies and label stale results.

## Author cues and low-memory reading

| Shape | Suggested default | Escape hatch |
|---|---|---|
| Mind map, rooted tree, organization | Radial or top-down tidy tree | Collapse by depth, show secondary links separately |
| Forest | Pack components with separate roots | Focus one component |
| Dependency DAG or process diagram | Layered, left to right, named ports | Identify cycles, offer condensed groups or general graph |
| General graph | Bounded force pass with fixed seed | Neighborhood query or clustered overview |
| Vision board | Authored positions, image thumbnails, z order | List view and full detail on activation |

Treat layout, spacing, direction, pinned nodes, preferred focus, minimum label scale and clustering as hints. Honor explicit positions where feasible. Report overrides. Maintain a finite visible window in world coordinates. Fit selection, reset, undo local moves and expose equivalent keyboard actions. Prefer title, plain description, image reference with alt text and a safe link. Evaluate a tiny emphasis/list/link subset later. Exclude raw HTML, recursive embeds and arbitrary Markdoc evaluation. Only decode images for visible nodes.

Start with a fixed-aspect poster and text outline. Load one active renderer on explicit activation, optionally prefetch on visibility with consent. Virtualize lists and cull offscreen detail. Stop simulations when settled, cancel stale layouts, close workers and release GPU resources when detached. Trial thresholds of 250 visible labels and 2,000 visible nodes trigger progressive detail, never silent truncation. Benchmark sparse and dense inputs separately on an old Chromebook. Record cold bytes, peak tab memory, long frames and memory after twenty mount/unmount cycles. Opening a document with fifty inactive embeds must load zero graph engines.

## A shared room without device assumptions

Translate pointer, touch, keyboard, switch input, gaze, voice, remote AI calls and sensor adapters into the same validated commands. Output adapters consume authorized state changes for displays, speech or haptics. Keep physical actuation behind separate device-specific safety controls. A graph command can never authorize hardware motion.

- Local inspection is independent. A participant explicitly follows the shared camera and may leave immediately. Camera control, pointer annotations, node layout and semantic edits have distinct permissions.
- In a standup, a human or delegated service requests a turn. A room coordinator grants a short renewable lease for a resource such as the shared camera. Show holder, countdown, queue and release control. Allow moderated handoff, accessible interruption and immediate local escape. Use a separate per-node lease for dragging. Persist a layout only through an authorized save.
- Each command carries room, view, actor, delegated principal, device, operation ID, expected revision, resource, lease generation and typed parameters. Authenticate independently. Reject stale generations, replayed IDs, nonfinite coordinates and unauthorized changes. Coalesce movement frames. Commit final positions once. Keep an audit of grants and decisions without raw sensor streams.
- On disconnect let leases expire. Offline edits stay local until reconciled. A new presenter gets a higher generation. Late packets cannot move the camera. Test a human-to-AI-to-switch-user handoff with lost acknowledgements, overlapping drags and a revoked presenter. A shared display uses its own authorized audience, never the presenter's private inspector.

## Next milestones and decisions

1. **M2 · ragbaz-common and Pieces.** Parse the proposed tag, validate the fixture, generate static SVG and text from one model, and compare the interactive Cytoscape projection. Test print, keyboard, reduced motion, unavailable attachments and prior tags.
2. **M3 · worker and rbq.** Round-trip the three matrix forms above, exercise cancellation and denied remote fetches, then reopen a pinned private graph offline. Test that changing access invalidates previews.
3. **M4 · Dash room.** Demonstrate the lease scenario with two browsers and a synthetic input adapter before connecting sensors.

For maintainer, Claude and Codex review, Q1 covers the renderer. **Q2** asks whether rich text is needed beyond an inspector. **Q3** asks when a remote graph may refresh automatically. Prefer pinned revisions for published pieces. **Q4** asks who may interrupt the shared camera. Start with explicit release and moderator revocation. These choices remain open.
