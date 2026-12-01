#!/bin/sh
# fetch-verified URL SHA256 OUTPUT: download, then refuse anything else.
set -eu
curl -fsSL --retry 3 --proto '=https' --tlsv1.2 -o "$3" "$1"
echo "$2  $3" | sha256sum -c - >/dev/null || { echo "checksum mismatch for $1" >&2; rm -f "$3"; exit 1; }
