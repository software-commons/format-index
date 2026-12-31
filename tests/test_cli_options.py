"""Exercise actual command parsers before package selection or CSV replay."""

from pathlib import Path
import subprocess
import sys
import unittest

from commons_engine import digest, encode, parse


PACKAGE = "knowledge/knowledge.json"
CLIENT = ("-m", "client")
REHEARSAL = ("-m", "client.rehearsal")
REPLAY = ("tools/replay_csv.py", "missing response.json", "0" * 64)


class CommandOptions(unittest.TestCase):
    def invoke(self, command, *arguments):
        return subprocess.run([sys.executable, "-B", *command, *arguments],
                              input=b"unused private row", capture_output=True, timeout=30)

    def test_duplicate_values(self):
        for command in (CLIENT, REHEARSAL, REPLAY):
            flags = ("--package",) if command == REPLAY else ("--package", "--sha256")
            for flag in flags:
                value = PACKAGE if flag == "--package" else "1" * 64
                for first, last in [(value, value), ("other-input", value), (value, "other-input"), ("", value)]:
                    with self.subTest(command=command, option=flag, first=first, last=last):
                        args = [f"{flag}={first}", flag, last]
                        if command == CLIENT:
                            args.insert(1, "-")
                        result = self.invoke(command, *args)
                        self.assertEqual((result.returncode, result.stdout), (2, b""))
                        self.assertIn(f"supply {flag} at most once".encode(), result.stderr)
                        for detail in (b"other-input", b"unused private row", b"Traceback", value.encode()):
                            self.assertNotIn(detail, result.stderr)

    def test_full_names_required(self):
        for command in (CLIENT, REHEARSAL, REPLAY):
            for abbreviation in (["--pack"] if command == REPLAY else ["--pack", "--sha"]):
                with self.subTest(command=command, abbreviation=abbreviation):
                    result = self.invoke(command, abbreviation, "private-value")
                    self.assertEqual((result.returncode, result.stdout), (2, b""))
                    self.assertIn(b"invalid command arguments", result.stderr)
                    self.assertNotIn(b"private-value", result.stderr)
                    self.assertNotIn(b"Traceback", result.stderr)

    def test_usage_errors_hide_inline_requests_and_paths(self):
        request = '{"operation":"search","query":"private marker"}'
        for command, arguments in [
            (CLIENT, ["--pack", "private-path", request]),
            (CLIENT, [request, "--unknown=private-option"]),
            (CLIENT, ["--sha=private-pin", request]),
            (REHEARSAL, ["--pack=private-path"]),
            (REPLAY, ["--pack=private-path"]),
        ]:
            with self.subTest(command=command, arguments=arguments):
                result = self.invoke(command, *arguments)
                self.assertEqual((result.returncode, result.stdout), (2, b""))
                self.assertIn(b"invalid command arguments", result.stderr)
                self.assertNotIn(b"private", result.stderr)
                self.assertNotIn(b"missing response.json", result.stderr)

    def test_default_and_single_values(self):
        pin = digest(encode(parse(Path(PACKAGE).read_bytes())))
        for command in (CLIENT, REHEARSAL):
            with self.subTest(command=command):
                default = self.invoke(command)
                explicit = self.invoke(command, "--package", PACKAGE, f"--sha256={pin}")
                self.assertEqual((default.returncode, default.stderr), (0, b""))
                self.assertEqual((explicit.returncode, explicit.stderr), (0, b""))
                self.assertEqual(explicit.stdout, default.stdout)
                key = "document" if command == REHEARSAL else "sha256"
                self.assertEqual(parse(explicit.stdout)[key], pin)

        # A supplied empty digest must still be checked.
        invalid = self.invoke(CLIENT, "--sha256=")
        self.assertEqual(invalid.returncode, 1)
        self.assertEqual(parse(invalid.stdout)["status"], "error")
