import importlib.util
import io
import json
import os
from contextlib import redirect_stdout
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("akka", Path(__file__).resolve().parents[1] / "akka.py")
akka = importlib.util.module_from_spec(spec)
spec.loader.exec_module(akka)

class DoctorTests(unittest.TestCase):
    def test_inventory_is_not_runner_availability(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "inventory").mkdir()
            (root / "recipes").mkdir()
            (root / "inventory/tools.tsv").write_text("rustc\t1.98.1\n")
            (root / "recipes/auto.sh").touch()
            out = io.StringIO()
            with patch.object(akka, "HOME", root), patch.dict(os.environ, {"AKKA_TARGET":"core","AKKA_IMAGE":"sha256:"+"a"*64,"SECRET_TEST":"hidden"}), redirect_stdout(out):
                akka.doctor([])
            report=json.loads(out.getvalue())
            self.assertEqual(report["schema"], "ragbaz.akka.doctor/1")
            self.assertEqual(report["runner_availability"], "not-assessed")
            self.assertEqual(report["tools"], {"rustc":"1.98.1"})
            self.assertNotIn("hidden",out.getvalue())
