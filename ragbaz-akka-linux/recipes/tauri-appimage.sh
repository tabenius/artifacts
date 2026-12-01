#!/bin/bash
# Tauri 2 AppImage (desktop target). Same contract as Tauri-Builder-Base.
set -euo pipefail
if test -f package-lock.json; then npm ci --no-audit --no-fund; fi
tauri build --bundles appimage
find "${CARGO_TARGET_DIR}/release/bundle/appimage" -maxdepth 1 -type f -name '*.AppImage' -exec cp '{}' /out/ \;
