# Offline fleet observations

Use the shared CI, artifact, Forge and Akka widgets without access to GitHub,
Forgejo, Zot or RustFS from the browser. Serve this directory **only** on
loopback (not the repository root or a directory containing private reports):

```sh
python3 -m http.server 8765 --bind 127.0.0.1 --directory Forge/widgets
```

Open http://127.0.0.1:8765/ and explicitly select local JSON files.

- Forge: `Forge/ci/forge_ci.py observe OWNER/NAME > runs.json` (the
  trusted host obtains observations using its configured credentials).
- CI placement: `Forge/ci/forge_ci.py placement get OWNER/NAME > placement.json`.
- Artifacts: select a local authorized `outputs.json` manifest or mirror observation.
- Akka: select `/out/provenance.slsa.json` from the build/act output.

The widgets distinguish observed availability from run outcomes and
reported evidence from independently verified integrity. They do not display
storage URIs, credential references, recipes or raw diagnostics. Do not select
reports from another authorization scope. No server API, automatic poll,
network fetch or artifact download is enabled. Files remain in tab memory.
PIN.json identifies exact common source candidate; upstream LICENSE included.

The v2 surface also accepts paired snapshots and optional runner observations; see [CI snapshots](../ci/SNAPSHOTS.md). Select original OCI inspection, CycloneDX, WeftMark evidence, Akka doctor and RebSync verification JSON explicitly. The Markdoc button prepares a static private CI comparison snapshot. No automatic publication.
