#!/usr/bin/env bash
# One-time setup: generate secrets (never committed) and .env.
# Existing secrets are kept; delete one to rotate it.
set -euo pipefail
cd "$(dirname "$0")/.."
engine=${FORGE_ENGINE:-$(command -v docker >/dev/null && echo docker || echo podman)}
forgejo=codeberg.org/forgejo/forgejo:17.0.2-rootless@sha256:39362ab93a94c0c9b8b330d2a877ddbb3f02fa8c0cba1b8d686d437b39f36a04
umask 077
mkdir -p secrets
if [ ! -e secrets/rustfs.env ]; then
  tmp=$(mktemp secrets/.rustfs.XXXXXX)
  trap 'rm -f "$tmp"' EXIT
  access_key=$(openssl rand -hex 12)
  secret_key=$(openssl rand -hex 32)
  printf 'RUSTFS_ACCESS_KEY=%s\nRUSTFS_SECRET_KEY=%s\n' "$access_key" "$secret_key" > "$tmp"
  ln "$tmp" secrets/rustfs.env || test -s secrets/rustfs.env
fi
# Job-side S3 settings for ci_outputs (RustFS credentials; trusted repositories only).
if [ ! -s secrets/runner-s3.env ] && [ -s secrets/rustfs.env ]; then
  . ./secrets/rustfs.env
  printf 'RAGBAZ_S3_ACCESS_KEY_ID=%s\nRAGBAZ_S3_SECRET_ACCESS_KEY=%s\n' "$RUSTFS_ACCESS_KEY" "$RUSTFS_SECRET_KEY" > secrets/runner-s3.env
fi
gen() { [ -s "secrets/$1" ] || "$engine" run --rm "$forgejo" forgejo generate secret "$2" > "secrets/$1"; }
gen forgejo-secret-key SECRET_KEY
gen forgejo-internal-token INTERNAL_TOKEN
gen forgejo-jwt-secret JWT_SECRET
[ -s secrets/runner-secret ] || openssl rand -hex 20 | tr -d "\n" > secrets/runner-secret
[ -s secrets/deploy-runner-secret ] || openssl rand -hex 20 | tr -d "\n" > secrets/deploy-runner-secret
if [ ! -s secrets/zot-htpasswd ]; then
  password=$(openssl rand -base64 24 | tr -d '/+=' | cut -c1-24)
  printf '%s' "$password" > secrets/zot-fleet-password
  "$engine" run --rm --entrypoint htpasswd docker.io/library/httpd:2.4-alpine -nbB fleet "$password" \
    | tr -d '\r' | sed '/^$/d' > secrets/zot-htpasswd
  chmod 0644 secrets/zot-htpasswd   # bcrypt hash; Zot reads it without DAC_OVERRIDE
fi
# Job-side Zot settings for ci-oci (fleet push user; trusted repositories only).
if [ ! -s secrets/runner-zot.env ] && [ -s secrets/zot-fleet-password ]; then
  printf 'RAGBAZ_ZOT_PASSWORD=%s\n' "$(cat secrets/zot-fleet-password)" > secrets/runner-zot.env
fi
# Read-only forge token for jobs that check out a pinned second repository:
# a job's own token is scoped to its repository, so cross-repository checkouts
# need the mirror owner's read token (see README "CI on GitHub, locally, or both").
state=${RAGBAZ_FORGE_STATE:-$HOME/.local/state/github-forgejo}
if [ ! -s secrets/runner-read.env ] && [ -s "$state/read-token" ]; then
  printf 'RAGBAZ_FORGE_READ_TOKEN=%s\n' "$(cat "$state/read-token")" > secrets/runner-read.env
fi
# Compose requires every env_file to exist. An empty one means "no mirror
# token"; a later run fills it in once the token is available.
[ -e secrets/runner-read.env ] || : > secrets/runner-read.env
if [ ! -f .env ]; then
  cp .env.example .env
  echo "wrote .env from .env.example: set FORGE_DOMAIN and FORGE_ROOT_URL for your host"
fi
echo "secrets in $(pwd)/secrets (mode 0600; zot-htpasswd 0644); Zot push user: fleet"
