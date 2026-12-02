# The deploy runner image: the forge runner plus the OpenBao CLI, cosign and
# ragbaz-bao-login. No job-output (RustFS) credentials are given to it.
ARG RUNNER_IMAGE=ragbaz-forge-runner:local
FROM quay.io/openbao/openbao:2.7.3@sha256:ba4b133eb9586630024e71a617e66f37f29cc3534cdd46a6233e098ceded8dc9 AS openbao
FROM ${RUNNER_IMAGE}
COPY --from=openbao /usr/bin/bao /usr/local/bin/bao
RUN curl -fsSL --retry 3 -o /usr/local/bin/cosign https://github.com/sigstore/cosign/releases/download/v3.1.6/cosign-linux-amd64 \
 && echo "318a99ade4156a0c4113aa983b46c0a0830fa7896a096c63121ee47b610a94c6  /usr/local/bin/cosign" | sha256sum -c - \
 && chmod 0755 /usr/local/bin/cosign
COPY runner/bao-login.sh /usr/local/bin/ragbaz-bao-login
COPY runner/deploy-config.yml /etc/forgejo-runner/config.yml
RUN chmod 0755 /usr/local/bin/ragbaz-bao-login
