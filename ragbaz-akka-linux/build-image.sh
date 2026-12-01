#!/usr/bin/env bash
# Build one ragbaz-akka target with docker or podman, record its image id and
# write an SBOM bound to that id: image contents plus runner requirements.
#   ./build-image.sh core|desktop|docs|android|full|runner
set -euo pipefail
target=${1:?target: core, desktop, docs, android, full or runner}
engine=${AKKA_ENGINE:-$(command -v docker >/dev/null && echo docker || echo podman)}
here=$(cd "$(dirname "$0")" && pwd)
version=$(cat "$here/VERSION")
tag="ragbaz-akka:$version-$target"
"$engine" build --platform linux/amd64 --target "$target" \
  --build-arg AKKA_VERSION="$version" \
  --label org.opencontainers.image.title=ragbaz-akka \
  --label org.opencontainers.image.version="$version-$target" \
  --label org.opencontainers.image.source=https://github.com/tabenius/artifacts \
  --label org.opencontainers.image.url=https://github.com/tabenius/artifacts/tree/main/ragbaz-akka-linux \
  --label org.opencontainers.image.licenses=GPL-3.0-or-later \
  --label cc.ragbaz.akka.runner="oci: host Linux kernel >= 4.18 x86_64; no kernel in image" \
  -t "$tag" "$here"
id=$("$engine" image inspect "$tag" --format '{{.Id}}')
mkdir -p "$here/images"
echo "AKKA_IMAGE=$id" > "$here/images/$target.env"
engine_version=$("$engine" --version)
"$engine" run --rm --entrypoint sh "$id" -c '
  set -e
  python3 /opt/ragbaz-akka/sbom/akka_sbom.py runtime --runner container --tested-with "$1" > /tmp/runtime.cdx.json
  python3 /opt/ragbaz-akka/sbom/akka_sbom.py assemble /opt/ragbaz-akka/sbom/out/image-contents.cdx.json /tmp/runtime.cdx.json --image-digest "$2"
' sh "$engine_version" "$id" > "$here/images/$target.cdx.json"
echo "$tag -> $id"
echo "SBOM: images/$target.cdx.json   use: export \$(cat images/$target.env)"
