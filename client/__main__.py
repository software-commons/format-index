import argparse
import sys

from commons_engine import encode, parse

from . import execute


def main():
    parser = argparse.ArgumentParser(description="Read one offline Format Index request.")
    parser.add_argument("request", nargs="?", help="JSON object or - for standard input")
    parser.add_argument("--package", default="knowledge/knowledge.json")
    parser.add_argument("--sha256", help="expected canonical document digest")
    options = parser.parse_args()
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
