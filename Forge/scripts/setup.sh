#!/usr/bin/env bash
# One-time setup: generate secrets (never committed) and .env.
# Existing secrets are kept; delete one to rotate it.
set -euo pipefail
cd "$(dirname "$0")/.."
engine=${FORGE_ENGINE:-$(command -v docker >/dev/null && echo docker || echo podman)}
forgejo=codeberg.org/forgejo/forgejo:17.0.2-rootless@sha256:39362ab93a94c0c9b8b330d2a877ddbb3f02fa8c0cba1b8d686d437b39f36a04
umask 077
mkdir -p secrets
gen() { [ -s "secrets/$1" ] || "$engine" run --rm "$forgejo" forgejo generate secret "$2" > "secrets/$1"; }
gen forgejo-secret-key SECRET_KEY
gen forgejo-internal-token INTERNAL_TOKEN
gen forgejo-jwt-secret JWT_SECRET
[ -s secrets/runner-secret ] || openssl rand -hex 20 | tr -d "\n" > secrets/runner-secret
if [ ! -s secrets/zot-htpasswd ]; then
  password=$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)
  printf '%s' "$password" > secrets/zot-fleet-password
  "$engine" run --rm --entrypoint htpasswd docker.io/library/httpd:2.4-alpine -nbB fleet "$password" \
    | tr -d '\r' | sed '/^$/d' > secrets/zot-htpasswd
  chmod 0644 secrets/zot-htpasswd   # bcrypt hash; Zot reads it without DAC_OVERRIDE
fi
if [ ! -f .env ]; then
  cp .env.example .env
  echo "wrote .env from .env.example: set FORGE_DOMAIN and FORGE_ROOT_URL for your host"
fi
echo "secrets in $(pwd)/secrets (mode 0600; zot-htpasswd 0644); Zot push user: fleet"
