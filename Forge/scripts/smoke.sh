#!/usr/bin/env bash
# Bring the forge up and prove each part works:
# Forgejo healthy, runner online, a pushed workflow succeeds on akka,
# Zot serves anonymous reads, refuses anonymous pushes, accepts the fleet
# user, and mirrors an upstream image on demand.
set -euo pipefail
cd "$(dirname "$0")/.."
engine=${FORGE_ENGINE:-$(command -v docker >/dev/null && echo docker || echo podman)}
compose() { "$engine" compose "$@"; }
set -a; . ./.env; set +a
base="http://127.0.0.1:${FORGE_HTTP_PORT:-3300}"
registry="127.0.0.1:${ZOT_PORT:-5300}"
fail() { echo "forge smoke: $*" >&2; exit 1; }

compose up -d --build
for _ in $(seq 60); do curl -fsS "$base/api/healthz" >/dev/null 2>&1 && break; sleep 3; done
curl -fsS "$base/api/healthz" >/dev/null || fail "Forgejo is not healthy"
echo "forge smoke: Forgejo healthy"

admin=fleet-admin
compose exec -T forgejo forgejo admin user list --admin | grep -qw "$admin" || \
  compose exec -T forgejo forgejo admin user create --admin --username "$admin" \
    --email "$admin@forge.invalid" --random-password --must-change-password=false >/dev/null
token=$(compose exec -T forgejo forgejo admin user generate-access-token --username "$admin" \
  --token-name "smoke-$(date +%s)" --scopes all --raw | tr -d '\r\n')
api() { curl -fsS -H "Authorization: token $token" -H 'Content-Type: application/json' "$@"; }

for _ in $(seq 40); do compose logs runner 2>&1 | grep -qiE "declared successfully" && break; sleep 3; done
compose logs runner 2>&1 | grep -qiE "declared successfully" || { compose logs runner | tail -20; fail "runner did not come online"; }
echo "forge smoke: runner online"

repo=akka-smoke-$(date +%s)
api -X POST "$base/api/v1/user/repos" -d "{\"name\":\"$repo\",\"private\":true}" >/dev/null
work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cp -r example/. "$work/"
( cd "$work" && cargo generate-lockfile --offline 2>/dev/null || touch Cargo.lock
  git init -q -b main && git add -A && git -c user.name=smoke -c user.email=smoke@forge.invalid commit -qm smoke
  git push -q "http://$admin:$token@127.0.0.1:${FORGE_HTTP_PORT:-3300}/$admin/$repo.git" main )
status=""
for _ in $(seq 120); do
  status=$(api "$base/api/v1/repos/$admin/$repo/actions/tasks" | python3 -c 'import json,sys; r=json.load(sys.stdin).get("workflow_runs") or [{}]; print(r[0].get("status",""))')
  case "$status" in success|failure|cancelled|skipped) break;; esac
  sleep 5
done
[ "$status" = success ] || { compose logs runner | tail -40; fail "workflow status: ${status:-none}"; }
echo "forge smoke: workflow ran on ragbaz-akka and succeeded"

curl -fsS "http://$registry/v2/" >/dev/null || fail "Zot not reachable"
mirror="$registry/mirror/docker.io/library/busybox:1.37"
# The mirror is readable anonymously (podman, skopeo, oras, containerd, API).
code=$(curl -s -o /dev/null -w '%{http_code}' -H 'Accept: application/vnd.oci.image.index.v1+json' \
  "http://$registry/v2/mirror/docker.io/library/busybox/manifests/1.37")
[ "$code" = 200 ] || fail "anonymous mirror read returned HTTP $code"
echo "forge smoke: Zot mirrored docker.io/library/busybox on demand, readable anonymously"
# The Docker CLI is challenged on /v2/ and needs a login even to pull.
export DOCKER_CONFIG=$work/docker
mkdir -p "$DOCKER_CONFIG"
"$engine" login -u fleet --password-stdin "$registry" < secrets/zot-fleet-password >/dev/null
"$engine" pull -q "$mirror" >/dev/null || fail "pull through the Zot mirror failed"
# A single-platform image of our own (a mirrored index lists platforms that
# the mirror deliberately did not fetch, so it is not re-pushable as is).
mkdir -p "$work/img" && date -u > "$work/img/stamp"
printf 'FROM scratch\nCOPY stamp /stamp\n' > "$work/img/Dockerfile"
"$engine" build -q -t "$registry/fleet/smoke:1" "$work/img" >/dev/null
"$engine" logout "$registry" >/dev/null
if "$engine" push -q "$registry/fleet/smoke:1" >/dev/null 2>&1; then fail "anonymous push accepted"; fi
"$engine" login -u fleet --password-stdin "$registry" < secrets/zot-fleet-password >/dev/null
"$engine" push -q "$registry/fleet/smoke:1" >/dev/null || fail "fleet push refused"
echo "forge smoke: Zot refuses anonymous pushes and accepts the fleet user"
code=$(curl -s -o /dev/null -w '%{http_code}' "http://$registry/v2/fleet/smoke/manifests/1")
[ "$code" = 401 ] || fail "fleet image readable anonymously (HTTP $code)"
echo "forge smoke: fleet images are not readable anonymously"
api -X DELETE "$base/api/v1/repos/$admin/$repo" >/dev/null
echo "forge smoke: ok"
