# syntax=docker/dockerfile:1.7
# ragbaz-akka: one builder and CI image for the ragbaz fleet.
# Targets: core < desktop < full; docs, android; runner (= full + GitHub runner).
# Upstream images are digest-pinned (linux/amd64); downloaded tools are
# checksum-pinned below. apt resolutions are recorded, not bit-reproducible.

FROM node:24-bookworm@sha256:7b559cf7f77d837192392499a850abb1a3d1f49fbc2bd0692d54b212c9e38f6d AS node24
FROM node:22-bookworm@sha256:7c400d78797d8cbe3f6bb21d2227b86af4cd24b0014cc9f62ff989cc16de988e AS node22
FROM anchore/syft@sha256:4cc92b64ca74ffca4c94d4c8fcc01f217731375300be14d0b6eeb2e82eaa110a AS syft
FROM rust:1.98.1-bookworm@sha256:93ce27a88655056a51dbdd8f5f2d7ddc071c7b0070fb288a37b5a285fc83971e AS rust

# Prebuilt tools, each verified against a pinned SHA-256 before unpacking.
FROM debian:trixie-slim@sha256:62bd423aeee912639ca8ee681c2b762cb3e25137e0a92b20be455898a9f034ad AS fetch
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates curl xz-utils unzip \
    && rm -rf /var/lib/apt/lists/*
COPY scripts/fetch-verified.sh /usr/local/bin/fetch-verified
RUN mkdir -p /tools/bin && cd /tmp \
 && fetch-verified https://github.com/gleam-lang/gleam/releases/download/v1.18.0/gleam-v1.18.0-x86_64-unknown-linux-musl.tar.gz ad039b18271fa3a59d50adb0eeca88e0ce2da106d4342d99591f39da767a7330 gleam.tgz \
 && tar -xzf gleam.tgz -C /tools/bin gleam \
 && fetch-verified https://github.com/bytecodealliance/wasmtime/releases/download/v49.0.1/wasmtime-v49.0.1-x86_64-linux.tar.xz c71f7e0d30a92e418f0d17db7c6d8f6664c1ad764340a1278678f4209deab534 wasmtime.txz \
 && tar -xJf wasmtime.txz --strip-components=1 -C /tools/bin wasmtime-v49.0.1-x86_64-linux/wasmtime \
 && fetch-verified https://github.com/bytecodealliance/wasm-tools/releases/download/v1.259.0/wasm-tools-1.259.0-x86_64-linux.tar.gz 3e9b374b4c7715b771b69bf0d65a337990ed4546ec5e97e01c0ff587dfc52160 wasm-tools.tgz \
 && tar -xzf wasm-tools.tgz --strip-components=1 -C /tools/bin wasm-tools-1.259.0-x86_64-linux/wasm-tools \
 && fetch-verified https://github.com/astral-sh/uv/releases/download/0.12.19/uv-x86_64-unknown-linux-gnu.tar.gz 23bf5552d220e0842b65c862097b2ebaeba0064b74eda5e565e77fd25969d8c8 uv.tgz \
 && tar -xzf uv.tgz --strip-components=1 -C /tools/bin uv-x86_64-unknown-linux-gnu/uv uv-x86_64-unknown-linux-gnu/uvx \
 && fetch-verified https://github.com/nektos/act/releases/download/v0.2.99/act_Linux_x86_64.tar.gz 244abf6b011257ae959be907d618a8243863991020190c9107e151b545e32cdd act.tgz \
 && tar -xzf act.tgz -C /tools/bin act \
 && mkdir -p /tools/licenses/act && tar -xzf act.tgz -C /tools/licenses/act LICENSE \
 && fetch-verified https://dl.google.com/android/repository/commandlinetools-linux-13114758_latest.zip 7ec965280a073311c339e571cd5de778b9975026cfcbe79f2b1cdcb1e15317ee cmdline-tools.zip \
 && mkdir -p /android/cmdline-tools && unzip -q cmdline-tools.zip -d /android/cmdline-tools && mv /android/cmdline-tools/cmdline-tools /android/cmdline-tools/latest \
 && fetch-verified https://github.com/actions/runner/releases/download/v2.338.2/actions-runner-linux-x64-2.338.2.tar.gz baebf204307bac6193480852732f0aba2ae97b6c5597c244f4d5558390147c40 runner.tgz \
 && mkdir -p /actions-runner && tar -xzf runner.tgz -C /actions-runner \
 && rm -f /tmp/*.tgz /tmp/*.txz /tmp/*.zip

# Rust-built tools, locked to their published dependency graphs.
FROM rust AS cargo-tools
RUN cargo install --locked --root /cargo-tools wac-cli@0.12.0 wasm-bindgen-cli@0.2.130

# core: everything the headless fleet builds and checks need.
FROM debian:trixie-slim@sha256:62bd423aeee912639ca8ee681c2b762cb3e25137e0a92b20be455898a9f034ad AS core
ARG AKKA_VERSION=0.1.0
ENV RUSTUP_HOME=/usr/local/rustup CARGO_HOME=/usr/local/cargo RUST_VERSION=1.98.1 \
    PATH=/usr/local/cargo/bin:/opt/ragbaz-akka/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
    UV_PYTHON_INSTALL_DIR=/opt/uv-python UV_CACHE_DIR=/cache/uv npm_config_cache=/cache/npm \
    CARGO_TARGET_DIR=/cache/target CARGO_BUILD_JOBS=2 CI=true AKKA_TARGET=core AKKA_VERSION=${AKKA_VERSION}
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    build-essential pkg-config libssl-dev musl-tools git ca-certificates curl wget jq file \
    python3 python3-venv rsync xz-utils zip unzip sqlite3 restic skopeo \
    erlang-nox erlang-dev rebar3 \
    && rm -rf /var/lib/apt/lists/*
COPY --from=rust /usr/local/cargo/ /usr/local/cargo/
COPY --from=rust /usr/local/rustup/ /usr/local/rustup/
COPY --from=node24 /usr/local/ /usr/local/
COPY --from=node22 /usr/local/ /opt/node22/
COPY --from=syft /syft /usr/local/bin/syft
COPY --from=fetch /tools/bin/ /usr/local/bin/
COPY --from=fetch /tools/licenses/ /usr/local/share/licenses/
COPY --from=cargo-tools /cargo-tools/bin/ /usr/local/bin/
RUN rustup component add rustfmt clippy \
 && rustup target add wasm32-unknown-unknown wasm32-wasip1 wasm32-wasip2 x86_64-unknown-linux-musl \
 && npm install --global --no-audit --no-fund @bytecodealliance/jco@1.43.0 @bytecodealliance/preview2-shim@0.32.0 \
 && UV_CACHE_DIR=/tmp/uv-cache uv python install 3.12 \
 && ln -s /opt/node22/bin/node /usr/local/bin/node22 \
 && rm -rf /cache /tmp/uv-cache /root/.npm
COPY akka.py /opt/ragbaz-akka/bin/akka
COPY recipes/ /opt/ragbaz-akka/recipes/
COPY sbom/ /opt/ragbaz-akka/sbom/
# Drop-in for Tauri-Builder-Base consumers (Tauri-Builder-Pieces).
RUN chmod 0755 /opt/ragbaz-akka/bin/akka /opt/ragbaz-akka/recipes/*.sh \
 && mkdir -p /opt/tauri-builder \
 && ln -s /opt/ragbaz-akka/inventory /opt/tauri-builder/inventory \
 && ln -s /opt/ragbaz-akka/recipes/tauri-appimage.sh /opt/tauri-builder/default-build.sh \
 && /opt/ragbaz-akka/sbom/finalize.sh
WORKDIR /tmp
ENTRYPOINT ["/opt/ragbaz-akka/bin/akka"]
CMD ["build"]

# desktop: Tauri 2 (GTK3, WebKitGTK 4.1) and AppImage packaging.
FROM core AS desktop
ENV AKKA_TARGET=desktop APPIMAGE_EXTRACT_AND_RUN=1
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    libgtk-3-dev libwebkit2gtk-4.1-dev librsvg2-dev libayatana-appindicator3-dev libxdo-dev \
    patchelf squashfs-tools xvfb xauth libfuse2t64 libgl1-mesa-dri libegl1 libgbm1 \
    gstreamer1.0-plugins-base gstreamer1.0-plugins-good \
    && rm -rf /var/lib/apt/lists/* \
 && npm install --global --no-audit --no-fund @tauri-apps/cli@2.12.3 \
 && /opt/ragbaz-akka/sbom/finalize.sh

# docs: PDF, figures and browser-driven checks.
FROM core AS docs
ENV AKKA_TARGET=docs
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    pandoc libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libffi-dev \
    chromium fonts-dejavu-core \
    && rm -rf /var/lib/apt/lists/* \
 && /opt/ragbaz-akka/sbom/finalize.sh

# android: JDK 21, SDK platform 37, build-tools 37.0.0, NDK 27.2.12479018.
# Licence acceptance is committed (android-licenses/, see ACCEPTED.md); the
# install runs with stdin closed, so a changed licence text fails the build
# instead of being accepted. cmdline-tools 19.0 is the classic sdkmanager:
# 20+ route through Google's `android` CLI, which collects usage metrics and
# can wait on a prompt instead of failing.
FROM core AS android
ENV AKKA_TARGET=android ANDROID_HOME=/opt/android-sdk ANDROID_SDK_ROOT=/opt/android-sdk \
    NDK_HOME=/opt/android-sdk/ndk/27.2.12479018 JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
COPY --from=fetch /android/ /opt/android-sdk/
COPY android-licenses/android-sdk-license /opt/android-sdk/licenses/android-sdk-license
RUN /opt/android-sdk/cmdline-tools/latest/bin/sdkmanager --sdk_root=/opt/android-sdk --install \
    "platform-tools" "platforms;android-37.0" "build-tools;37.0.0" "ndk;27.2.12479018" </dev/null \
 && test -d /opt/android-sdk/ndk/27.2.12479018 && test -x /opt/android-sdk/build-tools/37.0.0/apksigner \
 && rm -rf /root/.android/cache \
 && rustup target add aarch64-linux-android armv7-linux-androideabi i686-linux-android x86_64-linux-android \
 && /opt/ragbaz-akka/sbom/finalize.sh

# full: every fleet build in one image.
FROM desktop AS full
ENV AKKA_TARGET=full ANDROID_HOME=/opt/android-sdk ANDROID_SDK_ROOT=/opt/android-sdk \
    NDK_HOME=/opt/android-sdk/ndk/27.2.12479018 JAVA_HOME=/usr/lib/jvm/java-21-openjdk-amd64
RUN apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
    pandoc libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 libffi-dev \
    chromium fonts-dejavu-core openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/*
COPY --from=android /opt/android-sdk/ /opt/android-sdk/
COPY --from=android /usr/local/rustup/ /usr/local/rustup/
RUN /opt/ragbaz-akka/sbom/finalize.sh

# runner: full + GitHub's self-hosted runner, run as an unprivileged user and
# configured just in time (ACTIONS_RUNNER_INPUT_JITCONFIG); no stored tokens.
FROM full AS runner
ENV AKKA_TARGET=runner RUNNER_HOME=/opt/actions-runner
COPY --from=fetch /actions-runner/ /opt/actions-runner/
RUN /opt/actions-runner/bin/installdependencies.sh >/dev/null \
 && useradd --create-home --uid 1001 runner \
 && chown -R runner:runner /opt/actions-runner \
 && /opt/ragbaz-akka/sbom/finalize.sh
CMD ["runner"]
