#!/usr/bin/env bash
# Initialise (once) and configure (idempotently) OpenBao for the fleet forge:
#   secret/            KV v2 for deploy credentials: secret/deploy/OWNER/REPO/...
#   transit/cosign-fleet  ECDSA P-256 signing key for cosign; never exported
#   auth/forgejo       login with Forgejo Actions OIDC tokens (audience openbao)
#   audit              declared in openbao/config.hcl (container stdout)
# Initialisation writes 3 unseal shares (2 needed) and the root token to
# secrets/openbao-init.json (0600). Move them to Proton Pass, paper and a
# second place, revoke the root token when done, and delete the file.
set -euo pipefail
cd "$(dirname "$0")/.."
umask 077
set -a; . ./.env; set +a
api="http://127.0.0.1:${OPENBAO_PORT:-8200}/v1"
for _ in $(seq 30); do curl -fsS -m 30 "$api/sys/seal-status" >/dev/null 2>&1 && break; sleep 2; done
init=$(curl -fsS -m 30 "$api/sys/init") || { echo "openbao: not reachable at $api" >&2; exit 1; }
if [ "$(jq -er .initialized <<<"$init")" != true ]; then
  [ ! -e secrets/openbao-init.json ] || { echo "openbao: init file exists but OpenBao is uninitialised; refusing" >&2; exit 1; }
  tmp=$(mktemp secrets/.openbao-init.XXXXXX)
  trap 'rm -f "$tmp"' EXIT
  curl -fsS -m 300 -X PUT --data-binary '{"secret_shares":3,"secret_threshold":2}' "$api/sys/init" > "$tmp"
  jq -e '(.keys_base64 | length) == 3 and (.root_token | length) > 0' "$tmp" >/dev/null
  mv "$tmp" secrets/openbao-init.json
  echo "openbao: initialised; shares and root token in secrets/openbao-init.json (move them, then delete it)"
fi
scripts/openbao-unseal.sh
BAO_TOKEN=${BAO_TOKEN:-$(jq -r .root_token secrets/openbao-init.json)}
export BAO_TOKEN
bao() { docker compose exec -T -e BAO_TOKEN openbao bao "$@"; }
mounts=$(bao secrets list -format=json)
echo "$mounts" | jq -e '."secret/"' >/dev/null || bao secrets enable -path=secret -version=2 kv
echo "$mounts" | jq -e '."transit/"' >/dev/null || bao secrets enable transit
bao read -format=json transit/keys/cosign-fleet >/dev/null 2>&1 || bao write -f transit/keys/cosign-fleet type=ecdsa-p256 exportable=false
bao auth list -format=json | jq -e '."forgejo/"' >/dev/null || bao auth enable -path=forgejo jwt
# Keys are fetched inside the compose network; the issuer is Forgejo's public URL.
bao write auth/forgejo/config jwks_url=http://forgejo:3000/api/actions/.well-known/keys \
  bound_issuer="${FORGE_ROOT_URL%/}/api/actions" >/dev/null
bao policy write cosign-fleet-signer - >/dev/null <<'HCL'
path "transit/sign/cosign-fleet"     { capabilities = ["update"] }
path "transit/sign/cosign-fleet/*"   { capabilities = ["update"] }
path "transit/verify/cosign-fleet"   { capabilities = ["update"] }
path "transit/verify/cosign-fleet/*" { capabilities = ["update"] }
path "transit/keys/cosign-fleet"   { capabilities = ["read"] }
HCL
echo "openbao: configured (kv secret/, transit cosign-fleet, auth/forgejo; audit declared in config)"
