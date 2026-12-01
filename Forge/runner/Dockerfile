# forgejo-runner on ragbaz-akka: jobs run with the fleet's toolchains.
# Pin AKKA_IMAGE to a digest (ghcr.io/tabenius/ragbaz-akka@sha256:...).
ARG AKKA_IMAGE=ghcr.io/tabenius/ragbaz-akka:core
FROM code.forgejo.org/forgejo/runner:13.2.2@sha256:a8543a45fe62bebef0534d5c223cf485d3294e6dd2e42a82dbcbfd40c54a6a22 AS runner
FROM ${AKKA_IMAGE}
COPY --from=runner /bin/forgejo-runner /usr/local/bin/forgejo-runner
COPY entrypoint.sh /usr/local/bin/forge-runner-entrypoint
COPY config.yml /etc/forgejo-runner/config.yml
RUN chmod 0755 /usr/local/bin/forge-runner-entrypoint
ENV HOME=/var/lib/forgejo-runner
WORKDIR /var/lib/forgejo-runner
ENTRYPOINT ["/usr/local/bin/forge-runner-entrypoint"]
