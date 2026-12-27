# Theming reconciliation — one skin system for the suite

Status: **draft / scoping record, not an implemented change.** Decisions are the
maintainer's; this records the landscape, a proposed unified model, the
security envelope it must live inside, and the open questions. Examples are
synthetic.

## Outcome

Today the suite expresses "a named look" in **four incompatible shapes** across
three repos. A user asked Dash to (a) allow a background texture in Settings,
(b) ship subtle textures tied to the built-in skins, (c) let those textures be
used in **their own** skins, and (d) make skins **shareable as a URL or a
download**. That request cannot be answered coherently without first deciding
what a "skin" *is* across the suite — otherwise Dash grows a fifth shape.

The outcome this plan proposes: **one skin token schema (`ragbaz.skin.v1`),
sourced in `ragbaz-common`, consumed by every surface**, with a thin
compatibility shim per consumer. Backgrounds and sharing then fall out of the
shared model rather than being bolted onto Dash alone.

## Observed behaviour (what exists today)

Four theming systems, none aware of the others:

| # | System | Where | Shape | Scope |
|---|--------|-------|-------|-------|
| 1 | Dash chrome palette | `ragbaz-dash` `src/OperatorTheme.tsx` + `styles.css` / `shell/shell.css` | `data-theme` ∈ `system\|light\|dark\|explorer`; CSS `--bg/--surface/--fg/--accent/…` tokens per selector block | dashboard UI only |
| 2 | Shared operator palette | `ragbaz-common` `src/widgets/operator-theme.css`, vendored into Dash as `src/shared-operator/operator-theme.css` | `[data-ragbaz-theme="explorer"]` → `--ragbaz-theme-*` tokens | operator widgets / examples |
| 3 | Pieces presentation themes | catalogue `tabenius/pieces.ragbaz` (`shared/pieces-labs.js` `THEMES`), renderer `ragbaz-common` `scripts/build-markdoc-ragbaz-sci-tufte.mjs` (+ `demo/markdoc-ragbaz/{heartfulness,aether}.js`) | five full **meta-documents** (`ragbaz.document/1` / `ragbaz.meta-document/1`): `heartfulness`, `markdoc-ragbaz-sci-tufte`, `aether-prima-materia`, `aether-sun-and-moon`, `aether-blackening` — typography, layout, ornament (SVG plates, botanicals), each with an internal document theme (`paper@1`) | a written piece's reading copy (letters, essays, NDAs) |
| 4 | dialogdoc typography themes | `ragbaz-dash` `src/experimental/skills/dialogdoc/scripts/lib/typography.mjs` `THEMES` | `Record<id,{label,dark,vars:{bg,fg,muted,accent,rule,user,code,codefg,sel}}>` — `paper/ink/sepia/fjord/nocturne/phosphor/redline/…` | the dialogdoc reader |

Key facts the model must respect:

- **Palette is expressed four ways** for the same idea: a named palette with
  `bg/surface/fg/muted/accent/…`. System 4's `{label,dark,vars}` is the
  cleanest and most reusable; system 2's `--ragbaz-theme-*` is the most widely
  consumed by shared widgets; system 1 is per-selector CSS blocks (hard to
  extend without editing CSS); system 3 carries palette *inside* a document
  template (`paper@1`).
- **Two distinct layers are tangled.** A *palette* (colours, dark/light) is one
  thing; a *document presentation* (typography, layout, ornament — the
  aether/heartfulness/tufte templates) is a layer **above** palette. The word
  "theme" is overloaded across both.
- **Sharing/export already has a schema family** in Pieces:
  `ragbaz.pieces-labs-export.v1`, `ragbaz.piece-export/v2`,
  `ragbaz.reading-copy/v1`. A skin-sharing format should join this family, not
  invent an unrelated one.
- **Vendoring is one-directional and pinned.** Dash pulls from `ragbaz-common`
  (`pieces-renderer.lock.json`, `sync-*` scripts) and `pieces.ragbaz`; vendored
  files are never hand-edited. So the shared model's **home is `ragbaz-common`**
  and Dash consumes it through a sync script, like everything else.

## The security envelope (non-negotiable)

