#!/bin/sh
# Run as the last step of every image target: record installed versions and
# write the image SBOM (contents + runner requirements) into the image.
set -eu
base=/opt/ragbaz-akka
inv=$base/inventory
mkdir -p "$inv" "$base/sbom/out"
dpkg-query -W -f='${Package}\t${Version}\t${Architecture}\n' > "$inv/dpkg.tsv"
{ rustc --version; cargo --version; rustup target list --installed; } > "$inv/rust.txt"
{ node --version; /opt/node22/bin/node --version; npm --version; } > "$inv/node.txt"
npm list --global --depth=0 --json > "$inv/npm-tools.json"
{
  for t in gleam wasmtime wasm-tools wac wasm-bindgen uv act syft restic skopeo jco; do
    printf '%s\t' "$t"; "$t" --version 2>&1 | head -1 || echo missing
  done
  printf 'erlang\t'; erl -noshell -eval 'io:format("~s~n",[erlang:system_info(otp_release)]), halt().'
  printf 'python\t'; uv python find 3.12
} > "$inv/tools.tsv"
syft scan dir:/ -q \
  --exclude ./proc --exclude ./sys --exclude ./dev --exclude ./tmp --exclude ./cache \
  --exclude ./usr/local/cargo/registry --exclude ./opt/ragbaz-akka/sbom/out \
  -o cyclonedx-json="$base/sbom/out/image-contents.cdx.json"
python3 "$base/sbom/akka_sbom.py" runtime --runner container > "$base/sbom/out/runtime.cdx.json"
python3 "$base/sbom/akka_sbom.py" assemble "$base/sbom/out/image-contents.cdx.json" "$base/sbom/out/runtime.cdx.json" \
  > "$base/sbom/out/akka.cdx.json"
