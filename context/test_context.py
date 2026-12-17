"""Run python3 context/test_context.py from the repository root."""
import copy
import unittest

from check import Draft202012Validator, base, check, read


class ContextTest(unittest.TestCase):
    def setUp(self):
        self.doc = read(".ragbaz/context.json")
        self.record = self.doc["records"][0]
        self.claim = self.record["assertion"]

    def test_public(self):
        check(self.doc)

    def test_private_scopes_stay_out(self):
        for kind in ("user", "team"):
            self.doc["scope"] = {"kind": kind, "id": "example"}
            self.record["kind"] = "preference"
            self.claim["origin"] = "explicit_user"
            self.claim["value"] = False
            Draft202012Validator(base).validate(self.doc)
            self.assertRaises(ValueError, check, self.doc)

    def test_proposal_requires_review(self):
        for origin in ("assistant_proposal", "inference"):
            self.claim["origin"] = origin
            self.record["state"] = "accepted"
            self.assertFalse(Draft202012Validator(base).is_valid(self.doc))
            self.record["state"] = "proposed"
            Draft202012Validator(base).validate(self.doc)
            self.assertRaises(ValueError, check, self.doc)

    def test_duplicate(self):
        self.doc["records"].append(copy.deepcopy(self.record))
        self.assertRaises(ValueError, check, self.doc)

    def test_interval(self):
        self.claim.update(valid_from_ms=20, valid_until_ms=10)
        self.assertRaises(ValueError, check, self.doc)

    def test_extra_field(self):
        self.record["private_note"] = "synthetic"
        self.assertRaises(ValueError, check, self.doc)


if __name__ == "__main__":
    unittest.main()