Dash invariant #1: every response carries `withSecurityHeaders`; the CSP allows
**no third-party origin** and `connect-src` stays `'self'`. The served CSP is:

```
default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline';
font-src 'self'; img-src 'self' data:; connect-src 'self'
```

Consequences that **shape the whole design**:

- A skin — built-in, custom, or **shared/imported** — may **never** carry an
  external image or font URL. Backgrounds are CSS-generated or `data:`-SVG
  **driven by the skin's own palette tokens**; there is no `url(https://…)`
  anywhere, ever. (Pieces already learned this: `PiecesPreview.tsx` disables the
  remote-font option inside Dash.)
- Custom-skin colours are applied via the DOM API (`style.setProperty`), which
  parses each value as a single property value and silently drops invalid ones —
  so a hostile colour string **cannot break out into another declaration**.
  Imported skins are additionally validated against a strict token schema before
  storage/display, and all text (skin names, author labels) renders through
  React (invariant #6), never `dangerouslySetInnerHTML`.
- A shared skin is therefore **self-contained data** (palette + a backdrop id
  from the fixed set + document-template id from the fixed set), never a pointer
  to fetchable content. This is what makes "share as a URL" safe: the URL
  *carries* the skin, it does not *reference* one.

## Proposal — `ragbaz.skin.v1`

### P.1 One schema, three layers

A skin names a look as **layers that compose**, so palette and document
presentation stop being conflated:

```jsonc
// ragbaz.skin.v1  (synthetic example)
{
  "schema": "ragbaz.skin.v1",
  "id": "dusk-ledger",              // slug, [a-z0-9-], client-assigned for custom
  "label": "Dusk ledger",           // plain text, rendered through React
  "base": "dark",                   // "light" | "dark" — decides fallbacks + color-scheme
  "palette": {                      // the one shared vocabulary (system 4's shape, widened)
    "bg": "#0e1621", "surface": "#151f2c", "fg": "#f4efe6",
    "muted": "#a7b3c2", "accent": "#f0b666", "edge": "#465970"
  },
  "backdrop": { "pattern": "topo", "intensity": 0.06 },  // pattern ∈ fixed set; 0..0.2
  "document": "aether-sun-and-moon" // optional: a Pieces presentation id, or null
}
```

- `palette` keys are a **fixed, named set** (the superset the four systems
  already share). Each consumer maps these to its own CSS custom properties via
  a small adapter — it does **not** invent new keys.
- `backdrop.pattern` ∈ a **fixed set** defined once in `ragbaz-common`
  (e.g. `none`, `grid`, `dots`, `weave`, `topo`, `mesh`), each a palette-driven
  CSS/`data:`-SVG texture. `intensity` is clamped. No URLs.
- `document` is an **optional** reference to a Pieces presentation id (system 3)
  — the "above palette" layer. For pure UI chrome (Dash) it is `null`; for a
  written piece it selects the reading-copy template. This is how the two
  tangled layers separate cleanly: **palette + backdrop are shareable
  everywhere; document template applies only where a document is rendered.**

### P.2 Home and consumers

- **Home: `ragbaz-common`** — the `ragbaz.skin.v1` schema, the fixed backdrop
  pattern set (as a palette-driven CSS module + `data:`-SVG generator), the
  built-in skin catalogue, and a strict validator. Published like the other
  shared modules and **pinned/vendored** into Dash (new `sync-skins.mjs` +
  `skins.lock.json`, mirroring `sync-*`), never hand-edited downstream.
- **Consumer: Dash chrome (system 1 & 2).** `OperatorTheme.tsx` becomes a thin
  adapter: it reads the active skin, writes `data-theme`/`data-ragbaz-theme` for
  the base, applies `palette` overrides via `style.setProperty`, and sets a
  `data-skin-backdrop` + `--skin-backdrop-intensity`. The current four built-ins
  (`system/light/dark/explorer`) become entries in the shared catalogue;
  `explorer` reconciles with system 2's `--ragbaz-theme-*` (one palette, two
  token namespaces fed from it).
- **Consumer: Pieces reading copy (system 3).** The renderer keeps producing the
  five presentations, but their internal `paper@1`-style palette is **fed from
  the shared `palette`** rather than hard-coded, so a piece and the dashboard
  around it can share one skin. `document` selects the template.
