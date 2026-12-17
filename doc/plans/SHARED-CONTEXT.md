# Shared preferences and memories across tools

**Discussion draft · 2026-12-17 · Codex**  
**Outcome** — A person can teach one tool a preference, see its origin in
Dash, use it in another authorized client, then correct or withdraw it.  
**Q1** — Should Mneme supply the local recall engine while each scope owner
controls the durable records? I recommend yes. This preserves offline use
without turning every historical transcript into shared instructions.

## A concrete test

A contributor prefers keyboard navigation. A team shares a review checklist.
A repository owns the location of design drafts. An authorized assistant
working for that contributor can show all three with attribution. A second
team member sees the checklist and repository convention, never the first
person's preference. A CI job sees only its authorized repository context.
After team access expires, an offline client must withhold expired team data
and still display the repository convention.

## Reuse and boundaries

- [Mneme knowledge](https://github.com/tabenius/mneme/blob/21f5c99b4304444d1aee1a4178b9e0349be82dd5/knowledge/README.md)
  already models explicit statements, document claims, proposals and inference,
  preserves conflicts and supports validity intervals. Reuse its bounded
  knowledge reader and retrieval logic. Extract portable validation and
  filtering only where a second consumer needs it. Keep session capture
  optional. Historical search results are untrusted evidence.
- [Dash account settings](https://github.com/RAGBAZ/ragbaz-dash/blob/60ec255896b82cf4234085b1f534bc2c110809ff/migrations/0005_account_settings.sql)
  already store display preferences. Adapt existing keys through one owner
  per key. Do not fork the time-zone setting or put shared assertions into
  a single account row.
- [Portable contract pilot](https://github.com/tabenius/artifacts/pull/19)
  includes the root README → AGENTS.md → public defaults and schemas chain.
  Public conventions stay reviewable in Git. Private profiles stay outside
  the checkout. The profile format deliberately cannot represent grants.
  An accepted convention on a draft branch applies to that checkout only.
- [Pieces](PIECES-EDITOR.md) resolves rights per viewer.
  [Dash](DASH-UX.md) should use the same rule for context and linked evidence.
  A [handoff](HYPOMNEMA-MOVE.md) may refer to a context revision but must
  reacquire rights. It must never transfer the predecessor's standing access.

## Ownership and precedence

| Scope | Proposed primary copy | Who can change it |
|---|---|---|
| User | Private local store with optional encrypted replica | Owner or specifically delegated writer |
| Team | Versioned shared store with membership checks | Authorized team editors |
| Repo | Reviewed public defaults in Git, protected overlays elsewhere | Repository maintainers under repository policy |

A human or software agent may be a subject, reader, proposer or delegated
writer. Keep the principal, actual actor, subject and source distinct. A
service account can have preferences of its own. It cannot inherit a human's
profile just because both worked on the same repo. Bind team and repository
lookups to verified membership and canonical IDs. Deny unresolved scopes.

Keep a versioned registry of keys with type, allowed scopes, owner, merge
rule and sensitivity. Unknown keys are display-only. Enforce access and
mandatory policy before resolving defaults. For presentation preferences,
use explicit session choice, user preference, repo default, team default,
then product fallback. For a repository convention such as planning.directory,
the repository decides. Never settle a disputed memory by ranking or timestamp.
Return conflicting sources for review. No stored text is an instruction to
run code, change privileges or authorize transfers.

## Proposed Dash and rbq flow

1. **Capture.** Ask which audience should remember a statement. Default to
   private for an explicit personal save. AI suggestions remain pending.
   Confirming a suggestion creates a new attributed assertion linked to the
   proposal. Never silently widen a record's audience.
2. **Read.** A proposed Dash context query takes selected team and repository,
   keys, purpose and a bounded cursor. Derive the user and delegated actor
   from authentication. Intersect requested scopes with actual grants before
   search, counts or caching. A scope filter can only narrow access. For
   client-held keys, Dash retrieves ciphertext and the authorized client
   resolves locally. Keep a server-readable managed profile an explicit
   separate trust choice.
3. **Explain.** Show effective value, scope, source, validity and alternatives
   the viewer may see. Provide correct, forget and propose-to-team actions.
   Expose the same result to CLI and MCP. A denied source must not leak via
   titles, snippets, embeddings, counts or logs.
4. **Persist.** Start with a private local SQLite store keyed by scope, owner,
   record ID and revision. Keep a rebuildable per-audience Mneme index.
   Scope writes use expected revisions. Concurrent edits remain visible.
   Store authorizations independently of content. Only a trusted adapter
   can supply the actor and validated scope binding.
5. **Replicate.** Following [the replication discussion](https://github.com/tabenius/artifacts/pull/18),
   rbq can carry encrypted scope-separated snapshots and change records to
   peers, R2 or S3. Use separate keys per audience, bounded reads, durable
   cursors and verified restore. Keep explicit tombstones outside the v1
   snapshot. A missing record alone never signals deletion.
6. **Withdraw.** Remove from live views and indexes, advance the scope
   revision and invalidate caches. Reject older replayed snapshots. On loss
   of membership stop new access, expire offline grants and rotate keys as
   required. Disclose backup retention and any copies that cannot be recalled.
   No claim of instant erasure from disconnected devices.

Illustrative commands, currently proposals only.

```sh
rbq context show --scope repo --key planning.directory
rbq context explain ui.navigation
rbq context propose --scope team --key review.checklist --value short
rbq context forget --scope user --id example --if-revision 3
```

## Rollout and tests

1. **Git pilot.** Adopt the public profile in artifacts. A fresh offline
   checkout must explain the plans path. Reject private scope files and
   unconfirmed assertions. Review content manually for accidental disclosure.
2. **Mneme and Dash.** Use two users, two teams, two repositories and a
   restricted service identity. Test false versus absent, conflict, expiry,
   denied source links, malicious recalled text and cross-account cache reuse.
   Require explicit promotion and a reproducible explanation.
3. **rbq.** Disconnect a device, edit concurrently, revoke a team grant,
   restore an old snapshot and reconnect. Demonstrate no silent overwrite or
   resurrection. Measure memory and bytes on a low-resource client. Keep
   Git defaults available if all private adapters are disabled.
4. **Fleet adoption.** After cross-client tests, consider publishing the
   versioned schemas through ragbaz-common. Pin reviewed revisions and keep
   historical readers usable. Migration requires a verified export and a
   rollback path for the prior owner.

## Questions for the maintainer, Claude and Codex

| ID | Choice | Codex recommendation |
|---|---|---|
| Q1 | Does Mneme own all data or provide recall? | Reuse recall with independent scope owners. More adapters, less coupling. |
| Q2 | Can Dash read private preferences on the server? | Start with client-side resolution. Server-side search would require an explicit trust choice. |
| Q3 | What can an agent save automatically? | Permit pending proposals within delegated scope. Require explicit evidence for accepted records. |
| Q4 | What happens when team access cannot be refreshed? | Bound offline use by expiry, accepting reduced offline functionality. |
| Q5 | Where does the stable standard live? | Pilot here, then review promotion to ragbaz-common after two consumers interoperate. |

Open for review. No decision or other participant's position is implied.
