import json
import shutil
import tempfile
import unittest
from pathlib import Path

from discovery_check import DiscoveryCheck


FIXTURE = Path(__file__).resolve().parents[1] / "contracts/fixtures/discovery"


class Discovery(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.bundle = self.work / "bundle"
        shutil.copytree(FIXTURE / "bundle", self.bundle)
        self.inventory = json.loads((FIXTURE / "approved.json").read_text())

    def replace(self, file, old, new):
        path = self.bundle / file
        path.write_text(path.read_text().replace(old, new))

    def report(self):
        return DiscoveryCheck(self.bundle, self.inventory).run()

    def test_valid_fixture_produces_repeatable_evidence(self):
        first = self.report()
        self.assertEqual(first["status"], "passed")
        self.assertEqual(first, self.report())
        self.assertEqual(len(first["files"]), 5)
        self.assertEqual(len(first["files"]["llms.txt"]["sha256"]), 64)

    def test_sitemap_and_reading_map_refuse_unapproved_urls(self):
        self.replace("products/sitemap.xml", "/products/example-sync/", "/staff/")
        self.replace("llms.txt", "Approved external reference.", "[Staff](/staff/).")
        report = self.report()
        self.assertEqual(report["status"], "failed")
        self.assertIn("unapproved", report["checks"]["sitemaps"])
        self.assertIn("unapproved", report["checks"]["llms"])

    def test_reading_map_refuses_links_it_cannot_check(self):
        path = self.bundle / "llms.txt"
        original = path.read_text()
        for link in ("[Staff [internal]](/staff/)", "[](/staff/)", '<a href="/staff/">Staff</a>', "[Staff][hidden]"):
            with self.subTest(link=link):
                path.write_text(f"{original}\n{link}\n")
                report = self.report()
                self.assertEqual(report["status"], "failed")
                self.assertIn("cannot be checked", report["checks"]["llms"])

    def test_product_requires_canonical_and_schema_org_identity(self):
        file = "products/example-sync/index.html"
        self.replace(file, "https://schema.org", "https://vocabulary.example.test")
        self.assertIn("software entity", self.report()["checks"]["html"])
        self.replace(file, 'rel="canonical"', 'rel="alternate"')
        self.assertIn("canonical URL", self.report()["checks"]["html"])

    def test_schema_id_must_match_published_url(self):
        self.replace("schemas/product/v1/schema.json", "product/v1", "product/v2")
        self.assertIn("approved $id", self.report()["checks"]["schemas"])

    def test_bundle_rejects_symlink_before_reading(self):
        private_file = self.work / "outside.txt"
        private_file.write_text("outside the prepared bundle")
        path = self.bundle / "llms.txt"
        path.unlink()
        path.symlink_to(private_file)
        report = self.report()
        self.assertIn("symlinks", report["checks"]["llms"])
        self.assertNotIn("llms.txt", report["files"])


if __name__ == "__main__":
    unittest.main()