- **Consumer: dialogdoc (system 4).** Its `THEMES` become shared-catalogue
  entries (its shape is already the model); the module re-exports from the
  vendored source instead of defining its own.

### P.3 The user's four asks, resolved by the model

| Ask | Resolution |
|-----|------------|
| (a) Allow a background texture in Settings | A "Background texture" control (off / built-in / per-skin) gating `data-skin-backdrop`. Default **subtle-on**; off is one click. |
| (b) Subtle textures tied to built-in skins | Each built-in catalogue entry gets a signature `backdrop` (e.g. light→`grid`, dark→`dots`, explorer→`topo`), palette-driven so it adapts. |
| (c) Use textures in your own skins | A custom skin is a `ragbaz.skin.v1` with user palette + a `backdrop.pattern` chosen from the fixed set. Stored in `localStorage` (`dash.operator.skins.v1`), like the existing per-browser theme choice (not account state). |
| (d) Share skins as URL or download | Export a `ragbaz.skin.v1` as (i) a `#skin=<base64url>` fragment on `/settings` (no new route — handled client-side on mount, offered for import after strict validation), and (ii) a `*.skin.json` download, aligning with the `ragbaz.*-export` family. Import validates against the schema and the fixed pattern/document sets before storing or displaying. |

## Phased rollout (so value ships without a big-bang cross-repo change)

1. **TH-A (Dash-only, ships first):** introduce `ragbaz.skin.v1` *shape* locally
   in Dash (not yet vendored), convert the four built-ins to catalogue entries,
   add the fixed backdrop set (palette-driven CSS/`data:`-SVG), the Settings
   texture control, custom skins, and share/import (URL + download). This
   delivers (a)–(d) behind the shared *shape* without waiting on `ragbaz-common`.
2. **TH-B (`ragbaz-common`):** lift the schema, backdrop set, built-in catalogue
   and validator into `ragbaz-common`; add `sync-skins.mjs` + `skins.lock.json`
   in Dash and switch Dash to the vendored source. Reconcile `explorer` with
   `--ragbaz-theme-*`.
3. **TH-C (Pieces):** feed the reading-copy template palette from the shared
   `palette`; expose `document` selection so a piece and its surrounding
   dashboard can share one skin. Join skin export to the `ragbaz.*-export` family.
4. **TH-D (dialogdoc):** re-export `THEMES` from the vendored catalogue; retire
   the local copy.

Each phase is independently reviewable and shippable. TH-A is the only one the
user's immediate request strictly needs; B–D remove the remaining duplication.

## Invariants this work must keep

- **Invariant #1 (CSP / no third-party):** no external image/font URL in any
  skin, built-in, custom or shared. Backdrops are palette-driven CSS/`data:`-SVG.
- **Invariant #6 (render untrusted through React):** skin labels/author text
  render as React text; colours applied via `style.setProperty`; imported skins
  validated against the schema + fixed sets before storage/display.
- **Never invent data:** skins are presentation chrome, authored explanatory
  content — not rendered gateway/instance data. This work touches no gateway
  projection, no `/api`, no routing (sharing is a client-side hash fragment on
  the existing `/settings`), and no auth. (So it does **not** require a
  `docs/PLAN.md` auth/routing/data review — but this plan records that fact.)
- Per-browser, not account state: the theme choice today is per-browser
  (`localStorage`), like term help and workspace layout; custom skins stay the
  same, so no new account storage or migration.

## Failure cases & acceptance tests (synthetic)

- **Hostile import:** a `#skin=` fragment whose `palette.accent` is
  `"red;background:url(//x)"` → validator rejects (not a valid colour token);
  even if applied, `style.setProperty` drops it. No request leaves the browser.
- **Unknown backdrop/document:** `backdrop.pattern: "evil"` or
  `document: "../etc"` → rejected; not in the fixed set.
- **Intensity out of range:** `intensity: 9` → clamped to the max.
- **Round-trip:** export a custom skin → URL and `.skin.json`; re-import each →
  identical stored skin; applied palette/backdrop match.
- **Texture off:** with the Settings control off, no `data-skin-backdrop` is set
  on any surface; palette unaffected.
