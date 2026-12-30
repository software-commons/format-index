"""Synthetic contract controls. Never release these identities."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from commons_engine import DataError, Engine, digest, encode

from client import execute
from tools.project import build, cases, combine, operation


def fixture():
    rows = []
    for i in range(4):
        facts = dict(family="fixture" if i < 2 else "second", profile=str(i), extension=".tab", edition=str(i),
                     media_type=None if i == 1 else "example/tab", expresses=["text"], excludes=["bytes"])
        rows.append(dict(id=f"p{i}", label=f"Record {i}", aliases=["same", f"alias {i}"], facts=facts,
                         bindings={k: ["a"] for k in (*facts, "aliases", "label")}, evidence=["a"], links=[]))
    for i, p in ((1, 0), (2, 1), (2, 0)):
        rows[i]["links"].append(dict(relation="variant-of", target=f"p{p}", evidence=["a"]))
    rows[3]["links"].append(dict(relation="successor-of", target="p2", evidence=["a"]))
    return rows, {"a": dict(status="policy", locator="tests/test_projection.py", revision="1")}


class Projection(unittest.TestCase):
    def setUp(self):
        self.rows, self.ledger = fixture()
        self.doc = build(self.rows, self.ledger)
        self.engine = Engine(self.doc)
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.package = Path(directory.name) / "knowledge.json"
        self.package.write_bytes(encode(self.doc))

    def test_cases(self):
        for case in cases(self.doc):
            with self.subTest(op=case["operation"], inputs=case["inputs"]):
                if case["operation"] == "search" and case["case"] == "conflict":
                    self.assertEqual("same", case["inputs"]["query"])
                    self.assertEqual(4, len(case["expect"]["value"]))
                actual = self.engine.run(case["operation"], **case["inputs"])
                target = case["expect"]
                self.assertEqual(target["status"], actual["status"])
                if "value" in target:
                    self.assertEqual(target["value"], actual["value"])
                else:
                    self.assertEqual(target["sha256"], digest(encode(actual["value"])))

    def test_graph(self):
        self.rows.reverse()
        for row in self.rows:
            row["links"].reverse()
            row["aliases"].reverse()
        self.assertEqual(encode(self.doc), encode(build(self.rows, self.ledger)))
        links = self.engine.run("variant-of", id="p2")["value"]
        self.assertEqual(["p0", "p1"], [item["link"]["id"] for item in links])
        self.assertEqual([], self.engine.run("variant-of", id="p0")["value"])
        for target in ("p1", "absent"):
            self.rows[-1]["links"] = [dict(relation="variant-of", target=target, evidence=["a"])]
            with self.assertRaises(DataError):
                build(self.rows, self.ledger)

    def test_identity(self):
        query = self.engine.run
        self.assertEqual("p1", query("get", id="ALIAS 1")["value"]["id"])
        self.assertEqual(4, len(query("search", query="same")["value"]))
        self.assertEqual([], query("search", query="outside")["value"])
        for name, error in (("missing", "unknown"), ("same", "ambiguous")):
            with self.assertRaisesRegex(DataError, error):
                query("get", id=name)
        self.assertIsNone(query("compare", left="p1", right="p1")["value"]["media_type"]["equal"])

    def test_filter_request_is_a_snapshot(self):
        request = dict(operation="filter", profile=["1", "2"])
        result = execute(self.package, request)
        request["profile"].clear()
        self.assertEqual(["1", "2"], result["request"]["profile"])
        self.assertEqual(result, execute(self.package, result["request"]))

    def test_adapter_request_matches_digest_after_edits(self):
        request = dict(operation="identify", hints={"profile": "0"})
        result = execute(self.package, request)
        result["checks"][-1]["supplied"]["profile"] = "1"
        self.assertEqual("0", request["hints"]["profile"])
        request["hints"].clear()
        self.assertEqual(digest(encode(result["request"])), result["input_sha256"])
        self.assertEqual(["p0"], execute(self.package, result["request"])["candidates"])

    def test_condition(self):
        for term, value in (("text", "expressible"), ("bytes", "excluded"), ("offset", "unresolved")):
            self.assertEqual(value, self.engine.run("express", id="p1", distinction=term)["value"])
        match = execute(self.package, dict(operation="filter", profile=["1", "2"]))
        self.assertEqual(["p1", "p2"], match["value"]["matched"])
        match = execute(self.package, dict(operation="filter", profile=["0"], media_type=["example/tab"]))
        self.assertIn("p1", match["value"]["excluded"])
        self.assertIn({"id": "p1", "field": "media_type"}, match["unknown"])
        for bad in (None, False, "", " ", "unknown", "n/a", 1):
            with self.assertRaises(DataError):
                execute(self.package, dict(operation="filter", family=[bad]))
            with self.assertRaises(DataError):
                execute(self.package, dict(operation="express", id="p1", distinction=bad))
        with self.assertRaises(DataError):
            execute(self.package, dict(operation="describe"), sha256="0" * 64)
        with self.assertRaises(DataError):
            self.engine.run("filter", profile=["1"])
        switches = dict.fromkeys(self.engine.describe()["operations"]["filter"]["inputs"], False)
        for key in switches:
            for invalid in ("unknown", " ", 0, None, []):
                with self.assertRaises(DataError):
                    self.engine.run("filter", **{**switches, key: invalid})
        with self.assertRaisesRegex(DataError, "unsupported filter alternative"):
            execute(self.package, dict(operation="filter", profile=["missing"]))

    def test_evidence_loss(self):
        self.rows[0]["bindings"]["expresses"].append("b")
        self.rows[0]["evidence"].append("b")
        for state in ("withdrawn", "insufficient", "unknown", "conflicting", "inapplicable", "refuted"):
            self.ledger["b"] = dict(status=state, locator="test", revision="2")
            engine = Engine(build(self.rows, self.ledger))
            self.assertIsNone(engine.run("express", id="p0", distinction="text")["value"])
            self.assertEqual("excluded", engine.run("express", id="p0", distinction="bytes")["value"])
            self.assertEqual("expressible", engine.run("express", id="p1", distinction="text")["value"])
        del self.ledger["b"]
        with self.assertRaises(DataError):
            build(self.rows, self.ledger)
        self.assertEqual("expressible", self.engine.run("express", id="p0", distinction="text")["value"])

    def test_selection(self):
        self.ledger["a"].update(locator="sces:claim/test", status="supported")
        freeze = dict(source_commit="2" * 40, dataset="fixture", dataset_version="1.0.0",
                      claims=[dict(id="test", revision=1)])
        selected = build(self.rows, self.ledger, publication=freeze)
        self.assertEqual(freeze["source_commit"], selected["source"])
        for claims in ([], freeze["claims"] * 2, [dict(id="test", revision=2)]):
            with self.assertRaises(DataError):
                build(self.rows, self.ledger, publication={**freeze, "claims": claims})
        self.ledger["a"]["status"] = "withdrawn"
        with self.assertRaises(DataError):
            build(self.rows, self.ledger, publication=freeze)

    def test_withdrawn_exclusion(self):
        self.rows[0]["bindings"]["excludes"] = ["b"]
        self.ledger["b"] = dict(status="withdrawn", locator="test", revision="2")
        doc = build(self.rows, self.ledger)
        self.package.write_bytes(encode(doc))
        self.assertIsNone(Engine(doc).run("express", id="p0", distinction="text")["value"])
        result = execute(self.package, dict(operation="map", source="p1", target="p0",
                         required=[dict(field="id", comparison="exact", capability="text")],
                         rows=[{"input": {"id": "00123"}, "output": {"id": "00123"}}]))
        self.assertEqual(result["verdict"], "unknown")

    def test_adapter_identity_gate(self):
        self.ledger["b"] = dict(status="withdrawn", locator="test", revision="2")
        self.rows[0]["evidence"].append("b")
        self.rows[0]["bindings"]["label"].append("b")
        mapping = dict(operation="map", source="p0", target="p1",
                       required=[dict(field="a", comparison="exact")],
                       rows=[{"input": {"a": None}, "output": {"a": None}}])
        for status in ("withdrawn", "refuted", "unknown", "insufficient", "inapplicable", "conflicting"):
            self.ledger["b"]["status"] = status
            self.package.write_bytes(encode(build(self.rows, self.ledger)))
            for request in (dict(operation="identify", hints={"id": "p0"}),
                            dict(operation="validate", profile="p0", value="a", rule={"kind": "text"}),
                            mapping, dict(mapping, source="p1", target="p0")):
                with self.assertRaisesRegex(DataError, "unavailable identity"):
                    execute(self.package, request)
            result = execute(self.package, dict(operation="identify", hints={"id": "p1"}))
            self.assertEqual(result["verdict"], "resolved")
            self.assertEqual(set(result["unavailable_identities"]), {"p0"})
            self.assertEqual(execute(self.package, dict(mapping, source="p2"))["verdict"], "preserved")

    def test_adapter_control_gate(self):
        for path, replacement in ((("rules", "edition"), "2.0.0"), (("dataset",), "other"),
                                  (("edition",), "2.0.0"),
                                  (("evidence", "format-operation-policy", "status"), "withdrawn")):
            doc = deepcopy(self.doc)
            obj = doc
            for key in path[:-1]:
                obj = obj[key]
            obj[path[-1]] = replacement
            self.package.write_bytes(encode(doc))
            with self.assertRaisesRegex(DataError, "adapter"):
                execute(self.package, dict(operation="identify", hints={"id": "p0"}))

    def test_downstream(self):
        def call(**args):
            return execute(self.package, args)

        self.assertEqual("ambiguous", call(operation="identify", hints={"extension": ".tab"})["verdict"])
        self.assertEqual("valid", call(operation="validate", profile="p0", value="00123",
                                       rule={"kind": "text"})["verdict"])
        inputs = dict(operation="map", source="p0", target="p1",
                      rows=[{"input": {"id": "00123"}, "output": {"id": "00123"}}])
        for term, verdict in (("text", "preserved"), ("offset", "unknown"), ("bytes", "lossy")):
            result = call(**inputs, required=[dict(field="id", comparison="exact", capability=term)])
            self.assertEqual(verdict, result["verdict"])
            self.assertFalse(result["qualified"])
            self.assertEqual(self.engine.identity, result["identity"])
        inputs.update(source="p1", target="p0", required=[dict(field="id", comparison="exact")],
                      rows=[{"input": {"id": n}, "output": {"id": 123}} for n in ("00123", "123")])
        loss = call(**inputs)
        self.assertEqual("lossy", loss["verdict"])
        self.assertTrue(any(c["reason"] == "collision" for c in loss["checks"]))

    def test_unavailable_facts(self):
        for key in self.rows[0]["facts"]:
            rows = deepcopy(self.rows)
            rows[0]["facts"][key] = None
            doc = build(rows, self.ledger)
            self.package.write_bytes(encode(doc))
            request = dict(left="p0", right="p0")
            for result in (Engine(doc).run("compare", **request),
                           execute(self.package, dict(operation="compare", **request))):
                self.assertIsNone(result["value"][key]["equal"])
                self.assertIn({"field": key, "id": "p0"}, result["unknown"])
            del rows[0]["facts"][key]
            with self.assertRaises((ValueError, KeyError)):
                build(rows, self.ledger)

    def test_new_record_and_rule(self):
        new = deepcopy(self.rows[0])
        new.update(id="new", label="Added", aliases=["same"])
        self.rows.append(new)
        for size in (255, 256, 257, 1024):
            terms = [{"const": True}] * (size - 1) + [{"const": False}]
            op = operation("rule", "All terms required", inputs={}, output="boolean", expression={"all": terms})
            if size > 256:
                with self.assertRaises(DataError):
                    build(self.rows, self.ledger, {"added": op})
                op["expression"] = combine("all", terms)
            self.package.write_bytes(encode(build(self.rows, self.ledger, {"added": op})))
            self.assertIs(execute(self.package, dict(operation="added", id="new"))["value"], False)

    def test_added_profile_without_case_variants(self):
        new = deepcopy(self.rows[0])
        new.update(id="extra", label="Extra", aliases=[])
        self.rows.append(new)
        for terms in ([], ["1"], ["x", "X", "outside-fi-1"]):
            new["facts"].update(expresses=terms, excludes=[])
            generated = cases(build(self.rows, self.ledger))
            probes = [c for c in generated if c["operation"] == "express" and c["inputs"]["id"] == "extra"]
            self.assertTrue(any(c["expect"]["value"] == "unresolved" for c in probes))

    def test_invalid_source(self):
        for bad in ("unknown", "  UNKNOWN ", "n/A", "unresolved", "inapplicable", "unsupported"):
            for field, value in (("label", bad), ("aliases", ["ok", bad])):
                rows = deepcopy(self.rows)
                rows[0][field] = value
                with self.assertRaisesRegex(DataError, "reserved identity"):
                    build(rows, self.ledger)
        for field in self.rows[0]["facts"]:
            for value in ("", " ", "unknown", False, -1):
                rows = deepcopy(self.rows)
                rows[0]["facts"][field] = value
                with self.assertRaises(DataError):
                    build(rows, self.ledger)
        self.rows[0]["facts"]["excludes"] = ["text"]
        with self.assertRaises(DataError):
            build(self.rows, self.ledger)
