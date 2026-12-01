#!/bin/sh
# build-toolcache DIR: expose akka's Node and Python builds as tool-cache
# entries (TOOL/VERSION/x64 plus x64.complete), as setup-* actions expect.
set -eu
tc=$1
entry() { # entry TOOL VERSION PREFIX
  mkdir -p "$tc/$1/$2/x64/bin"
  for item in "$3"/*; do
    [ "$(basename "$item")" = bin ] || ln -sfn "$item" "$tc/$1/$2/x64/$(basename "$item")"
  done
  for tool in "$3"/bin/*; do ln -sfn "$tool" "$tc/$1/$2/x64/bin/$(basename "$tool")"; done
  touch "$tc/$1/$2/x64.complete"
}
entry node "$(node --version | tr -d v)" /usr/local
entry node "$(/opt/node22/bin/node --version | tr -d v)" /opt/node22
for prefix in /opt/uv-python/cpython-3.*-linux-x86_64-gnu; do
  [ -L "$prefix" ] && continue
  version=$(basename "$prefix" | sed -E 's/^cpython-([0-9.]+)-.*/\1/')
  entry Python "$version" "$prefix"
  minor=$(echo "$version" | cut -d. -f1,2)
  [ -e "$tc/Python/$version/x64/bin/python" ] || ln -s "python$minor" "$tc/Python/$version/x64/bin/python"
done
ls "$tc"/*
