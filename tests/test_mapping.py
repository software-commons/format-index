"""Independent of Commons Engine, using only synthetic records."""

import json
import unittest
from copy import deepcopy
from pathlib import Path

from format_index.mapping import evaluate


DATA = json.loads((Path(__file__).resolve().parents[1] / "fixtures/mapping.json").read_bytes())


class MappingTests(unittest.TestCase):
    def test_enum_literals_preserve_whitespace(self):
        rule = dict(kind="enum", values=[" ", "\t", "A", " A", "unknown"])
        for value, expected in [(" ", "valid"), ("\t", "valid"), ("A", "valid"),
                                (" A", "valid"), ("unknown", "valid"), ("", "invalid"),
                                ("  ", "invalid"), ("A ", "invalid"), ("a", "invalid"),
                                (None, "invalid")]:
            with self.subTest(value=value):
                request = dict(operation="validate", profile="old", rule=rule, value=value)
                result = evaluate(request, DATA["records"])
                self.assertEqual(expected, result["verdict"])
                self.assertEqual(value, result["checks"][0]["supplied"])
                self.assertEqual(request, result["request"])

    def test_enum_declarations_and_metadata_remain_strict(self):
        for values in (None, "A", [], [""], ["A", ""], [" ", " "], ["\t", "\t"],
                       ["A", None], [1], [False], [[]], [{}]):
            with self.subTest(values=values), self.assertRaises(ValueError):
                evaluate(dict(operation="validate", profile="old", value="A",
                              rule=dict(kind="enum", values=values)), DATA["records"])
        for rule in (dict(kind="package", members=[" "]),
                     dict(kind="record", fields={"\t": dict(kind="text")}, required=[],
                          extensions="reject")):
            with self.subTest(rule=rule), self.assertRaises(ValueError):
                evaluate(dict(operation="validate", profile="old", rule=rule, value=None),
                         DATA["records"])

    def test_deep_extension_can_be_preserved_and_replayed(self):
        nested = "x"
        for _ in range(525):
            nested = [nested]
        request = dict(operation="validate", profile="old", value={"z": nested},
                       rule=dict(kind="record", fields={}, required=[], extensions="preserve"))
        result = evaluate(request, DATA["records"])
        self.assertEqual("valid", result["verdict"])
        nested.clear()
        self.assertEqual(json.dumps(result), json.dumps(evaluate(result["request"], DATA["records"])))

    def test_reuse_of_a_mapping_input_preserves_the_first_result(self):
        request = dict(operation="map", source="old", target="new",
                       required=[dict(field="id", comparison="exact")],
                       rows=[dict(input={"id": ["003"]}, output={"id": ["003"]})])
        first = evaluate(request, DATA["records"])
        request["rows"][0]["output"]["id"][0] = "004"
        self.assertEqual("lossy", evaluate(request, DATA["records"])["verdict"])
        self.assertEqual("preserved", first["verdict"])
        self.assertEqual(first, evaluate(first["request"], DATA["records"]))

    def test_collision_witness_is_independent_of_request(self):
        request = deepcopy(DATA["cases"][5]["request"])
        result = evaluate(request, DATA["records"])
        collision = next(c for c in result["checks"] if c["reason"] == "collision")
        collision["expected"][0].clear()
        self.assertEqual(DATA["cases"][5]["request"], request)
        self.assertEqual(request, result["request"])

    def test_identity_evidence_belongs_to_the_result(self):
        records = deepcopy(DATA["records"])
        request = DATA["cases"][5]["request"]
        result = evaluate(request, records)
        result["identity_evidence"]["new"].clear()
        self.assertEqual(DATA["records"], records)
        self.assertTrue(evaluate(request, records)["identity_evidence"]["new"])

    def test_nested_validation_rule_and_evidence_are_independent(self):
        records = deepcopy(DATA["records"])
        rule = dict(kind="record", extensions="reject", required=["x"],
                    fields={"x": dict(kind="integer", min=0, max=1)})
        request = dict(operation="validate", profile="old", value={"x": 1}, rule=rule)
        result = evaluate(request, records)
        result["checks"][-1]["expected"]["max"] = 0
        result["identity_evidence"].clear()
        self.assertEqual(1, rule["fields"]["x"]["max"])
        self.assertEqual(DATA["records"], records)
        self.assertEqual("valid", evaluate(result["request"], records)["verdict"])

    def test_frozen(self):
        self.assertEqual(55, len(DATA["cases"]))
        for n, case in enumerate(DATA["cases"]):
            with self.subTest(n=n):
                result = evaluate(case["request"], DATA["records"])
                self.assertEqual(case["verdict"], result["verdict"])
                self.assertIn(case["reason"], [c["reason"] for c in result["checks"]])
                self.assertEqual(result, evaluate(case["request"], DATA["records"][::-1]))
                self.assertFalse(result["qualified"])
                json.dumps(result, allow_nan=False)

    def test_collision(self):
        result = evaluate(DATA["cases"][5]["request"], DATA["records"])
        witness = next(c for c in result["checks"] if c["reason"] == "collision")
        self.assertEqual(witness["expected"], [{"id": "00123"}, {"id": "123"}])
        self.assertEqual(witness["supplied"], {"present": True, "value": 123})
        self.assertEqual(witness["witnesses"], [0, 1])

    def test_csv_content(self):
        case = next(c for c in DATA["cases"] if c["reason"] == "parsed")
        parsed = evaluate(case["request"], DATA["records"])["checks"][0]["parsed"]
        self.assertEqual(parsed, [["München, DE", 'a"b', "line\nbreak", ""]])

    def test_rejects_unexpected_inputs(self):
        for case in DATA["cases"]:
            request = case["request"]
            for name in request:
                if name == "value":
                    continue
                for bad in [None, "", [], False, " ", 42, 1.5]:
                    with self.subTest(name=name, bad=bad), self.assertRaises(ValueError):
                        evaluate({**request, name: bad}, DATA["records"])
            with self.assertRaises(ValueError):
                evaluate({**request, "unused": 1}, DATA["records"])

    def test_invalid_and_unsupported(self):
        for hints in [{}, {"id": "bad"}, {"profile": None}, {"edition": " "}, {"bad": "v"}]:
            with self.assertRaises(ValueError):
                evaluate(dict(operation="identify", hints=hints), DATA["records"])
        for rule in [{"kind": "integer", "min": False, "max": 10},
                     {"kind": "integer", "min": 20, "max": 10},
                     {"kind": "decimal", "precision": 0, "scale": 0},
                     {"kind": "record", "extensions": "ignore", "fields": {"opt": {}},
                      "required": []}]:
            with self.assertRaises(ValueError):
                evaluate(dict(operation="validate", profile="old", value={}, rule=rule),
                         DATA["records"])
        request = DATA["cases"][5]["request"]
        with self.assertRaises(ValueError):
            evaluate(dict(request, rows=[*request["rows"], {"input": {"id": "123"}, "output": {}}]),
                     DATA["records"])

    def test_known_loss_survives_missing_input(self):
        request = next(c["request"] for c in DATA["cases"] if c["reason"] == "excluded-capability")
        result = evaluate(request, DATA["records"])
        self.assertEqual({"lossy", "unknown", "preserved"}, {c["verdict"] for c in result["checks"]})
        self.assertEqual("lossy", result["verdict"])

    def test_reversible_width(self):
        request = next(c["request"] for c in DATA["cases"]
                       if c["request"].get("required", [{}])[0].get("width") == 5)
        request = dict(request, required=[{"field": "id", "comparison": "fixed-width", "width": 2}],
                       rows=[dict(input={"id": f"{i:02d}"}, output={"id": i}) for i in range(100)])
        self.assertEqual("preserved", evaluate(request, DATA["records"])["verdict"])
        request["rows"][1]["output"]["id"] = 0
        self.assertEqual("lossy", evaluate(request, DATA["records"])["verdict"])

    def test_presence_beats_unavailable_comparison(self):
        for mode in ["exact", "instant", "decimal", "nfc", "utf8", "fixed-width"]:
            req = dict(field="a", target_field="b", comparison=mode)
            if mode == "fixed-width":
                req["width"] = 2
            for value in ["bad", None, 0, False, []]:
                for left, right, reason in [({"a": value}, {}, "omitted"), ({}, {"b": value}, "introduced")]:
                    with self.subTest(mode=mode, value=value, reason=reason):
                        request = dict(operation="map", source="old", target="new", required=[req],
                                       rows=[dict(input=left, output=right)])
                        result = evaluate(request, DATA["records"])
                        self.assertEqual("lossy", result["verdict"])
                        self.assertIn(reason, [c["reason"] for c in result["checks"]])

    def test_reserved_metadata_is_data_only(self):
        for token in [" Unknown ", "N/A", "inapplicable", "unsupported", "unresolved"]:
            with self.assertRaises(ValueError):
                evaluate(dict(operation="identify", hints={"profile": token}), DATA["records"])
            req = dict(field="id", comparison="exact")
            request = dict(operation="map", source="old", target="new", required=[req],
                           rows=[dict(input={"id": token}, output={"id": token})])
            self.assertEqual("preserved", evaluate(request, DATA["records"])["verdict"])
            req["capability"] = token
            with self.assertRaises(ValueError):
                evaluate(request, DATA["records"])

    def test_missing_capability_peers(self):
        old, new = DATA["records"]
        for key, cap, verdict in [("excludes", "integer", "unknown"), ("expresses", "null", "lossy")]:
            request = dict(operation="map", source="old", target="new",
                           required=[dict(field="x", comparison="exact", capability=cap)],
                           rows=[dict(input={"x": 1}, output={"x": 1})])
            for section in ("facts", "bindings"):
                target = dict(new, **{section: dict(new[section], **{key: None})})
                self.assertEqual(verdict, evaluate(request, [old, target])["verdict"])
            with self.assertRaises(ValueError):
                evaluate(request, [old, dict(new, evidence=[])])
