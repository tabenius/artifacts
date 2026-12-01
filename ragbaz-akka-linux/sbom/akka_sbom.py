#!/usr/bin/env python3
"""CycloneDX 1.6 documents for ragbaz-akka.

An OCI image contains no kernel: its processes run on the kernel of whatever
runs the container. The image SBOM therefore lists, beside the image contents
found by Syft, what the image needs from its runner: a Linux kernel (with a
minimum version and features) and an OCI runtime, both marked as provided by
the host. When the same root filesystem is booted as a VM, the kernel becomes
part of the artifact; that mode requires naming the exact kernel package and
the virtual machine monitor, and never guesses them.

  akka_sbom.py runtime  --runner container [--target T]            > runtime.cdx.json
  akka_sbom.py runtime  --runner vm --kernel-purl P --kernel-version V --vmm NAME
  akka_sbom.py assemble IMAGE.cdx.json RUNTIME.cdx.json [--image-digest sha256:...] > akka.cdx.json
"""
import argparse
import json
import os
import platform
import sys
import uuid
from datetime import datetime, timezone

SPEC = "1.6"
IMAGE_REF = "ragbaz-akka"
# Node.js 24 documents Linux kernel >= 4.18 (with glibc >= 2.28) for x64; the
# image's glibc 2.41 itself needs >= 3.2. The stricter bound wins.
KERNEL_MIN = "4.18"


def prop(name, value):
    return {"name": name, "value": str(value)}


def doc(component, components, dependencies):
    return {
        "bomFormat": "CycloneDX",
        "specVersion": SPEC,
        "serialNumber": f"urn:uuid:{uuid.uuid4()}",
        "version": 1,
        "metadata": {
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "tools": {"components": [{"type": "application", "name": "akka_sbom.py",
                                      "version": os.environ.get("AKKA_VERSION", "0.1.0")}]},
            "component": component,
        },
        "components": components,
        "dependencies": dependencies,
    }


def image_component(target):
    return {
        "type": "container",
        "bom-ref": "akka-image",
        "name": IMAGE_REF,
        "version": f"{os.environ.get('AKKA_VERSION', '0.1.0')}-{target}",
        "description": "ragbaz fleet builder and CI image (linux/amd64, glibc)",
        "properties": [prop("ragbaz:akka:target", target), prop("ragbaz:libc", "glibc 2.41 (Debian 13 trixie)")],
    }


def runtime(args):
    image = image_component(args.target)
    built_on = args.built_on or platform.release()
    kernel = {
        "type": "operating-system",
        "bom-ref": "runner-kernel",
        "name": "linux",
        "scope": "required",
        "properties": [
            prop("ragbaz:kernel:arch", "x86_64"),
            prop("ragbaz:kernel:min-version", KERNEL_MIN),
            prop("ragbaz:kernel:min-version-reason", "Node.js 24 platform requirement; glibc 2.41 needs >= 3.2"),
            prop("ragbaz:kernel:requires", "namespaces (mnt, pid, net, ipc, uts), cgroup v2 limits, seccomp"),
            prop("ragbaz:kernel:not-required", "fuse (APPIMAGE_EXTRACT_AND_RUN=1), kvm, binfmt_misc"),
            prop("ragbaz:kernel:memory", "do not cap virtual memory (ulimit -v): wasmtime and V8 reserve large address ranges"),
        ],
    }
    if args.runner == "container":
        kernel["description"] = ("Linux kernel of the container host. The image ships no kernel; "
                                 "this component is provided by the runner, not by the image.")
        kernel["properties"] += [prop("ragbaz:provided-by", "host"),
                                 prop("ragbaz:kernel:image-built-on", built_on)]
        runner = {
            "type": "platform",
            "bom-ref": "runner-oci",
            "name": "oci-runtime",
            "scope": "required",
            "description": "OCI engine and runtime on the host: Docker or Podman with runc or crun, linux/amd64.",
            "properties": [
                prop("ragbaz:provided-by", "host"),
                prop("ragbaz:oci:engines", "docker >= 24, podman >= 4.4"),
                prop("ragbaz:oci:runtimes", "runc, crun"),
                prop("ragbaz:oci:platform", "linux/amd64"),
                prop("ragbaz:oci:mounts", "/source read-only; /out writable; /cache optional"),
                prop("ragbaz:oci:privileges", "no --privileged, no docker socket; cap_drop ALL plus CHOWN, DAC_OVERRIDE, FOWNER, SETUID, SETGID"),
            ],
        }
        if args.tested_with:
            runner["properties"].append(prop("ragbaz:oci:tested-with", args.tested_with))
    else:
        missing = [n for n in ("kernel_purl", "kernel_version", "vmm") if not getattr(args, n)]
        if missing:
            sys.exit("vm runner needs " + ", ".join("--" + n.replace("_", "-") for n in missing)
                     + ": the kernel is then part of the artifact and must be named exactly")
        kernel.update(version=args.kernel_version, purl=args.kernel_purl,
                      description="Linux kernel booted with this root filesystem; part of the VM artifact.")
        kernel["properties"].append(prop("ragbaz:provided-by", "image"))
        runner = {
            "type": "platform",
            "bom-ref": "runner-vmm",
            "name": args.vmm,
            "scope": "required",
            "description": "Virtual machine monitor that boots the image (kernel + root filesystem).",
            "properties": [prop("ragbaz:provided-by", "host"), prop("ragbaz:vm:arch", "x86_64")],
        }
    deps = [{"ref": "akka-image", "dependsOn": ["runner-kernel", runner["bom-ref"]]},
            {"ref": runner["bom-ref"], "dependsOn": ["runner-kernel"] if args.runner == "container" else []}]
    json.dump(doc(image, [kernel, runner], deps), sys.stdout, indent=2)
    print()


def assemble(args):
    image_bom = json.load(open(args.image))
    runtime_bom = json.load(open(args.runtime))
    component = runtime_bom["metadata"]["component"]
    if args.image_digest:
        component["hashes"] = [{"alg": "SHA-256", "content": args.image_digest.removeprefix("sha256:")}]
        component["purl"] = f"pkg:oci/{IMAGE_REF}@{args.image_digest}?arch=amd64"
    contents = image_bom.get("components", [])
    refs = [c["bom-ref"] for c in contents if "bom-ref" in c]
    out = doc(component, runtime_bom["components"] + contents,
              runtime_bom["dependencies"] + [{"ref": "akka-image-contents", "dependsOn": refs}])
    # The image's own files are a sub-assembly so tools can tell host-provided
    # runtime requirements from shipped contents.
    out["components"].insert(0, {"type": "file", "bom-ref": "akka-image-contents",
                                 "name": "root filesystem", "description": "Contents found by Syft in the image root filesystem"})
    out["dependencies"][0]["dependsOn"].append("akka-image-contents")
    tools = image_bom.get("metadata", {}).get("tools", {}).get("components", [])
    out["metadata"]["tools"]["components"] += tools
    json.dump(out, sys.stdout, indent=2)
    print()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    r = sub.add_parser("runtime")
    r.add_argument("--runner", choices=["container", "vm"], required=True)
    r.add_argument("--target", default=os.environ.get("AKKA_TARGET", "core"))
    r.add_argument("--built-on")
    r.add_argument("--tested-with")
    r.add_argument("--kernel-purl")
    r.add_argument("--kernel-version")
    r.add_argument("--vmm")
    a = sub.add_parser("assemble")
    a.add_argument("image")
    a.add_argument("runtime")
    a.add_argument("--image-digest")
    args = parser.parse_args()
    {"runtime": runtime, "assemble": assemble}[args.command](args)


if __name__ == "__main__":
    main()
