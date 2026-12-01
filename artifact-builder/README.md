# Browser artifact builder alpha

The VFS uses RBQ's domain-scoped CAS and fixed-v1 recipe identity, including
the original canonical preimage and upstream vectors. It stores verified
immutable chunks in memory; no persistent store, encryption, durability,
signature, receipt-chain append or authority is implied. A new VFS has a
fresh domain. Logical paths are portable ASCII, case-fold collision checked.
ZIP uses the installed zip.js library, CRC checking, bounded stream output
and a restrictive regular-file profile. These are host quotas, not
universal contract constraints. Never execute uploaded code in the builder.

Vendor copies are pinned to merged RebSync 34fcd146. Transfer, raw placement
and receipt schemas are included for interoperability, not claims that the
browser implements durable placement or authenticated transfer.
