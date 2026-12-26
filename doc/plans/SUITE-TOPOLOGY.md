# SUITE-TOPOLOGY.md

**Status: draft, pending review.** How the suite is laid out once one machine
can run several instances of different types. Short on purpose.

Related: `DASH-UX.md` (the shell), `INTEGRATION-DASH-REBSYNC-REBEKAH.md` (board).

## The model — 3 independent axes

- **Host** — a machine. Yours today; a cloud container later.
- **Instance** — a running unit on a host, with its own id and lifecycle.
- **Type** — what it is: `rebekah`, `detcordon`, `wp-gatekeeper`
  (already in Dash's `shared/services.js`). Each type has its own view
  schemas, capabilities and command vocabulary.

One host can carry a Rebekah **and** a DetCordon **and** a Gatekeeper.

```mermaid
flowchart LR
  subgraph HOST["Host — your machine today, cloud container later"]
    direction TB
    SUP["Host supervisor<br/>1 sealed credential · 1 outbound channel"]
    REB["Rebekah<br/>microVM"]
    DET["DetCordon<br/>microVM · observe-only"]
    GK["Gatekeeper<br/>microVM"]
    SUP --> REB
    SUP --> DET
    SUP --> GK
  end
  DASH["Dash — cloud Worker<br/>project views · queue decisions · audit"]
  SUP == "push views / pull commands<br/>outbound only — Dash never dials in" ==> DASH
```

## The one real choice: **one host supervisor per machine** (recommended)

A thin per-host supervisor multiplexes every instance on the machine over
**one** sealed credential and **one** outbound channel — instead of one
gateway connector per instance (today's shape).

- Matches the DetCordon posture: a minimal host control plane, each instance a
  microVM below it, projecting signed/abstracted evidence upward — never the
  k+1 tracer's raw reads, never covert-channel internals.
- Local → cloud becomes a deployment detail: the channel is outbound either way.
- Cost: the supervisor is a new (small) component in Rebekah/RebSync land.

## Stays fixed (don't weaken)

Outbound-only (Dash never dials in) · through-the-instance decisions · sealed
tokens · **DetCordon observe-only** (no control commands) · UTC · everything
audited. Generalize *around* these.

## Local-first — the host works offline

The host supervisor is the **local authority**: it already holds every
instance's projections. So the local console (same chrome) reads from the
supervisor **directly** and runs with no cloud dependency. Cloud Dash is an
aggregator / remote lens — cross-host roll-up and access from elsewhere —
never a prerequisite for operating the machine in front of you.

- Machine offline from cloud → lose cross-host roll-up + remote access only;
  that host's full control-room still works locally.
- HITL decisions go through the instance (invariant 18), with no cloud hop locally.

```mermaid
flowchart LR
  OP["Operator at the machine"] --> LC["Local console<br/>same chrome · served by the supervisor"]
  LC --> SUP["Host supervisor<br/>(local authority)"]
  SUP -. "optional, when online" .-> DASH["Cloud Dash<br/>aggregator / remote lens"]
```

## Storage + sync: RBQ / RebSync substrate

Online-only Pieces features (comments/threads, share & NDA state, review
signals, presence — "messages coming and going") move onto the substrate so
they work locally too:

- **RBQ = local store of record.** Content-addressed repo per account/instance;
  Pieces content already lives here (template instances today). Offline by
  construction.
- **RebSync = sync substrate.** Replicates RBQ between replicas — local↔local on
  a host, local↔cloud when reachable. Transport, not a dependency.
- **Pub/sub = a thin log/topic layer on RebSync.** Collaboration becomes
  append-only event streams keyed per piece/room, not cloud API calls. Writers
  append locally; subscribers tail; RebSync reconciles across replicas and
  relays via cloud when online. No central broker — cloud is just another relay.
- **Ordering/conflict** rides on RBQ's hash-chained entries (causal order, same
  shape as the Ephor chain), with CRDT / last-writer per mutable field.

## One design system, two surfaces

```mermaid
flowchart TB
  subgraph MODEL["Model: 3 independent axes"]
    direction LR
    H["Host<br/>(machine)"] --> I["Instance<br/>(running unit)"] --> TY["Type<br/>rebekah / detcordon / gatekeeper<br/>→ its own schemas, capabilities, commands"]
  end
  subgraph UI["One design system, two surfaces"]
    direction LR
    CH["Shared control-room chrome<br/>rail · panes · tokens · aspects"]
    CH --> RC["Rebekah local console<br/>its own host + instances"]
    CH --> DA["Dash<br/>+ host→instance→type picker<br/>+ cross-host / cross-type roll-up"]
  end
```

The shell chrome is a shared design system. A Rebekah's local console wears it;
Dash differs only in what it uniquely owns — the **host → instance → type**
picker and the cross-host / cross-type roll-up.

## Migration (Dash side, later, slice by slice)

1. Model host/instance/type (today's "instance" = a `rebekah` instance on an
   implicit host).
2. Per-type view schemas (`detcordon.*.v1`, `gatekeeper.*.v1`) + validators,
   dispatched by schema. A type's aspects appear **only** when it emits real
   data — never invented.
3. Host supervisor contract (RebSync/Rebekah): fan-in of instance projections
   over one credential.

## Decisions

- **D1 (2026-12-26, @tabenius):** one thin host supervisor per machine,
  multiplexing every instance on it. Resolves Q1. Q2 (credential model) leans
  one-per-host as a consequence, pending confirmation.
- **D2 (2026-12-26, @tabenius):** local-first. The local console (same chrome)
  reads from the host supervisor directly and must fully operate a host while
  it is offline from the cloud. Cloud Dash is an aggregator / remote lens, never
  a dependency for local operation.
- **D3 (2026-12-26, @tabenius):** RBQ / RebSync is the underlying storage and
  synchronization substrate. Online-only Pieces features (incl. messaging /
  pub-sub) re-express as RBQ documents + RebSync-replicated event logs, so they
  work locally and sync when online.

## Open questions

- **Q2** Credential model: one sealed credential per host (implied by D1), or still per instance?
- **Q3** Gatekeeper commands: which (if any) control actions, vs observe-only like DetCordon?
