"""A supplied document digest cannot replace FI-1 projection checks."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from commons_engine import DataError, digest, encode, parse

from client import execute
from format_index.mapping import evaluate
from tools.project import build


PACKAGE = Path("knowledge/knowledge.json")
PIN = digest(PACKAGE.read_bytes())
EXPORT = parse(Path("export/records.json").read_bytes())
IDS = {row["facts"]["profile"]: row["id"] for row in EXPORT["records"]}
DISCOVER = {"operation": "describe"}
MAP = dict(operation="map", source=IDS["csv-present"], target=IDS["json"],
           required=[dict(field="id", comparison="exact", capability="text")],
           rows=[dict(input={"id": "00123"}, output={"id": "00123"})])


class ClientIntegrity(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "knowledge.json"
        self.doc = parse(PACKAGE.read_bytes())
        self.rows = {row["facts"]["profile"]["value"]: row for row in self.doc["records"]}

    def write(self):
        raw = encode(self.doc)
        self.path.write_bytes(raw)
        return digest(raw)

    def reject(self, message):
        with self.assertRaisesRegex(DataError, message):
            execute(self.path, DISCOVER, sha256=self.write())

    def test_overlap_rejected_before_any_operation(self):
        self.rows["json"]["facts"]["excludes"]["value"].append("text")
        replacement = self.write()
        with self.assertRaisesRegex(DataError, "unexpected knowledge digest"):
            execute(self.path, MAP, sha256=PIN)
        for request in (MAP, dict(operation="express", id=IDS["json"], distinction="text"),
                        dict(operation="get", id=IDS["xml"]), DISCOVER):
            for pin in (None, replacement):
                with self.subTest(operation=request["operation"], pin=pin):
                    with self.assertRaisesRegex(DataError, "contradictory expressibility"):
                        execute(self.path, request, sha256=pin)
        self.doc["evidence"]["profile-json"]["status"] = "withdrawn"
        self.reject("contradictory expressibility")

    def test_capabilities_are_exact_per_profile(self):
        facts = self.rows["json"]["facts"]
        for value in (["Text"], [" text"], [], None):
            facts["excludes"]["value"] = value
            result = execute(self.path, MAP, sha256=self.write())
            self.assertEqual("unknown" if value is None else "preserved", result["verdict"])
        for value in (["text", "text"], [" "], ["unresolved"]):
            facts["excludes"]["value"] = value
            self.reject("distinction|metadata")

    def test_lookup_names_cannot_move_between_identities(self):
        for selected in (True, False):
            for left, right, field, lookup in (
                ("json", "xml", "aliases", "JSON"),
                ("avro-new", "avro-old", "label", "Apache Avro 1.12.0 binary"),
            ):
                with self.subTest(selected=selected, field=field):
                    self.doc = parse(PACKAGE.read_bytes())
                    rows = {row["id"]: row for row in self.doc["records"]}
                    a, b = rows[IDS[left]], rows[IDS[right]]
                    a[field], b[field] = b[field], a[field]
                    if not selected:
                        content = {key: self.doc[key] for key in ("records", "evidence")}
                        self.doc["source"] = digest(encode(content))
                    changed = self.write()
                    for pin in (None, changed):
                        for request in (dict(operation="get", id=lookup), DISCOVER):
                            with self.assertRaisesRegex(DataError, "identity names"):
                                execute(self.path, request, sha256=pin)

    def test_selected_endpoints_and_source(self):
        for source in ("a" * 40, "b" * 64):
            self.doc["source"] = source
            self.reject("source")
        del self.doc["source"]
        self.reject("source")
        self.doc["source"] = parse(PACKAGE.read_bytes())["source"]
        self.doc["records"].remove(self.rows["xml"])
        self.reject("inventory")

    def test_identity_binding_and_scope(self):
        row = self.rows["json"]
        for field in ("profile", "family", "edition"):
            original = row["facts"][field]
            for change in ({"value": "other"}, {"evidence": ["profile-xml"]}):
                row["facts"][field] = dict(original, **change)
                self.reject("identity")
            row["facts"][field] = original
        row["evidence"] = ["profile-xml"]
        self.reject("identity")

    def test_csv_header_swaps_fail_even_with_a_recomputed_digest(self):
        request = dict(operation="identify", hints=dict(media_type="text/csv", header="present"))
        self.assertEqual(execute(PACKAGE, request, sha256=PIN)["candidates"], [IDS["csv-present"]])
        for selected in (True, False):
            for part in ("value", "evidence"):
                self.doc = parse(PACKAGE.read_bytes())
                headers = [row["facts"]["header"] for row in self.doc["records"]
                           if row["facts"]["family"]["value"] == "csv"]
                a, b = headers
                a[part], b[part] = b[part], a[part]
                if not selected:
                    content = {key: self.doc[key] for key in ("records", "evidence")}
                    self.doc["source"] = digest(encode(content))
                changed = self.write()
                with self.assertRaisesRegex(DataError, "unexpected knowledge digest"):
                    execute(self.path, request, sha256=PIN)
                for pin in (None, changed):
                    with self.subTest(selected=selected, part=part, pin=pin):
                        with self.assertRaisesRegex(DataError, r"identity field .*\.header"):
                            execute(self.path, request, sha256=pin)

    def test_hint_values_and_single_owner_include_unavailable_fields(self):
        for name, row in self.rows.items():
            claim = "profile-" + name
            owner = parse(Path(f"sces/records/claim/{claim}--1.json").read_bytes())
            facts = parse(owner["value"].encode())["facts"]
            other = "profile-xml" if name == "json" else "profile-json"
            for field in ("extension", "media_type", "header"):
                original = row["facts"][field]
                self.assertEqual(original, dict(value=facts.get(field), evidence=[claim]))
                for change in (dict(value=None if original["value"] is not None else "present"),
                               dict(evidence=[other]), dict(evidence=[claim, other])):
                    with self.subTest(profile=name, field=field, change=change):
                        row["facts"][field] = dict(original, **change)
                        self.reject("identity field")
                row["facts"][field] = original

    def test_links_bind_both_endpoints_and_exact_direction(self):
        for name in ("csv-present", "ods", "odt", "avro-new"):
            row = self.rows[name]
            original, = row["links"]
            for change in ([], [dict(original, evidence=row["evidence"])],
                           [dict(original, evidence=[*original["evidence"], "profile-xml"])],
                           [dict(original, id=IDS["xml"])],
                           [dict(original, relation="successor-of" if name in ("csv-present", "ods")
                                 else "variant-of")]):
                with self.subTest(profile=name, links=change):
                    row["links"] = change
                    self.reject("link")
            row["links"] = [original]
        self.rows["csv-present"]["links"] = []
        self.rows["csv-absent"]["links"] = [
            dict(id=IDS["csv-present"], relation="variant-of", evidence=["profile-csv-absent", "profile-csv-present"])
        ]
        self.reject("link")

    def test_unselected_content_digest_and_valid_adapter_agreement(self):
        rows = deepcopy(EXPORT["records"])
        direct = evaluate(MAP, rows)
        for doc in (self.doc, build(rows, EXPORT["evidence"])):
            self.doc = doc
            result = execute(self.path, MAP, sha256=self.write())
            self.assertFalse(result["qualified"])
            self.assertEqual(direct, {k: result[k] for k in direct})
        self.rows = {r["id"]: r for r in self.doc["records"]}
        self.rows[IDS["json"]]["facts"]["expresses"]["value"].remove("text")
        self.reject("source")
