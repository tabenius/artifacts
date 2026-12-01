# ragbaz-akka (Linux, glibc)

One OCI image to build, test and run CI for the ragbaz fleet: Rust (native,
musl, wasm), WebAssembly components, Node, Python with `uv`, Gleam on the
BEAM, Tauri desktop apps, documents, and Android. Built on Debian 13 (glibc
2.41) for `linux/amd64`; runs under Docker or Podman today and is laid out to
boot as a VM later.

## Modes and mounts

| mount | access | purpose |
|---|---|---|
| `/source` | **read-only** (a writable mount is refused) | sources to build |
| `/out` | writable, empty | where targets are assembled, with logs, SBOMs and provenance |
| `/cache` | optional volume | cargo target, npm and uv caches |

| mode | what it does |
|---|---|
| `akka build` (default) | copies sources into the container, runs `BUILD_RECIPE`, assembles into `/out`, writes SLSA provenance and a source SBOM |
| `akka ci [act args]` | runs the repository's own `.github/workflows` with [nektos/act](https://github.com/nektos/act) directly on this image (no Docker socket); log in `/out/ci.log`, artifacts in `/out/artifacts` |
| `akka runner` | ephemeral GitHub self-hosted runner (`runner` target), just-in-time configured; register with labels `self-hosted, ragbaz-akka` |
| `akka sbom` / `akka doctor` | print the image SBOM / check mounts and list tools |

Sources come from the mounted directory (`SOURCE_KIND=directory`, the
default, excluding VCS metadata, dependencies, build output and secret-looking
files), a mounted Git repository (`git`, with `SOURCE_REF`) or an HTTPS
GitHub repository (`github`, with `SOURCE_REPOSITORY` and `SOURCE_REF`).
`PROJECT_SUBDIR` selects a subproject.

```sh
./build-image.sh core                      # or desktop, docs, android, full, runner
export $(cat images/core.env)              # AKKA_IMAGE=sha256:… (never a moving tag)
mkdir -p out
SOURCE_DIR=/srv/ragbaz/src/vendors/ragbaz/head/mneme OUTPUT_DIR=$PWD/out \
  BUILD_RECIPE=mneme docker compose run --rm akka build
SOURCE_DIR=… OUTPUT_DIR=… docker compose run --rm akka ci push -j rust
```

## Published images

CI builds the images and hosts them in GHCR as
`ghcr.io/tabenius/ragbaz-akka:<target>` (also `<version>-<target>` and
`<target>-<commit>`). `core`, `desktop`, `docs` and `android` are published on
every change to `main`; `full` and `runner` (too large for every push) by a
manual run of `ragbaz-akka-publish`. Each pushed digest
carries GitHub-signed build provenance and an SBOM attestation (the SBOM
described below), verifiable with

```sh
gh attestation verify oci://ghcr.io/tabenius/ragbaz-akka:core --owner tabenius
```

Pin a digest, not a tag, in builds that must be repeatable.

## Targets

| target | adds |
|---|---|
| `core` | Rust 1.98.1 (+ rustfmt, clippy; `wasm32-unknown-unknown`, `wasm32-wasip1`, `wasm32-wasip2`, `x86_64-unknown-linux-musl`), Node 24 (+ Node 22 as `node22`), Python 3.13 and 3.12 via uv 0.12.19, Gleam 1.18.0 on Erlang/OTP 27, wasmtime 49.0.1, wasm-tools 1.259.0, wac 0.12.0, wasm-bindgen-cli 0.2.130, jco 1.43.0, act 0.2.99, Syft, restic, skopeo, sqlite, musl-tools |
| `desktop` | Tauri CLI 2.12.3, GTK 3, WebKitGTK 4.1, AppImage tooling, Xvfb |
| `docs` | pandoc, Cairo/Pango, Chromium, DejaVu fonts |
| `android` | JDK 21, Android cmdline-tools 19.0 (classic sdkmanager, no usage metrics), SDK platform 37.0, build-tools 37.0.0, NDK 27.2.12479018, Rust Android targets; licence acceptance is committed in `android-licenses/` |
| `full` | `desktop` + `docs` + `android` |
| `runner` | `full` + GitHub Actions runner 2.338.2, running as user `runner` |

Every downloaded tool is checksum-pinned in the Dockerfile and every base
image is digest-pinned. Debian packages are resolved at build time and
recorded in `/opt/ragbaz-akka/inventory`: a rebuild is equivalent, not
bit-identical.

## Recipes

