#!/usr/bin/env bash
# Unseal OpenBao (needed after every restart). Uses secrets/openbao-init.json
# while it exists; once its shares live in Proton Pass and elsewhere, asks
# for two of them. Shares go to the API on stdin, never on a command line.
set -euo pipefail
cd "$(dirname "$0")/.."
api="http://127.0.0.1:${OPENBAO_PORT:-8200}/v1"
sealed() {
  local status
  status=$(curl -fsS -m 30 "$api/sys/seal-status") || return 2
  [ "$(jq -er .sealed <<<"$status")" = true ]
}
state=0; sealed || state=$?
case $state in
  0) ;;
  1) echo "openbao: already unsealed"; exit 0 ;;
  *) echo "openbao: not reachable at $api" >&2; exit 1 ;;
esac
if [ -s secrets/openbao-init.json ]; then
  for i in 0 1; do
    jq -c "{key: .keys_base64[$i]}" secrets/openbao-init.json | curl -fsS -m 30 -X PUT --data-binary @- "$api/sys/unseal" >/dev/null
  done
else
  for i in 1 2; do
    read -r -s -p "unseal share $i: " share; echo
    jq -nc --arg key "$share" '{key: $key}' | curl -fsS -m 30 -X PUT --data-binary @- "$api/sys/unseal" >/dev/null
  done
fi
if sealed; then echo "openbao: still sealed" >&2; exit 1; fi
echo "openbao: unsealed"
