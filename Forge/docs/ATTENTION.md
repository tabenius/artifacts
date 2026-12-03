# Attention inbox and credential metadata

`forge attention` writes the fleet attention document
(`ragbaz.fleet.attention/1`) that Dash Home and the shared operator views
render. The contract and rendering rules are described in
`rebekah/docs/HUMAN-INTERFACE-PLAN.md` §5.3 and
`ragbaz-dash/docs/ATTENTION-INBOX.md`; this page covers the producer.

```sh
forge attention                 # probe sites, credentials and local services
forge attention --no-sites      # skip network probes; sites stay "unavailable"
forge attention --json          # the exact wire document
forge attention --output ~/.local/state/ragbaz-forge/attention-feed.json
```

The document is persisted in `~/.local/state/ragbaz-forge/attention.json` so
`first_seen` and `new_since_last_visit` survive between runs. Deleting that file
only resets those two fields.

## What is checked

| Check | Source | Severity |
|---|---|---|
| `sites` | public `GET` of each configured URL (`attention-sites.json`, else the five fleet sites) | action required when it does not answer |
| `credentials` | recorded metadata only | action required for expired/revoked, degraded inside the warning window or with no expiry |
| `services` | `metrics.containers()` from the local Docker socket | degraded when not running, action required on a non-zero exit |

A check that cannot run is reported as `unavailable` with a reason, and the
document is `complete: false`. The reader refuses to show an all-clear for an
incomplete document, so a broken probe fails loudly instead of hiding an outage.

Site configuration (optional):

```json
[{"id": "face", "url": "https://face.ragbaz.cc/", "title": "The face viewer",
  "owner": "tabenius/face-expressions-emotion-modeling"}]
```

Only `http(s)` URLs are probed. The probe reports the status a visitor sees; it
does not scan origins, resolve private names or record uptime history.

## Credential metadata

The registry stores **no secret values**. A value, token, password or key field
is refused, and the file is written `0600`. Values belong to the issuer or to
OpenBao's KV; the record keeps where it lives, who owns it and when it must be
rotated.

```sh
forge credentials record --id cloudflare-api --name "Cloudflare API token" \
  --owner fleet --purpose "Workers deploy for face.ragbaz.cc" \
  --location openbao:secret/data/cloudflare --expires 2027-03-01 \
  --rotation-days 90 --warn-days 14
forge credentials list
forge credentials revoke cloudflare-api
```

Rules that keep the bookkeeping small:

- `--expires` is the date the issuer enforces. Without one the credential is
  reported as `credential-unquantified` (degraded) rather than being trusted.
- Warnings start `--warn-days` before expiry (default 14) and are degraded, not
  action required; only an expired or revoked credential is action required.
- `--rotation-days` adds an informational reminder once the interval has
  elapsed, while the credential is still valid.
- Revoking keeps the record and its history; record the replacement under a new
  id rather than reusing one.

Nothing here contacts OpenBao. An adapter that reads expiry metadata from
`secret/metadata/*` can fill the same records later; until it exists the
registry is what an operator maintains.
