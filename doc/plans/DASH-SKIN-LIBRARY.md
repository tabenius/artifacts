# Dash skin library, icon sets, and bundled mono font

Status: **draft / scoping record.** Decisions made with the maintainer are
recorded at the end with date and rationale; silence and passing CI do not
establish agreement. Palettes and license notes here are authored presentation
data, not rendered gateway data.

This plan extends the theming reconciliation (see
`THEMING-RECONCILIATION.md`). That work unified the skin *model*
(`ragbaz.skin.v1`, a 6-key palette + backdrop + optional `document`) and kept a
small shared core (light / dark / explorer) as ragbaz-common built-ins. This
plan grows the *content* a user can choose from, without widening that shared
core.

## Goals

1. A larger, coherent **skin library** the Dash shell offers — suite-identity
   skins, reading skins derived from the Pieces presentation themes, a
   terminal/vim-inspired family, and an original artful skin — organised into
   named families the user can browse, apply, and fork.
2. A **switchable icon set** so the shell's iconography can follow a chosen
   family (the current bespoke SVGs, Tango, and a curated Nerd Fonts subset),
   all self-hosted under the strict CSP.
3. A **bundled monospace font** (Intel One Mono) for offline modes on both
   surfaces of the shared shell (see `ragbaz-dash/docs/SHARED-SHELL.md`): Dash's
   **cloud surface** and the **local console** (`surface: 'local'`,
   `mountOperatorShell`), Rebekah's built-in offline-first console.

### Terminology

Per `SHARED-SHELL.md`: the shared web GUI common to Dash and Rebekah is named
**Cord**; the chrome itself is the **aspect shell**; Dash is Cord's **cloud
surface**; the offline-first console in Rebekah is Cord's **local console**
(`surface: 'local'`). "Rebekah" below means that local console / its repo.

## Non-goals

