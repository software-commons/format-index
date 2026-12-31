import argparse
import sys

from commons_engine import encode, parse

from . import execute


class CommandParser(argparse.ArgumentParser):
    """Keep inline requests, pins and paths out of usage diagnostics."""

    def error(self, message):
        super().error("invalid command arguments")

    def duplicate(self, option):
        super().error(f"supply {option} at most once")


def parse_options(parser, *, digest_help=None):
    """Select one package and one optional document digest before reading input."""
    parser.add_argument("--package", action="append")
    parser.add_argument("--sha256", action="append", help=digest_help)
    options = parser.parse_args()
    if options.package and len(options.package) > 1:
        parser.duplicate("--package")
    if options.sha256 and len(options.sha256) > 1:
        parser.duplicate("--sha256")
    options.package = options.package[0] if options.package else "knowledge/knowledge.json"
    options.sha256 = options.sha256[0] if options.sha256 else None
    return options


def main():
    parser = CommandParser(description="Read one offline Format Index request.", allow_abbrev=False)
    parser.add_argument("request", nargs="?", help="JSON object or - for standard input")
    options = parse_options(parser, digest_help="expected canonical document digest")
    try:
        if options.request is None:
            request = {"operation": "describe"}
        else:
            raw = sys.stdin.buffer.read(1048577) if options.request == "-" else options.request.encode()
            if len(raw) > 1048576:
                raise ValueError("request exceeds 1 MiB")
            request = parse(raw)
            # The replay worker measures the canonical request, including
            # its final newline. Apply both limits before parsing any CSV.
            if (isinstance(request, dict) and request.get("operation") == "validate"
                    and isinstance(request.get("rule"), dict) and request["rule"].get("kind") == "csv"
                    and isinstance(request.get("value"), str) and len(encode(request)) > 1048576):
                raise ValueError("canonical CSV request exceeds 1 MiB")
        result = execute(options.package, request, sha256=options.sha256)
        sys.stdout.buffer.write(encode(result))
    except (ValueError, OSError, ImportError, KeyError, TypeError, RecursionError) as error:
        sys.stdout.buffer.write(encode({"status": "error", "error": str(error)}))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
