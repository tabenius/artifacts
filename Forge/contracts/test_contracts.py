"""Every valid fixture validates and every invalid fixture is refused."""
import json
import unittest
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

HERE = Path(__file__).resolve().parent
SCHEMA = json.loads((HERE / "forge-ci.v1.schema.json").read_text())


class Contracts(unittest.TestCase):
    validator = Draft202012Validator(SCHEMA, format_checker=FormatChecker())

    def test_schema_is_valid_draft_2020_12(self):
        Draft202012Validator.check_schema(SCHEMA)

    def test_valid_fixtures_validate(self):
        files = sorted((HERE / "fixtures/valid").glob("*.json"))
        self.assertGreaterEqual(len(files), 10)
        for path in files:
            with self.subTest(path.name):
                errors = list(self.validator.iter_errors(json.loads(path.read_text())))
                self.assertEqual(errors, [], [e.message for e in errors])

    def test_invalid_fixtures_are_refused(self):
        files = sorted((HERE / "fixtures/invalid").glob("*.json"))
        self.assertGreaterEqual(len(files), 10)
        for path in files:
            with self.subTest(path.name):
                self.assertFalse(self.validator.is_valid(json.loads(path.read_text())))

    def test_every_document_type_has_a_valid_fixture(self):
        kinds = {json.loads(p.read_text())["schema"] for p in (HERE / "fixtures/valid").glob("*.json")}
        self.assertEqual(kinds, set(SCHEMA["properties"]["schema"]["enum"]))


if __name__ == "__main__":
    unittest.main()
