# ragbaz-render

One OCI image that turns a Markdown file into a standalone HTML reading copy,
offline, with no branch to drift and no network to fetch from.

This is the "compiled state" of the draft pipeline: the renderer sources are
vendored at one reviewed commit, dependencies come from the reviewed lockfile,
and the image proves at build time that it can render. A machine with the
archive and podman needs nothing else — no `ragbaz-common` checkout, no
`node_modules`, no worktree that may have moved.

## Why vendored sources

The old pipeline depended on a worktree (`ragbaz-common-pieces-print`) checked
out at a particular commit, and on an adapter whose own pin had moved. Both are
ambient state: they change under you. Here the source is
`vendor/ragbaz-common-0fdff6e.tar.gz`, a `git archive` of
`tabenius/ragbaz-common@0fdff6ed…`, verified by SHA-256 during `docker build`.
A changed archive fails the build, which is the only place it can fail safely.

## Build

```
./build.sh                        # -> ~/.local/ragbaz/artifacts/render.oci
ARTIFACT_DIR=/srv/tmp/out ./build.sh
```

`build.sh` builds, renders the fixture twice and refuses to export unless both
renders are identical, then writes `render.oci` and `render.oci.json`. The
sidecar records the archive digest, image digest, renderer commit and the
fixture's render digest — the values to compare when you wonder whether the
archive you have is the one that was qualified.

CI builds the same Dockerfile. This directory is the recipe; the local script
exists so a machine without CI can reproduce what CI produced.

## Run

```
podman run --rm --network=none --read-only --tmpfs /tmp:rw,nosuid,nodev,size=256m \
  --security-opt no-new-privileges:true --cap-drop ALL --userns=keep-id \
  -v /abs/dir:/abs/dir \
  oci-archive:$HOME/.local/ragbaz/artifacts/render.oci \
  --input /abs/dir/Draft.md --output /abs/dir/Draft.html
```

Compose users get the same policy from `compose.yaml`:

```
RENDER_IMAGE=localhost/ragbaz-render:local WORK_DIR=/abs/dir INPUT=/abs/dir/Draft.md \
  docker compose run --rm render
```

The mount is an **identity mount**: the directory appears at the same absolute
path inside the container. That keeps `--output` semantics, error messages and
any path the document mentions identical on both sides, instead of translating
paths and hoping.

## Contract

`contract.json` travels inside the image and is printed by `--version`:

- `schema`: `ragbaz.render-container/1`
- `meta[]`: short names (`sci-tufte`, `heartfulness`, the three aether plates)
  mapped to template ids, so callers never pass `markdoc-ragbaz-sci-tufte`
- `renderer`: repository, commit and source archive digest
- `io`: `--input`, `--output`, `-` for stdout, diagnostics on stderr
- `network`: `none`; writes: the output path, a temporary file beside it, `/tmp`

A caller that knows this schema can refuse an archive that does not advertise
it, instead of rendering plausible-looking output from the wrong image.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | rendered |
| 1 | renderer backend failed |
| 64 | usage |
| 65 | document refused (renderer diagnostics) |
| 66 | input unreadable |
| 74 | output unwritable |

Output is atomic: a temporary file beside the destination is renamed into
place, so a refused or interrupted render leaves the previous file intact.

## Non-goals

No publishing, no credentials, no network, no ambient discovery, no batch mode.
One document in, one document out. Publishing belongs to the caller, which holds
the credentials and the consent posture; the image cannot leak what it does not
have.

## Provenance

| Field | Value |
|---|---|
| renderer | `tabenius/ragbaz-common` `0fdff6ed603a7bced20ac6f317ed08fbd305b184` |
| source archive SHA-256 | `c1742a347b1a75e4785f41d32a737ea0826e01d10f3d1107bd5fb655e2067f84` |
| base image | `node@sha256:8e12e31d005d7c14673383bdc64449a483168ec397230792c493fce5c28013e8` |
| verified | reproduces `draft/Draft.html` byte-for-byte (SHA-256 `1767f6ef…`), 2026-12-02 |
