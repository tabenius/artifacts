"""The runtime SBOM must say who provides the kernel, and never guess one."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1] / "sbom" / "akka_sbom.py"


def run(*args):
    return subprocess.run([sys.executable, str(TOOL), *args], capture_output=True, text=True)


def props(component):
    return {p["name"]: p["value"] for p in component.get("properties", [])}


class RuntimeSbom(unittest.TestCase):
    def test_container_kernel_is_required_and_provided_by_the_host(self):
        result = run("runtime", "--runner", "container", "--target", "core", "--tested-with", "Docker 28")
        self.assertEqual(result.returncode, 0, result.stderr)
        bom = json.loads(result.stdout)
        self.assertEqual((bom["bomFormat"], bom["specVersion"]), ("CycloneDX", "1.6"))
        self.assertEqual(bom["metadata"]["component"]["type"], "container")
        kernel = next(c for c in bom["components"] if c["bom-ref"] == "runner-kernel")
        self.assertEqual((kernel["type"], kernel["scope"]), ("operating-system", "required"))
        self.assertNotIn("version", kernel, "a container SBOM must not claim a kernel version")
        p = props(kernel)
        self.assertEqual(p["ragbaz:provided-by"], "host")
        self.assertEqual(p["ragbaz:kernel:min-version"], "4.18")
        oci = next(c for c in bom["components"] if c["bom-ref"] == "runner-oci")
        self.assertIn("Docker 28", props(oci)["ragbaz:oci:tested-with"])
        image_deps = next(d for d in bom["dependencies"] if d["ref"] == "akka-image")
        self.assertEqual(set(image_deps["dependsOn"]), {"runner-kernel", "runner-oci"})

    def test_vm_mode_requires_an_exact_kernel(self):
        result = run("runtime", "--runner", "vm")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("--kernel-purl", result.stderr)
        result = run("runtime", "--runner", "vm", "--kernel-purl", "pkg:deb/debian/linux-image-cloud-amd64@6.12.57-1",
                     "--kernel-version", "6.12.57-1", "--vmm", "qemu")
        self.assertEqual(result.returncode, 0, result.stderr)
        kernel = next(c for c in json.loads(result.stdout)["components"] if c["bom-ref"] == "runner-kernel")
        self.assertEqual(props(kernel)["ragbaz:provided-by"], "image")
        self.assertEqual(kernel["version"], "6.12.57-1")

    def test_assembly_binds_the_image_digest_and_keeps_contents_apart(self):
        runtime = run("runtime", "--runner", "container").stdout
        contents = {"bomFormat": "CycloneDX", "specVersion": "1.6", "metadata": {"tools": {"components": [{"type": "application", "name": "syft"}]}},
                    "components": [{"type": "library", "bom-ref": "pkg-a", "name": "a"}]}
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "r.json").write_text(runtime)
            Path(tmp, "c.json").write_text(json.dumps(contents))
            result = run("assemble", f"{tmp}/c.json", f"{tmp}/r.json", "--image-digest", "sha256:" + "ab" * 32)
        self.assertEqual(result.returncode, 0, result.stderr)
        bom = json.loads(result.stdout)
        image = bom["metadata"]["component"]
        self.assertEqual(image["hashes"][0]["content"], "ab" * 32)
        self.assertTrue(image["purl"].startswith("pkg:oci/ragbaz-akka@sha256:"))
        refs = {c["bom-ref"] for c in bom["components"]}
        self.assertTrue({"runner-kernel", "runner-oci", "akka-image-contents", "pkg-a"} <= refs)
        contents_dep = next(d for d in bom["dependencies"] if d["ref"] == "akka-image-contents")
        self.assertEqual(contents_dep["dependsOn"], ["pkg-a"])


if __name__ == "__main__":
    unittest.main()
