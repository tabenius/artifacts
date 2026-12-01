# Blob recipe v1 — observed entry

Status: observed owner format; **not fully qualified across runtimes**.
Source revision and file hashes: [evidence record](../evidence/rebsync-38ed375.md).

## Identifiers and representation

- Owner: `tabenius/rebsync`, `crates/rebsync-core/src/blob.rs`.
- JSON Schema `$id`: `urn:ragbaz:rbq:blob-recipe:v1`.
- Instance `schema`: `rbq.blob-recipe.v1`.
- Fields: `schema`, `domain`, `sha256`, `size`, `chunk_bytes`, `chunks`.
- Unknown fields are rejected; chunks use [CAS chunk references](cas-chunk.v1.md).

JSON represents the model; it is **not the identity encoding**.
Serde deserialization alone is insufficient: `BlobRecipe::from_json` also
enforces encoded byte limits and calls `validate`.

## Bounds and semantic checks

- Encoded input to `from_json`: at most 67108864 bytes.
- Chunk count: at most 262144.
- Fixed chunk size: 1..67108864 bytes.
- Schema maximum whole size: 17592186044416 bytes (2^44).
  Rust's count/chunk-size consistency constraints imply that bound.
- Domain/digest syntax follows chunk-reference rules, including empty blobs.
- Number of chunks must equal `ceil(size / chunk_bytes)`.
- Every chunk is in the recipe domain and has the expected fixed size, except
  the final remainder; the remaining byte count must reach zero.
- For an empty blob, the digest must be SHA-256 of empty input.

JSON Schema does **not** express all those relationships. An observed
counterexample changes the existing `hello` fixture's whole size from 5 to 6
without changing its sole size-5 chunk. Schema validation passes; Rust's
`validate` rejects the incorrect chunk count.

## Identity

`BlobRecipe::recipe_id` validates, then hashes this concatenation with SHA-256:

```text
ASCII("rbq.blob-recipe.v1") || 0x00 || ASCII("fixed-v1") || 0x00
|| ASCII(domain) || ASCII(whole_sha256)
|| be_u64(size) || be_u64(chunk_bytes) || be_u64(chunk_count)
|| [ ASCII(chunk.sha256) || be_u64(chunk.size) ] for each chunk in order
```

Hex text is ASCII, not decoded digest bytes. Counts/lengths are unsigned
big-endian 64-bit integers. Chunk-domain repetition is omitted only because
validation requires every chunk domain to match the recipe domain.
Reordering chunks changes the preimage; reordering JSON object keys does not.

For the owner's single-chunk `hello` vector:

```text
recipe_id: a8e1ed896881f0ec8155249f1e0f397a0fd93a8f862cb9391a38ac84f95bf82f
preimage length: 220 bytes
```

Recipe ID differs from whole-blob digest. Rechunking may change the former
without changing the latter. No canonical JSON requirement or new binary
envelope is introduced by this entry.

## Publication and migration

`RecipeStore` binds the selected domain and exact recipe ID; published recipes
are verified against CAS chunks and winning stored bytes are reloaded.
Loading a valid recipe alone is not proof every chunk is available.

Unknown schema versions are refused by the current semantic validator.
Any future codec or migration must preserve the specified identity or declare
a new model and explicit identity change. No migration algorithm is registered.

## Qualification gaps

- Retain cross-language negative vectors, not only the positive fixture.
- Record numeric parsing policy across JSON implementations and test overflow.
- Test duplicate fields and all entry points; do not assume every caller invokes
  `from_json` instead of bare Serde decoding.
- Qualify bounded decoding and memory budgets on actual target runtimes.
