# Preservation Atlas source capsule (alpha)

Actual source of the pinned Atlas: original Markdoc, renderer, model, UI,
stylesheet, service-worker template and Node build script. Only reachable
renderer modules are included. The new minimal package declaration is
authored source. Its lockfile is derived from the exact upstream lock.
Published HTML, manifest, generated icons, configured worker and ZIP are
derived outputs, not original source.

## Rebuild with Node

```sh
npm ci --omit=optional --ignore-scripts
node scripts/build-preservation.mjs --output /tmp/atlas
```

Node 22 is the declared support baseline, not a proved lower bound. Markdoc
0.5.10 and YAML 2.9.1 are exact pins; no lower package versions are qualified.
See build-deps.json. Optional type packages are not needed for this JS build.
The source capsule is distinct from its portable browser build profile.
The latter executes only installed trusted code, not source scripts supplied
by an uploaded capsule. An altered implementation requires an explicitly
trusted native build or an updated installed profile.

Offline reconstruction requires a verified dependency cache, plus the
runtime and OS. The cache is a derived supply-chain input, not authored
source. Source identity is not proof of author identity.
