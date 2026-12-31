"""FI-1 product boundaries. Passing a schema grants no distribution authority."""
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import unittest
from unittest.mock import patch

from jsonschema import Draft202012Validator

from tools import catalog


def contract(name):
    schema = catalog.read(Path("schemas/products") / f"{name}.json")
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema)


class Products(unittest.TestCase):
    def test_records(self):
        check = contract("records")
        records = catalog.read(Path("export/records.json"))
        check.validate(records)
        xml = "profile-xml"
        for path, value in [
            (("records", 0, "facts", "header"), "unknown"),
            (("records", 0, "facts", "syntax"), None),
            (("records", 0, "bindings", "profile"), []),
            (("selection", "limitations"), []),
            (("selection", "source_commit"), "0" * 40),
            (("evidence", xml, "revision"), 1),
            (("evidence", xml, "locator"), "sces:claim/profile-xml\n"),
            (("evidence", xml, "sources", 0, "id"), "0example"),
            (("evidence", xml, "due"), "2027-11-31T00:00:00Z"),
            (("evidence", xml, "claim", "value"), "plain text"),
            (("evidence", xml, "claim", "scope"), {"profile": "xml", "edition": "1.0-fifth"}),
            (("evidence", xml, "sources", 0, "captured_sha256"), "f" * 63),
            (("evidence", xml, "dependencies", 0, "basis", "kind"), "claim"),
            (("evidence", xml, "dependencies", 0, "citation", "locator"), ""),
            (("search", "csv"), ["shared"]),
            (("incoming", next(iter(records["incoming"])), 0, "source"), False),
        ]:
            with self.subTest(path=path):
                changed = deepcopy(records)
                target = changed
                for field in path[:-1]:
                    target = target[field]
                target[path[-1]] = value
                self.assertFalse(check.is_valid(changed))
        del records["records"][0]["facts"]["header"]
        self.assertFalse(check.is_valid(records))

    def test_coverage(self):
        check = contract("coverage")
        root = Path("registry/coverage")
        current = catalog.read(root / "current.json")
        check.validate(current)
        self.assertEqual(current, catalog.read(root / "snapshots/fi-1-0-0.json"))
        for updates in ({"selected": current["selected"][:-1]},
                        {"withheld": current["selected"][:1]},
                        {"observed": {}}, {"method": "unknown"}, {"approved": True}):
            self.assertFalse(check.is_valid(dict(current, **updates)))
        current["candidates"][0]["disposition"] = "proposed"
        self.assertFalse(check.is_valid(current))

    def test_due_instant(self):
        due = datetime(2027, 6, 29, tzinfo=timezone.utc)
        tick = timedelta(microseconds=1)
        for value in [due - tick, due, due.astimezone(timezone(timedelta(hours=5))).isoformat()]:
            catalog.active(Path.cwd(), value)
        for value in [due + tick, (due + tick).isoformat(), due + timedelta(milliseconds=999)]:
            with self.assertRaisesRegex(ValueError, "expired"):
                catalog.active(Path.cwd(), value)
        with self.assertRaisesRegex(ValueError, "aware"):
            catalog.active(Path.cwd(), due.replace(tzinfo=None))

    def test_builder_does_not_round_down(self):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2027, 6, 29, microsecond=1, tzinfo=timezone.utc).astimezone(tz)

        with patch.object(catalog, "datetime", Clock):
            with self.assertRaisesRegex(ValueError, "expired"):
                catalog.generate(Path.cwd(), check=True, report=False)
