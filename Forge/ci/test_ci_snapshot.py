import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from ci_snapshot import collect, targets, write_snapshot

TARGET = {"repository": "tabenius/artifacts", "workflow": "ci.yml", "commit": "a"*40}

class SnapshotTests(unittest.TestCase):
    def test_exact_pair_and_redaction(self):
        def observe(client, repo, workflow, commit):
            return {"availability":"available", "observed_at":"2026-12-01T22:00:00Z",
                    "run":{"id":"1","status":"completed","conclusion":"passed",
                           "commit":"b"*40,"web_url":"https://example.test/secret?token=hidden"}}
        with patch("ci_snapshot.observe_one", side_effect=observe):
            report=collect([TARGET], {"github":{}, "fleet-forge":{}}, factory=lambda _: object())
        pair=report["pairs"][0]
        self.assertEqual(pair["commit"], TARGET["commit"])
        self.assertEqual(len(pair["observations"]),2)
        self.assertEqual(pair["observations"][0]["run"]["commit"],"b"*40)
        self.assertNotIn("hidden", json.dumps(report))

    def test_missing_endpoint_and_bounds(self):
        report=collect([TARGET], {})
        self.assertTrue(all(x["availability"]=="unavailable" for x in report["pairs"][0]["observations"]))
        for value in ([], [TARGET]*2, [{**TARGET,"commit":"main"}], [{**TARGET,"repository":"../a"}], [{**TARGET,"credential":"secret"}]):
            with self.assertRaises(ValueError):
                targets(value)

    def test_atomic_private_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"ci-snapshot.json"
            write_snapshot(path, collect([TARGET], {}))
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertEqual(json.loads(path.read_text())["schema"], "ragbaz.ci.snapshot/1")
            with self.assertRaises(ValueError):
                write_snapshot(path, {"oversize":"x"*300000})
            self.assertEqual(json.loads(path.read_text())["schema"], "ragbaz.ci.snapshot/1")

if __name__=="__main__":
    unittest.main()
