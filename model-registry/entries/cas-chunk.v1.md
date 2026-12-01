# CAS chunk reference v1 — observed entry

Status: observed owner format; **not fully qualified across runtimes**.
Source revision and file hashes: [evidence record](../evidence/rebsync-38ed375.md).

## Identifiers and representation

- Owner: `tabenius/rebsync`, `crates/rebsync-core/src/cas.rs`.
- JSON Schema `$id`: `urn:ragbaz:rbq:cas-chunk:v1`.
- The instance has **no `schema` member**; its context selects this model.
- Fields: `domain`, `sha256`, `size`; no additional fields.
- `ChunkRef` deserializes through `RawChunkRef` and `ChunkRef::new`, so domain,
  digest and size checks occur during deserialization.

## Identity and bounds

`sha256` is SHA-256 of exact original content bytes, expressed as 64 lowercase
ASCII hexadecimal characters. It is not a hash of the JSON reference, ciphertext
or a backend ETag. `domain` is 32 lowercase hexadecimal characters.
Size is an unsigned integer in 1..67108864 bytes.

Storage key:

```text
cas/v1/domains/{domain}/chunks/sha256/{first-two-digest-characters}/{sha256}
```

Changing the domain changes the storage namespace, not the content digest.
Domain selection is a trusted-caller responsibility; a domain identifier alone
is neither authorization nor encryption.

No separate reference-object ID, canonical JSON encoding or global envelope
exists in this model. JSON object key order is not content identity.
No independent reference JSON byte/depth limit is established by its schema;
callers must impose bounded input in addition to the field bounds.

## Required verification

Parsing establishes a structurally valid reference, not byte availability.
`Cas` binds references to its selected domain. Reads require range support,
exact stored size and SHA-256 verification; writes require atomic
create-if-absent and range reads, then verify the winning bytes.
Backend immutability, durability and caller authorization are separate.

The existing positive vector uses UTF-8 `hello`, size 5:

```text
domain: 0123456789abcdef0123456789abcdef
sha256: 2cf24dba5fb0a30e26e83b2ac5b9e29e1b161e5c1fa7425e73043362938b9824
```

The owner fixture and existing Rust tests were checked; Python independently
reproduced the content digest. See the evidence record for exact scope.

## Compatibility and qualification gaps

- Do not add a `schema` field under this existing schema: it is forbidden.
- Unknown-format dispatch and migrations belong outside this reference parser.
- Add independently retained negative vectors for missing/duplicate fields,
  bad hex, zero/oversized size and unexpected numeric encodings.
- Qualify JavaScript and actual browser/WASI hosts separately. Neither a Python
  digest check nor a wasm compile demonstrates storage guarantees.