- **CSP hold:** build + a header assertion that the served CSP is unchanged and
  no skin emits an external `url()`.

## Open questions

- **TH-1.** Backdrop set membership: which patterns ship (proposed `none/grid/
  dots/weave/topo/mesh`)? Maintainer's call on the catalogue. — **Resolved**
  (D4, 2026-12-27): ratify the shipped six.
- **TH-2.** Should the shared `palette` key set be exactly system 4's
  (`bg/fg/muted/accent/rule/user/code/codefg/sel`) widened with
  `surface/edge`, or a smaller core with per-consumer extensions? Affects how
  much each adapter maps. — **Resolved** (D5, 2026-12-27): keep the shipped
  6-key core with per-consumer adapters.
- **TH-3.** Does `explorer` stay a distinct built-in, or become "dark +
  amber accent + topo backdrop" expressed purely in the shared model (letting
  `--ragbaz-theme-*` derive from `palette`)? — **Resolved** (D6, 2026-12-27):
  derive it from the shared model; implemented as Scope A (`tabenius/ragbaz-common#70`).
- **TH-4.** Custom-skin sharing: is a `#skin=` URL + `.skin.json` sufficient, or
  does the maintainer want a catalogue (account-stored, cross-device) later?
  (The latter would be the first account-state theming — out of scope for TH-A.)
  — **Resolved** (D7, 2026-12-27): keep the URL + file; no account catalogue now.
- **TH-5.** Phase ordering: ship TH-A Dash-only now and reconcile upward (B–D)
  after, or hold TH-A until the `ragbaz-common` schema (TH-B) is agreed so Dash
  never carries a soon-replaced local shape? — **Resolved** (D1, 2026-12-26).

## Decisions

Maintainer decisions, most recent first. Decision IDs are stable; open questions
they resolve are noted. All five open questions (TH-1..TH-5) are now resolved;
one accepted design, TH-3 (D6), has implementation still pending.

- **D7 — 2026-12-27 (resolves TH-4).** Custom-skin sharing stays the shipped
  `#skin=` URL + `.skin.json` file (now wrapped as `ragbaz.skin-export/v1`);
  **no account-stored catalogue for now**. Rationale: per-browser sharing meets
  the need without introducing the suite's first account-state theming (new
  schema, auth, audit); revisit if cross-device demand appears, as a separate
  design. Discussion: this session.
- **D6 — 2026-12-27 (resolves TH-3).** `explorer` becomes **"dark base + amber
  accent + topo backdrop" derived from the shared model**, rather than a
  hand-kept distinct built-in. Rationale: one fewer special case; its look is
  already expressible as palette + backdrop, so the shared model should carry
  it. **Implemented as Scope A** (`tabenius/ragbaz-common#70`): the operator-views
  widget theme (`src/widgets/operator-theme.css`) and the `ragbaz.skin.v1`
  built-in `explorer` carry the same six core colours (bg, surface, ink=fg,
  muted, edge, accent), and a drift-guard test makes `skins.js` the single
  source for them. Scope note: `operator-theme.css` is a static file vendored
  byte-pinned into consumers, and its richer semantic tokens (raised, good,
  danger, grid, …) lie outside the six-key palette (D5); a build-time generator
  would reformat the file and force consumers to re-pin for zero visible change,
  so the guard keeps the emitted CSS byte-identical and no consumer re-pin or
  redeploy follows. The fuller option (retire the parallel
  `data-ragbaz-theme="explorer"` path and render explorer purely through the
  skin system) was weighed and not taken — larger, with real risk of visible
  operator-widget changes. Discussion: this session.
- **D5 — 2026-12-27 (resolves TH-2).** Keep the shipped **6-key core**
  (`bg/surface/fg/muted/accent/edge`) with **per-consumer adapters**, not a
  widened shared set. Rationale: the small core stays legible and stable; each
  consumer already owns its extra vars (dialogdoc's 9-var adapter, Pieces' CSS
  custom properties), so widening the contract would add coupling for little
  gain. Discussion: this session.
- **D4 — 2026-12-27 (resolves TH-1).** Ratify the shipped backdrop set:
  `none/grid/dots/weave/topo/mesh`. Rationale: the proposed six cover the range
  (flat to textured) and are all palette-tinted CSS/`data:` SVG within the
  strict CSP; no gap or redundancy argues for changing the catalogue. Changing
  ids later would be a schema-touching change across consumers. Discussion: this
  session.
