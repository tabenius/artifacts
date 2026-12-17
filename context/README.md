# Portable context for humans and AI agents

Draft v1. This checkout demonstrates a public repository convention. The
private adapters described here are proposals. No background collection,
upload or automatic instruction injection is part of this format.

## Adopt in another repository

1. Link the root README to the root AGENTS.md. Keep AGENTS.md short and
   readable by humans. Link the relevant standards, schemas, plans, tests
   and the local defaults from there. Keep existing component manifests.
2. Place public defaults in [.ragbaz/context.json](../.ragbaz/context.json).
   Copy the two schemas together from a reviewed revision for offline checks.
   Record the source commit. Extend the existing cooperation rules in
   [ragbaz-common](https://github.com/tabenius/ragbaz-common/blob/0340a1f47acaa90eb737fdef3f87f0175e076137/AGENTS.md)
   without duplicating conversations or changing who can approve work.
3. Validate against [repository.v1.schema.json](repository.v1.schema.json),
   which narrows [context.v1.schema.json](context.v1.schema.json). From the
   root run `python3 context/check.py` with jsonschema 4.18+ and referencing.
   Run regression tests with `python3 context/test_context.py`.
   Review the actual text for disclosure and accuracy. A schema cannot detect
   arbitrary private content, authenticate the author or grant consent.

## Reading a record

The scope is the owner namespace. The subject is what the claim concerns.
A user preference about a project stays in that user's private namespace.
`self` is a local placeholder. Bind it to the verified checkout and revision
before indexing. Resolve canonical repository IDs through Frog where available.
Never combine unresolved placeholders across repositories.

Identify a record by owner namespace and id. Require increasing revisions
and compare against the expected previous revision. A stale write or two
different payloads at the same revision require review. Reject duplicate IDs
in one snapshot and invalid intervals. Times are UTC milliseconds with an
inclusive start and exclusive end. The format is a bounded current snapshot,
not a deletion log. Absence means unknown.

Keep private user and team snapshots outside Git. Authenticate the reader,
verify the delegated actor and filter access before indexing, ranking,
counting or returning results. Recheck on each read and sync. Preserve the
claim's origin, author and source separately from the actor recording it.
A proposal needs a fresh attributable confirmation to become a distinct
accepted assertion. Do not edit the origin to manufacture approval.

[Mneme knowledge](https://github.com/tabenius/mneme/blob/21f5c99b4304444d1aee1a4178b9e0349be82dd5/knowledge/README.md)
already supports the inner assertion fields. A trusted adapter can project
authorized, accepted, current records into its assertions array. Keep scope,
revision and review metadata alongside the index. Never combine audiences in
a globally readable knowledge file. Keep source references inert. A
withdrawal invalidates the relevant index entry and cached view.

No claim overrides policy, authorizes a transfer, changes membership or
executes a command. Resolve only declared preference keys. Show conflicting
memories with attribution. A missing or unreadable private store leaves the
public checkout usable.
