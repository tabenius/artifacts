#!/bin/sh
# ragbaz-bao-login: exchange this job's Forgejo OIDC token (audience "openbao")
# for a short-lived OpenBao token, exported to later steps as BAO_TOKEN and
# VAULT_TOKEN (masked). Needs `permissions: id-token: write` in the workflow.
set -eu
: "${ACTIONS_ID_TOKEN_REQUEST_URL:?no OIDC token offered; add permissions: id-token: write}"
url=$ACTIONS_ID_TOKEN_REQUEST_URL
# Forgejo advertises its public ROOT_URL; inside the compose network that is
# the forgejo service.
if [ -n "${FORGE_PUBLIC_URL:-}" ] && [ -n "${FORGE_INTERNAL_URL:-}" ]; then
  url=$(printf '%s' "$url" | sed "s#^${FORGE_PUBLIC_URL%/}#${FORGE_INTERNAL_URL%/}#")
fi
case $url in *\?*) url="$url&audience=openbao" ;; *) url="$url?audience=openbao" ;; esac
jwt=$(curl -fsS -H "Authorization: Bearer $ACTIONS_ID_TOKEN_REQUEST_TOKEN" "$url" | jq -r .value)
role=$(printf '%s' "$GITHUB_REPOSITORY" | sed 's#/#--#')
token=$(jq -n --arg role "$role" --arg jwt "$jwt" '{role: $role, jwt: $jwt}' \
  | curl -fsS -X POST --data-binary @- "$BAO_ADDR/v1/auth/forgejo/login" | jq -r .auth.client_token)
[ -n "$token" ] && [ "$token" != null ] || { echo "ragbaz-bao-login: OpenBao refused role $role" >&2; exit 1; }
echo "::add-mask::$token"
printf 'BAO_TOKEN=%s\nVAULT_TOKEN=%s\n' "$token" "$token" >> "$GITHUB_ENV"
echo "ragbaz-bao-login: OpenBao token for role $role (expires within 15 minutes)"
