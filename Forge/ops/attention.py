"""One bounded document saying what needs a person, and why.

The contract is Rebekah's attention inbox (`ragbaz.fleet.attention/1`, see
`rebekah/docs/HUMAN-INTERFACE-PLAN.md` §5.3). Dash and the shared operator
views render it; this module is the offline producer.

Checks are independent observations. A check that could not run is
`unavailable`, and an unavailable check never yields an all-clear. Recorded
credentials hold metadata only (owner, purpose, expiry, rotation and a
reference); values live in OpenBao's KV and are never read here.
"""
import json
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
import urllib.error
import urllib.request

from common import STATE, FLEET, now, atomic_json

SCHEMA = "ragbaz.fleet.attention/1"
SITES = STATE / "attention-sites.json"
CREDENTIALS = STATE / "credentials.json"
SEEN = STATE / "attention.json"
MAX_ITEMS = 200
DEFAULT_SITES = [
    {"id": "www", "url": "https://www.ragbaz.cc/", "title": "The main site",
     "owner": "tabenius/www.ragbaz"},
    {"id": "dash", "url": "https://dash.ragbaz.cc/", "title": "Dash",
     "owner": "RAGBAZ/ragbaz-dash"},
    {"id": "rebekah", "url": "https://rebekah.ragbaz.cc/", "title": "Rebekah",
     "owner": "tabenius/rebekah"},
    {"id": "face", "url": "https://face.ragbaz.cc/", "title": "The face viewer",
     "owner": "tabenius/face-expressions-emotion-modeling"},
    {"id": "doc", "url": "https://doc.ragbaz.cc/", "title": "The documentation site",
     "owner": "tabenius/doc.ragbaz"},
]
SECRET_KEYS = {"secret", "value", "token", "password", "key", "credential", "apikey", "api_key"}


