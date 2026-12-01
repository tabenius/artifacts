#!/usr/bin/env python3
"""Store a CI job's outputs in S3-compatible storage (RustFS) and write a
ragbaz.ci.outputs/1 manifest next to them. Standard library only (SigV4).

  ci_outputs.py DIRECTORY        # inside a job; skips cleanly when unconfigured

Environment: RAGBAZ_S3_ENDPOINT, RAGBAZ_S3_ACCESS_KEY_ID,
RAGBAZ_S3_SECRET_ACCESS_KEY, RAGBAZ_CI_OUTPUTS_BUCKET (default ci-outputs),
RAGBAZ_FORGE_ID (default fleet-forge) and the GitHub-compatible variables
GITHUB_REPOSITORY, GITHUB_RUN_ID, GITHUB_SHA, GITHUB_WORKFLOW_REF or
GITHUB_WORKFLOW, GITHUB_JOB. Every object's ETag is checked against its MD5
after upload; the manifest is uploaded last, so its presence means complete.
"""
import hashlib
import hmac
import json
import mimetypes
import os
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

REGION = "us-east-1"


def sign(key, msg):
    return hmac.new(key, msg.encode(), hashlib.sha256).digest()


def put(endpoint, access, secret, bucket, key, body, content_type):
    url = urllib.parse.urlsplit(endpoint)
    path = "/" + bucket + "/" + urllib.parse.quote(key, safe="/-_.~")
    stamp = datetime.now(timezone.utc)
    amz_date, day = stamp.strftime("%Y%m%dT%H%M%SZ"), stamp.strftime("%Y%m%d")
    payload = hashlib.sha256(body).hexdigest()
    headers = {"host": url.netloc, "x-amz-content-sha256": payload, "x-amz-date": amz_date, "content-type": content_type}
    signed = ";".join(sorted(headers))
    canonical = "\n".join(["PUT", path, "", *(f"{k}:{headers[k]}" for k in sorted(headers)), "", signed, payload])
    scope = f"{day}/{REGION}/s3/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canonical.encode()).hexdigest()])
    k = sign(sign(sign(sign(("AWS4" + secret).encode(), day), REGION), "s3"), "aws4_request")
    signature = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    headers["authorization"] = f"AWS4-HMAC-SHA256 Credential={access}/{scope}, SignedHeaders={signed}, Signature={signature}"
    request = urllib.request.Request(f"{url.scheme}://{url.netloc}{path}", data=body, method="PUT",
                                     headers={k: v for k, v in headers.items() if k != "host"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(request, timeout=300) as response:
        etag = response.headers.get("ETag", "").strip('"')
    if etag and etag != hashlib.md5(body).hexdigest():
        raise SystemExit(f"ci_outputs: {key}: storage ETag {etag} does not match the uploaded bytes")


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1]).resolve()
    env = os.environ
    endpoint = env.get("RAGBAZ_S3_ENDPOINT")
    if not endpoint:
        print("ci_outputs: RAGBAZ_S3_ENDPOINT unset; outputs stay with the forge")
        return
    if not root.is_dir():
        sys.exit(f"ci_outputs: {root} is not a directory")
    access, secret = env["RAGBAZ_S3_ACCESS_KEY_ID"], env["RAGBAZ_S3_SECRET_ACCESS_KEY"]
    bucket = env.get("RAGBAZ_CI_OUTPUTS_BUCKET", "ci-outputs")
    owner, _, name = env["GITHUB_REPOSITORY"].partition("/")
    run_id, job = env["GITHUB_RUN_ID"], env.get("GITHUB_JOB", "job")
    forge = env.get("RAGBAZ_FORGE_ID", "fleet-forge")
    workflow = (env.get("GITHUB_WORKFLOW_REF", "").split("@")[0].rsplit("/", 1)[-1]) or env.get("GITHUB_WORKFLOW", "workflow")
    prefix = f"{forge}/{owner}/{name}/{run_id}/{job}/"
    objects = []
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.is_symlink()):
        key = path.relative_to(root).as_posix()
        if key == "outputs.json":
            continue
        body = path.read_bytes()
        media = mimetypes.guess_type(key)[0] or "application/octet-stream"
        put(endpoint, access, secret, bucket, prefix + key, body, media)
        objects.append({"key": key, "sha256": hashlib.sha256(body).hexdigest(), "size": len(body), "media_type": media})
    manifest = {"schema": "ragbaz.ci.outputs/1", "repository": {"forge": forge, "owner": owner, "name": name},
                "run_id": run_id, "job": job, "commit": env["GITHUB_SHA"], "workflow": workflow,
                "bucket": bucket, "prefix": prefix, "objects": objects,
                "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    for kind, names in (("provenance", ("provenance.slsa.json",)), ("sbom", ("source.cdx.json", "builder.cdx.json"))):
        found = next((o["key"] for o in objects if o["key"].rsplit("/", 1)[-1] in names), None)
        if found:
            manifest[kind] = found
    body = (json.dumps(manifest, indent=2) + "\n").encode()
    put(endpoint, access, secret, bucket, prefix + "outputs.json", body, "application/json")
    print(f"ci_outputs: stored {len(objects)} objects; manifest s3://{bucket}/{prefix}outputs.json")


if __name__ == "__main__":
    main()
