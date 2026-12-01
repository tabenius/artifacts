# Signed receipts and checkpoints v1 — observed entries

Status: observed owner formats; **not fully qualified across runtimes**.
Source revision and file hashes: [evidence record](../evidence/rebsync-38ed375.md).
Owner module: `tabenius/rebsync`, `crates/rebsync-core/src/receipt.rs`.

## Distinct models

| Model | Schema `$id` | Instance discriminator |
|---|---|---|
| Signed receipt wrapper and body | `urn:ragbaz:rbq:substrate-receipt:v1` | `body.schema = rbq.substrate-receipt.v1` |
| External checkpoint | `urn:ragbaz:rbq:receipt-checkpoint:v1` | `schema = rbq.receipt-checkpoint.v1` |

`SignedReceipt` contains `body`, `signer`, `signature`. A checkpoint contains
`schema`, `domain`, `chain`, `sequence`, `body_id`, `signer`.
All corresponding Serde structs reject unknown fields.

The checkpoint has **no separately specified canonical identity hash** in the
inspected module. `body_id` anchors the referenced receipt body, not the JSON
checkpoint as a whole. Do not invent a checkpoint preimage.

## Body identity and signatures

`ReceiptBody::id` validates and hashes:

```text
ASCII("rbq.substrate-receipt.v1") || 0x00
|| ASCII(chain) || be_u64(sequence)
|| previous_tag || [ASCII(previous) when present]
|| ASCII(subject) || ASCII(evidence)
|| event_code || be_u64(observed_ms)
```

`previous_tag` is byte 0 for absent predecessor or byte 1 for present.
Event codes: chunk verified=1, blob verified=2, snapshot readable=3,
repository checked=4, restore compared=5, checkpoint=6.

Chain is 32 lowercase hex characters; subject/evidence/predecessor are
64 lowercase hex characters. Sequence and observed milliseconds are bounded
to 0..9007199254740991. Sequence zero iff predecessor is absent.

The Ed25519 signature covers the 32 body-ID bytes. `signer` is lowercase hex
SHA-256 of the raw verifying-key bytes. Verification uses a caller-selected
trusted key and strict signature checking. The signature is 128 lowercase hex
characters. A matching signer string alone is not authentication.

Observed time is a claim, not trusted timestamp evidence. Subject/evidence
hashes do not prove that the corresponding bytes remain available.

## Checkpoint and log verification

`ReceiptLog::verify_checkpoint` checks schema/domain/chain scope, loads the
exact sequence slot, verifies its signed body, and compares its derived anchor
with the supplied checkpoint. Bare checkpoint deserialization does not perform
these checks; there is no standalone `ReceiptCheckpoint::validate` here.

`load` requires range reads and receipt object size 1..8192 bytes.
`append_after` requires atomic create-if-absent and ranges, validates predecessor
or explicit genesis, bounds encoded size, and verifies the stored winner.
The 8192-byte bound is a log I/O bound, not a byte limit enforced by bare
`serde_json::from_slice::<SignedReceipt>`.

An anchor detects missing/replaced expected entries; it does not prove newest
head, no other forks, retention of all evidence, or global durability.

## Decoder/schema parity question

The JSON Schema requires the `previous` member, with either null or a valid
digest. Rust declares `previous: Option<String>` without a custom
required-presence deserializer; normal Serde handling allows omission as None.
Thus missing and explicit-null predecessor can take different acceptance paths.

Observed: JSON Schema rejects a genesis-shaped body with `previous` omitted.
Rust acceptance is inferred from the derive/type declaration; a dedicated
Rust missing-field fixture was **not run** in this tranche.

Resolve explicitly with the owner before claiming schema/decoder parity:

1. Is explicit presence normative, or should omitted mean null?
2. Which compatibility impact follows from changing the schema or decoder?
3. Add positive/null and negative/missing fixtures at all decoding boundaries.

This artifact records the discrepancy; it does not change either format.

## Qualification gaps

Existing Rust tests cover signing, tampering, predecessor mismatch, immutable
slots and retained anchors. No standalone language-neutral signed receipt or
checkpoint vector file was retained here.

Next: retain public test-key vectors with exact body preimages, signer/signature,
successor/checkpoint expectations and negative cases; independently check them
in a second implementation. Never publish operational signing keys.
