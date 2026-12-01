# First registry evidence tranche

Date: 2026-12-01. Documentation-only observations from immutable source:

```text
repository: https://github.com/tabenius/rebsync
revision: 38ed3757a126b7a5562c79b05b6fd96961c869c8
```

Use the full revision in source retrieval, not moving `main`.
The table hashes **exact owner file bytes**, not parsed/reformatted JSON.
Files are referenced at their owner; this artifact does not vendor them.

## Exact source-file SHA-256

All paths are relative to the revision above.

| Path | SHA-256 |
|---|---|
| `contracts/cas-chunk.v1.schema.json` | `6dfe53afa0cb1a488d7f3dfb37617c0030f1382d254699ac9f2171af6d1de66c` |
| `contracts/cas-chunk.v1.vectors.json` | `683941240c4a89ecd1bf4137bcbb3b8bf8d6809f875d0bff6d61578439bebe32` |
| `contracts/blob-recipe.v1.schema.json` | `7dfea60c82631205ca2ec45ae9f48fd54e9fde36b947c998b8c2e7796864e464` |
| `contracts/blob-recipe.v1.vectors.json` | `615af324cf64eab44c040a4c0736c3ae91e87017993ccbfd20c6014d5afe1ec6` |
| `contracts/substrate-receipt.v1.schema.json` | `c0a90e9ccf2bde44d15b57623230d15a8f4099811a9860f01e1d64cbeb3e21aa` |
| `contracts/receipt-checkpoint.v1.schema.json` | `4b037e9fc8aee7cc16c53ff29aa7f5702349efd862acc1043c76c93990016a98` |

Retrieval pattern (example; run in an existing owner checkout):

```sh
git show 38ed3757a126b7a5562c79b05b6fd96961c869c8:contracts/cas-chunk.v1.schema.json | sha256sum
```

## Executed observations

| Check | Result | Does not establish |
|---|---|---|
| `sha256sum` on the six files above | Digests recorded above | Schema correctness or runtime qualification |
| Python stdlib SHA-256 of owner's UTF-8 `hello` chunk | Matched owner fixture | CAS read/write or storage semantics |
| Python stdlib reconstruction of recipe preimage using `struct.pack(">Q", n)` | 220 bytes; digest matched `a8e1ed896881f0ec8155249f1e0f397a0fd93a8f862cb9391a38ac84f95bf82f` | General cross-language decoder parity |
| Python `jsonschema.Draft202012Validator.check_schema` on four schemas | Passed | Semantic validation or crypto verification |
| Recipe fixture size changed 5→6, sole chunk remains size 5; chunk `$ref` resolved locally via `referencing.Registry` | JSON Schema accepted | Rust acceptance; `validate` rejects count mismatch |
| Genesis-shaped receipt with `previous` omitted | JSON Schema rejected required field | Rust missing-field behavior was not executed |
| `cargo test -p rebsync-core --locked cas::tests` | 5 passed | Browser/WASI/backend conformance |
| `cargo test -p rebsync-core --locked blob::tests` | 3 passed | Comprehensive malformed-input vectors |
| `cargo test -p rebsync-core --locked receipt::tests` | 2 passed | Independent signature/anchor implementation |

Commands ran on the existing native Linux workspace with its locked Cargo
dependencies and installed Python libraries. They were not backend/load tests.
The Python checks were one-off read-only inspections, not committed test
harnesses. Exact tool versions:

```text
rustc 1.98.1 (48a229cea 2026-09-01)
cargo 1.98.1 (797e8a9bc 2026-08-05)
Python 3.14.10
jsonschema 4.26.0
referencing 0.37.0
```

## Qualification status

Four schemas and two owner vector files have pinned digests. Two positive
content/recipe expectations were independently reproduced in Python.
No model is promoted to “qualified”: a retained reproducible cross-runtime
harness, decoder parity, broader negative vectors and backend evidence remain
outstanding.

These are inspection results, not signed attestations or claims of deployed
health. Future tranches should include immutable run logs and their digests.
