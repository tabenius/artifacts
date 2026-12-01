# Owner refusal crosswalk — comparison, not a wire rewrite

Source revisions and verification scope:
[registry reconciliation](../model-registry/reconciliation.md).
The taxonomy vocabulary is proposed; existing owner variants remain canonical.
Preserve original code, operation and disposition when adding any adapter view.

## unit-core host ABI

| `ragbaz:host/types.host-error` | Proposed comparison | Important distinction |
|---|---|---|
| `unavailable(string)` | `unsupported-capability` when capability absent | Not simply a transient outage; do not retry an absent capability forever |
| `denied(string)` | `policy-denied` / `permission-denied`, per context | No authority escalation or weaker fallback |
| `disconnected(string)` | `unavailable` at transport level | Backend unreachable now; retry safety still depends on operation |
| `invalid(string)` | `invalid-input` | Malformed key/range/URL/size; do not automatically retry unchanged |
| `failed(string)` | `backend-failure`, preserving uncertainty | Does not establish whether a mutation committed |

Object-store absence is `none` or `false`, **not** a host-error. Check the
specific operation result before mapping absence to a reason.
There is no `uncertain` case in this host-error ABI; an adapter cannot add one
to `ragbaz:host@0.1.0` without version/compatibility work. It may retain that
disposition in separate host-owned evidence without fabricating a definite result.

The synchronous JS provider reports asynchronous fetch/R2/KV unavailable;
do not mask that as “empty result” or substitute async operations into sync WIT.

## unit-core inbox draft

WIT variants are `invalid`, `conflict`, `unknown-event`, `unavailable`, `denied`,
`exhausted`, `failed`, `uncertain`. These align with much of the proposed
taxonomy but `unknown-event` is operation-specific and should stay explicit.
The portable Rust trait uses an associated error type; it does not itself
guarantee those WIT variants or universal transaction durability.

**WIT parser blocker remains:** the owner file's `record` method is unescaped.
This crosswalk is an inspection of the draft, not proof it builds.
An idempotent `receive=false` or `record=false` is not a refusal when it means
the semantically identical item/state was already retained.
Acknowledgement is not approval, deletion or a signed receipt.

## common gift verification

Keep the owner's reason codes exactly (table order is not executable precedence):

| Owner reason | Comparison / limits |
|---|---|
| `malformed` | Invalid envelope; no need to reveal private resource existence |
| `unsupported_format` | Unknown signature profile, not automatic downgrade |
| `invalid_key` | Invalid encoding/point; not missing transport authentication |
| `not_yet_valid` | Temporal context refusal, not necessarily clock authenticity |
| `expired` | Lifetime refusal; not proof of revocation or deletion |
| `not_a_recipient` | Recipient-context refusal; caller may omit that context under its explicit policy |
| `bad_signature` | Signature failure; retain strict crypto checks |

Do not collapse these into HTTP statuses or the broader taxonomy before
recording the owner outcome. Gift schema validity, crypto validity, owner-issued
key binding and permission to act are independent checks.

`verifyGift` interleaves malformed, format and key checks. Unknown signature
format wins over later checks of empty recipients/invalid dates in the tested
mixed-invalid input. The owner documentation's linear list must not be used
to invent a stronger malformed-first rule.

## Facts and collection capabilities

`Fact::Unknown`, `Unsupported`, `Denied` and collection capability `null` are
data states, not operation errors. A projection to null may lose the reason.
Never turn unknown into false or treat denied facts as permission to probe
through another channel.

## Remaining gaps

- Define context-specific adapters without changing existing wire enums.
- Preserve `uncertain` disposition when the narrow owner ABI cannot encode it.
- Test refusal ordering, sanitized diagnostics and idempotent non-error returns.
- Do not infer machine-readable error codes from common source-exchange's
  generic thrown diagnostic string.