def _iso(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        at = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return (at if at.tzinfo else at.replace(tzinfo=timezone.utc)).astimezone(timezone.utc).isoformat()


def _text(value, limit):
    return value.strip()[:limit] if isinstance(value, str) and value.strip() else None


def _read(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return default


def item(severity, kind, title, *, why=None, consequence=None, action=None,
         source=None, owner=None, observed_at=None, change_set=None, ident=None):
    """Build one bounded item. Unknown severities are refused."""
    if severity not in ("action-required", "degraded", "info"):
        raise ValueError("severity must be action-required, degraded or info")
    if not _text(title, 200):
        raise ValueError("item needs a title")
    return {
        "id": _text(ident, 80) or f"{kind}:{_text(title, 60).lower().replace(' ', '-')}",
        "severity": severity,
        "kind": _text(kind, 48) or "other",
        "title": _text(title, 200),
        "why": _text(why, 400),
        "consequence": _text(consequence, 400),
        "action": _text(action, 300),
        "source": _text(source, 512),
        "owner": _text(owner, 160),
        "observed_at": _iso(observed_at) or now(),
        "first_seen": None,
        "change_set": _text(change_set, 160),
    }


def sites():
    configured = _read(SITES, None)
    if isinstance(configured, list):
        return [s for s in configured if isinstance(s, dict) and _text(s.get("id"), 32) and _text(s.get("url"), 512)]
    return DEFAULT_SITES


def probe(url, timeout=8, opener=None):
    """One public GET. Returns (ok, reason). Never follows to a private host."""
    request = urllib.request.Request(url, headers={"user-agent": "ragbaz-forge-attention/1"})
    open_ = opener or urllib.request.urlopen
    try:
        with open_(request, timeout=timeout) as response:
            code = getattr(response, "status", None) or response.getcode()
    except urllib.error.HTTPError as e:
        return False, f"HTTP {e.code}"
    except Exception as e:  # unreachable, DNS, TLS, timeout: all the same to a visitor
        return False, type(e).__name__.lower().replace("error", "") or "unreachable"
    return (200 <= code < 400), f"HTTP {code}"


def site_items(probe_impl=probe):
    items, checked, failures = [], 0, []
    for site in sites()[:12]:
        ok, reason = probe_impl(site["url"])
        checked += 1
        if ok:
            continue
        title = f'{site.get("title") or site["id"]} did not answer ({reason})'
        items.append(item(
            "action-required", "site-unavailable", title, ident=f'site-{site["id"]}',
            why="A public check of this site did not receive a successful response.",
            consequence="Visitors see an error page until the server or route is restored.",
            action="Open the source link, check whether the origin host is reachable, then restore it or publish the content elsewhere.",
            source=site["url"], owner=site.get("owner")))
    source = {"id": "sites", "availability": "available" if checked else "unavailable",
              "checked": checked, "reason": failures[0] if failures else None}
    return items, source


def credential_records():
    records = _read(CREDENTIALS, [])
    return [r for r in records if isinstance(r, dict) and _text(r.get("id"), 80)]


def credential_items(records=None, at=None):
    """Expiry and rotation warnings from metadata alone."""
    at = at or datetime.now(timezone.utc)
    items, checked = [], 0
    for record in credential_records() if records is None else records:
        checked += 1
        name = record.get("name") or record["id"]
        owner = record.get("owner")
        source = record.get("location") or record.get("source")
        if record.get("revoked_at"):
            items.append(item(
                "action-required", "credential-revoked",
                f"{name} is recorded as revoked",
                ident=f"credential-{record['id']}", owner=owner, source=source,
                why=f'Revoked {_iso(record["revoked_at"])}.',
                consequence="Anything still using it fails, and any use after this point is unexplained.",
                action="Remove it from every consumer, then rotate the replacement and record that instead."))
            continue
        expires = _iso(record.get("expires_at"))
        if not expires:
            items.append(item(
                "degraded", "credential-unquantified", f"{name} has no recorded expiry",
                ident=f"credential-{record['id']}", owner=owner, source=source,
                why="A credential without an expiry cannot be scheduled for rotation.",
                consequence="It will be discovered by an outage instead of by the inbox.",
                action="Look up the real expiry in the issuing service and record it with `forge credentials record`."))
            continue
        end = datetime.fromisoformat(expires)
        days = (end - at).total_seconds() / 86400
        warn = float(record.get("warn_days") or 14)
        if days < 0:
            items.append(item(
                "action-required", "credential-expired", f"{name} expired {abs(days):.0f} days ago",
                ident=f"credential-{record['id']}", owner=owner, source=source,
                why=f"Recorded expiry {expires} has passed.",
                consequence="Dependent deploys and checks fail, and a stale secret may be locked out at the issuer.",
                action=f"Rotate it, update the consumer, then record the new expiry (was {expires[:10]})."))
        elif days <= warn:
            items.append(item(
                "degraded", "credential-expiring", f"{name} expires in {days:.0f} days",
                ident=f"credential-{record['id']}", owner=owner, source=source,
                why=f"Recorded expiry {expires} is within the {warn:.0f}-day warning window.",
                consequence="Work that depends on it stops at expiry; rotation late in the window is rushed.",
                action=f"Rotate with the issuer and update the record before {expires[:10]}."))
        elif record.get("rotation_days"):
            due = end - timedelta(days=float(record["rotation_days"]))
            if at >= due:
                items.append(item(
                    "info", "credential-rotation-due",
                    f"{name} is due for scheduled rotation",
                    ident=f"credential-{record['id']}", owner=owner, source=source,
                    why=f"Rotation interval of {record['rotation_days']} days has elapsed; it is still valid until {expires[:10]}.",
                    consequence="Rotating now is routine; waiting until the expiry window makes it urgent.",
                    action="Rotate at the next convenient point and record the new expiry."))
    source = {"id": "credentials", "availability": "available", "checked": checked, "reason": None}
    return items, source


def service_items(runtime=None):
    """Containers the forge declares but that are not running."""
    records = runtime.get("value") if isinstance(runtime, dict) else runtime
    if records is None:
        return [], {"id": "services", "availability": "unavailable", "checked": 0,
                    "reason": "runtime_unreadable"}
    items = []
    for container in records:
        state = str(container.get("state") or "").lower()
        detail = container.get("status") or state or "not running"
        code = None
        if "exited" in detail.lower():
            digits = "".join(ch for ch in detail.split("Exited")[-1].split(")")[0] if ch.isdigit())
            code = int(digits) if digits else None
        if state in ("running", "restarting"):
            continue
        if state == "exited" and code == 0:
            continue  # a one-shot registration container that finished its job
        name = container.get("service") or container.get("name") or "a forge service"
        failed = state == "exited" and code not in (None, 0)
        items.append(item(
            "action-required" if failed else "degraded", "service-down",
            f"{name} is {state or 'not running'}" + (f" (exit {code})" if failed else ""),
            ident=f"service-{str(name).replace(' ', '-')}",
            why=f"Container observation: {detail}.",
            consequence="Local CI, mirrors or dependency caches it provides are unavailable.",
            action="Read its last log lines, fix the cause, then start it and confirm health.",
            source=f"forge status · {name}"))
    return items, {"id": "services", "availability": "available",
                   "checked": len(records), "reason": None}


def stamp(items, previous):
    """Attach first_seen from the last run, and count what is genuinely new."""
    seen = {entry.get("id"): entry for entry in (previous or {}).get("seen", []) if isinstance(entry, dict)}
    at = now()
    fresh = 0
    for entry in items:
        prior = seen.get(entry["id"])
        if prior:
            entry["first_seen"] = _iso(prior.get("first_seen")) or at
        else:
            entry["first_seen"] = at
            fresh += 1
    state = {"schema": SCHEMA, "observed_at": at,
             "seen": [{"id": e["id"], "first_seen": e["first_seen"]} for e in items]}
    return fresh, state


def build(probe_impl=probe, runtime=None, records=None, previous=None, include_sites=True):
    observed_at = now()
    items, sources = [], []
    if include_sites:
        site_list, site_source = site_items(probe_impl)
    else:
        site_list = []
        site_source = {"id": "sites", "availability": "unavailable", "checked": 0, "reason": "skipped"}
    items += site_list
    sources.append(site_source)
    cred_list, cred_source = credential_items(records)
    items += cred_list
    sources.append(cred_source)
    try:
        import metrics
        runtime = runtime if runtime is not None else metrics.containers()
        svc_list, svc_source = service_items(runtime)
    except Exception:
        svc_list, svc_source = [], {"id": "services", "availability": "unavailable",
                                    "checked": 0, "reason": "runtime_unreadable"}
    items += svc_list
    sources.append(svc_source)
    items = items[:MAX_ITEMS]
    complete = bool(sources) and all(s["availability"] == "available" for s in sources)
    fresh, state = stamp(items, previous if previous is not None else _read(SEEN, {}))
    return {"schema": SCHEMA, "observed_at": observed_at, "complete": complete,
            "items": items, "sources": sources,
            "new_since_last_visit": fresh}, state


def check(probe_impl=probe, runtime=None, records=None, persist=True, include_sites=True):
    previous = _read(SEEN, {})
    document, state = build(probe_impl=probe_impl, runtime=runtime, records=records,
                            previous=previous, include_sites=include_sites)
    if persist:
        atomic_json(SEEN, state)
    return document


def record_credential(entry):
    """Add or replace credential *metadata*. Values are refused outright."""
    if not isinstance(entry, dict):
        raise ValueError("credential must be an object")
    bad = SECRET_KEYS & {str(k).lower() for k in entry}
    if bad:
        raise ValueError(f"this records metadata only; refuse to store {sorted(bad)}")
    ident = _text(entry.get("id"), 80)
    if not ident:
        raise ValueError("credential needs an id")
    if not _text(entry.get("owner"), 160):
        raise ValueError("credential needs an owner")
    if not _text(entry.get("purpose"), 300):
        raise ValueError("credential needs a purpose")
    record = {"id": ident, "name": _text(entry.get("name"), 120) or ident,
              "owner": _text(entry.get("owner"), 160), "purpose": _text(entry.get("purpose"), 300),
              "location": _text(entry.get("location"), 300),
              "expires_at": _iso(entry.get("expires_at")),
              "rotation_days": int(entry["rotation_days"]) if entry.get("rotation_days") else None,
              "warn_days": int(entry["warn_days"]) if entry.get("warn_days") else 14,
              "revoked_at": _iso(entry.get("revoked_at")),
              "recorded_at": now()}
    records = [r for r in credential_records() if r.get("id") != ident] + [record]
    atomic_json(CREDENTIALS, sorted(records, key=lambda r: r["id"]))
    return record


def revoke_credential(ident, at=None):
    records = credential_records()
    for record in records:
        if record.get("id") == ident:
            record["revoked_at"] = _iso(at) or now()
            atomic_json(CREDENTIALS, records)
            return record
    raise ValueError(f"no recorded credential {ident!r}")
