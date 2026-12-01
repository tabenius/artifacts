#!/bin/bash
# rebsync (Rebeqah): the CI gates, then rbq builds into /out.
set -euo pipefail
cargo fmt --all --check
cargo clippy --workspace --all-targets --all-features --locked -- -D warnings
cargo test --workspace --locked
cargo check -p rebsync-core --no-default-features --target wasm32-wasip2 --locked
cargo check -p rebsync-core --no-default-features --target wasm32-unknown-unknown --locked
cargo build --release --locked -p rebsync-cli
mkdir -p /out/bin
cp "$CARGO_TARGET_DIR/release/rbq" /out/bin/rbq
cargo build --release --locked -p rebsync-cli --no-default-features --bin rbq --target-dir "$CARGO_TARGET_DIR/lean"
cp "$CARGO_TARGET_DIR/lean/release/rbq" /out/bin/rbq-lean
cargo metadata --locked --format-version 1 > /out/cargo-metadata.json
