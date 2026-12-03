# syntax=docker/dockerfile:1
# A renderer that cannot fetch, cannot write outside its mounts and cannot drift.
#
# Build from this directory:  ./build.sh
# The sources are vendored as a git archive of one reviewed commit, checked by
# SHA-256 at build time, so the build has no network dependency and no branch.
ARG NODE_IMAGE=node@sha256:8e12e31d005d7c14673383bdc64449a483168ec397230792c493fce5c28013e8
FROM ${NODE_IMAGE}

ARG SOURCE_REPOSITORY=tabenius/ragbaz-common
ARG SOURCE_COMMIT=0fdff6ed603a7bced20ac6f317ed08fbd305b184
ARG SOURCE_ARCHIVE=ragbaz-common-0fdff6e.tar.gz
ARG SOURCE_SHA256=c1742a347b1a75e4785f41d32a737ea0826e01d10f3d1107bd5fb655e2067f84

LABEL org.opencontainers.image.title="ragbaz-render" \
      org.opencontainers.image.description="Offline Markdown renderer for the sci-tufte surface" \
      org.opencontainers.image.source="https://github.com/${SOURCE_REPOSITORY}" \
      org.opencontainers.image.revision="${SOURCE_COMMIT}" \
      org.opencontainers.image.licenses="UNLICENSED" \
      io.ragbaz.render.contract="ragbaz.render-container/1" \
      io.ragbaz.render.commit="${SOURCE_COMMIT}"

ENV LC_ALL=C.UTF-8 \
    LANG=C.UTF-8 \
    TZ=UTC

WORKDIR /opt/render

# Verify before extraction: a changed archive fails the build, not the render.
COPY vendor/${SOURCE_ARCHIVE} /tmp/source.tar.gz
RUN set -eu; \
    echo "${SOURCE_SHA256}  /tmp/source.tar.gz" | sha256sum -c -; \
    mkdir -p /opt/render/app; \
    tar -xzf /tmp/source.tar.gz -C /opt/render/app; \
    rm -f /tmp/source.tar.gz

# Dependencies come from the reviewed lockfile. esbuild is a devDependency
# because the standalone builder bundles the reading runtime at render time.
WORKDIR /opt/render/app
RUN npm ci --ignore-scripts --no-audit --no-fund

COPY entrypoint.mjs /opt/render/entrypoint.mjs
COPY contract.json /opt/render/contract.json
COPY tests/fixture.md /opt/render/tests/fixture.md

# Build-time proof that the image renders: a broken image never gets a tag.
RUN set -eu; \
    node /opt/render/entrypoint.mjs --input /opt/render/tests/fixture.md \
      --output /tmp/fixture.html --meta sci-tufte; \
    test -s /tmp/fixture.html; \
    node -e "const h=require('fs').readFileSync('/tmp/fixture.html','utf8'); if(!h.includes('ragbaz.render/1')) throw Error('renderer payload missing')"; \
    rm -f /tmp/fixture.html

ENTRYPOINT ["node", "/opt/render/entrypoint.mjs"]
