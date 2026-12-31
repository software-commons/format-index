"""Reproduce one trusted Format Index CSV response in a fresh process."""

import argparse
import csv
from hashlib import sha256
from pathlib import Path
import sys


class CommandParser(argparse.ArgumentParser):
    """Report usage errors without printing response paths or arguments."""

    def error(self, message):
        super().error("invalid command arguments")

    def duplicate_package(self):
        super().error("supply --package at most once")


def replay(response, expected, package):
    from client import execute
    from commons_engine import encode, parse
    from format_index.mapping import require_csv_field_size_limit

    maximum = 16 * 1024 * 1024
    with response.open("rb") as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum or sha256(raw).hexdigest() != expected:
        raise ValueError("response size or digest mismatch")
    saved = parse(raw)
    if not isinstance(saved, dict) or encode(saved) != raw:
        raise ValueError("expected a canonical response")
    request = saved["request"]
    if not (isinstance(request, dict) and request.get("operation") == "validate"
            and isinstance(request.get("rule"), dict) and request["rule"].get("kind") == "csv"
            and isinstance(request.get("value"), str)):
        raise ValueError("expected decoded CSV validation")
    payload = encode(request)
    if len(payload) > 1048576 or sha256(payload).hexdigest() != saved["input_sha256"]:
        raise ValueError("request size or digest mismatch")

    # The external response digest binds both the document pin and the
    # parser setting. Never infer either from the running interpreter.
    limit = saved["csv_field_size_limit"]
    if type(limit) is not str or len(limit) > 20 or str(int(limit)) != limit:
        raise ValueError("expected a canonical field limit")
    pin = saved["identity"]["sha256"]
    if not isinstance(pin, str) or len(pin) != 64:
        raise ValueError("missing document digest")
    previous = csv.field_size_limit(int(limit))
    try:
        require_csv_field_size_limit(limit)
        actual = execute(package, request, sha256=pin)
        if encode(actual) != raw:
            raise ValueError("CSV replay differs")
    finally:
        csv.field_size_limit(previous)
    return encode({"reproduced": True, "response_sha256": expected,
                   "csv_field_size_limit": limit, "verdict": actual["verdict"]})


def main():
    parser = CommandParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("response", type=Path, help="canonical saved client response")
    parser.add_argument("sha256", help="independently retained SHA-256 of that response")
    parser.add_argument("--package", type=Path, action="append")
    options = parser.parse_args()
    if options.package and len(options.package) > 1:
        parser.duplicate_package()
    package = options.package[0] if options.package else Path("knowledge/knowledge.json")
    try:
        sys.stdout.buffer.write(replay(options.response, options.sha256, package))
    except (ValueError, OSError, ImportError, LookupError, TypeError, OverflowError, RecursionError):
        # Parser errors can contain the original row. Do not echo it.
        print("Could not reproduce the saved CSV response.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.exit(main())
