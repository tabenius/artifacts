# ragbaz forge

Fleet operations: [`ops/README.md`](ops/README.md) provides the Python `forge`
CLI (capabilities, progress, upstream candidates, MOTD and resource graphs),
five [operating skills](skills/), and the [fleet ontology](../doc/fleet-ontology.md).
The [reconciliation plan](../doc/forge-fleet-plan.md) records integration work.

A self-hosted forge for the ragbaz fleet: Git hosting, review, packages and
CI that speak GitHub's workflow syntax, run on the fleet's own builder image
(ragbaz-akka), keep a local OCI registry and mirror, and can federate with
other forges. One Compose file; every image digest-pinned.

```sh
scripts/setup.sh                 # secrets (never committed) and .env
$EDITOR .env                     # FORGE_DOMAIN, FORGE_ROOT_URL, AKKA_IMAGE digest
docker compose up -d             # podman compose works the same
scripts/smoke.sh                 # proves every part, see "Verification"
```

## Repository mirrors and evidence bundles

`mirror/mirror.py` mirrors every configured GitHub owner (user timer
`github-forgejo-mirrors`, 00/08/16:30). GitHub remains authoritative. To spare
a thin uplink it skips a repository whose GitHub `pushed_at` matches its last
verified observation (`--full` compares every repository's refs), pull mirrors
have no Forgejo fetch interval (the script requests a fetch when refs differ),
and `~/.local/state/github-forgejo/exclude` lists large upstream forks that are
never mirrored. Forgejo pins public resolvers (`dns:` in `compose.yaml`) because
a resolver captured at container start goes stale when the host moves networks.

RustFS serves the S3 API on host loopback (`RUSTFS_PORT`, default `9000`).
`scripts/setup.sh` generates its credentials in `secrets/rustfs.env`;
the data persists in the `rustfs-data` volume. From this directory, create
the evidence bucket once after the service is ready:

```sh
(
  . ./.env
  . ./secrets/rustfs.env
  unset AWS_SESSION_TOKEN
  AWS_ACCESS_KEY_ID="$RUSTFS_ACCESS_KEY" AWS_SECRET_ACCESS_KEY="$RUSTFS_SECRET_KEY" \
    aws --region us-east-1 --endpoint-url "http://127.0.0.1:${RUSTFS_PORT:-9000}" \
    s3api create-bucket --bucket forge-evidence
)
scripts/archive-mirror.sh nostoi
```

Archives are manual snapshots of the mirror's Git branches and tags. Each
successful run prints the content-addressed S3 URI and restored HEAD after
downloading the bundle, comparing its bytes and running `git fsck` on a fresh
clone. LFS objects, issues and release attachments are outside the bundle.
The host AWS CLI is the interim transport; rbq is the intended uploader.
The mirror and bucket share this host, so this is not an off-host backup.

## CI on GitHub, locally, or both

Each repository's CI placement is one value, `RAGBAZ_CI` = `github`
(default), `local` or `both`, stored as an Actions variable on GitHub and on
its local mirror. Workflows gate their jobs with the same expression on both
forges:

```yaml
on: [push, pull_request, workflow_dispatch]
jobs:
  build:
    if: >-
      ${{ (github.server_url == 'https://github.com' && vars.RAGBAZ_CI != 'local') ||
          (github.server_url != 'https://github.com' && (vars.RAGBAZ_CI == 'local' || vars.RAGBAZ_CI == 'both')) }}
    runs-on: ubuntu-latest        # on the local forge: ragbaz-akka
```

```sh
ci/forge_ci.py placement set tabenius/ragbaz-unit-core both   # writes both forges
ci/forge_ci.py dispatch tabenius/ragbaz-unit-core              # syncs the mirror, then dispatches
ci/forge_ci.py observe tabenius/ragbaz-unit-core               # one observation per forge
```

Mirror syncs deliver new commits as push events, so a repository with
placement `local` or `both` runs its push CI on the mirror's copy as soon as
the sync reaches the commit; a manual dispatch re-runs a ref or starts a
`workflow_dispatch`-only workflow. Placement is
written to the local mirror first, so a failure never leaves GitHub saying
`local` while the mirror cannot run.

**Outputs in RustFS and Zot.** In a local job, `ragbaz-ci-outputs DIR` (in
the runner image) stores every file under
`s3://ci-outputs/fleet-forge/OWNER/REPO/RUN/JOB/`, checks each object's ETag
against its bytes, and writes a `ragbaz.ci.outputs/1` manifest
(`outputs.json`) last. `ragbaz-ci-oci DIR REPOSITORY:TAG` pushes the same
directory as one OCI artifact to Zot, with one layer per file and an empty
config; the manifest is written last, so its tag means every layer was
accepted. Zot gives tools an OCI view and referrers; RustFS keeps the flat
objects and the completeness manifest. Both commands are no-ops when their
endpoint environment is unset, so the same workflow step also runs on GitHub;
use `actions/upload-artifact` there. Jobs receive the RustFS credentials and
the Zot fleet push password through the runner, so local CI is for the fleet's
own, trusted repositories (see "Isolation").

**Pinned cross-repository checkouts.** A job's token is scoped to the
repository the workflow runs in, so `actions/checkout` of a second repository
at a pinned commit (the `ragbaz-common` and `WeftMark` sources) needs a token
that can read the mirror. `scripts/setup.sh` copies the mirror owner's
read-only token from the mirror state directory into `secrets/runner-read.env`,
the runner injects it as `RAGBAZ_FORGE_READ_TOKEN`, and workflows pass it only
on the local forge:

```yaml
token: ${{ github.server_url == 'https://github.com' && github.token || env.RAGBAZ_FORGE_READ_TOKEN }}
```

**What runs where.** With placement `both` every workflow runs on GitHub
unchanged. Locally, `portable-core`, `forge`, `artifact-builder`,
`preservation-atlas` (build) and `ragbaz-akka-linux` (unit) run on akka and
store their outputs; the jobs that need Docker, Buildx, GHCR or GitHub
attestations — `ragbaz-akka-linux`'s `core-image`, `ragbaz-akka-publish` and
`preservation-atlas`'s `publish` — stay on GitHub and are skipped locally by
`if:` guards.

## Mirrors and evidence

`mirror/mirror.py` mirrors GitHub owners (`tabenius` into `mirrors/`,
organisations into same-named private Forgejo organisations): public sources
as Forgejo pull mirrors, private ones host-pushed with per-ref leases from a
state directory holding the tokens, credential helper and Git caches
(`~/.local/state/github-forgejo`). With `--archive`, each mirror is bundled
from Forgejo's own copy, stored content-addressed in
`s3://forge-evidence/mirrors/OWNER/NAME/SHA256.bundle`, downloaded again,
compared byte for byte, cloned and fsck-checked. Every repository leaves a
`ragbaz.forge.mirror-observation/1` document. `--retry-empty` asks the forge
to fetch again for pull mirrors whose first fetch never completed (nothing is
deleted). Host-pushed mirrors are created with Actions off, so pushing into
them never runs their workflows; only `forge_ci.py placement set` turns
Actions on for a repository that opts into local CI.

## Offline CI and artifact widgets

See [local fleet observations](widgets/README.md) for shared read-only widgets for CI runs, placement, mirrors, outputs and Akka build provenance.

The [public discovery plan](docs/PUBLIC-DISCOVERY-PLAN.md) connects product
records, public pages and schemas to Forge release evidence. Run
`bash Forge/scripts/check-discovery.sh` from the repository root to exercise
the synthetic publication fixture. The [local OpenCode handoff](docs/OPENCODE-DISCOVERY-HANDOFF.md)
shows how to test a prepared site bundle and compare CI runs.

## Contracts

[`contracts/forge-ci.v1.schema.json`](contracts/forge-ci.v1.schema.json)
defines the messages exchanged with a forge, ours or GitHub: endpoint,
CI placement, dispatch, run observation, CI outputs manifest and mirror
observation. The read side follows WeftMark's forge-port-v0: an observation is
`available`, `missing`, `unsupported` or `unavailable`, and none of the last
three is a test result; provider values that cannot be mapped exactly become
`unknown`; capabilities describe support, not authority; credentials appear
only as references (`credential_ref`), never as values. Dispatch is the only
write-side message and is gated by the endpoint's `workflow_dispatch`
capability. Fixtures under `contracts/fixtures` (valid and invalid) are
checked by `contracts/test_contracts.py`.

## Secrets and deploys: OpenBao and the deploy runner

OpenBao (2.7, single-node raft, loopback and compose network only) holds what
deploys need; build runners never see it:

- `secret/deploy/OWNER/REPO/...` (KV v2) for deploy credentials (Cloudflare,
  R2, APT and F-Droid signing material);
- `transit/cosign-fleet`, an ECDSA P-256 key that signs for cosign and never
  leaves OpenBao (`cosign sign --key hashivault://cosign-fleet`);
- `auth/forgejo`: jobs log in with their Forgejo Actions OIDC token
  (`permissions: id-token: write`, audience `openbao`); one role per
  repository allowed to deploy, bound to its `repository` claim and to `main`
  or tags, issuing 10-minute tokens;
- an audit log of every request (declared in `openbao/config.hcl`).

**Forgejo specifics.** A job gets an OIDC token only with the Forgejo job key
`enable-openid-connect: true` (not GitHub's `permissions: id-token`). GitHub
rejects that key, so deploy jobs live in `.forgejo/workflows/`; when that
directory exists Forgejo runs only it and ignores `.github/workflows`, so it
carries the repository's build and test jobs too (see ragbaz-unit-core).

The **deploy runner** (label `deploy`) is a separate container with its own
registration, no RustFS credentials and no secrets of its own; it adds the
`bao` CLI, cosign and `ragbaz-bao-login`. Any workflow may target it, but only
a role in OpenBao turns a job into a deploy.

```sh
scripts/openbao-init.sh                               # once, then idempotent
scripts/openbao-unseal.sh                             # after every restart
scripts/openbao-allow-deploy.sh mirrors/ragbaz-unit-core
```

**Seal and keys.** OpenBao seals on every restart; two of three unseal shares
open it. `openbao-init.sh` writes the shares and the root token once to
`secrets/openbao-init.json` (0600, never printed). Move one share to Proton
Pass, one offline (paper), one to a second place or person, store the root
token in Proton Pass and revoke it after setup (regenerate from shares when
needed), then delete the file; `openbao-unseal.sh` then asks for two shares.
Until then the shares sit next to the data, which protects nothing against
someone with this host.

## Fleet tooling: frog, WeftMark and nostoi

Each tool keeps its own trust boundary; CI never writes into their records.

- **frog** writes verification receipts only from its server runner. Give a
  repository a `ci` build target in frog's `FROG_MODEL_BUILD_CONFIG` file;
  frog runs it for the task's revision and records the receipt itself:

  ```json
  "local": {"path:482be4c68688a481": {"ci": {
    "argv": ["python3", "/srv/ragbaz/src/vendors/ragbaz/head/artifacts/Forge/ci/forge_ci.py",
             "verify", "tabenius/frog", "--workflow", "mcp-model.yml", "--wait", "240"],
    "cwd": "/srv/ragbaz/worktrees/frog-authority-sync", "timeout_seconds": 300}}}
  ```

- **WeftMark** records commit-bound evidence by running a command itself:
  `weftmark evidence run CHANGESET --kind ci --command python3 …/forge_ci.py verify OWNER/NAME`.
- **nostoi** keeps the tamper-evident CI chain:
  `forge_ci.py observe OWNER/NAME | forge_ci.py record --chain /srv/ragbaz/var/forge/ci-audit.jsonl -`
  then `nostoi verify /srv/ragbaz/var/forge/ci-audit.jsonl`.

`forge_ci.py verify` takes the commit from the current worktree's HEAD,
requires a passed run on every forge the placement names, and exits 0
(passed), 1 (a run completed without passing) or 2 (not observable yet:
missing, unavailable, unsupported or still running), following WeftMark's
rule that unavailability is never a test result. `dispatch` no longer
dispatches when a mirror sync has already started a run for the commit.

## Tools and responsibilities

| tool | version | responsibility |
|---|---|---|
| **Forgejo** | 17.0.2 (rootless image) | Git over HTTPS and SSH, users and organisations, issues and pull requests, wikis, releases, package registry (OCI, Cargo, npm, PyPI, Debian, generic), mirrors to and from other forges, the Actions control plane, and ForgeFed federation |
| **Forgejo Actions** | built into Forgejo | schedules workflows written in GitHub Actions syntax from `.forgejo/workflows` (else `.github/workflows`), keeps logs, artifacts and caches, hands jobs to runners by label |
| **ForgeFed** | Forgejo `[federation]` | ActivityPub-based federation between forges (in Forgejo today: following and starring across instances; more is in development). Enabled, but experimental, and only meaningful with a public HTTPS `ROOT_URL` |
| **forgejo-runner** | 13.2.2 | pulls jobs from Forgejo (outbound only, no inbound port) and executes them; here on **ragbaz-akka**, so every fleet toolchain is present |
| **Zot** | 2.1.23 | OCI-native registry: fleet images and artifacts (signatures, SBOMs and attestations as OCI 1.1 referrers), pull-through mirror of ghcr.io, Docker Hub and the Forgejo registries for disconnected builds, integrity scrubbing, garbage collection, search and UI |
| docker:dind | 29 (profile `dind`, optional) | a Docker engine for `docker://` jobs and service containers; privileged, so off by default |

Forgejo's own package registry and Zot overlap on purpose. Forgejo packages
belong to repositories and their permissions (a project's crates, wheels,
releases). Zot is infrastructure: the fleet's images, the mirror that lets
builds run without the internet, and a store for supply-chain evidence that
tools like cosign and ORAS read directly.

## Adapted to the fleet

- **Jobs run on ragbaz-akka.** The runner image is ragbaz-akka plus the
  pinned runner binary. Jobs use the host executor, so they run inside that
  container: Rust (native, musl, wasm), Node, uv, Gleam/BEAM, wasm tools, act,
  Syft and headless Chromium are present, with no Docker socket and no
  privileged container.
- **GitHub workflows run unchanged.** The runner maps `ubuntu-latest`,
  `ubuntu-24.04`, `ubuntu-22.04` and `self-hosted` onto akka (plus its own
  label `akka`), and `uses:` actions resolve on GitHub
  (`FORGE_ACTIONS_URL=github`). GitHub-only features do not exist here:
  `actions/attest-*`, GitHub OIDC tokens, hosted-image specifics. Guard such
  steps with `if: github.server_url == 'https://github.com'` and keep evidence
  portable: akka writes SLSA provenance and CycloneDX SBOMs itself.
- **Mirrors for disconnected work.** Zot fetches `ghcr.io/tabenius/*`,
  `docker.io/library/*` and `forgejo/*` images on first use and serves them
  afterwards, e.g. `127.0.0.1:5300/mirror/ghcr.io/tabenius/ragbaz-akka:core`.
  Actions can be mirrored into the forge as repositories and resolved with
  `FORGE_ACTIONS_URL=self`. Only `mirror/**` is readable anonymously; fleet
  images need the `fleet` account. Anonymous reads work for podman, skopeo,
  ORAS and containerd; the Docker CLI is challenged on `/v2/` once authentication is
  configured, so run `docker login` (any fleet account) before pulling. Zot
  is OCI-native; `http.compat: ["docker2s2"]` lets it accept the Docker
  schema-2 manifests that `docker push` sends.
- **Private by default where it matters.** Registration is closed, new
  repositories pushed by Git are private, e-mail addresses are hidden, ports
  bind to loopback. Publish through the fleet's reverse proxy or mesh.
- **Small footprint.** SQLite in WAL mode, one runner, local volumes: one
  modest fleet node is enough. Move to PostgreSQL and more runners when load
  says so, not before.

## Methodology

1. **One authority per repository.** Today GitHub is authoritative: the
   forge pull-mirrors GitHub repositories (Forgejo migrations with mirroring)
   and runs their workflows. When a repository moves, flip the direction:
   the forge becomes authoritative and push-mirrors to GitHub, which stays
   the public face. Never let both accept writes.
2. **Workflows are portable by construction.** GitHub syntax, tools from the
   akka image rather than setup actions where possible, evidence written by
   the build itself, platform-specific steps guarded.
3. **Inbound and outbound are explicit.** Forgejo receives HTTPS, SSH and
   webhooks; runners only dial out to Forgejo and to dependency registries
   (or to Zot and the other mirrors when disconnected); Zot dials out only to
   the registries it mirrors. No component needs the Docker socket except the
   optional `dind` engine.
4. **Pinned inputs, recorded outputs.** Images are digest-pinned here;
   `AKKA_IMAGE` should be a digest; builds produce SBOMs and provenance;
   images and evidence go to Zot by digest.
5. **Secrets stay out of Git.** `scripts/setup.sh` writes them under
   `secrets/` (ignored, mode 0600) and Compose passes them as files; the
   runner registers with a shared secret, not a token pasted from the UI.

### Runner registration

`runner-register` runs `forgejo-cli actions register --secret-file` against
the Forgejo data volume (idempotent, `--keep-labels`); the runner derives its
credentials from the same 40-hex secret with `create-runner-file`. Runner 13
marks that path deprecated in favour of `server.connections` with a uuid and
token; the shared secret keeps registration offline and reproducible, and the
move is a configuration change when Forgejo drops it.

### Isolation

Local jobs hold RustFS credentials for outputs and the Zot fleet push
password for OCI outputs; a dedicated, bucket-scoped RustFS user and a
repository-scoped Zot user should replace the shared keys before untrusted
code runs here.

Host-executor jobs share the runner container and its caches: use it for
trusted repositories (the fleet's own). For untrusted code, use ephemeral
runners (`--ephemeral` registration, one job per fresh container), the `dind`
profile with its privileged engine on a separate host, or, as ragbaz-akka's
VM mode matures, VM-isolated runners (Firecracker, Kata, cloud-hypervisor).

### Operations and backup

- A runner keeps its credentials in the `runner-state` volume. After
  resetting Forgejo's database, start the runner once with
  `RUNNER_REREGISTER=1` (or remove that volume) so it registers again.

- Back up `forgejo-data` with `forgejo dump`
  (`docker compose exec forgejo forgejo dump --file /var/lib/gitea/dump.zip`)
  and the Zot volume; preserve both with rbq like any other fleet data.
- Upgrade by changing one pinned digest at a time; Forgejo migrates its
  database on start, so back up first and read its release notes.
- `scripts/smoke.sh` after every change.

## Verification

`scripts/smoke.sh` brings the stack up and checks, in order: Forgejo is
healthy; the runner is online; a pushed repository's workflow
(`example/.forgejo/workflows/akka.yml`: checkout, `cargo run --locked`,
toolchain versions) succeeds on akka; Zot serves reads, mirrors
`docker.io/library/busybox` on demand, refuses anonymous pushes and accepts
the fleet user. It uses a throwaway Docker configuration.

## Alternatives

| role | chosen | alternatives and why not (yet) |
|---|---|---|
| forge | **Forgejo**: GPL, governed by Codeberg e.V., light, GitHub-like, Actions-compatible, federating | **Gitea** (MIT; nearly the same software, governed by a company). **GitLab CE** (complete, but 4-8 GB RAM and its own CI syntax). **SourceHut** (minimal, VM builds, e-mail workflow, no Actions syntax). **OneDev** (all-in-one, own CI). **Radicle** (peer-to-peer and offline-first; a strong complement for the mesh, not a hosted forge) |
| CI engine | **Forgejo Actions** + forgejo-runner: GitHub syntax, outbound-only runners | **Woodpecker** (Apache-2.0, simple container pipelines, own YAML). **Dagger** (pipelines as code that run identically anywhere; could sit inside jobs). **GitHub's actions/runner** (only for GitHub; akka has a `runner` target). **Buildbot**, **Concourse**, **Tekton** (larger, more moving parts) |
| local workflow runs | act inside ragbaz-akka (`akka ci`) | forgejo-runner `exec`; Dagger |
| registry | **Zot**: OCI-native, single binary, sync mirror, referrers | **Forgejo packages** (per repository, no mirror). **Harbor** (CNCF, complete, heavy: PostgreSQL, Redis, several services). **CNCF Distribution** (minimal, no fine-grained access or scrubbing). **Quay** (heavy) |
| federation | ForgeFed in Forgejo | Radicle for peer-to-peer replication; push/pull mirrors between forges |
| isolation for untrusted jobs | ephemeral runners / `dind` profile | rootless Podman, gVisor, Kata Containers, Firecracker |
| supply-chain evidence | SLSA + CycloneDX from akka, OCI referrers in Zot | cosign/Sigstore for signatures (self-hostable Rekor and Fulcio), in-toto/witness, Dependency-Track for SBOM intake |

## Limits

ForgeFed federation in Forgejo is experimental and partial. Host-executor
jobs are not isolated from one another. `docker://` jobs and service
containers need the `dind` profile. SQLite suits a small fleet; switch to
PostgreSQL for many users or busy CI.

## CAD Engineering Design Index integration

The `tabenius/cad` repository has a Forgejo-specific workflow at `.forgejo/workflows/cad.yml` targeting the `akka` label. This deliberately avoids the `docker compose config` command in CAD's GitHub CI, because the default host-executor runner has no Docker socket. It runs the existing Rust index and Python headless-check tests, the engineering plan consistency check, and produces an unsigned check-log inventory and source CycloneDX SBOM.

**Operator onboarding:** configure `tabenius/cad` as a **pull-mirrored** GitHub repository in Forgejo, restrict workflow execution to trusted RAGBAZ contributors, verify that the mirrored `main` SHA matches GitHub, and check the first real CAD workflow run and `cad-forge-checks` artifact. Do not configure both forges as writable authorities. The CAD-specific guide is [CAD Forge integration](https://github.com/tabenius/cad/blob/main/docs/FORGE-INTEGRATION.md).

The CAD workflow uses `actions/checkout@v4` and `actions/upload-artifact@v4`; validate that the installed Forgejo version and action-resolution policy can fetch and run them. This integration is configuration, **not confirmation that CAD is currently mirrored or that its Forgejo workflow passed**. KiCad CLI is not part of the documented akka core toolchain, so real ERC/DRC jobs need a separate pinned KiCad-enabled executor.
