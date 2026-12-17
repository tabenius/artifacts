# Draft pad — authoring home for drafts, shareable and convertible

Status: **draft design.** A pad in RAGBAZ Dash where a human or agent writes a
draft, gets a short shareable link, and optionally turns it into a conversation —
with or without an NDA. The pad is the missing *origin* for the altitude model in
`PROVENANCE-ALTITUDES.md`: it is where a `draft:` node is actually born.

Interim ownership: like the rest of `doc/plans/`, this design lives in the
`artifacts` repo until a durable store exists in rbq / rebsync / r2.

## 1. Why this exists

`PROVENANCE-ALTITUDES.md` treats a draft as *untrusted upstream intent* and keeps
its body out of the governed ledger — WeftMark stores only the `refines` edge to
a `draft:<id>` node. That design never said **where the draft body lives**. The
pad is that home: drafts are authored, viewed, edited and shared in Dash, and
only their identity and lineage events cross into the governed world.

## 2. Identity and links

- **Id:** a short hex string, e.g. `9f3a2c71`. This is the draft's stable
  identity and the `draft:<id>` node ref already reserved in
  `PROVENANCE-ENVELOPE.md`.
- **Link:** `d/9f3a2c71` canonical. A slug is **opt-out**, not opt-in-only:
  `d/9f3a2c71-provenance-envelope` only when a slug is explicitly enabled.
  Rationale — a slug leaks the draft's subject into the URL and into referrer
  logs and browser history, so the safe default for anything that might later
  carry an NDA is the bare hex. The hex alone always resolves; the slug is
  cosmetic and never required.

## 3. MCP tool surface (Dash MCP server)

Minimal, verb-per-tool, all returning the draft id / link:

| tool | does |
|------|------|
| `draft.create` | new pad, returns `{id, link}` |
| `draft.read` | fetch body + metadata (subject to authorization, §5) |
| `draft.edit` | replace / patch body; new version, prior retained |
| `draft.list` | drafts visible to the caller |
| `draft.comment` | threaded comment on a draft |
| `draft.get_link` | canonical link; `slug: true` to opt a slug in |
| `draft.share` | grant another agent/human access (§4) |
| `draft.convert_to_conversation` | open a conversation seeded by the draft (§4), takes the NDA flag (§5) |

The surface is deliberately CRUD + share + convert; it does not reach into
governance. Promotion of a draft to a *plan* stays a WeftMark gateway
`apply_command` (`altitude.promote`), not a pad tool — the pad never mints
governed artifacts.

## 4. Sharing and conversion

- **Share to agent/human.** `draft.share` records who may resolve the link. Each
  grant is a `provenance.edge.v1` event off the `draft:<id>` node
  (`relation: shared_to`, `authorized_by` the sharer), so the draft's exposure is
  itself auditable lineage, not an opaque ACL change.
- **Convert to conversation.** `draft.convert_to_conversation` opens a
  conversation (with an agent or a human) seeded by the draft body. This is the
  bridge to the altitude model: the resulting discussion can be promoted to a
  plan, and the `refines` edge points back at this `draft:<id>`.

## 5. NDA = an authorization facet, not a new mechanism

An NDA is **not** a separate system — it is a gate on the resolve / convert edge:

- *Without NDA:* the share / convert edge carries no gate; anyone the link is
  shared with resolves the body.
- *With NDA:* the edge records an `authorized_by` + `attestation` requirement; the
  link resolves to content **only** for a principal who has countersigned. The
  countersignature is itself an attested provenance event (same `attestation`
  block as the envelope). No signature, no content — fail-closed, consistent with
  the rest of the suite.

This reuses exactly the authorization/attestation facets the envelope already
defines; the pad adds no bespoke access-control model.

## 6. Where it lives (recommended split)

Reuse the in-progress **dash + pieces + ragbaz-common + artifacts** CAD/CAM
document-set sharing substrate rather than building a parallel one. A draft is
simply a **one-artifact document set**; the CAD/CAM case is a many-artifact set,
so the same storage, renderer and link resolver serve both.

| concern | home |
|---------|------|
| storage + renderer/viewer/editor + link resolver | Dash |
| id / slug / NDA / authorization **schema** | ragbaz-common (shared by WeftMark and the MCP server) |
| the MCP tools (§3) | Dash MCP server |
| the `refines` edge + `draft:<id>` node | WeftMark (edge only; never the body) |

Keeping the schema in ragbaz-common means WeftMark and the pad agree on one
definition of a draft's identity, slug policy and NDA facet, and the
untrusted-content boundary from `PROVENANCE-ALTITUDES.md` §3 stays intact:
WeftMark governs the edge, the pad holds the body.

## 7. Open questions

- Versioning granularity of `draft.edit` — every keystroke, every save, or
  explicit snapshots? (Leaning explicit snapshots, to keep the lineage legible.)
- Does `convert_to_conversation` fork a *new* draft id for the conversation's
  output, or append to the original node's lineage? (Leaning new id, `derived_from`
  the original.)
- Retention: when the rbq / rebsync / r2 store lands, how do existing `d/<hex>`
  links migrate without breaking shared references?
