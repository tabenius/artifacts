# Fleet ontology, version 1

The vocabulary is [`Forge/ops/ontology.json`](../Forge/ops/ontology.json);
the formal inventory contract is
[`fleet-ontology.v1.schema.json`](../Forge/contracts/fleet-ontology.v1.schema.json).
Validate an inventory with `forge ontology --validate FILE`.
The validator also checks unique IDs and reference integrity. No document
automatically grants access by stating a capability.

## Source and change

| Term | Definition | Owner |
|---|---|---|
| Repository | Authority-governed versioned object graph, independent of checkouts and mirrors | Git authority; registry entry in Frog |
| Workspace | Machine-local working location selecting repositories/worktrees | machine operator |
| Branch | Mutable named ref within one repository | repository write authority |
| Commit | Immutable full Git object digest in repository context | Git |
| Change set | Intended change, scope, lineage, review and evidence spanning commits | WeftMark |
| Plan | Human-readable goals, milestones and acceptance in owning repo `doc/` | owning project |
| Task | Coordinated actionable slice, often derived from a plan | Frog model |

A branch name or local path is not a globally unique repository ID. Reuse
existing **source-qualified** IDs. Frog and WeftMark historically both used
`git:` with different meanings. Do not merge identities by prefix or introduce
a replacement hash scheme. Current model IDs must come from the model registry.

## Execution and people

| Term | Definition |
|---|---|
| Machine | Physical or virtual execution host with its own lifecycle |
| Container | Process isolation environment on a machine; not synonymous with its image |
| Process | Machine + boot identity + PID namespace + PID + start time |
| Human | Person; a name or email does not authenticate them |
| Identity | Authenticated principal or key-backed subject within an authority |
| User | Account in a named authority domain (Linux UID, Forgejo account, Dash user) |
| Authority | Explicit policy owner entitled to decide writes or grants |
| Scope | Resource boundary and its enforcement domain |
| Capability | Action/resource support and grant for a principal within a scope |

Support is `supported | unsupported | unknown`; grant is
`allowed | denied | unknown`. These are independent axes. A program implementing
`objects.put` does not mean this caller can write that bucket.

Scopes explicitly name `rbq`, `cf-worker`, `linux-process` or
`rootless-container`. A rootless scope carries host UID, container UID, machine
and namespace; UID 0 inside it is not host root. A CF Worker binding is scoped
to its deployed Worker and environment, not the developer's ambient login.
An rbq credential/connection scope is not every storage destination in the fleet.
Credential references are identifiers (`file:`, `env:`, `bao:` etc.), not values.

## Persistence

Storage is an addressable persistence service with backend and namespace.
Filesystem paths, RustFS/S3 buckets, Cloudflare R2, Rebekah-mediated storage,
rbq/rebsync object layers, rustic/restic repositories, Git, Google Drive and
Proton Drive are vocabulary entries. Adapter support is observed independently;
listing Drive does not claim a working Drive connector.

Rebekah and rbq are mediators, so deployments must name their actual backing
stores. Git bundles omit LFS, issues, packages and release attachments unless
separately collected. A same-host RustFS copy is not off-host disaster recovery.
Storage operations should retain object digests, destination, verification
receipts, namespace and observation time across online/offline transitions.

## Evidence and continuation

An evidence record is a source-attributed observation of a subject at a time.
WeftMark binds command evidence to changes. Nostoi verifies chain consistency;
tail removal detection requires a trusted external head. Mneme indexes OpenCode
history; a historical claim is neither a fresh observation nor authorization.
Hypomnema constructs bounded handoffs from that history and verified project
facts. Review private bundles before any explicit transfer.

Availability uses `available | missing | unsupported | unavailable`, following
the existing Forge CI contracts. Run outcome is separate. Source merge, static
tests, deployed revision and live health are distinct facts.

## Formal use

An inventory contains typed entities linked by existing IDs. Required fields
depend on kind: repository authority; branch/commit repository and digest;
workspace machine/path; process machine/scope/boot/PID/start; scoped capabilities
with principal, resource, action, support, grant and evidence references.
Schema v1 intentionally defines these local exchange semantics; it does not
replace existing Frog, WeftMark, rbq or WIT contracts.
