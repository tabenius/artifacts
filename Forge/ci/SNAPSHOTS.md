# CI observation snapshots

On the trusted Forge host, create a private targets JSON file:

```json
[{"repository":"tabenius/artifacts","workflow":"forge.yml","commit":"<full reviewed Git commit>"}]
```

Replace the placeholder with a real 40- or 64-character lowercase commit ID.
Then create a dedicated private directory and run:

```sh
umask 077
mkdir -p "$HOME/fleet-ci-snapshot"
python3 Forge/ci/ci_snapshot.py targets.json "$HOME/fleet-ci-snapshot/ci-snapshot.json"
```

The existing endpoint configuration and host credential references are used;
the report contains no credentials, URLs, logs or storage paths. Each pair
records exact requested identity and actual provider observation separately.
Collection is read-only, with at most 16 targets. A host-owned timer may run
this command periodically; no timer is installed automatically. Failed
collection leaves the last atomic report, which consumers mark stale.
An unavailable endpoint is not a failed build. Configure a dedicated reader
group or ACL for the gateway (the file is created mode 0600; use a trusted
same-UID reader or a reviewed host-side permission handoff after replacement).
Do not mount the checkout, token files, or entire home directory.

Akka's `akka doctor` now emits `ragbaz.akka.doctor/1` with tool inventory,
mount checks and reported builder image identity. A successful doctor
invocation does not establish that a runner is registered, idle or online.
