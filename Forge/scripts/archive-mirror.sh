#!/usr/bin/env bash
# Archive a Forgejo mirror's branches and tags; prove the uploaded bundle restores.
set -euo pipefail
cd "$(dirname "$0")/.."
repo=${1:?usage: archive-mirror.sh REPO_NAME}
[[ $repo =~ ^[a-zA-Z0-9][a-zA-Z0-9._-]*$ ]] || exit 2
umask 077
source .env
source secrets/rustfs.env
endpoint="http://127.0.0.1:${RUSTFS_PORT:-9000}"
bucket=forge-evidence
engine=${FORGE_ENGINE:-docker}
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT

# Read committed refs from the forge, never the operator's working directory.
"$engine" compose exec -T forgejo git --git-dir="/var/lib/gitea/git/repositories/mirrors/$repo.git" \
  bundle create - HEAD --branches --tags > "$work/source.bundle"
read -r digest _ < <(sha256sum "$work/source.bundle")
object="s3://$bucket/mirrors/$repo/$digest.bundle"

# Interim Linux transport until rbq supports a direct upload to this endpoint.
s3() {
  env -u AWS_SESSION_TOKEN AWS_ACCESS_KEY_ID="$RUSTFS_ACCESS_KEY" \
    AWS_SECRET_ACCESS_KEY="$RUSTFS_SECRET_KEY" AWS_PAGER="" \
    aws --region us-east-1 --endpoint-url "$endpoint" "$@"
}
s3 s3api head-bucket --bucket "$bucket" >/dev/null
s3 s3 cp --only-show-errors "$work/source.bundle" "$object"
s3 s3 cp --only-show-errors "$object" "$work/restored.bundle"
cmp "$work/source.bundle" "$work/restored.bundle"
git clone -q --mirror "$work/restored.bundle" "$work/restore.git"
git -C "$work/restore.git" fsck --full --no-dangling
printf 'Verified %s (HEAD %s)\n' "$object" "$(git -C "$work/restore.git" rev-parse HEAD)"
