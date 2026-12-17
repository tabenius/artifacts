"""Offline conformance checks for the public checkout. Run from repo root."""
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def invalid_number(_):
    raise ValueError("non-finite number")


def read(path):
    with Path(path).open("rb") as stream:
        raw = stream.read(1048577)
    if len(raw) > 1048576:
        raise ValueError("context file exceeds 1 MiB")
    return json.loads(raw.decode("utf8"), object_pairs_hook=unique,
                      parse_constant=invalid_number)


base = read("context/context.v1.schema.json")
public = read("context/repository.v1.schema.json")
for schema in (base, public):
    Draft202012Validator.check_schema(schema)
registry = Registry().with_resource("context.v1.schema.json", Resource.from_contents(base))
validator = Draft202012Validator(public, registry=registry)


def check(doc):
    if not validator.is_valid(doc):
        raise ValueError("invalid public context shape")
    seen = set()
    for record in doc["records"]:
        if record["id"] in seen:
            raise ValueError("duplicate record")
        seen.add(record["id"])
        claim = record["assertion"]
        end = claim.get("valid_until_ms")
        if end is not None and end <= claim.get("valid_from_ms", 0):
            raise ValueError("empty validity interval")


if __name__ == "__main__":
    check(read(".ragbaz/context.json"))
    print("Public context passed structural checks")
