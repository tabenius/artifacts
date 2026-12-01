#!/bin/bash
# ragbaz-unit-core: library tiers, then the ragbaz:host null provider.
set -euo pipefail
cargo test
cargo test --all-features
cargo check --no-default-features --target wasm32-wasip2
cargo check --no-default-features --target wasm32-unknown-unknown
wasm-tools component wit wit/host.wit > /dev/null
cargo build --release --target wasm32-unknown-unknown --manifest-path hosts/null/Cargo.toml --target-dir "$CARGO_TARGET_DIR/null-host"
mkdir -p /out/components
wasm-tools component new "$CARGO_TARGET_DIR/null-host/wasm32-unknown-unknown/release/ragbaz_null_host.wasm" -o /out/components/null-host.wasm
wasm-tools validate /out/components/null-host.wasm
wasm-tools component wit /out/components/null-host.wasm > /out/components/null-host.wit
cp wit/host.wit /out/components/ragbaz-host.wit
