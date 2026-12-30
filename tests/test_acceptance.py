"""Acceptance review regressions on both consumer interfaces."""
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from commons_engine import encode, parse
from client import execute
from format_index.mapping import evaluate

PACKAGE = Path("knowledge/knowledge.json")
ROWS = parse(Path("export/records.json").read_bytes())["records"]
IDS = {row["facts"]["profile"]: row["id"] for row in ROWS}


class Acceptance(unittest.TestCase):
    def both(self, request, expected):
        result = execute(PACKAGE, request)
        self.assertEqual(expected, result["verdict"])
        for rows in (ROWS, ROWS[::-1]):
            direct = evaluate(request, rows)
            for key in ("verdict", "candidates", "checks"):
                self.assertEqual(result.get(key), direct.get(key))
        return result

    def identify(self, expected, **hints):
        request = dict(operation="identify", hints=hints)
        result = self.both(request, expected)
        reverse = dict(request, hints=dict(reversed(hints.items())))
        self.assertEqual(result["checks"], evaluate(reverse, ROWS)["checks"])
        return result

    def test_coverage_is_not_exclusivity(self):
        self.identify("unsupported", edition="RFC7159")
        self.identify("unsupported", family="json", edition="RFC7159")
        self.identify("conflict", family="json", edition="RFC4180")
        self.identify("narrowed", family="json", edition="RFC8259")
        self.identify("unknown", family="avro", extension=".json")
        for family in sorted({row["facts"]["family"] for row in ROWS}):
            self.identify("unsupported", family=family, edition="future")
            self.identify("conflict", family=family, profile="future",
                          edition="RFC4180" if family != "csv" else "RFC8259")

    def test_header_requires_context(self):
        self.identify("ambiguous", extension=".csv")
        self.identify("ambiguous", media_type="text/csv")
        for header, other in (("present", "absent"), ("absent", "present")):
            target = IDS["csv-" + header]
            self.identify("narrowed", header=header)
            for context in (dict(media_type="text/csv"), dict(extension=".csv"), dict(family="csv")):
                result = self.identify("resolved", **context, header=header)
                self.assertEqual(result["candidates"], [target])
                check = next(c for c in result["checks"] if c.get("candidate") == target
                             and c["field"] == "header")
                self.assertIn("profile-csv-" + header, check["evidence"])
            self.identify("conflict", profile="csv-" + other, header=header)
            self.identify("conflict", id=target, header=other)
        for invalid in ("sometimes", None, False, "unknown", " present", 1):
            with self.assertRaises(ValueError):
                execute(PACKAGE, dict(operation="identify", hints={"header": invalid}))

    def test_header_loss_and_identity_withdrawal(self):
        request = dict(operation="identify", hints=dict(media_type="text/csv", header="present"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "knowledge.json"
            for token in ("csv-present", "csv-absent"):
                doc = parse(PACKAGE.read_bytes())
                row = next(r for r in doc["records"] if r["id"] == IDS[token])
                doc["evidence"]["gap"] = dict(locator="fixture", status="withdrawn", revision="1")
                row["facts"]["header"]["evidence"] = ["gap"]
                path.write_bytes(encode(doc))
                self.assertEqual("unknown", execute(path, request)["verdict"])
                doc["evidence"][row["evidence"][0]]["status"] = "withdrawn"
                path.write_bytes(encode(doc))
                result = execute(path, request)
                self.assertIn(IDS[token], result["unavailable_identities"])
                self.assertNotIn(IDS[token], result["candidates"])
                self.assertEqual("unsupported" if token == "csv-present" else "resolved", result["verdict"])
                with self.assertRaisesRegex(ValueError, "unavailable identity"):
                    execute(path, dict(operation="identify", hints={"id": IDS[token]}))
        with self.assertRaisesRegex(ValueError, "unknown profile id"):
            execute(PACKAGE, dict(operation="identify", hints={"id": "not-allocated"}))

    def test_independent_constraints(self):
        for encoding, status, reason in [(None, "unknown", "missing-encoding"),
                                         ("unknown", "unknown", "missing-encoding"),
                                         ("utf-16", "unsupported", "unsupported-encoding"),
                                         ("utf-8", "valid", None)]:
            rule = dict(kind="csv", columns=2, delimiter=",")
            if encoding is not None:
                rule["encoding"] = encoding
            for value, finding in [(17, "wrong-type"), (None, "wrong-type"), ('"x', "malformed"),
                                   ("x", "column-count"), ("x,unknown", "parsed"),
                                   ("x\n" + "y" * (csv.field_size_limit() + 1), "parser-limit"),
                                   ('x\n"bad', "malformed")]:
                result = self.both(dict(operation="validate", profile=IDS["csv-present"],
                                        rule=rule, value=value), status if finding == "parsed" else "invalid")
                reasons = [check["reason"] for check in result["checks"]]
                self.assertIn(finding, reasons)
                if reason:
                    self.assertIn(reason, reasons)
                if finding == "parsed":
                    self.assertEqual(result["checks"][-1]["parsed"], [["x", "unknown"]])
                if isinstance(value, str) and "\n" in value:
                    self.assertIn("column-count", reasons)

    def test_record_keeps_all_violations(self):
        rule = dict(kind="record", required=["id"], extensions="reject",
                    fields=dict(id=dict(kind="text"), n=dict(kind="integer", min=0, max=1)))
        result = self.both(dict(operation="validate", profile=IDS["json"], rule=rule,
                                value=dict(n=False, unknown="unknown")), "invalid")
        self.assertTrue({"required", "forbidden", "wrong-type"} <= {c["reason"] for c in result["checks"]})

    def test_enum_literals_in_csv_and_records(self):
        choices = dict(kind="enum", values=[" ", "\t", "A"])
        response = self.both(dict(operation="validate", profile=IDS["csv-present"], value=" ,\t,A,",
                                  rule=dict(kind="csv", delimiter=",", columns=4, encoding="utf-8")),
                             "valid")
        row, = response["checks"][-1]["parsed"]
        self.assertEqual([" ", "\t", "A", ""], row)
        for literal in row:
            with self.subTest(literal=literal):
                self.both(dict(operation="validate", profile=IDS["csv-present"],
                               rule=choices, value=literal), "valid" if literal else "invalid")
        rule = dict(kind="record", required=["state"], fields={"state": choices}, extensions="reject")
        for value, verdict, reason in [({"state": " "}, "valid", "listed"),
                                       ({"state": ""}, "invalid", "not-listed"),
                                       ({}, "invalid", "required")]:
            result = self.both(dict(operation="validate", profile=IDS["json"], value=value,
                                    rule=rule), verdict)
            self.assertEqual(reason, result["checks"][-1]["reason"])

    def test_old_installation_and_stale_response(self):
        request = dict(operation="identify", hints=dict(family="json", edition="RFC7159"))
        for version in (None, "1.0.0", "1.1.0", "1.1.1"):
            with patch("format_index.mapping.VERSION", version), self.assertRaisesRegex(ValueError, "installed adapter"):
                execute(PACKAGE, request)
        for version in ("1.0.0", "1.1.1"):
            stale = {"adapter": version, "verdict": "conflict"}
            with patch("format_index.mapping.evaluate", return_value=stale):
                with self.assertRaisesRegex(ValueError, "adapter response"):
                    execute(PACKAGE, request)

    def test_legacy_policy_cannot_select_new_adapter(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "knowledge.json"
            for key in ("rules", "policy"):
                old = parse(PACKAGE.read_bytes())
                if key == "rules":
                    old["rules"]["edition"] = "1.0.0"
                else:
                    old["evidence"]["format-operation-policy"]["revision"] = "1"
                path.write_bytes(encode(old))
                with self.assertRaisesRegex(ValueError, "adapter"):
                    execute(path, dict(operation="identify", hints={"extension": ".csv"}))
