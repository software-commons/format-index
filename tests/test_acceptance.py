"""Acceptance review regressions on both consumer interfaces."""
import csv
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from commons_engine import digest, encode, parse
from client import execute
from format_index import mapping
from format_index.mapping import evaluate
from tools.project import build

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

    def test_separately_cited_header_can_be_unavailable(self):
        # Use synthetic profiles where the header has an independent citation.
        # FI-1 binds the header and identity to the same claim.
        rows = []
        for key in ("present", "absent"):
            facts = dict(family="csv", edition="fixture", profile=key, extension=".csv",
                         media_type="text/csv", header=key, expresses=[], excludes=[])
            rows.append(dict(id=key, label=key, aliases=[], facts=facts, links=[], evidence=[key],
                             bindings={k: [key] for k in (*facts, "label", "aliases")}))
        ledger = {key: dict(locator="fixture/" + key, status="supported", revision="1")
                  for key in ("present", "absent", "gap")}
        ledger["gap"]["status"] = "withdrawn"
        request = dict(operation="identify", hints=dict(media_type="text/csv", header="present"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "knowledge.json"
            for row in rows:
                row["bindings"]["header"] = ["gap"]
                path.write_bytes(encode(build(rows, ledger)))
                self.assertEqual("unknown", execute(path, request)["verdict"])
                row["bindings"]["header"] = row["evidence"]

    def test_header_binding_and_identity_withdrawal(self):
        request = dict(operation="identify", hints=dict(media_type="text/csv", header="present"))
        with TemporaryDirectory() as directory:
            path = Path(directory) / "knowledge.json"
            for token in ("csv-present", "csv-absent"):
                doc = parse(PACKAGE.read_bytes())
                row = next(r for r in doc["records"] if r["id"] == IDS[token])
                doc["evidence"]["gap"] = dict(locator="fixture", status="withdrawn", revision="1")
                row["facts"]["header"]["evidence"] = ["gap"]
                path.write_bytes(encode(doc))
                with self.assertRaisesRegex(ValueError, "identity field"):
                    execute(path, request)
                row["facts"]["header"]["evidence"] = row["evidence"]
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

    def capability(self, missing, status, term, output="00123"):
        # Give each field its own citations. An unrelated withdrawal stays
        # in the ledger, so listing every unresolved key would be wrong.
        rows = []
        for key in ("a", "b"):
            facts = dict(family="fixture", edition="one", profile=key, extension=".tab", media_type=None,
                         expresses=["text"], excludes=["bytes"], comment="example")
            rows.append(dict(id=key, label=key, aliases=[], facts=facts, links=[],
                             bindings={k: [key] for k in (*facts, "label", "aliases")},
                             evidence=[key]))
        target = rows[1]
        target["bindings"].update(expresses=["yes"], excludes=["no"], comment=["unrelated"])
        ledger = {key: dict(status="supported", locator="fixture/" + key, revision="1")
                  for key in ("a", "b", "yes", "no", "gap", "unrelated")}
        ledger["unrelated"]["status"] = "withdrawn"
        ledger["gap"]["status"] = status
        target["bindings"][missing].append("gap")
        if status == "supported":
            target["facts"][missing] = None
        request = dict(operation="map", source="a", target="b",
                       required=[dict(field="id", comparison="exact", capability=term)],
                       rows=[dict(input={"id": "00123"}, output={"id": output})])
        with TemporaryDirectory() as directory:
            path = Path(directory) / "knowledge.json"
            path.write_bytes(encode(build(rows, ledger)))
            result = execute(path, request)
            express = execute(path, dict(operation="express", id="b", distinction=term))
        # A direct caller masks unavailable facts while retaining bindings.
        target["facts"][missing] = None
        target["facts"]["comment"] = None
        direct = evaluate(request, rows)
        self.assertEqual(direct["checks"], result["checks"])
        check = result["checks"][0]
        self.assertEqual("representation", check["role"])
        self.assertEqual({k: sorted(target["bindings"][k]) for k in ("expresses", "excludes")},
                         check["bindings"])
        self.assertEqual(status, result["evidence"]["gap"]["status"])
        self.assertEqual(direct["verdict"], result["verdict"])
        self.assertFalse(result["qualified"])
        return check, result["verdict"], express

    def test_capability_gap_keeps_matching_observations_and_references(self):
        for status in ("withdrawn", "conflicting", "refuted", "unknown",
                       "insufficient", "inapplicable", "supported"):
            for missing, available, evidence, matches in (
                    ("excludes", "expresses", "yes", ["expresses"]),
                    ("expresses", "excludes", "no", [])):
                with self.subTest(status=status, missing=missing):
                    check, verdict, express = self.capability(missing, status, "text")
                    self.assertEqual(["unknown", "unknown"], [verdict, check["verdict"]])
                    self.assertEqual("unresolved-capability", check["reason"])
                    self.assertEqual([available], check["available"])
                    self.assertEqual(matches, check["supplied"])
                    self.assertEqual([evidence], check["evidence"])
                    self.assertIsNone(express["value"])
                    self.assertIn(dict(id="b", field=missing), express["unknown"])
                    self.assertIn("gap", express["trace"][0]["evidence"])

    def test_capability_gap_cannot_hide_loss(self):
        check, result, express = self.capability("expresses", "conflicting", "bytes")
        self.assertEqual("excluded", express["value"])
        self.assertEqual("excluded-capability", check["reason"])
        self.assertEqual(["no"], check["evidence"])
        self.assertEqual(["excludes"], check["supplied"])
        self.assertEqual("lossy", result)
        check, result, _ = self.capability("excludes", "withdrawn", "text", "123")
        self.assertEqual("unknown", check["verdict"])
        self.assertEqual("lossy", result)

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

    def test_nfc_replay_requires_the_saved_database(self):
        request = dict(operation="map", source=IDS["json"], target=IDS["json"],
                       required=[dict(field="name", comparison="nfc")],
                       rows=[dict(input={"name": "e\u0301"}, output={"name": "\u00e9"})])
        saved = self.both(request, "preserved")
        self.assertEqual("1.1.5", saved["adapter"])
        self.assertEqual(unicodedata.unidata_version, saved["unicode_version"])
        self.assertEqual(saved["unicode_version"], evaluate(request, ROWS)["unicode_version"])
        self.assertEqual(digest(encode(request)), saved["input_sha256"])
        mapping.require_unicode_version(saved["unicode_version"])
        replay = execute(PACKAGE, saved["request"], sha256=saved["identity"]["sha256"])
        self.assertEqual(encode(saved), encode(replay))
        for version in (None, "", False, 0, "other", " " + saved["unicode_version"]):
            with self.assertRaisesRegex(ValueError, "Unicode database version mismatch"):
                mapping.require_unicode_version(version)

    def test_nfc_database_is_specific_to_the_declared_comparison(self):
        req = dict(operation="map", source=IDS["json"], target=IDS["json"],
                   required=[dict(field="x", comparison="exact")],
                   rows=[dict(input={"x": 1, "y": None}, output={"x": 1, "y": None})])
        self.assertNotIn("unicode_version", self.both(req, "preserved"))
        req["required"].append(dict(field="y", comparison="nfc"))
        self.assertEqual(unicodedata.unidata_version, self.both(req, "unknown")["unicode_version"])
        req["rows"][0]["output"]["x"] = 2
        self.assertEqual(unicodedata.unidata_version, self.both(req, "lossy")["unicode_version"])

    def test_nfc_order_and_collision_in_the_active_database(self):
        # A mark with class zero is a starter. A higher positive class
        # changes position relative to a following, lower positive class.
        a, b = "#\u0897\u0323#", "#\u0323\u0897#"
        req = dict(operation="map", source=IDS["json"], target=IDS["json"],
                   required=[dict(field="x", comparison="nfc")],
                   rows=[dict(input={"x": x}, output={"x": b}) for x in (a, b)])
        same = unicodedata.combining("\u0897") > unicodedata.combining("\u0323") > 0
        answer = self.both(req, "preserved" if same else "lossy")
        collisions = [c["witnesses"] for c in answer["checks"] if c["reason"] == "collision"]
        self.assertEqual([] if same else [[0, 1]], collisions)
        for mode in ("utf8", "exact"):
            req["required"][0]["comparison"] = mode
            self.assertNotIn("unicode_version", self.both(req, "lossy"))

    def test_csv_replay_records_the_limit_separately_from_the_request(self):
        request = dict(operation="validate", profile=IDS["csv-present"], value="x;abcde",
                       rule=dict(kind="csv", columns=2, delimiter=";", encoding="utf-8"))
        self.addCleanup(csv.field_size_limit, csv.field_size_limit())
        csv.field_size_limit(5)
        saved = self.both(request, "valid")
        self.assertEqual("5", saved["csv_field_size_limit"])
        self.assertEqual(request, saved["request"])
        self.assertEqual(digest(encode(request)), saved["input_sha256"])
        csv.field_size_limit(4)
        with self.assertRaisesRegex(ValueError, "CSV field size limit"):
            mapping.require_csv_field_size_limit(saved["csv_field_size_limit"])
        self.assertEqual(4, csv.field_size_limit())
        limited = self.both(request, "unsupported")
        self.assertEqual("4", limited["csv_field_size_limit"])
        self.assertEqual("parser-limit", limited["checks"][0]["reason"])
        self.assertEqual(saved["input_sha256"], limited["input_sha256"])
        self.assertEqual(4, csv.field_size_limit())
        csv.field_size_limit(5)
        mapping.require_csv_field_size_limit(saved["csv_field_size_limit"])
        self.assertEqual(saved, execute(PACKAGE, saved["request"], sha256=saved["identity"]["sha256"]))

    def test_csv_replay_metadata_tracks_parser_use(self):
        request = dict(operation="validate", profile=IDS["csv-present"], value=None,
                       rule=dict(kind="csv", columns=2, delimiter=";", encoding="utf-8"))
        self.assertNotIn("csv_field_size_limit", self.both(request, "invalid"))
        plain = dict(request, rule=dict(kind="text"), value="x;abcde")
        self.assertNotIn("csv_field_size_limit", self.both(plain, "valid"))
        self.addCleanup(csv.field_size_limit, csv.field_size_limit())
        csv.field_size_limit(4)
        for value, failure in [('x;"abc', "malformed"), ("x\nx;abcde", "parser-limit")]:
            case = dict(request, value=value)
            result = self.both(case, "invalid")
            self.assertEqual("4", result["csv_field_size_limit"])
            self.assertEqual(result["csv_field_size_limit"], evaluate(case, ROWS)["csv_field_size_limit"])
            self.assertEqual(failure, result["checks"][0]["reason"])
            if failure == "parser-limit":
                self.assertEqual([0], result["checks"][-1]["rows"])

    def test_csv_replay_rejects_observed_drift_even_on_parser_error(self):
        for value in ("x;y", 'x;"y'):
            request = dict(operation="validate", profile=IDS["csv-present"], value=value,
                           rule=dict(kind="csv", columns=2, delimiter=";", encoding="utf-8"))
            with patch("csv.field_size_limit", side_effect=[5, 4]) as limit:
                with self.assertRaisesRegex(ValueError, "CSV field size limit"):
                    evaluate(request, ROWS)
                self.assertEqual([(), ()], [call.args for call in limit.call_args_list])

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
        for version in (None, "1.0.0", "1.1.0", "1.1.1", "1.1.2", "1.1.3", "1.1.4"):
            with patch("format_index.mapping.VERSION", version), self.assertRaisesRegex(ValueError, "installed adapter"):
                execute(PACKAGE, request)
        for version in ("1.0.0", "1.1.1", "1.1.2", "1.1.3", "1.1.4"):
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
