import argparse
import json
import unittest
from unittest.mock import patch

import forge_ci


class ContextTests(unittest.TestCase):
    def args(self, online=False):
        return argparse.Namespace(repository="tabenius/artifacts", online=online, action="get")

    def registry(self):
        return {
            "fleet-forge": {"dialect": "forgejo", "api_url": "http://127.0.0.1:3300/api/v1",
                            "credential_ref": "env:SECRET_TOKEN", "capabilities": {}},
            "github": {"dialect": "github", "api_url": "https://api.github.com",
                       "credential_ref": "gh-cli:github.com", "capabilities": {}},
        }

    def test_offline_never_reads_credentials_or_placement(self):
        with patch.object(forge_ci, "endpoints", return_value=self.registry()), \
             patch.object(forge_ci, "placement", side_effect=AssertionError("network")), \
             patch.object(forge_ci.Forge, "token", side_effect=AssertionError("credential")):
            doc = forge_ci.context(self.args())
        self.assertEqual(doc["default_target"], "local")
        self.assertEqual(doc["placement"]["state"], "not_queried")
        self.assertNotIn("credential_ref", json.dumps(doc))
        self.assertNotIn("SECRET_TOKEN", json.dumps(doc))

    def test_online_unavailable_is_not_github_fallback(self):
        with patch.object(forge_ci, "endpoints", return_value=self.registry()), \
             patch.object(forge_ci, "placement", side_effect=forge_ci.Forge.Unavailable("secret")):
            doc = forge_ci.context(self.args(True))
        self.assertEqual(doc["placement"], {"state": "unavailable"})
        self.assertNotIn("secret", json.dumps(doc))

    def test_online_preserves_placement(self):
        doc = {"target": "both"}
        with patch.object(forge_ci, "endpoints", return_value=self.registry()), \
             patch.object(forge_ci, "placement", return_value=doc):
            result = forge_ci.context(self.args(True))
        self.assertEqual(result["placement"], {"state": "observed", "document": doc})

    def test_credential_url_is_refused(self):
        registry = self.registry()
        registry["fleet-forge"]["api_url"] = "https://user:password@forge.invalid"
        with patch.object(forge_ci, "endpoints", return_value=registry):
            with self.assertRaises(ValueError):
                forge_ci.context(self.args())

    def test_command_is_exposed_by_owning_parser(self):
        args = forge_ci.build_parser().parse_args(["context", "tabenius/artifacts", "--online"])
        self.assertTrue(args.online)
        self.assertEqual(args.action, "get")


if __name__ == "__main__":
    unittest.main()
