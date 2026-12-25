"""Egress attribution, delegated to Minotaur's netpath-egress adapter.

Forge deploys the egress ledger (Forge/egress: Squid ports per principal,
apt-cacher-ng, the docker.io cache); Minotaur owns the observation: uplink
samples, ledger attribution, probe cost and coverage
(ragbaz-minotaur/scripts/netpath-egress.py, doc/netpath-measurement.md).
`forge egress` keeps its commands and runs that adapter."""
import json
import os
from pathlib import Path

from common import FLEET, run

CANDIDATES = (
    os.environ.get("MINOTAUR_NETPATH_EGRESS"),
    str(Path.home() / ".local/libexec/minotaur/netpath-egress.py"),
    "/opt/minotaur/scripts/netpath-egress.py",
    str(FLEET / "ragbaz-minotaur/scripts/netpath-egress.py"),
)


def adapter():
    for candidate in CANDIDATES:
        if candidate and Path(candidate).is_file():
            return candidate
    raise RuntimeError("Minotaur's netpath-egress.py is not installed (see ragbaz-minotaur README)")


def _call(*args):
    out = run(["python3", adapter(), *args], timeout=120)
    return json.loads(out)


def sample():
    return _call("sample")


def report(hours=24, top=15):
    return _call("report", "--hours", str(hours), "--top", str(top))
