# CAD mirror, Akka CI and evidence handoff (2026-12-02)

**Scope:** `tabenius/cad` integration with Forgejo/RAGBAZ Forge, and extension for precision DAQ engineering builds. This is a plan, not evidence that the CAD mirror has run successfully.

## Existing fleet facilities

Forge's current README documents `Forge/mirror/mirror.py` for GitHub mirrors and content-addressed bundles in RustFS, `Forge/ci/forge_ci.py` for `RAGBAZ_CI=github|local|both` placement, dispatch and observation, `ragbaz-ci-outputs` for CI output manifests, and OpenBao for gated deploy secrets. The `akka` runner is **trusted host execution** and has no Docker socket by default. RustFS on the same host is not an independent backup.

CAD has a Forge workflow at `tabenius/cad/.forgejo/workflows/cad.yml` and an unsigned local check-log inventory; **these are not yet proven to agree with the central `ragbaz.ci.outputs/1` contract**.

## Milestones and acceptance

1. **P0 — Forge live qualification:** mirror `tabenius/cad`, compare exact git SHA, set placement to `both` after operator review, dispatch, obtain run observations on both providers; never map unavailable to passed.
2. **P0 — Portable evidence:** use runner-native `ragbaz-ci-outputs` (where available), ensure CAD's check logs and source SBOM are retained, inspect manifest under `s3://ci-outputs`, and compare with GitHub artifact evidence for the same SHA. Test tampering and missing outputs.
3. **P0 — Frog gating:** add allowlisted `ci` target invoking `forge_ci.py verify tabenius/cad --workflow cad.yml` from the actual source revision; Frog server writes its own receipt. Keep CI artifacts inert and unsigned until separately authenticated.
4. **P1 — Pinned EDA runner:** prepare separate KiCad CLI/IPC execution profile; do not install arbitrary upstream KiCad versions into shared trusted runner, and never run untrusted modeling scripts in it.
5. **P1 — Artifact graph and review:** produce subject-to-source SHA, manifest, SBOM, KiCad check, WeftMark Change Set and Nostoi verification references; keep all authority layers separate.
6. **P2 — Portable engineering release:** package design sources, derived fabrication outputs, measurement data and evidence using the repo's portable artifact contract; preserve source identities, refusal semantics and offline restoration checks.

## Dependencies / task ownership

- Frog task slugs: `forge-cad-mirror-qualify`, `forge-cad-evidence-output`, `forge-cad-frog-ci-gate`, `forge-kicad-runner`, `forge-cad-release-graph`.
- Detailed CAD-domain tasks: [CAD handoff](https://github.com/tabenius/cad/blob/main/docs/CAD-FORGE-DAQ-HANDOFF.md).
- Frog bootstrap and dependency graph: [Frog handoff](https://github.com/tabenius/frog/blob/main/docs/CAD-FORGE-TASK-HANDOFF.md).

## Deployment verification commands

The operator first confirms host credentials and service status without revealing credentials in logs:

```sh
cd Forge
scripts/smoke.sh
python3 ci/forge_ci.py observe tabenius/cad
# After checking mirror SHA and permissions:
python3 ci/forge_ci.py placement set tabenius/cad both
python3 ci/forge_ci.py dispatch tabenius/cad
python3 ci/forge_ci.py observe tabenius/cad
```

Actual command options and workflow selection must be checked against the installed `forge_ci.py --help` before automation. Only the operator can declare the mirror and runner live after observing a real run.

## Safety and authorization

Do not give engineering AI agents deploy secrets, automatic manufacturing authority, or host-executor permission for unreviewed PRs. KiCad test success does not prove analog accuracy or automotive safety. Sealed/signing secret handling remains with OpenBao and deploy runner.
