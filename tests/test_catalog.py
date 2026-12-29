import json
from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import unittest

from jsonschema import ValidationError
from tools.catalog import registry, compile_records, schema, encode


class Registry(unittest.TestCase):
    def setUp(self):
        scratch = TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        shutil.copytree("schemas/domain", self.root / "schemas/domain")
        self.keys = ["f" + str(i) * 32 for i in range(4)]
        self.claims = {}
        for i, key in enumerate(self.keys):
            item = dict(id=key, subject=str(i), claims=[], kind="profile", links=[], history=[])
            for part, obj in enumerate([dict(label=str(i), aliases=["shared"], facts=dict(
                    family="fixture", edition=str(i), profile=str(i))), dict(facts=dict(syntax="b"))]):
                name = f"test-{i}-{part}"
                item["claims"].append(dict(id=name, revision=1))
                self.claims[name, 1] = dict(id=name, revision=1, value=json.dumps(obj), subject=str(i),
                                            predicate="profile-definition", scope=dict(edition=str(i), profile=str(i)))
            self.save(item)
            cid = "c" + key[1:]
            self.write(f"registry/candidates/{cid}.json", dict(id=cid, origin="fixture", subject=str(i),
                       entity=key, disposition="admitted", reason="synthetic"))
        self.entities = registry(self.root)[0]

    def write(self, path, item):
        path = self.root / path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(encode(item))

    def save(self, item):
        key = item["id"]
        self.write(f"registry/entities/{key[1:3]}/{key}.json", item)

    def link(self, i, j):
        item = self.entities[self.keys[i]]
        item["links"].append(dict(relation="variant-of", target=self.keys[j]))
        self.save(item)

    def build(self):
        return compile_records(registry(self.root)[0], self.claims, schema(self.root, "profile"))

    def test_graph_and_provenance(self):
        self.link(1, 0)
        self.link(2, 1)
        self.link(2, 3)
        result = self.build()
        self.assertEqual(result["search"]["shared"], self.keys)
        self.assertEqual(len(result["incoming"][self.keys[0]]), 1)
        self.assertEqual(result["records"][0]["links"], [])
        self.assertEqual(result["records"][0]["bindings"]["syntax"], ["test-0-1"])
        self.assertEqual(len(result["records"][2]["links"]), 2)
        self.claims = dict(reversed(self.claims.items()))
        self.assertEqual(encode(result), encode(self.build()))
        self.link(0, 2)
        with self.assertRaises(ValueError):
            self.build()

    def test_withhold_peer(self):
        self.link(1, 0)
        for part in range(2):
            del self.claims[f"test-0-{part}", 1]
        result = self.build()
        self.assertFalse(result["incoming"])
        self.assertEqual(len(result["records"]), 3)
        self.assertEqual(result["records"][0]["links"], [])

    def test_invalid_inputs(self):
        first = self.entities[self.keys[0]]
        first["links"] = [dict(relation="successor-of", target="f" + "a"*32)]
        self.save(first)
        with self.assertRaises(ValueError):
            self.build()
        first["links"] = []
        self.save(first)
        self.claims["test-0-1", 1]["value"] = '{"facts":{"edition":"other"}}'
        with self.assertRaises(ValueError):
            self.build()
        self.claims["test-0-1", 1]["value"] = '{"facts":{"edition":false}}'
        with self.assertRaises(ValidationError):
            self.build()
        self.write("registry/entities/ff/wrong.json", first)
        with self.assertRaises(ValueError):
            registry(self.root)

    def test_scope_and_withdrawal(self):
        claim = self.claims["test-0-1", 1]
        claim["scope"]["profile"] = "wrong"
        with self.assertRaisesRegex(ValueError, "scope"):
            self.build()
        claim["scope"]["profile"] = "0"
        item = self.entities[self.keys[0]]
        item["history"].append(dict(event="withdrawn", targets=[], decision="fixture"))
        self.save(item)
        with self.assertRaisesRegex(ValueError, "inactive"):
            self.build()


