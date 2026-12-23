#!/usr/bin/env bash
set -euo pipefail

forge_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
fixture="$forge_root/contracts/fixtures/discovery"

case "$#" in
    0) set -- "$fixture/bundle" "$fixture/approved.json" ;;
    2) ;;
    *) printf 'Usage: %s [BUNDLE_DIR APPROVED_INVENTORY.json]\n' "$0" >&2; exit 2 ;;
esac

exec python3 "$forge_root/ci/discovery_check.py" "$1" --inventory "$2"
