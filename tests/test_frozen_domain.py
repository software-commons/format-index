"""Checks independent of regenerated interpretation cases."""

from graphlib import CycleError
from pathlib import Path
import shutil
import tempfile
import unittest

from tools import catalog, project


EDGES = {
    ("csv-present", "variant-of", "csv-absent"),
    ("ods", "variant-of", "odt"),
    ("avro-new", "successor-of", "avro-old"),
    ("odt", "successor-of", "odt-old"),
}


class Snapshot(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        for name in ("registry", "schemas/domain", "research", "sces", "export"):
            shutil.copytree(name, self.root / name)
        self.paths = {catalog.read(p)["subject"]: p
                      for p in (self.root / "registry/entities").rglob("*.json")}

    def test_exact_inputs(self):
        spec = catalog.read(self.root / "sces/publication.json")
        catalog.check_domain(self.root, spec)
        with self.assertRaisesRegex(ValueError, "unreviewed"):
            catalog.check_domain(self.root, dict(spec, source_commit="1" * 40))
        files = catalog.domain_inventory(self.root)
        self.assertEqual(len(files), 22)
        for name in files:
            with self.subTest(path=name):
                path = self.root / name
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                with self.assertRaisesRegex(ValueError, "domain inventory"):
                    catalog.check_domain(self.root, spec)
                path.write_bytes(raw)
        sample = self.paths["csv-present"]
        other = sample.with_suffix(".old")
        other.write_bytes(sample.read_bytes())
        with self.assertRaisesRegex(ValueError, "domain inventory"):
            catalog.check_domain(self.root, spec)
        other.unlink()
        sample.unlink()
        with self.assertRaisesRegex(ValueError, "domain inventory"):
            catalog.check_domain(self.root, spec)

    def test_case_only_renames(self):
        spec = catalog.read(self.root / "sces/publication.json")
        for name in ("registry", "schemas", "research", "registry/candidates",
                     "registry/entities", "schemas/domain", "research/scope.md"):
            with self.subTest(path=name):
                original = self.root / name
                renamed = original.with_name(original.name.upper())
                temp = original.with_name("fixture")
                original.rename(temp)
                temp.rename(renamed)
                try:
                    with self.assertRaisesRegex(ValueError, "exact domain path"):
                        catalog.check_domain(self.root, spec)
                finally:
                    renamed.rename(temp)
                    temp.rename(original)
                catalog.check_domain(self.root, spec)

    def test_directed_links(self):
        by_id = {catalog.read(p)["id"]: name for name, p in self.paths.items()}
        for path, target in [("export/records.json", "target"), ("knowledge/knowledge.json", "id")]:
            edges = []
            for row in catalog.read(Path(path))["records"]:
                for link in row["links"]:
                    left, right = by_id[row["id"]], by_id[link[target]]
                    edges.append((left, link["relation"], right))
                    self.assertCountEqual(link["evidence"], ["profile-" + left, "profile-" + right])
            self.assertCountEqual(edges, EDGES)

    def test_changed_relation_rejected_before_generation(self):
        path = self.paths["csv-present"]
        record = catalog.read(path)
        record["links"][0]["relation"] = "successor-of"
        path.write_bytes(catalog.encode(record))
        export = self.root / "export/records.json"
        original = export.read_bytes()
        for build in (catalog.generate, project.generate):
            for check in (True, False):
                with self.assertRaisesRegex(ValueError, "domain inventory"):
                    build(self.root, check)
        self.assertEqual(export.read_bytes(), original)
        self.assertFalse((self.root / "knowledge").exists())

    def test_changed_export_rejected_before_projection(self):
        export = self.root / "export/records.json"
        data = catalog.read(export)
        next(row for row in data["records"] if row["links"])["links"] = []
        export.write_bytes(catalog.encode(data))
        with self.assertRaisesRegex(ValueError, "stale output"):
            project.generate(self.root)
        self.assertFalse((self.root / "knowledge").exists())

    def test_identity_transitions_cannot_cycle(self):
        left, right = self.paths["csv-present"], self.paths["csv-absent"]

        def point(source, dest):
            row = catalog.read(source)
            row["history"] = [dict(event="replaced", targets=[catalog.read(dest)["id"]],
                                   decision="synthetic")]
            source.write_bytes(catalog.encode(row))

        point(left, left)
        with self.assertRaises(CycleError):
            catalog.registry(self.root)
        point(left, right)
        catalog.registry(self.root)
        point(right, left)
        with self.assertRaises(CycleError):
            catalog.registry(self.root)
