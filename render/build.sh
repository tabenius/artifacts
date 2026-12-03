#!/usr/bin/env bash
# Build, smoke-test and export the renderer as one OCI archive.
#
#   ./build.sh                     # -> ~/.local/ragbaz/artifacts/render.oci
#   ARTIFACT_DIR=/srv/tmp/out ./build.sh
#
# CI builds the same recipe; this script is for a machine without CI and for
# reproducing what CI produced. It never pushes anywhere.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
artifact_dir=${ARTIFACT_DIR:-$HOME/.local/ragbaz/artifacts}
engine=${ENGINE:-podman}
revision=$(git -C "$here" rev-parse --short HEAD 2>/dev/null || echo local)
tag="localhost/ragbaz-render:${revision}"

"$engine" build --format oci --label "io.ragbaz.render.artifact=${revision}" -t "$tag" "$here"

scratch=$(mktemp -d)
trap 'rm -rf "$scratch"' EXIT
common_flags=(--rm --network=none --read-only --tmpfs /tmp:rw,nosuid,nodev,size=256m
  --security-opt no-new-privileges:true --cap-drop ALL)

render() { "$engine" run "${common_flags[@]}" --userns=keep-id -v "$scratch:$scratch" "$tag" "$@"; }

render --input /opt/render/tests/fixture.md --output "$scratch/first.html"
render --input /opt/render/tests/fixture.md --output "$scratch/second.html"

first=$(sha256sum "$scratch/first.html" | cut -d' ' -f1)
second=$(sha256sum "$scratch/second.html" | cut -d' ' -f1)
[ "$first" = "$second" ] || { echo "render is not deterministic: $first != $second" >&2; exit 1; }
[ -s "$scratch/first.html" ] || { echo "render produced no output" >&2; exit 1; }

mkdir -p "$artifact_dir"
"$engine" save --format oci-archive -o "$artifact_dir/render.oci" "$tag"

node - "$artifact_dir/render.oci" "$tag" "$first" "$here" <<'NODE'
const { readFileSync, writeFileSync } = require('node:fs');
const { createHash } = require('node:crypto');
const { execFileSync } = require('node:child_process');
const { join } = require('node:path');
const [archive, tag, fixture, here] = process.argv.slice(2);
const bytes = readFileSync(archive);
const inspect = JSON.parse(execFileSync('podman', ['image', 'inspect', tag], { encoding: 'utf8' }))[0];
const contract = JSON.parse(readFileSync(join(here, 'contract.json'), 'utf8'));
const record = {
  schema: 'ragbaz.render-artifact/1',
  archive,
  archiveSHA256: createHash('sha256').update(bytes).digest('hex'),
  archiveBytes: bytes.length,
  image: tag,
  imageDigest: inspect.Digest,
  imageID: inspect.Id,
  baseImage: inspect.Labels?.['org.opencontainers.image.base.digest'] ?? null,
  renderer: contract.renderer,
  contract: contract.schema,
  builtAt: new Date().toISOString(),
  fixtureRenderSHA256: fixture,
};
writeFileSync(`${archive}.json`, JSON.stringify(record, null, 2) + '\n');
console.log(JSON.stringify(record, null, 2));
NODE

echo "exported $artifact_dir/render.oci"