`auto` detects Cargo, npm, uv and Gleam projects and runs their locked build
and tests. `tauri-appimage` builds a Tauri AppImage. `rebsync`, `mneme` and
`ragbaz-unit-core` mirror those repositories' CI and assemble their
deliverables (`rbq`, the static `mneme` binary, the `ragbaz:host` null
provider). `BUILD_RECIPE=/recipe/build.sh` runs a mounted recipe instead.
Recipes are trusted code with network access: never build an unreviewed
repository with secrets in the environment.

**Pieces:** the image is a drop-in for Tauri-Builder-Base. It keeps
`/opt/tauri-builder/inventory` and the `BUILD_RECIPE` contract, so
Tauri-Builder-Pieces runs unchanged with
`TAURI_BUILDER_IMAGE=$(./build-image.sh desktop >/dev/null; . images/desktop.env; echo $AKKA_IMAGE)`.

## CI systems

- **GitHub Actions syntax everywhere.** `akka ci` runs a repository's
  workflows locally through act, mapping `ubuntu-latest`, `ubuntu-24.04`,
  `ubuntu-22.04` and `self-hosted` onto this image. Steps that only need
  tools run as on GitHub; `actions/checkout` uses the mounted sources;
  Docker-based actions and service containers need an engine and are not
  available without one. Secrets are read only from
  `/run/secrets/act.env` when mounted.
- **GitHub self-hosted runner.** The `runner` target runs GitHub's own
  runner, ephemeral and just-in-time configured from
  `ACTIONS_RUNNER_INPUT_JITCONFIG` (from `POST
  /repos/{owner}/{repo}/actions/runners/generate-jitconfig`); no registration
  token is stored in the image or on disk.
- **Forgejo, Gitea and GitHub-hosted jobs** can use the image as a job
  container (`jobs.<id>.container.image`) once it is published to a
  registry; their runners speak the same workflow syntax.

## Inspect build and CI observations

Open the [shared local fleet widgets](../Forge/widgets/README.md) and select the emitted `provenance.slsa.json`. Reported outcome and image identity are not signature or output-integrity verification.

## Evidence and standards

- **SLSA v1 provenance** in an in-toto v1 Statement, `/out/provenance.slsa.json`:
  every assembled file as a subject with its SHA-256, the source commit (or
  the digest of the source inventory for directory sources), the recipe, and
  the builder image id as reported by the launcher. It is **unsigned**; sign
  it (for example with Sigstore) where an attestation is required.
- **CycloneDX 1.6 SBOMs:** `/out/source.cdx.json` (sources, by Syft),
  `/out/builder.cdx.json` (this image), and `images/<target>.cdx.json` from
  `build-image.sh`, bound to the image digest.
- OCI labels: `org.opencontainers.image.*`.

An SBOM is an inventory, not a vulnerability scan, signature, licence grant or
reproducibility proof.

## The kernel and the runner

**An OCI image contains no kernel.** Every process in a container runs on the
host's Linux kernel, through the host's OCI engine. The image SBOM says so:
beside the image contents it lists

- `linux` (`operating-system`, scope `required`, `ragbaz:provided-by=host`):
  x86_64, **kernel 4.18 or newer** (Node.js 24's documented minimum; glibc
  2.41 itself needs 3.2), with namespaces, cgroup v2 limits and seccomp. Not
  needed: FUSE (AppImages are extracted), KVM, binfmt_misc. Virtual memory
  must not be capped (`ulimit -v`), because wasmtime and V8 reserve large
  address ranges. The kernel the image was built on is recorded, but it is
  not a version requirement.
- `oci-runtime` (`platform`, scope `required`, provided by the host): Docker
  24+ or Podman 4.4+ with runc or crun on linux/amd64, the mount contract
  above, and no privileged mode or Docker socket.

Both are runner requirements, not image contents: no CycloneDX consumer
should read them as shipped software.

**As a VM.** Booting the same root filesystem as a virtual machine makes the
kernel part of the artifact. Generate that SBOM with
`sbom/akka_sbom.py runtime --runner vm --kernel-purl pkg:deb/debian/<package>@<version> --kernel-version <version> --vmm <qemu|cloud-hypervisor|firecracker>`:
the kernel component then carries its exact version and
`ragbaz:provided-by=image`, and the OCI runtime is replaced by the virtual
machine monitor. The tool refuses VM mode without an exact kernel; it never
guesses one. In a VM, `/source` becomes a read-only share (virtio-fs) and
`/out` a writable disk or share; the modes stay the same.

## Limits

`linux/amd64` only; no aarch64 cross-linker yet (build arm64 natively). act
is not GitHub: expressions, contexts and most actions match, but hosted
images differ and Docker-dependent steps need an engine. Provenance is
unsigned. Debian packages float within trixie until the image is rebuilt.
