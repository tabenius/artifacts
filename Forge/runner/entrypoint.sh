#!/bin/sh
# Derive the runner file from the shared secret once, then serve jobs.
set -eu
state=/var/lib/forgejo-runner
config=$state/config.yml
mkdir -p "$state/work" /cache/actcache
sed "s/^  capacity: .*/  capacity: ${RUNNER_CAPACITY:-1}/" /etc/forgejo-runner/config.yml > "$config"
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
