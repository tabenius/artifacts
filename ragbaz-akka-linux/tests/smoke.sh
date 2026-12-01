#!/usr/bin/env bash
# Exercise a built image through its real mounts: refusals, a build with
# provenance, the embedded SBOM, and a GitHub workflow run through act.
#   tests/smoke.sh IMAGE_ID
set -euo pipefail
image=${1:?image id}
engine=${AKKA_ENGINE:-$(command -v docker >/dev/null && echo docker || echo podman)}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
src=$work/src
mkdir -p "$src/src" "$src/.github/workflows"
cat > "$src/Cargo.toml" <<'TOML'
[package]
name = "akka-fixture"
version = "0.1.0"
edition = "2021"
[dependencies]
TOML
echo 'fn main() { println!("hello from akka"); } #[test] fn adds() { assert_eq!(1 + 1, 2); }' > "$src/src/main.rs"
cat > "$src/.github/workflows/ci.yml" <<'YAML'
name: ci
on: push
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: cargo test --offline
      - run: test "$CI" = true && node --version && gleam --version
YAML
akka() { "$engine" run --rm --cap-drop ALL --cap-add CHOWN --cap-add DAC_OVERRIDE --cap-add FOWNER \
  --cap-add SETUID --cap-add SETGID --security-opt no-new-privileges -e AKKA_IMAGE="$image" \
  -e OUTPUT_UID="$(id -u)" -e OUTPUT_GID="$(id -g)" "$@"; }
fail() { echo "smoke: $*" >&2; exit 1; }

# A writable /source is refused; read-only sources and a writable /out work.
mkdir "$work/out0"
if akka -v "$src:/source" -v "$work/out0:/out" "$image" build 2>"$work/err"; then fail "writable /source accepted"; fi
grep -q "read-only" "$work/err" || fail "unexpected refusal: $(cat "$work/err")"

mkdir "$work/out1"
akka -v "$src:/source:ro" -v "$work/out1:/out" -e BUILD_RECIPE=auto "$image" build
python3 - "$work/out1" <<'PY'
import json, sys, hashlib, pathlib
out = pathlib.Path(sys.argv[1])
p = json.loads((out / "provenance.slsa.json").read_text())
assert p["_type"] == "https://in-toto.io/Statement/v1" and p["predicateType"] == "https://slsa.dev/provenance/v1"
assert p["predicate"]["runDetails"]["byproducts"][0]["content"] == "success"
for s in p["subject"]:
    assert hashlib.sha256((out / s["name"]).read_bytes()).hexdigest() == s["digest"]["sha256"], s["name"]
names = {s["name"] for s in p["subject"]}
assert {"source.json", "source-inventory.json", "builder.cdx.json", "source.cdx.json"} <= names, names
bom = json.loads((out / "builder.cdx.json").read_text())
kernel = next(c for c in bom["components"] if c.get("bom-ref") == "runner-kernel")
assert {x["name"]: x["value"] for x in kernel["properties"]}["ragbaz:provided-by"] == "host"
print("smoke: build, provenance and builder SBOM ok;", len(bom["components"]), "SBOM components")
PY
# A second run into a finished /out is refused.
if akka -v "$src:/source:ro" -v "$work/out1:/out" "$image" build 2>/dev/null; then fail "reused /out accepted"; fi

mkdir "$work/out2"
akka -v "$src:/source:ro" -v "$work/out2:/out" "$image" ci push || { cat "$work/out2/ci.log"; fail "act workflow failed"; }
grep -q "Job succeeded" "$work/out2/ci.log" || fail "act did not report success"
echo "smoke: GitHub workflow ran under act on the image"
akka --entrypoint akka "$image" doctor | python3 -c 'import json,sys; d=json.load(sys.stdin); assert d["tools"]["act"]; print("smoke: doctor ok,", d["target"])'
