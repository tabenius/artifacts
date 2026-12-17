# RAGBAZ artifacts

Public, portable educational and technical artifacts, organized in independent subdirectories.

Start with [AGENTS.md](AGENTS.md) for shared planning rules and the portable context contract for people and AI tools.

- [The Preservation Atlas](preservation-atlas/README.md) — interactive Markdoc handbook on storage, preservation, recovery, evacuation and evidence.
- [ragbaz-akka (Linux)](ragbaz-akka-linux/README.md) — OCI builder and CI image for the ragbaz fleet: read-only sources, assembled targets, GitHub-compatible workflow runs, SLSA provenance and an SBOM that states its kernel and runner requirements.
- [Forge](Forge/README.md) — self-hosted Forgejo with Actions and ForgeFed, forgejo-runner on ragbaz-akka, and the Zot registry and mirror, adapted to the fleet; tools, responsibilities, methodology and alternatives.
- [Installer](Installer/README.md) — installs rbq, Forge and Rebekah on Debian, Fedora, SUSE or Arch hosts, each under its own unprivileged user with rootless Podman and lingering systemd user services. rbq comes from the Dash-connected binaries store, APT, a source build or a local file.
- [Portable model registry](model-registry/README.md) — draft inventory, identity rules and qualification requirements for cross-runtime data contracts.
- [Portable refusal taxonomy](refusal-taxonomy/README.md) — draft failure, partial-result and uncertain-write semantics; no implemented API or backend qualification.

Each artifact records its source and build identity. A public educational artifact is not a production health observation or a cryptographic attestation.
