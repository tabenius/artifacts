# Pieces editor — the authoring home for drafts and plans

Status: **draft design.** (Supersedes the earlier `DRAFT-PAD.md`.) The draft pad
is really a **pieces editor**: a piece *is* a draft. You write a piece in RAGBAZ
Dash, attach artifacts to it, reference those attachments inline as markdown
URLs, get a short shareable link, and optionally turn it into a conversation —
with or without an NDA. The pieces editor is the missing *origin* for the
altitude model in `PROVENANCE-ALTITUDES.md`: it is where a `draft:` / `piece:`
node is actually born.

Interim ownership: like the rest of `doc/plans/`, this lives in the `artifacts`
repo until a durable store exists in rbq / rebsync / r2.

## 1. Why this exists

`PROVENANCE-ALTITUDES.md` treats a draft as *untrusted upstream intent* and keeps
its body out of the governed ledger — WeftMark stores only the `refines` edge to
a `draft:<id>` node. It never said **where the body lives**. A piece is that
home: pieces are authored, attached-to, viewed, shared and converted in Dash, and
only their identity and lineage events cross into the governed world.

## 2. Identity and links

- **Id:** a short hex string, e.g. `9f3a2c71` — the piece's stable identity and
  the `piece:<id>` / `draft:<id>` node ref reserved in `PROVENANCE-ENVELOPE.md`.
- **Link:** `d/9f3a2c71` canonical. A slug is **opt-out**, not opt-in-only:
  `d/9f3a2c71-pieces-editor` only when explicitly enabled. A slug leaks the
  subject into the URL, referrer logs and history, so the safe default for
  anything that might carry an NDA is the bare hex. The hex alone always
  resolves; the slug is cosmetic and never required.

## 3. Attachments / artifacts on a piece

A piece can carry attachments (uploaded files) and artifacts (rendered things
from the artifact-builder, CAD/CAM sets, images, other pieces). Each attachment
has its own stable id — `att:<hex>` — and, crucially, **its own permissions**,
which need not match the piece's.

The author references an attachment inline with an internal markdown URL:

```markdown
See the [envelope diagram](piece:9f3a2c71/att:3b7e) and the
[sibling spec](piece:0a1b2c3d).
```

These refs are used **identically in the editor and in the viewer**: the renderer
resolves each ref *per reader* (§5). The body never stores a signed URL or the
attachment bytes — only the id. That keeps the piece movable and keeps resolution
honest.

## 4. References are capability *claims*, resolved at read time

Three distinct concepts, deliberately separated:

| concept | what it is | when | who may |
|---------|-----------|------|---------|
| **reference** | the markdown link (an id) | author time | always allowed to *write* |
| **grant** | who may resolve that id to content | explicit author action | recorded as a provenance edge |
| **resolution** | reader-rights ∩ grants → render / lock / hide | read time, per viewer | fail-closed |

The load-bearing rule: **writing a reference never grants access, and embedding
never widens an attachment's permissions.** Widening is always an explicit,
logged author choice (`relation: grants`). This is why a reference is cheap and
safe to write even to things the reader can't see — it resolves to a locked chip,
not a leak.

## 5. The hard part: an attachment with different permissions than the piece

Your questions — *ask when attaching? what about hand-written URLs? how is the UX
nice?* — all reduce to: **reconcile only on a downward delta, never force a
decision, resolve per-viewer.**

### 5.1 Attaching — ask only when it would silently hide content

On attach, compute the delta between the attachment's audience and the piece's
current audience:

- Attachment **equal or more permissive** → no prompt. Insert the ref. (Every
  piece-viewer can already see it.)
- Attachment **more restrictive** (some piece-viewers are blocked) → a
  **non-blocking inline prompt**, not a modal:

  > This attachment is visible to fewer people than this piece.
  > **[ Match piece ]  [ Keep restricted ]  [ Decide per viewer ]**

  Default is **Keep restricted** — least privilege. "Match piece" is an explicit
  widen (logged as a `grants` edge). "Decide per viewer" defers to resolution
  time with a request-access path.

So the editor interrupts the author in exactly one case: when inserting a ref
would make the piece's own audience hit a wall they can't see past. Never
otherwise.

### 5.2 Hand-written / pasted URLs — same reconciliation, lazily, with a live badge

The editor runs a **live resolver** on every ref the moment it appears, whether
attached or typed. Each ref is annotated inline with a small permission badge:

