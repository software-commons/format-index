"""Explain every inclusion and omission in a literal FI-1 name search."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import stat
import sys

from commons_engine import Engine, digest, encode, parse
from commons_engine.algorithms import require

from client import execute
from . import catalog


REPORT = "31e67f1f43244354a6ebcc2e826c865a10ac860f456abd34b5cc504f2636a0fb"
DOCUMENT = "7a5d33880ce68094fbc9c4a8c050c51efc00d056048b3a799b8a0320ee989c10"
POLICY = "35a3a769c588a1debb7fef8b675b2173000881175e72a2658c800dbfa3e8c184"
LIMIT = ("Only IDs, labels and aliases in the nine FI-1 profiles were searched. "
         "An omission says nothing about other editions or format capabilities.")


def check_context(root):
    def local(path, kind):
        info = path.lstat()
        require(kind(info.st_mode) and not (getattr(info, "st_file_attributes", 0)
                                            & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                f"unexpected file type or link at {path}")

    policy = root / "client/README.md"
    local(policy.parent, stat.S_ISDIR)
    local(policy, stat.S_ISREG)
    require(digest(policy.read_bytes().replace(b"\r\n", b"\n")) == POLICY,
            "changed FI-1 operation policy")

    # An advisory may be a dangling link. Inspect the directory entry itself.
    advisories = root / "sces/advisories"
    local(advisories.parent, stat.S_ISDIR)
    try:
        local(advisories, stat.S_ISDIR)
    except FileNotFoundError:
        return
    require(not any(p.name.casefold() == "fi-1-0-0.json" for p in advisories.iterdir()), "withdrawn release")


def inventory(root, document):
    """Bind the whole search population before looking for any matches."""
    check_context(root)
    report = (root / "sces/releases/fi-1-0-0/qualification.json").read_bytes()
    require(digest(report) == REPORT, "changed FI-1 report")
    require(digest((root / "sces/publication.json").read_bytes()) == parse(report)["selection_sha256"],
            "changed FI-1 selection")
    selection, claims, ledger = catalog.active(root, datetime.now(timezone.utc))
    catalog.check_domain(root, selection)
    entities, _ = catalog.registry(root)
    rows = {row["id"]: row for row in document["records"]}
    require(document["source"] == selection["source_commit"] and rows.keys() == entities.keys()
            and len(document["records"]) == len(entities) == len(claims) == 9, "changed FI-1 roster")

    profiles = []
    for key, entity in entities.items():
        ref, = entity["claims"]
        claim = claims[catalog.reference(ref)]
        names = parse(claim["value"].encode())
        row = rows[key]
        citation = {field: ledger[ref["id"]][field] for field in ("status", "locator", "revision")}
        require(entity["subject"] == claim["subject"] and row["evidence"] == [ref["id"]]
                and document["evidence"][ref["id"]] == citation
                and (row["label"], row["aliases"]) == (names["label"], sorted(names["aliases"])),
                f"changed identity or evidence for {key}")
        # Alias positions refer to the original claim. Projection sorts them.
        profiles.append(dict(id=key, label=names["label"], aliases=names["aliases"], claim=ref,
                             scope=claim["scope"], conditions=claim["conditions"],
                             limitations=claim["limitations"]))
    return sorted(profiles, key=lambda profile: (profile["label"].casefold(), profile["id"]))


def explain(root, query):
    request = {"operation": "search", "query": query}
    require(type(query) is str and len(encode(request)) <= 1048576, "expected a string request within 1 MiB")
    path = root / "knowledge/knowledge.json"
    raw = path.read_bytes()
    require(digest(raw) == DOCUMENT, "changed FI-1 document")
    document = parse(raw)
    profiles = inventory(root, document)

    needle = query.casefold()
    decisions, hits = [], []
    for profile in profiles:
        fields = {"id": profile["id"], "label": profile["label"]}
        fields.update({f"aliases[{i}]": alias for i, alias in enumerate(profile["aliases"])})
        matches = [field for field, value in fields.items() if needle in value.casefold()]
        decisions.append(dict(profile, matching_fields=matches, decision="include" if matches else "omit"))
        if matches:
            hits.append(profile["id"])

    # Construct the entire expected response before calling the client.
    # Only the reader identity comes from the engine. Hits come from the claims.
    identity = Engine(document, sha256=DOCUMENT).identity
    inputs = {"query": query}
    operation = document["rules"]["operations"]["search"]
    keys = set(operation["evidence"])
    keys.update(d["claim"]["id"] for d in decisions if d["matching_fields"])
    evidence = {key: document["evidence"][key] for key in keys}
    expected = encode(dict(
        identity=identity, operation="search", status="unqualified", unknown=[], value=hits,
        inputs=inputs, request=request, input_sha256=digest(encode(inputs)),
        operation_sha256=digest(encode(operation)), explanation=operation["explanation"],
        trace=[dict(identity=identity, evidence=evidence)],
    ))
    answer = execute(path, request, sha256=DOCUMENT)
    require(encode(answer) == expected, "search disagrees with FI-1 replay")
    return dict(answer=answer, decisions=decisions, report_sha256=REPORT, limit=LIMIT)


def render(result):
    answer = result["answer"]
    count = len(answer["value"])
    lines = [f'FI-1 search for {json.dumps(answer["inputs"]["query"])}  |  {answer["status"]}',
             f'{count} included, {len(result["decisions"]) - count} omitted', ""]
    for row in result["decisions"]:
        claim = row["claim"]
        reason = ", ".join(row["matching_fields"]) or "no matching field"
        lines.append(f'{row["decision"]:7}  {row["label"]}  ({reason})')
        lines.append(f'         {row["id"]}  {claim["id"]}@{claim["revision"]}  {json.dumps(row["aliases"])}')
    return "\n".join([*lines, "", result["limit"]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", help="literal substring, including spaces (empty enumerates all)")
    parser.add_argument("--json", action="store_true", help="include the original client response and claim scope")
    args = parser.parse_args()
    try:
        result = explain(Path.cwd(), args.query)
    except (OSError, ValueError, KeyError, TypeError) as error:
        parser.exit(1, f"FI-1 search inspection stopped: {error}\n")
    if args.json:
        sys.stdout.buffer.write(encode(result))
    else:
        print(render(result))


if __name__ == "__main__":
    main()