- Widening the 6-key skin palette (decision D5 of the reconciliation stands).
- Any external font/image origin. Everything is self-hosted; CSP `connect-src`
  stays `'self'` and no third-party origin is added (Dash invariant #1).
- Account-stored, cross-device skin catalogues (decision D7 stands; the library
  ships with Dash and user skins stay in `localStorage`).
- Bundling anything whose license forbids redistribution (FA Pro, restricted
  Nerd Fonts glyph sets — see below).

## Decisions taken (see log for dates/rationale)

- **DL-1.** The expanded library is **Dash-local**: a curated preset catalogue
  shipped with Dash that the user applies or forks. ragbaz-common's shared
  built-ins stay minimal (light / dark / explorer). No change to the shared
  public skin contract.
- **DL-2.** Icon switching ships, **including a curated Nerd Fonts subset**,
  alongside the bespoke SVG set and Tango. All self-hosted; restricted glyph
  sets excluded and documented.
- **DL-3.** **Intel One Mono** (SIL OFL 1.1) is the bundled offline monospace
  for the Dash shell and Rebekah.

---

## 1. Skin library

### Structure

Skins are presets in a Dash-local module (proposed `src/skin-library.ts`),
each a valid `ragbaz.skin.v1` object plus catalogue metadata
`{ family, credit }`. The Settings skin manager gains a **browsable library**
grouped by family; "Apply" selects a preset, "Fork" copies it into the user's
editable `dash.operator.skins.v1` so the existing editor/export flow is reused
unchanged. Built-ins (light/dark/explorer) are not duplicated into the library;
they remain the base themes.

Palettes below are the 6 keys `bg / surface / fg / muted / accent / edge`, a
`base` (light|dark) and a `backdrop`. Terminal palettes are *adaptations* of
each scheme to the 6-key shell model, not verbatim 16-colour tables.

### Family: Suite identity

| id | label | base | bg | surface | fg | muted | accent | edge | backdrop | credit |
|----|-------|------|----|---------|----|-------|--------|------|----------|--------|
| detcordon | DetCordon | dark | #0a0e12 | #121a21 | #e8f0f4 | #8ba0ad | #43d9ad | #2a3a44 | mesh | original (this suite) |
| ragbaz-cc | ragbaz.cc | light | #f6f5f1 | #ffffff | #1b1b20 | #5b5b66 | #28634d | #e4e2da | grid | suite site palette |

`detcordon` is the skin shown in the screenshots; `ragbaz-cc` mirrors the
ragbaz.cc site identity (it is the current `light` built-in's palette surfaced
as a named, forkable preset with the site's green accent).

### Family: Reading (derived from the Pieces presentation themes)

Shell skins whose palette is drawn from each reading-copy theme, each carrying
a `document` preference so "Match my skin" and the Pieces default line up. These
adapt the authored reading themes; the renderers themselves are unchanged.

| id | label | base | bg | surface | fg | muted | accent | edge | backdrop | document |
|----|-------|------|----|---------|----|-------|--------|------|----------|----------|
| reading-heartfulness | Heartfulness | light | #fafafa | #ffffff | #2b2b2b | #6f6f6f | #b07d48 | #ececec | dots | heartfulness |
| reading-sci-tufte | Sci-Tufte | light | #fffff8 | #ffffff | #111111 | #6b6b6b | #a00000 | #e8e8e0 | grid | markdoc-ragbaz-sci-tufte |
| reading-prima-materia | Prima Materia | dark | #14110f | #1d1915 | #efe6d8 | #a79a86 | #c98a3a | #3a322a | topo | aether-prima-materia |
| reading-sun-and-moon | Sun and Moon | light | #f4efe6 | #ffffff | #221e1a | #6a6257 | #3a6ea5 | #e3dccd | weave | aether-sun-and-moon |
| reading-blackening | Blackening | dark | #0b0b0c | #16161a | #e9e9ee | #9a9aa6 | #8f82f2 | #2a2a32 | dots | aether-blackening |

(Exact accents to be confirmed against each renderer's own tokens during
implementation; values above are the adaptation targets.)

### Family: Terminal / vim

Each is an adaptation of a well-known scheme. License column is what governs
redistribution of the *scheme*; adapting colour values to our model is authored
work, credited in a NOTICE file shipped with the library.

| id | label | base | bg | surface | fg | muted | accent | edge | license / credit |
|----|-------|------|----|---------|----|-------|--------|------|------------------|
| gruvbox-dark | Gruvbox Dark | dark | #282828 | #3c3836 | #ebdbb2 | #928374 | #fe8019 | #504945 | MIT (morhetz/gruvbox) |
| gruvbox-light | Gruvbox Light | light | #fbf1c7 | #ebdbb2 | #3c3836 | #7c6f64 | #af3a03 | #d5c4a1 | MIT (morhetz/gruvbox) |
| solarized-dark | Solarized Dark | dark | #002b36 | #073642 | #93a1a1 | #586e75 | #268bd2 | #073642 | MIT (Ethan Schoonover) |
| solarized-light | Solarized Light | light | #fdf6e3 | #eee8d5 | #657b83 | #93a1a1 | #268bd2 | #eee8d5 | MIT (Ethan Schoonover) |
| monokai | Monokai | dark | #272822 | #3e3d32 | #f8f8f2 | #75715e | #f92672 | #49483e | reconstructed classic palette; attributed "inspired by Monokai". Monokai Pro is proprietary and not used |
| elflord | Elflord | dark | #000000 | #1a1a2e | #ffffff | #808080 | #40e0d0 | #303030 | Vim license (ships with Vim; charityware) |
| dracula | Dracula | dark | #282a36 | #44475a | #f8f8f2 | #6272a4 | #bd93f9 | #44475a | MIT (Dracula Theme) |
| nord | Nord | dark | #2e3440 | #3b4252 | #d8dee9 | #4c566a | #88c0d0 | #434c5e | MIT (Arctic Ice Studio) |
| tomorrow-night | Tomorrow Night | dark | #1d1f21 | #282a2e | #c5c8c6 | #969896 | #81a2be | #373b41 | MIT (Chris Kempson / base16) |
| one-dark | One Dark | dark | #282c34 | #21252b | #abb2bf | #5c6370 | #61afef | #3b4048 | MIT (Atom / One Dark) |
| tokyo-night | Tokyo Night | dark | #1a1b26 | #24283b | #c0caf5 | #565f89 | #7aa2f7 | #292e42 | MIT (enkia/tokyo-night) |

That covers the requested monokai, gruvbox dark/light, solarized dark/light,
elflord, plus five further popular schemes (Dracula, Nord, Tomorrow Night, One
Dark, Tokyo Night), all MIT except elflord (Vim license) and monokai
(reconstructed + attributed).

### Family: Artful

| id | label | base | bg | surface | fg | muted | accent | edge | backdrop | credit |
|----|-------|------|----|---------|----|-------|--------|------|----------|--------|
| rice-paper-koi | Rice Paper & Koi | light | #f3ead3 | #faf5e6 | #2a2622 | #7b6f5c | #d4512e | #e0d3b0 | topo | original (yellowish rice-paper ground, sumi ink, koi-orange accent, mountain backdrop) |

The "mountains / koi" motif is carried by the `topo` backdrop tinted from the
palette (CSS/`data:`-SVG, per invariant #1) plus the warm ground and ink fg; no
raster art, no external asset.

### Attribution

A `src/skin-library.NOTICE.md` (and a short in-app credits line in the library
view) lists each adapted scheme, its author, and its license. MIT and OFL texts
are vendored where their terms require the license to travel with the work.

---

## 2. Icon sets

### Current state

Dash has **no icon font**. Icons are bespoke inline `<svg>` drawn with
`currentColor` (e.g. `src/FactoryIcon.tsx`); there is no central icon registry.
This is deliberate for the CSP (invariant #1) and keeps icons palette-driven.

### Design

Introduce a **semantic icon registry**: a map from semantic name (e.g.
`instance`, `keystore`, `handoff`, `menu`) to a renderer per icon set. A
`IconSet` setting (new `account_settings`/local preference) chooses the active
set; a central `<Icon name=…>` component resolves it. The current bespoke SVGs
become the default set ("Longhouse"), so the shell looks identical until a user
opts into another set.

Sets, all **self-hosted** (bundled in Dash assets, no external origin):

| set | form | license | status |
|-----|------|---------|--------|
| Longhouse (current) | inline SVG, `currentColor` | original | default, unchanged |
| Tango | SVG (recoloured to `currentColor` where sensible) | public domain (Tango Desktop Project) | include |
| Nerd Fonts (curated subset) | self-hosted WOFF2 subset | per-source OFL/MIT/Apache | include, curated |

### Nerd Fonts: what is in and what is out

Nerd Fonts aggregates many glyph sources under different licenses. We bundle a
**curated subset** and exclude anything whose terms or trademarks make
redistribution unclear:

- **Included** (permissive, redistributable): the base symbol sets commonly
  under OFL/MIT/Apache — e.g. Font Awesome Free glyphs (CC BY 4.0 / OFL),
  Octicons (MIT), Material Design Icons (Apache/OFL), Codicons (CC BY 4.0),
  Devicons (MIT), Weather Icons (OFL).
- **Excluded**: Pomicons (more restrictive license), Seti-UI / custom sets with
  unclear terms, and any vendor **brand/logo** glyphs (trademark risk).
- The subset is generated from pinned upstream sources, each source's license
  vendored next to the subset, and the exact included code-point ranges listed
  in a manifest so the bundle is auditable. We subset for size, so the subset is
  **renamed** (not shipped under "Nerd Font" or a reserved upstream name) and
  the manifest records provenance.

Font Awesome Free *on its own* was offered and not chosen as a separate set; its
freely-licensed glyphs arrive via the curated Nerd Fonts subset instead.

### CSP / safety

Fonts and SVGs are same-origin static assets served through
`withSecurityHeaders`; `font-src 'self'` (added to the existing CSP without any
third-party origin). No `connect-src` change. Icons that are glyphs render as
text with `aria-hidden` and an accessible label on the control, matching the
current pattern.

---

## 3. Bundled mono font — Intel One Mono

**License: SIL OFL 1.1** ("Intel One Mono" is the Reserved Font Name). Suitable
to self-host for offline modes in the Dash shell and Rebekah.

Compliance:

- Vendor the **unmodified** WOFF2 per weight from a pinned `intel/intel-one-mono`
  release, with the upstream `OFL.txt` and copyright beside it. (Subsetting is a
  modification under OFL and would require renaming away from the reserved name,
  so we ship the font unmodified.)
- Confirm each vendored file is OFL **1.1** (a Fedora review noted some files
  carried 1.0); pin to a release where the shipped faces are 1.1.
- `@font-face` with `font-display: swap`, `src: local()` then the bundled WOFF2;
  `font-src 'self'`. No external origin.
- Cloud surface (Dash): offer it as the shell/preview monospace (a font choice
  in Settings, or the default where a mono face is used). Local console
  (Rebekah): **separate repo — not in this session's scope**; mirror the same
  vendored font + OFL file there as a follow-up PR, bundled with the vendored
  `operator-views.js`.

---

## Phasing (PRs)

1. **Skin library — suite + reading + artful families** (Dash): `src/skin-library.ts`
   with detcordon, ragbaz-cc, the five reading skins, rice-paper-koi; the
   Settings "Library" browse/apply/fork UI; NOTICE file; UI test coverage.
2. **Skin library — terminal/vim family** (Dash): the eleven schemes above +
   their NOTICE entries + tests.
3. **Bundled mono font** (Dash): vendor Intel One Mono (OFL), `@font-face`,
   `font-src 'self'`, Settings choice; a sync/pin script like the other vendored
   assets so it is auditable.
4. **Icon registry + Tango set** (Dash): the `<Icon>` abstraction, the current
   SVGs as the default set, Tango as the second set, the IconSet setting.
5. **Nerd Fonts curated subset** (Dash): the subset generator + manifest +
   per-source licenses + the third icon set.
6. **Rebekah mono font** (rebsync/Rebekah repo, out of this session's scope):
   mirror PR.

Each PR is draft-first; the maintainer authorises merges and deploys per the
established rhythm. Fonts and subsets are vendored via pin scripts (never
hand-edited), matching how `shared/skins.js` and other vendored assets are kept.

## Open questions

- **SL-1.** Confirm the five reading-skin accents against each renderer's own
  tokens at implementation time (values here are targets).
- **SL-2.** Which Rebekah repo hosts the mirrored mono font (name it so PR 6 can
  be scoped)?
- **SL-3.** Should the terminal/vim skins also carry a matching `document`
  preference, or leave `document` unset (no preferred reading theme)?

## Decisions log

- **DL-1 — 2026-12-27.** Expanded skin library is **Dash-local** (curated preset
  catalogue), shared built-ins stay light/dark/explorer. Rationale: keeps the
  shared public skin contract small (consistent with reconciliation D5), matches
  "adopt into Dash", lets the user fork presets through the existing editor.
  Discussion: this session (maintainer chose "Dash-local catalogue").
- **DL-2 — 2026-12-27.** Icon switching ships **including a curated Nerd Fonts
  subset**, with Tango and the current SVGs, all self-hosted; restricted glyph
  sets excluded and documented. Rationale: maintainer chose the fullest icon
  scope; licensing handled by curation + manifest + vendored licenses.
  Discussion: this session.
- **DL-3 — 2026-12-27.** **Intel One Mono** (SIL OFL 1.1) is the bundled offline
  monospace for Dash and Rebekah, vendored unmodified with its OFL text.
  Rationale: maintainer asked; OFL permits self-hosted redistribution, fitting
  the strict CSP. Discussion: this session.
