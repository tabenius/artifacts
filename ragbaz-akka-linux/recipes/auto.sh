#!/bin/bash
# Detect the project's toolchains and run their locked build and tests.
# Assembles nothing beyond logs: use a project recipe to ship artifacts.
set -euo pipefail
ran=0
locked() { if [ -f "$1" ]; then echo --locked; fi; }
if [ -f Cargo.toml ]; then
  cargo build $(locked Cargo.lock) --workspace --all-targets
  cargo test $(locked Cargo.lock) --workspace
  ran=1
fi
if [ -f package.json ]; then
  if [ -f package-lock.json ]; then npm ci --no-audit --no-fund; else npm install --no-audit --no-fund; fi
  npm run --if-present build
  npm test --if-present
  ran=1
fi
if [ -f pyproject.toml ]; then
  if [ -f uv.lock ]; then uv sync --locked --all-extras --python 3.12; else uv sync --all-extras --python 3.12; fi
  if [ -d tests ]; then uv run --no-sync python -m pytest -q 2>/dev/null || uv run --no-sync python -m unittest discover -s tests; fi
  ran=1
fi
if [ -f gleam.toml ]; then
  gleam build
  gleam test
  ran=1
fi
if [ "$ran" = 0 ]; then
  echo "auto: no Cargo.toml, package.json, pyproject.toml or gleam.toml here; choose BUILD_RECIPE" >&2
  exit 2
fi
