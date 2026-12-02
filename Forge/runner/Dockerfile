# forgejo-runner on ragbaz-akka: jobs run with the fleet's toolchains.
# Pin AKKA_IMAGE to a digest (ghcr.io/tabenius/ragbaz-akka@sha256:...).
ARG AKKA_IMAGE=ghcr.io/tabenius/ragbaz-akka:core
FROM code.forgejo.org/forgejo/runner:13.2.2@sha256:a8543a45fe62bebef0534d5c223cf485d3294e6dd2e42a82dbcbfd40c54a6a22 AS runner
FROM ${AKKA_IMAGE}
COPY --from=runner /bin/forgejo-runner /usr/local/bin/forgejo-runner
COPY runner/entrypoint.sh /usr/local/bin/forge-runner-entrypoint
COPY runner/config.yml /etc/forgejo-runner/config.yml
COPY ci/ci_outputs.py /usr/local/bin/ragbaz-ci-outputs
COPY ci/oci_outputs.py /usr/local/bin/ragbaz-ci-oci
RUN chmod 0755 /usr/local/bin/forge-runner-entrypoint /usr/local/bin/ragbaz-ci-outputs /usr/local/bin/ragbaz-ci-oci
# Chromium for browser qualification tests (artifact-builder's
# `npm run test:browser` launches /usr/bin/chromium). No GPU, no sandbox.
RUN apt-get update \
 && apt-get install -y --no-install-recommends chromium fonts-liberation \
 && rm -rf /var/lib/apt/lists/*
# A tool cache in the layout of GitHub-hosted runners: actions/setup-node and
# actions/setup-python find these versions locally and never download (or
# call GitHub with the job's Forgejo token).
COPY runner/toolcache.sh /usr/local/bin/build-toolcache
RUN UV_CACHE_DIR=/tmp/uv uv python install 3.11 3.13 3.14 && rm -rf /tmp/uv \
 && sh /usr/local/bin/build-toolcache /opt/hostedtoolcache
ENV HOME=/var/lib/forgejo-runner
WORKDIR /var/lib/forgejo-runner
ENTRYPOINT ["/usr/local/bin/forge-runner-entrypoint"]
