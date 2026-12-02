#!/bin/sh
# Derive the runner file from the shared secret once, then serve jobs.
set -eu
state=/var/lib/forgejo-runner
config=$state/config.yml
mkdir -p "$state/work" /cache/actcache
sed "s/^  capacity: .*/  capacity: ${RUNNER_CAPACITY:-1}/" /etc/forgejo-runner/config.yml > "$config"
# Hand the RustFS settings to jobs (runner.envs); values stay out of the image.
for name in RAGBAZ_S3_ENDPOINT RAGBAZ_S3_ACCESS_KEY_ID RAGBAZ_S3_SECRET_ACCESS_KEY RAGBAZ_CI_OUTPUTS_BUCKET RAGBAZ_ZOT_URL RAGBAZ_ZOT_USERNAME RAGBAZ_ZOT_PASSWORD RAGBAZ_FORGE_READ_TOKEN RAGBAZ_FORGE_ID FORGE_INTERNAL_URL FORGE_PUBLIC_URL; do
  value=$(printenv "$name" || true)
  [ -n "$value" ] && sed -i "/^  envs:$/a\    $name: \"$value\"" "$config"
done
chmod 0600 "$config"
if [ "${RUNNER_REREGISTER:-0}" = 1 ]; then
  rm -f "$state/.runner"
fi
if [ ! -s "$state/.runner" ]; then
  # Deprecated in runner v13 in favour of server.connections, but still the
  # offline, secret-based path; see README "Runner registration".
  forgejo-runner create-runner-file --connect \
    --instance "$FORGE_INTERNAL_URL" --name "$RUNNER_NAME" \
    --secret "$(cat /run/secrets/runner_secret)"
  mv .runner "$state/.runner" 2>/dev/null || true
fi
exec forgejo-runner daemon --config "$config"
