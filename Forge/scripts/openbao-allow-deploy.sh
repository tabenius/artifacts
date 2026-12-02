#!/usr/bin/env bash
# Let one repository on the local forge deploy: its jobs on main or on tags
# may read secret/deploy/OWNER/REPO/* and sign with cosign-fleet.
#   scripts/openbao-allow-deploy.sh OWNER/REPO     (the forge-side name, e.g. mirrors/ragbaz-unit-core)
set -euo pipefail
cd "$(dirname "$0")/.."
repo=${1:?usage: openbao-allow-deploy.sh OWNER/REPO}
[[ $repo =~ ^[A-Za-z0-9][A-Za-z0-9._-]*/[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || exit 2
role=${repo//\//--}
BAO_TOKEN=${BAO_TOKEN:-$(jq -r .root_token secrets/openbao-init.json)}
export BAO_TOKEN
bao() { docker compose exec -T -e BAO_TOKEN openbao bao "$@"; }
bao policy write "deploy-$role" - >/dev/null <<HCL
path "secret/data/deploy/$repo/*"     { capabilities = ["read"] }
path "secret/metadata/deploy/$repo/*" { capabilities = ["list", "read"] }
HCL
jq -n --arg repo "$repo" --arg policy "deploy-$role" '{
  role_type: "jwt", user_claim: "repository", bound_audiences: ["openbao"],
  bound_claims_type: "glob",
  bound_claims: {repository: $repo, ref: ["refs/heads/main", "refs/tags/*"]},
  claim_mappings: {sha: "sha", workflow_ref: "workflow_ref", run_id: "run_id"},
  token_policies: [$policy, "cosign-fleet-signer"], token_ttl: "10m", token_max_ttl: "15m",
  token_no_default_policy: true}' | bao write "auth/forgejo/role/$role" - >/dev/null
echo "openbao: $repo may deploy from main and tags (role $role)"
