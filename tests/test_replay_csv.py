"""Run the checkout replay command with synthetic decoded CSV results."""

from copy import deepcopy
import csv
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from client import execute
from commons_engine import digest, encode, parse


PACKAGE = Path("knowledge/knowledge.json")
WORKER = Path("tools/replay_csv.py")


def saved(limit, text="x;abcde"):
    original = csv.field_size_limit(limit)
    try:
        return execute(PACKAGE, {
            "operation": "validate", "profile": "f33c90ca1de8549cbafa7c6551863abf3",
            "rule": {"kind": "csv", "columns": 2, "delimiter": ";", "encoding": "utf-8"},
            "value": text,
        })
    finally:
        csv.field_size_limit(original)


class Replay(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "saved response.json"

    def run_worker(self, raw, expected=None, *, pin=None, package=PACKAGE):
        self.path.write_bytes(raw)
        before = csv.field_size_limit()
        process = subprocess.run(
            [sys.executable, "-B", WORKER, self.path, pin or digest(raw), "--package", package],
            timeout=30, capture_output=True)
        self.assertEqual(before, csv.field_size_limit())
        if expected is None:
            self.assertEqual(1, process.returncode)
            self.assertEqual(b"", process.stdout)
            self.assertEqual(b"Could not reproduce the saved CSV response.", process.stderr.strip())
        else:
            self.assertEqual(0, process.returncode, process.stderr)
            self.assertEqual(b"", process.stderr)
            self.assertEqual({"reproduced": True, "response_sha256": digest(raw),
                              "verdict": expected,
                              "csv_field_size_limit": parse(raw)["csv_field_size_limit"]},
                             parse(process.stdout))

    def test_canonical_request_limit(self):
        request = saved(5)["request"]
        request["rule"]["columns"] = 1
        request["value"] = ""
        overhead = len(encode(request))
        maximum = 1024 * 1024
        for offset in (-1, 0, 1):
            with self.subTest(offset=offset):
                # Keep the individual fields below the interpreter limit.
                blocks, tail = divmod(maximum + offset - overhead, 100002)
                request["value"] = ("a" * 100000 + "\n") * blocks + "b" * tail
                raw = encode(request).removesuffix(b"\n")
                self.assertEqual(len(raw), maximum + offset - 1)
                run = subprocess.run([sys.executable, "-B", "-m", "client", "-"], input=raw,
                                     capture_output=True, timeout=30)
                self.assertEqual(run.stderr, b"")
                if offset <= 0:
                    self.assertEqual(run.returncode, 0)
                    self.run_worker(run.stdout, "valid")
                else:
                    self.assertEqual(run.returncode, 1)
                    self.assertEqual(parse(run.stdout), {"status": "error",
                                                         "error": "canonical CSV request exceeds 1 MiB"})

    def test_same_input_two_outcomes(self):
        limited = saved(4)
        valid = saved(5)
        self.assertEqual(limited["input_sha256"], valid["input_sha256"])
        self.run_worker(encode(limited), "unsupported")
        self.run_worker(encode(valid), "valid")
        self.run_worker(encode(valid), pin=digest(encode(limited)))
        self.run_worker(encode(saved(12, 'x;"broken')), "invalid")

    def test_no_inferred_or_rounded_limit(self):
        valid = saved(5)
        for value in [None, True, 5, "05", "+5", "5 ", "4", "9" * 20]:
            with self.subTest(value=value):
                self.run_worker(encode(dict(valid, csv_field_size_limit=value)))
        del valid["csv_field_size_limit"]
        self.run_worker(encode(valid))
        for limit in [0, -1]:
            self.run_worker(encode(saved(limit)), "unsupported")

    def test_complete_response_and_document(self):
        result = saved(4)
        for key in ["input_sha256", "evidence", "identity", "adapter", "checks", "request"]:
            with self.subTest(missing=key):
                self.run_worker(encode({k: v for k, v in result.items() if k != key}))
        wrong = deepcopy(result)
        wrong["checks"][0]["reason"] = "parsed"
        self.run_worker(encode(wrong))
        self.run_worker(encode(dict(result, verdict="valid")))
        self.run_worker(encode(dict(result, qualified=True)))
        wrong = deepcopy(result)
        wrong["identity"]["sha256"] = "0" * 64
        self.run_worker(encode(wrong))
        different = parse(PACKAGE.read_bytes())
        key = next(k for k in different["evidence"] if k != "format-operation-policy")
        different["evidence"][key]["status"] = "withdrawn"
        other = self.path.with_name("different.json")
        other.write_bytes(encode(different))
        self.run_worker(encode(result), package=other)

    def test_reject_other_requests_and_invalid_json(self):
        result = saved(5)
        self.run_worker(encode(execute(PACKAGE, {"operation": "describe"})))
        self.run_worker(encode(saved(5, None)))
        self.run_worker(b'{"csv_field_size_limit":"4",' + encode(result)[1:])
        self.run_worker(b" " + encode(result))
        self.run_worker(b'{"request":"private row"}')
        self.run_worker(b"null")
