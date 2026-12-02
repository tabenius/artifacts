---
name: forge-upstream
description: Show relevant upstream changes, stable releases and alpha/beta/RC/canary/staging candidates for Forgejo, forgejo-runner, Akka, RustFS, Zot and OpenBao. Use for Forge update reviews.
---
# Forge upstream watch

Read `../../ops/README.md`. Run `forge --json upstream --online` when live
upstream retrieval is requested and connectivity is available. Use
`forge --json upstream` for a cached, offline report. Show cache age and failed
provider queries. `../../ops/upstreams.json` owns the explicit project list.

Expect flaky upstream transport from the current `kali` / `kali-1` physical
location. The helper retries reads twice and retains per-provider last-good
data. Label cached candidates and their original timestamps; a failed fetch is
not proof that an upstream release disappeared.

Compare releases with the declared image pins. Review release notes and
configuration changes before recommending an upgrade. Separate published
stable releases, alpha/beta/RC, canary/nightly and staging/development branches.
Tag spelling is only a channel hint; a branch is not a qualified release.
The first 5 releases and 30 tags/branches are bounded coverage, not an exhaustive audit.

Report new or changed observations relative to the prior cache; on the first
run say “first observation.” GitHub's Akka source is `tabenius/artifacts`.
For repository reconciliation compare ancestry and changes, not commit dates.

Return a short table: component, current declared pin, candidate/channel,
relevant change, source, observation time, recommended qualification.
Do not silently edit image pins, pull images or deploy from a watch request.
