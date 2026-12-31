"""Check the FI-1 inspection example independently of generated search cases."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timezone
from io import StringIO
from pathlib import Path
import shutil
import stat
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from commons_engine import encode, parse

from client import execute
from tools.explain_search import explain, main, render


PACKAGE = Path("knowledge/knowledge.json")
MISS = "outside-fi-1"


class SearchInspection(unittest.TestCase):
    def test_inclusions_in_claim_order(self):
        for query, profiles, fields in (
            ("aPaChe Avro", ["avro-old", "avro-new"], ["label", "aliases[1]"]),
            ("RFC 4180", ["csv-absent", "csv-present"], ["aliases[1]"]),
            ("F03D5DDE143B8440EA149101FAF5B5DC0", ["odt-old"], ["id"]),
            (" ODF ", [], []),
        ):
            with self.subTest(query=query):
                result = explain(Path.cwd(), query)
                self.assertEqual(result["answer"], execute(PACKAGE, dict(operation="search", query=query)))
                matches = [row for row in result["decisions"] if row["decision"] == "include"]
                self.assertEqual([row["scope"]["profile"] for row in matches], profiles)
                self.assertEqual([row["matching_fields"] for row in matches], [fields] * len(profiles))

    def test_all_omissions_have_their_own_claim(self):
        all_rows = explain(Path.cwd(), "")
        self.assertEqual(len(all_rows["answer"]["value"]), 9)
        result = explain(Path.cwd(), MISS)
        self.assertEqual(result["answer"]["status"], "unqualified")
        self.assertEqual(result["answer"]["value"], [])
        self.assertEqual(set(result["answer"]["trace"][0]["evidence"]), {"format-operation-policy"})
        self.assertIn("0 included, 9 omitted", render(result))
        rows = result["decisions"]
        self.assertEqual([row["id"] for row in rows], all_rows["answer"]["value"])
        self.assertEqual(len({row["claim"]["id"] for row in rows}), 9)
        for row in rows:
            self.assertEqual((row["decision"], row["matching_fields"]), ("omit", []))
            ref = row["claim"]
            claim = parse(Path(f'sces/records/claim/{ref["id"]}--{ref["revision"]}.json').read_bytes())
            self.assertEqual(row["aliases"], parse(claim["value"].encode())["aliases"])
            for field in ("scope", "conditions", "limitations"):
                self.assertEqual(row[field], claim[field])

    def test_no_result_on_disagreement(self):
        request = dict(operation="search", query="csv")
        for change in ("order", "trace", "status", "input"):
            with self.subTest(change=change):
                answer = execute(PACKAGE, request)
                if change == "order":
                    answer["value"].reverse()
                elif change == "trace":
                    del answer["trace"][0]["evidence"]["profile-csv-present"]
                elif change == "status":
                    answer["status"] = "qualified"
                else:
                    answer["inputs"]["query"] = "other"
                with patch("tools.explain_search.execute", return_value=answer), self.assertRaises(ValueError):
                    explain(Path.cwd(), "csv")

    def test_paired_identity_changes_on_empty_search(self):
        for field, value in (("dataset", "other"), ("source", "0" * 40),
                             ("engine", "1.1.2"), ("rules_sha256", "0" * 64)):
            with self.subTest(field=field):
                answer = execute(PACKAGE, dict(operation="search", query=MISS))
                answer["identity"][field] = answer["trace"][0]["identity"][field] = value
                with patch("tools.explain_search.execute", return_value=answer), self.assertRaises(ValueError):
                    explain(Path.cwd(), MISS)

    def test_empty_search_requires_the_exact_response(self):
        answer = execute(PACKAGE, dict(operation="search", query=MISS))
        for change in ({"unknown": None}, {"unknown": False}, {"unknown": {}}, {"unexpected": []}):
            with self.subTest(change=change), patch("tools.explain_search.execute", return_value=answer | change):
                with self.assertRaises(ValueError):
                    explain(Path.cwd(), MISS)

    def test_cli_produces_no_partial_answer_when_a_field_is_missing(self):
        answer = execute(PACKAGE, dict(operation="search", query=MISS))
        del answer["request"]
        out, err = StringIO(), StringIO()
        argv = ["inspect", "--json", MISS]
        with patch("tools.explain_search.execute", return_value=answer), patch("sys.argv", argv):
            with redirect_stdout(out), redirect_stderr(err), self.assertRaises(SystemExit) as stopped:
                main()
        self.assertEqual(stopped.exception.code, 1)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("search disagrees with FI-1 replay", err.getvalue())

    def test_expired_selection(self):
        with patch("tools.explain_search.datetime") as clock:
            clock.now.return_value = datetime(2027, 6, 29, 0, 0, 0, 1, tzinfo=timezone.utc)
            with self.assertRaisesRegex(ValueError, "expired"):
                explain(Path.cwd(), MISS)


class ChangedCheckout(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        for folder in ("client", "knowledge", "registry", "schemas", "research", "sces"):
            shutil.copytree(folder, self.root / folder)

    def test_policy_requires_the_original_text(self):
        policy = self.root / "client/README.md"
        original = policy.read_bytes().replace(b"\r\n", b"\n")
        for raw in (original, original.replace(b"\n", b"\r\n")):
            policy.write_bytes(raw)
            self.assertEqual(explain(self.root, MISS)["answer"]["value"], [])
        policy.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "operation policy"):
            explain(self.root, MISS)
        policy.unlink()
        with self.assertRaises(FileNotFoundError):
            explain(self.root, MISS)

    def test_advisories_must_be_absent_or_a_local_directory(self):
        directory = self.root / "sces/advisories"
        directory.write_bytes(b"")
        with self.assertRaisesRegex(ValueError, "advisories"):
            explain(self.root, MISS)
        directory.unlink()
        directory.mkdir()
        self.assertEqual(explain(self.root, MISS)["answer"]["value"], [])

        # Simulate links even where creating symlinks needs elevated privileges.
        original = Path.lstat
        for mode, attributes in ((stat.S_IFLNK, 0), (stat.S_IFDIR, stat.FILE_ATTRIBUTE_REPARSE_POINT)):
            link = SimpleNamespace(st_mode=mode, st_file_attributes=attributes)
            with patch.object(Path, "lstat", lambda path: link if path == directory else original(path)):
                with self.assertRaisesRegex(ValueError, "advisories"):
                    explain(self.root, MISS)

    def test_withdrawal_of_each_omitted_profile(self):
        path = self.root / PACKAGE
        original = path.read_bytes()
        for row in parse(original)["records"]:
            with self.subTest(profile=row["id"]):
                doc = parse(original)
                doc["evidence"][row["evidence"][0]]["status"] = "withdrawn"
                path.write_bytes(encode(doc))
                # A plain empty search never cites any of these identities.
                self.assertEqual(execute(path, dict(operation="search", query=MISS))["value"], [])
                with self.assertRaisesRegex(ValueError, "changed FI-1 document"):
                    explain(self.root, MISS)
        path.write_bytes(original)
        self.assertEqual(len(explain(self.root, MISS)["decisions"]), 9)

    def test_inputs_checked_even_for_no_hits(self):
        for name in ("sces/publication.json", "sces/releases/fi-1-0-0/qualification.json",
                     "sces/records/claim/profile-json--1.json", "sces/releases/fi-1-0-0/claims.json",
                     "registry/entities/03/f03d5dde143b8440ea149101faf5b5dc0.json"):
            with self.subTest(name=name):
                path = self.root / name
                raw = path.read_bytes()
                path.write_bytes(raw + b" ")
                with self.assertRaises(ValueError):
                    explain(self.root, MISS)
                path.write_bytes(raw)
        advisory = self.root / "sces/advisories/fi-1-0-0.json"
        advisory.parent.mkdir(exist_ok=True)
        advisory.write_bytes(b"{}")
        with self.assertRaisesRegex(ValueError, "withdrawn"):
            explain(self.root, MISS)
