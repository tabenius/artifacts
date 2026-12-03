# Forge reconciliation and fleet operations

Date: 2026-12-02. Owner: Tobias Abenius / RAGBAZ. Implementation:
`reconcile/forge-fleet-20261202`. GitHub: `tabenius/artifacts`.

## Outcome

One reconciled local source tree; preserved local runtime adaptations; five
Forge operating skills; a Python CLI with coloured human output, JSON and
fish/bash completion; and a shared fleet vocabulary in prose and JSON Schema.

## Observed starting point

- Local and fetched GitHub `main`: `826d438`.
- Three upstream tips have commits absent from main:
  - `feat/local-ci-rustfs-20261202` (`57b2624`): four commits, local CI placement,
    RustFS/Zot outputs and workflow validation.
  - `feat/ci-observation-snapshot` (`5a8f5f7`): 26 commits, exact-commit
    observations, runner summaries, contracts and fleet widgets.
  - `alpha/durable-builder-jobs` (`03574ac`): four commits, retained browser
    build jobs and multi-root storage. The other fetched branches are ancestors.
- The live runner uses `/srv/ragbaz/worktrees/artifacts-forge-ci-20261201`.
  Seven files there have uncommitted adaptations. Review and copy the delta
  into the integration tree with provenance; preserve the source worktree.
- Six Forge containers are running: Forgejo, runner, deploy-runner, RustFS,
  OpenBao and Zot. Deployment roots differ; source merge is not a deployment.
- Frog's model responds: 39 repositories, 311 tasks. Old README statements
  about the archived database do not override the live model protocol.

## Steps and acceptance

1. **Reconcile source.** Capture branch tips and the local delta; merge all three
   unmerged upstream tips by ancestry. Resolve conflicts preserving contracts
   and local changes. Run Forge Python/schema tests, Akka tests and affected
   builder/widget tests. Fast-forward the canonical local checkout after checks.
   Record the local Forgejo mirror's revision separately from source HEAD.
2. **Map ownership.** Finish `~/Forge.md` and the near-top `~/AGENTS.md` section:
   approximately twenty projects, their responsibilities, owning repositories,
   real CLI entry points and the plan → Frog → WeftMark → Nostoi → Mneme →
   Hypomnema workflow. Ownership means responsibility, not inferred permissions.
3. **Operational helper (`forge`).**
   - A: describe actual `forge_ci.py` commands, read/write effects and examples.
   - B: report Git ancestry/dirty state, runtime inventory and Frog progress,
     with timestamps and unknown/unavailable states.
   - C: query configured upstream release/tag/branch APIs; distinguish stable,
     prerelease, beta/RC, canary and staging. Cache observations for offline use;
     report pinned versus candidate versions without silently updating pins.
   - D: generate an evidence-based MOTD for online/offline fleet integration:
     action caches, source mirrors, artifacts, scope, restoration and evidence.
   - E: persist samples in SQLite; graph CPU, memory and bandwidth over time,
     list container processes and host helper processes, state sampling coverage.
     Container-network counters are shared by its processes, not per-PID traffic.
4. **Ontology.** Define repository/workspace/branch/commit/change set, storage,
   machine/container/process, human/identity/user, authority, capabilities and
   scopes. Model filesystem, S3/RustFS/R2, Rebekah, rbq/rebsync, rustic/restic,
   Git, Google Drive and Proton Drive without claiming unimplemented adapters.
   Validate schema and cross-reference rules, including rootless UID/namespace
   boundaries and unknown capabilities.
5. **Skills.** Five focused skills for A–E, maintained in this repo and linked
   from `~/AGENTS.md` and the three local agent skill directories. Commands
   share one parser and completion source. Use fleet design-system tokens.
6. **Evidence and delivery.** Run meaningful regressions, collect a short
   metrics series and a graph, exercise offline cache behavior and both
   completion syntaxes. Record results and remaining operational gaps in this
   plan; distinguish implemented, tested, deployed and observed.
7. **Attention inbox (`forge attention`).** One bounded, provider-neutral
   document (`ragbaz.fleet.attention/1`) says what needs a person: sites that do
   not answer, credentials nearing expiry or revocation, non-running forge
   services and recorded CI failures. Each item carries severity
   (action required / degraded / informational), what was observed, why it is
   shown, the consequence of inaction, the safest next action, the authoritative
   source and freshness. Dash Home and the shared operator views render the same
   document through `mountAttentionInbox`; widget badges show the most serious
   count, and the Handoffs menu shows arrivals since the last visit. An
   unavailable check is never rendered as an all-clear. Credentials are recorded
   as metadata only (owner, purpose, expiry, rotation, a reference); values stay
   with the issuer or in OpenBao's KV and are refused by the recorder.

## Operational boundaries

GitHub remains the documented write authority; Forgejo is its pull mirror.
Keep reconciliation work locally until the publication path is explicit.
Runtime changes use the existing Compose project and exact service identities.
Changing source alone does not establish a successful production rollout.
Metric collection runs as the invoking identity; another user's rootless
containers need an explicitly configured read adapter. Missing access stays
unknown. Store host-specific reports outside the public source tree.

## Reading surface

Open this file once using the existing Kitty/Glow bridge as requested, minimized
with keep-focus behavior. No periodic visible-window action is part of the CLI.
