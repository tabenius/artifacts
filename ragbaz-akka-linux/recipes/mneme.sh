#!/bin/bash
# mneme: the CI gates, then a static musl binary into /out.
set -euo pipefail
cargo fmt --all --check
cargo clippy --workspace --locked --all-targets -- -D warnings
cargo test --workspace --locked
uv venv --quiet --python 3.12 /tmp/mneme-venv
VIRTUAL_ENV=/tmp/mneme-venv uv pip install --quiet -r evaluation/requirements.txt
/tmp/mneme-venv/bin/python -m unittest discover -s tests -p 'test_*.py'
cargo build --locked
/tmp/mneme-venv/bin/python scripts/check-retrieval.py --binary "$CARGO_TARGET_DIR/debug/mneme"
cargo check -p mneme-core --locked --target wasm32-wasip2
cargo check -p mneme-core --locked --target wasm32-unknown-unknown
CC=musl-gcc cargo build --release --locked --target x86_64-unknown-linux-musl
mkdir -p /out/bin
cp "$CARGO_TARGET_DIR/x86_64-unknown-linux-musl/release/mneme" /out/bin/mneme
file /out/bin/mneme | tee /out/bin/mneme.file.txt