| badge | meaning |
|-------|---------|
| 🌐 | public |
| 🔓 | visible to everyone who can see this piece |
| 🔒 N | narrower — N of the piece's viewers would be blocked |
| ⚠️ | *you* can see it, but you haven't granted the piece's audience — downward delta |
| ⛔ | *you* can't resolve this id — it will be blocked for everyone (a broken ref, caught at author time) |
| ↗︎ | external URL — not access-controlled by us |

Hovering a `⚠️` or `🔒` ref offers the **same reconcile choice** as the attach
flow (`Match piece / Keep restricted / Decide per viewer`). So a hand-written URL
is never a second-class citizen and never a silent trap: it gets a badge the
instant it's typed, and the author reconciles lazily if and when they care. A
typed ref to something the author can't even see lights up `⛔` immediately — you
find out before the viewer does.

Nice-UX summary: **badges always, prompts only on a downward delta, defer is
always allowed, broken refs surface at author time.**

### 5.3 Viewer experience for a blocked ref

Per-viewer resolution, fail-closed. For each blocked ref the author picked a
disclosure mode (default per context):

- **redacted-visible** (default for collaboration): a neutral locked chip —
  `🔒 Attachment — Request access` — so the reader knows *something* is there and
  can ask. The chip reveals no title or content.
- **invisible** (default under NDA / secret context): the ref renders as nothing;
  the reader never learns it existed.

If resolution is ever *uncertain*, treat as no-access. The viewer never sees
bytes the grants don't cover, even transiently, because the body carries only
ids and the renderer resolves against the reader.

## 6. NDA = an authorization facet, not a new mechanism

An NDA is a gate on the resolve / convert edge: without it, the share edge
carries no gate; with it, the edge records an `authorized_by` + `attestation`
requirement and the link resolves **only** for a principal who has
countersigned. The countersignature is itself an attested provenance event. No
signature, no content — fail-closed, consistent with §5 and with the rest of the
suite. The same gate applies to a *restricted attachment*: "Match piece" under an
NDA'd piece grants only to the NDA'd audience.

## 7. MCP tool surface (Dash MCP server)

| tool | does |
|------|------|
| `piece.create` | new piece, returns `{id, link}` |
| `piece.read` | body + metadata (subject to resolution, §5) |
| `piece.edit` | replace / patch body; new version, prior retained |
| `piece.list` | pieces visible to the caller |
| `piece.attach` | add an attachment/artifact; returns `att:<id>`; runs the §5.1 delta check |
| `piece.comment` | threaded comment |
| `piece.get_link` | canonical link; `slug: true` opts a slug in |
| `piece.share` | grant another agent/human access (a `shared_to` edge) |
| `piece.grant` | widen an attachment's audience (an explicit `grants` edge) |
| `piece.convert_to_conversation` | open a conversation seeded by the piece; takes the NDA flag |

Promotion of a piece to a governed **plan** stays a WeftMark gateway
`apply_command` (`altitude.promote`), never a pieces tool — the editor mints no
governed artifacts.

## 8. Where it lives (recommended split)

Reuse the in-progress **dash + pieces + ragbaz-common + artifacts** CAD/CAM
document-set sharing substrate. A piece is a document set; a plain draft is a
one-artifact set, a CAD/CAM bundle a many-artifact set — same storage, renderer,
resolver.

| concern | home |
|---------|------|
| storage + editor/viewer + per-viewer resolver | Dash |
| id / slug / grant / NDA **schema** | ragbaz-common (shared by WeftMark and the MCP server) |
| the MCP tools (§7) | Dash MCP server |
| the `refines` edge + `piece:<id>` node | WeftMark (edge only; never the body) |

WeftMark governs the edge; the editor holds the body. The untrusted-content
boundary from `PROVENANCE-ALTITUDES.md` §3 stays intact.

## 9. Open questions

- Versioning granularity of `piece.edit` — leaning explicit snapshots over
  per-keystroke, to keep lineage legible.
- Does `convert_to_conversation` fork a new id (`derived_from` the piece) or
  append to the original node's lineage? Leaning new id.
- Attachment grant inheritance when a piece is itself attached to another piece
  (nested sets) — resolve transitively, fail-closed, or flatten at attach time?
- Retention / link migration when the rbq / rebsync / r2 store lands: `d/<hex>`
  links must survive.
