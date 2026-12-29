"""Candidate-level tests and isolated mutations. Never modify the active tree."""
from copy import deepcopy
from pathlib import Path
import shutil
import tempfile
import unittest

from commons_engine import Engine
from tools.catalog import active, encode, read
from tools.project import operation


class Selection(unittest.TestCase):
    def test_closure(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            base = root / "sces"
            shutil.copytree("sces", base)
            assessment = read(base / "publication.json")["evaluated_at"]
            original = active(root, assessment)
            with self.assertRaisesRegex(ValueError, "expired"):
                active(root, "9999-01-01T00:00:00Z")
            for folder in ("source", "disposition", "claim", "verification", "dependency"):
                path = next((base / "records" / folder).glob("*.json"))
                data = path.read_bytes()
                path.write_bytes(data + b" ")
                with self.assertRaisesRegex(ValueError, "inventory"):
                    active(root, assessment)
                path.write_bytes(data)
            path = base / "advisories/fi-1-0-0.json"
            path.parent.mkdir(exist_ok=True)
            path.write_bytes(b"{}")
            with self.assertRaisesRegex(ValueError, "withdrawn"):
                active(root, assessment)
            path.unlink()
            self.assertEqual(original, active(root, assessment))

    def test_documentary_dependency(self):
        # Both ends are isolated, unapproved copies. No actual upstream ID.
        doc = read(Path("knowledge/knowledge.json"))
        other = deepcopy(doc)
        other["dataset"] = "fixture-document"
        original = Engine(other)
        row = doc["records"][0]
        peer = other["records"][-1]
        row["links"].append(dict(relation="cites", id=peer["id"], evidence=row["evidence"],
                                 external=dict(dataset=other["dataset"], edition=other["edition"],
                                               digest=original.identity["sha256"])))
        doc["rules"]["operations"]["cites"] = operation("traverse", "Fixture citation", relation="cites")
        for change in ("absent", "replaced", "withdrawn", "replay"):
            revised = deepcopy(other)
            if change == "replaced":
                revised["edition"] = "2.0.0"
            if change == "withdrawn":
                revised["evidence"][peer["evidence"][0]]["status"] = "withdrawn"
            host = Engine(doc, references=[] if change == "absent" else [Engine(revised)])
            self.assertEqual(host.run("get", id=row["id"])["value"]["label"], row["label"])
            answer = host.run("cites", id=row["id"])
            if change == "replay":
                self.assertEqual(answer["value"][0]["label"], peer["label"])
                self.assertEqual(answer["status"], "unqualified")
            else:
                self.assertEqual(answer["status"], "unresolved")

