---
schema: ragbaz.document/1
document:
  title: The Preservation Atlas
dialects: [paper@1, labs@1]
---

# The Preservation Atlas

A field guide to the survival of digital knowledge. Explore storage, identity, encrypted backups, reconstruction, emergency evacuation, evidence and portable interfaces through small experiments. All examples are synthetic; no production repository, credential or personal file is accessed.

## 01 / Identity before location

A file name is a reference, not the content. Content-addressed storage (CAS) identifies bytes by a cryptographic digest. A recipe describes the ordered chunks required to reconstruct a blob. A manifest records how blobs relate to an artifact. Separate the logical namespace from physical placement and security domain: identical bytes may be shared only inside an authorized deduplication domain.

{% lab ref="cas" title="The chunk laboratory" %}
Compare two versions of an illustrative file. Repeated chunks are stored once in a shared domain; distinct domains intentionally keep separate copies. Identical digest and length are necessary checks, not authorization.
{% /lab %}

Physical placement contracts describe a loose object or immutable pack, store, offsets and lengths. A pack index is not proof that bytes exist. Reconstruct in recipe order, verify each chunk and the complete original. A cache, OCI layer or Git LFS object can be important without being the logical artifact itself.

{% lab ref="placement" title="Recipe, pack, placement and reconstruction" %}
A recipe A–B–C can be reconstructed from loose objects or verified pack ranges. Losing a pack may make several logical objects unavailable. Replication is useful only if the alternate placement is independently accessible.
{% /lab %}

## 02 / Backup is not preservation

Synchronization reconciles states; it may propagate deletions. A backup captures a recoverable point in time. Preservation includes the ability to interpret, authenticate and reconstruct knowledge across changing software and institutions. An archive, Git bundle, OCI layout or LFS store is a representation, not a recovery guarantee.

Rustic is the preferred native encrypted snapshot engine; Restic remains a compatible alternative. Local filesystem, S3-compatible storage, R2 and removable media are physical options. Encryption in transit is not encryption at rest. Independently escrow recovery access; never put unprotected keys in the same evacuation manifest. A configured mirror is not a verified mirror.

{% lab ref="backup" title="The recovery evidence ladder" %}
A snapshot identifier, a repository check, a restore and an independent comparison are different observations. Restore the exact expected inventory into a clean destination; only comparison establishes that this particular drill reproduced the expected bytes.
{% /lab %}

{% lab ref="topology" title="Failure domains and independent copies" %}
A laptop, phone, USB drive and encrypted remote repository may share power, location, account or credential dependencies. Multiple copies are not necessarily independent. Loss of recovery access can make encrypted copies inaccessible.
{% /lab %}

## 03 / Evacuation under uncertainty

Disaster may interrupt a transfer before its nominal completion. Prioritize original designs, decisions, contracts, ontologies, interpretation rules and recovery manifests; preserve expensive binaries where the opportunity permits. Recoverability and reproduction cost are separate from class. A summary is not the original. Fidelity constraints, recipient authorization and dependency closure remain binding during emergencies.

{% lab ref="evacuation" title="Intellectual lifeboat simulator" %}
Try a constrained deadline, change bandwidth or switch modes. The illustrative greedy scheduler evaluates feasible dependency closures before ranking goals. It models bytes and time, not stochastic survival probabilities. A partially sent physical object is not counted as usable unless its independent semantic unit and dependencies are complete.
{% /lab %}

## 04 / Streaming, fragments and resumption

A logical chunk belongs to a content recipe; a transport frame belongs to a channel. Neither is necessarily an independently understandable piece of knowledge. The typed WIT verifier accepts arbitrary segmentation. Legacy framed IPC profiles have explicit host-selected limits; the component API does not impose a universal frame size. Backpressure, credit, quotas and cancellation belong to host policy.

{% lab ref="stream" title="Interrupt, reframe, verify, resume" %}
Change the illustrative fragment size and the interruption point. Only complete verified logical chunks contribute to a contiguous recovery prefix. A receiver must revalidate retained bytes and bind progress to intent, destination and representation before resumption.
{% /lab %}

## 05 / Evidence and forensics

A digest proves equality with an independently trusted expected identity, not authorship or truth. A signature binds a claim to a key, not automatically to a trustworthy signer. Receipts record specific observations, such as a chunk verification or restore comparison. Nostoi-inspired chains link receipts and make alteration detectable against a trusted checkpoint. A malicious writer can rewrite an unanchored chain. Preserve original evidence, acquisition context, provenance, authority, timestamps and independent anchors; never silently replace it with a lossy copy.

{% lab ref="forensics" title="The tamper-evident chain" %}
This educational chain uses actual SHA-256 over a simplified canonical preimage. It is not the RBQ signed receipt format. Alter a record, recompute the chain and compare the retained external checkpoint. The example contains no real evidence or signing keys.
{% /lab %}

## 06 / Contracts outlive implementations

WIT expresses typed component boundaries, resources and their operations; the canonical ABI provides component interoperability. JSON Schema describes serialized values, OpenAPI describes explicit HTTP bindings, AsyncAPI describes asynchronous messages, and Smithy separates service semantics from protocol. A contract must also specify preconditions, invariants, lifecycle, errors, confidentiality and evidence.

{% lab ref="contracts" title="One semantic model, multiple projections" %}
Compare WIT, Rust, JSON and TypeScript representations of a byte offset. JavaScript Number cannot distinguish all u64 values. WIT u64 maps to BigInt; a portable JSON profile can use canonical decimal strings. Do not equate transport handles with transferable authorization.
{% /lab %}

Glither policy dialects express advisory decisions and restrictions; Gleam can generate portable reference logic targeting JavaScript and BEAM. Rust owns native storage, cryptography and privileged operations. Policy cannot bypass independently enforced authority. Generate language bindings and codecs from reviewed typed contracts; differential tests keep implementations honest.

## 07 / Design a recovery seed

The smallest useful recovery seed contains interpretation rules, schema and contract versions, exact content identities, recipes, dependency graphs, a trusted anchor, instructions and separately protected recovery access. Add source, build recipes, original design decisions and verified representations. Keep recovery procedures testable without the original application.

{% callout kind="note" title="An operational rule" %}
A successful write is not a successful independent restore. A receipt is not a substitute for the bytes. A simulation is not an observation of your systems.
{% /callout %}

## Sources and implementation trail

- [RebSync substrate, backup and receipt implementations](https://github.com/tabenius/rebsync)
- [Evacuation planner](https://github.com/tabenius/rebsync/pull/57)
- [Transfer intent and checkpoints](https://github.com/tabenius/rebsync/pull/58)
- [Rustic Android and mediated WASM streaming](https://github.com/tabenius/rebsync/pull/59)
- [WIT and contract generation pilot](https://github.com/tabenius/rebsync/pull/60)
- [Glither preservation advisory dialect](https://github.com/tabenius/baz-weaver/pull/7)
- [RAGBAZ shared renderer](https://github.com/tabenius/ragbaz-common)
- [WIT specification](https://component-model.bytecodealliance.org/design/wit.html)
- [Restic documentation](https://restic.readthedocs.io/)
- [Rustic documentation](https://rustic.cli.rs/)

The examples explain design concepts and intentionally simplify production algorithms. They make no claims about the health, availability or confidentiality of any actual RAGBAZ installation.
