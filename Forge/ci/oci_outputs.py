#!/usr/bin/env python3
"""Push a job's output directory as one OCI artifact to Zot.

  oci_outputs.py DIRECTORY REPOSITORY:TAG

Environment: RAGBAZ_ZOT_URL (for example http://zot:5000),
RAGBAZ_ZOT_USERNAME, RAGBAZ_ZOT_PASSWORD. When the URL is unset the command is
a clean no-op, so the same workflow step also runs on GitHub. Standard library
only. The artifact uses an empty OCI config and one descriptor per file; the
manifest is written last, so its presence means every layer was accepted.
"""
import hashlib
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

CONFIG = b"{}"
CONFIG_TYPE = "application/vnd.oci.empty.v1+json"
MANIFEST_TYPE = "application/vnd.oci.image.manifest.v1+json"
ARTIFACT_TYPE = "application/vnd.ragbaz.ci.outputs.v1+json"
LAYER_TYPE = "application/octet-stream"


def digest(data):
    return "sha256:" + hashlib.sha256(data).hexdigest()


class Registry:
    def __init__(self, base, username, password):
        self.base = base.rstrip("/")
        self.authorization = "Basic " + __import__("base64").b64encode(
            f"{username}:{password}".encode()).decode()
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def call(self, method, path, body=None, headers=None):
        request = urllib.request.Request(
            self.base + path, data=body, method=method,
            headers={"Authorization": self.authorization, **(headers or {})})
        try:
            with self.opener.open(request, timeout=300) as response:
                return response.status, response.headers, response.read()
        except urllib.error.HTTPError as error:
            detail = error.read(512).decode("utf-8", "replace").strip()
            raise SystemExit(
                f"oci_outputs: {method} {path}: HTTP {error.code}"
                + (f": {detail}" if detail else "")) from None
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            raise SystemExit(
                f"oci_outputs: {method} {path}: {type(error).__name__}") from None

    def upload(self, repository, data):
        path = "/v2/" + urllib.parse.quote(repository, safe="/") + "/blobs/uploads/"
        status, headers, _ = self.call("POST", path, b"", {"Content-Length": "0"})
        if status != 202:
            raise SystemExit(f"oci_outputs: upload start returned HTTP {status}")
        location = headers.get("Location")
        if not location:
            raise SystemExit("oci_outputs: upload start returned no Location")
        target = urllib.parse.urljoin(self.base + "/", location)
        separator = "&" if "?" in target else "?"
        target += separator + urllib.parse.urlencode({"digest": digest(data)})
        request = urllib.request.Request(
            target, data=data, method="PUT",
            headers={"Authorization": self.authorization,
                     "Content-Type": LAYER_TYPE,
                     "Content-Length": str(len(data))})
        try:
            with self.opener.open(request, timeout=300) as response:
                status = response.status
        except urllib.error.HTTPError as error:
            detail = error.read(512).decode("utf-8", "replace").strip()
            raise SystemExit(
                f"oci_outputs: blob upload: HTTP {error.code}"
                + (f": {detail}" if detail else "")) from None
        if status != 201:
            raise SystemExit(f"oci_outputs: blob upload returned HTTP {status}")
        return digest(data)

    def manifest(self, repository, reference, body):
        path = ("/v2/" + urllib.parse.quote(repository, safe="/")
                + "/manifests/" + urllib.parse.quote(reference, safe=":"))
        status, headers, _ = self.call(
            "PUT", path, body,
            {"Content-Type": MANIFEST_TYPE, "Content-Length": str(len(body))})
        if status != 201:
            raise SystemExit(f"oci_outputs: manifest write returned HTTP {status}")
        if headers.get("Docker-Content-Digest") not in (None, digest(body)):
            raise SystemExit("oci_outputs: registry reported a different manifest digest")
        return digest(body)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    repository, separator, reference = sys.argv[2].rpartition(":")
    if not separator or not repository or not reference:
        sys.exit("oci_outputs: use REPOSITORY:TAG")
    if not root.is_dir():
        sys.exit(f"oci_outputs: {root} is not a directory")
    endpoint = os.environ.get("RAGBAZ_ZOT_URL")
    if not endpoint:
        print("oci_outputs: RAGBAZ_ZOT_URL unset; no OCI artifact is written")
        return
    try:
        username = os.environ["RAGBAZ_ZOT_USERNAME"]
        password = os.environ["RAGBAZ_ZOT_PASSWORD"]
    except KeyError as missing:
        sys.exit(f"oci_outputs: {missing.args[0]} is unset")

    registry = Registry(endpoint, username, password)
    config_digest = registry.upload(repository, CONFIG)
    layers = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        body = path.read_bytes()
        layers.append({
            "mediaType": LAYER_TYPE,
            "digest": registry.upload(repository, body),
            "size": len(body),
            "annotations": {
                "org.opencontainers.image.title": path.relative_to(root).as_posix(),
            },
        })
    created = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    manifest = {
        "schemaVersion": 2,
        "mediaType": MANIFEST_TYPE,
        "artifactType": ARTIFACT_TYPE,
        "config": {"mediaType": CONFIG_TYPE, "digest": config_digest, "size": len(CONFIG)},
        "layers": layers,
        "annotations": {
            "org.opencontainers.image.created": created,
            "org.opencontainers.image.revision": os.environ.get("GITHUB_SHA", ""),
            "org.opencontainers.image.source": os.environ.get("GITHUB_SERVER_URL", ""),
            "org.opencontainers.image.title": os.environ.get("GITHUB_REPOSITORY", repository),
            "io.ragbaz.ci.run-id": os.environ.get("GITHUB_RUN_ID", ""),
            "io.ragbaz.ci.job": os.environ.get("GITHUB_JOB", ""),
        },
    }
    body = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    manifest_digest = registry.manifest(repository, reference, body)
    print(f"oci_outputs: stored {len(layers)} layers; {repository}:{reference}@{manifest_digest}")


if __name__ == "__main__":
    main()
