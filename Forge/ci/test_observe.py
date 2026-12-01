import os
import unittest
from unittest.mock import patch

from forge_ci import Forge, observe_one

REPO = {"forge": "github", "owner": "tabenius", "name": "artifacts"}
REQUEST = "a" * 40
OBSERVED = "b" * 40


class FakeForge:
    def __init__(self, runs, github=True):
        self.github = github
        self.endpoint = {"capabilities": {"workflow_runs": True}}
        self.runs = runs

    def call(self, *args, **kwargs):
        return {"workflow_runs": self.runs}


def run(**kwargs):
    return {"id": 1, "head_sha": OBSERVED, "status": "completed",
            "conclusion": "success", **kwargs}


class ObservationTests(unittest.TestCase):
    def test_requested_commit_is_not_overwritten(self):
        doc = observe_one(FakeForge([run()]), REPO, "ci.yml", REQUEST)
        self.assertEqual(doc["commit"], REQUEST)
        self.assertEqual(doc["run"]["commit"], OBSERVED)
        self.assertEqual(doc["run"]["conclusion"], "passed")
        self.assertNotIn("commit", observe_one(FakeForge([run()]), REPO, "ci.yml", None))

    def test_invalid_provider_records_are_not_test_failures(self):
        for runs in ([None], [run(id="bad")], [run(head_sha="not-a-commit")], [run()] * 31):
            with self.subTest(runs=runs):
                doc = observe_one(FakeForge(runs), REPO, "ci.yml", REQUEST)
                self.assertEqual(doc["availability"], "unavailable")
                self.assertNotIn("run", doc)

    def test_local_workflow_matching_is_exact(self):
        doc = observe_one(FakeForge([run(path=".github/workflows/other-ci.yml")], False),
                          REPO, "ci.yml", None)
        self.assertEqual(doc["availability"], "missing")
        doc = observe_one(FakeForge([run(path=".github/workflows/ci.yml@refs/heads/main")], False),
                          REPO, "ci.yml", OBSERVED)
        self.assertEqual(doc["run"]["commit"], OBSERVED)

    def test_unknown_status_and_invalid_optional_metadata(self):
        doc = observe_one(FakeForge([run(status={"unexpected": True},
                                          html_url="https://user:password@example.org",
                                          run_started_at="not-a-date")]), REPO, "ci.yml", None)
        self.assertEqual(doc["run"]["status"], "unknown")
        self.assertNotIn("conclusion", doc["run"])
        self.assertNotIn("web_url", doc["run"])
        self.assertNotIn("started_at", doc["run"])

    def test_missing_credential_is_unavailable_without_secret_name(self):
        forge = Forge({"id": "test", "dialect": "github",
                       "credential_ref": "env:TEST_PRIVATE_CREDENTIAL",
                       "api_url": "https://example.invalid",
                       "capabilities": {"workflow_runs": True}})
        with patch.dict(os.environ, {}, clear=True):
            doc = observe_one(forge, REPO, "ci.yml", REQUEST)
        self.assertEqual(doc["availability"], "unavailable")
        self.assertEqual(doc["reason"], "credential unavailable")
        self.assertNotIn("run", doc)


if __name__ == "__main__":
    unittest.main()