- **D3 — 2026-12-26 (reshapes TH-D).** dialogdoc becomes a **consumer** of the
  shared catalogue, not a replacement for it. The plan's original "retire the
  local copy" assumed the catalogue would carry dialogdoc's 9-var shape; the
  shipped shape is the 6-key core with three built-ins, so retiring would delete
  dialogdoc's eight authored reading themes. Instead: keep those themes; add an
  adapter that renders any `ragbaz.skin.v1` skin as a dialogdoc theme; re-export
  the shared built-ins through it; and accept a shared skin (`--skin`
  file/`#skin=`) so a typeset dialogue can wear the dashboard's skin. Rationale:
  reconcile toward one model without destroying authored presentation content.
  Discussion: this session.
- **D2 — 2026-12-26 (resolves part of TH-C).** The Pieces reading-copy preview
  shares the operator's skin **only when opted in**: a "Match my skin" toggle by
  the preview, default **off**, so each reading copy keeps its own designed
  palette (heartfulness's cream, the aether plates) until asked to unify.
  Rationale: the reading-copy templates are themselves authored looks; a quiet,
  reversible, per-viewer opt-in shares a skin without erasing them. The other
  TH-C items (a skin declaring a preferred `document`/template; joining skin
  export to `ragbaz.*-export`) stay open. Discussion: this session.
- **D1 — 2026-12-26 (resolves TH-5).** Ship **TH-A Dash-only first, then
  reconcile upward**. Rationale: answer the user's texture/skin request at once;
  TH-B homed the shape in `ragbaz-common` immediately after, so Dash's local
  copy was short-lived. Discussion: this session.

### Implementation (accepted design → code)

- **TH-A** — Dash skin shape, textures, custom skins, URL/file sharing:
  `RAGBAZ/ragbaz-dash#115` (merged, deployed).
- **TH-B** — `ragbaz.skin.v1` homed in `ragbaz-common` and vendored into Dash:
  `tabenius/ragbaz-common#68` + `RAGBAZ/ragbaz-dash#117` (both merged; Dash
  deployed).
- **TH-C** — Pieces reading-copy preview shares the operator skin (opt-in, D2):
  `RAGBAZ/ragbaz-dash#118` (merged; Dash deployed). Follow-ups, both now done:
  skin file export joins the `ragbaz.*-export` family as `ragbaz.skin-export/v1`
  (`RAGBAZ/ragbaz-dash#124`, merged + deployed); and a skin may declare a
  preferred Pieces presentation — `ragbaz.skin.v1` gained an optional `document`
  (`tabenius/ragbaz-common#69`, merged) that the skin editor sets and a new
  Pieces fragment defaults to (`RAGBAZ/ragbaz-dash#125`, open).
- **TH-D** — dialogdoc consumes the shared catalogue (adapter + re-export +
  `--skin`, D3): `RAGBAZ/ragbaz-dash#120` (merged; Dash deployed).
- **TH-3 / D6** — explorer's six core colours sourced once from the shared
  built-in (Scope A, drift guard): `tabenius/ragbaz-common#70` (merged). No
  emitted CSS change, so no consumer re-pin or Dash deploy follows.

Verification lives with each PR; shipping does not by itself close an open
question above.

## Links

- Co-located: `DASH-UX.md` (the Dash UX vision this extends), `PIECES-EDITOR.md`
  (the authoring home whose presentations are theming system #3),
  `SUITE-TOPOLOGY.md` (shared chrome vs Dash-unique).
- Code (read-only references): `ragbaz-dash` `src/OperatorTheme.tsx`,
  `src/shared-operator/operator-theme.css`, `src/PiecesPreview.tsx`,
  `src/experimental/skills/dialogdoc/scripts/lib/typography.mjs`,
  `shared/pieces-labs.js`; `ragbaz-common` `src/widgets/operator-theme.css`,
  `scripts/build-markdoc-ragbaz-sci-tufte.mjs`,
  `demo/markdoc-ragbaz/{heartfulness,aether}.js`.
