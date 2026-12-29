"""Bind actual reviewer decisions to the first edition and prepare its SCES selection.

Use only safe, separately exported execution records. This tool cannot attest
authenticity, decide entitlement or approve publication. See tools/evidence.md.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

POLICY = "14da3f31f697ab828d4a4560f060dbe511861020db54bea7bc531e20ea0855ce"
CHECKS = {"authenticity", "integrity", "relevance", "interpretation",
          "applicability", "contradiction"}


def unique(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError(f"duplicate key {name}")
        result[name] = value
    return result


def load(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def encode(data):
    return (json.dumps(data, sort_keys=True, ensure_ascii=False, allow_nan=False,
                       separators=(",", ":")) + "\n").encode()


def digest(data):
    return sha256(data).hexdigest()


def ref(record):
    return {field: record[field] for field in ("kind", "id", "revision")}


def record_path(record):
    name = record["id"]
    revision = record["revision"]
    if record["kind"] not in {"dependency", "claim", "source", "verification", "disposition"}:
        raise ValueError("unsupported record kind")
    if not re.fullmatch("[a-z][a-z0-9-]*", name) or type(revision) is not int or revision < 1:
        raise ValueError("invalid record identity")
    return Path("sces/records") / record["kind"] / f"{name}--{revision}.json"


def append(root, files):
    root = root.resolve()
    for relative, data in files.items():
        path = root / relative
        if not path.is_relative_to(root) or path.resolve() != path:
            raise ValueError(f"unsafe path {path}")
        if path.exists() and path.read_bytes() != data:
            raise ValueError(f"immutable {path}")
    for relative, data in files.items():
        path = root / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        if not path.exists():
            with path.open("xb") as target:
                target.write(data)


def verification(root, claim, edges, phase, manifest, files):
    run = {key: manifest[key] for key in ("execution", "agent", "harness", "model",
                                         "started", "completed")}
    events = manifest["events"]
    trace = b"".join(map(encode, events))
    trace_path = f"sces/artifacts/receipts/{digest(trace)}.jsonl"
    files[Path(trace_path)] = trace
    run["trace"] = {"path": trace_path, "sha256": digest(trace)}
    decision = manifest["decisions"][claim["id"]]
    if decision["claim_sha256"] != digest((root / record_path(claim)).read_bytes()):
        raise ValueError(f"changed claim {claim['id']}")
    if decision["conclusion"] != "supported":
        raise ValueError(f"withhold {claim['id']}")
    if set(decision["bindings"]) != {edge["id"] for edge in edges} or not edges:
        raise ValueError("incomplete bindings")
    result = dict(kind="verification", id=f"{phase}-{claim['id']}", revision=1,
                  phase=phase, run=run, claim=ref(claim), assessments=[], acquisitions=[])
    for field in ("claim_sha256", "conclusion", "reasoning", "limitations"):
        result[field] = decision[field]
    if phase == "independent-review":
        result["challenge"] = decision["challenge"]
        if result["challenge"]["targeted"] is not True:
            raise ValueError("missing targeted challenge")
    for edge in edges:
        binding = decision["bindings"][edge["id"]]
        if edge["relation"] != "support" or binding["outcome"] != "supports":
            raise ValueError("requires manual adjudication")
        source = load(root / record_path(edge["basis"]))
        if (binding["dependency_sha256"] != digest((root / record_path(edge)).read_bytes())
                or binding["source_sha256"] != digest((root / record_path(source)).read_bytes())):
            raise ValueError("changed dependency or source")
        if binding["checks"] != {key: "pass" for key in CHECKS}:
            raise ValueError("source check missing or failed")
        matches = [event for event in events if event["capture"] == binding["capture"]]
        if len(matches) != 1:
            raise ValueError("missing or duplicate receipt")
        event = matches[0]
        if (event["source"] != ref(source) or event["locator"] != source["locator"]
                or event["sha256"] != source["captured_sha256"]
                or event["execution"] != run["execution"] or event["event"] != "direct-inspection"
                or not run["started"] <= event["retrieved_at"] <= run["completed"]):
            raise ValueError("receipt mismatch")
        acquisition = {key: event[key] for key in ("capture", "source", "locator",
                                                   "retrieved_at", "sha256")}
        result["acquisitions"].append(dict(acquisition, dependency=ref(edge)))
        result["assessments"].append(dict(dependency=ref(edge), outcome=binding["outcome"],
                                          reasoning=binding["reasoning"], checks=binding["checks"]))
    files[record_path(result)] = encode(result)
    return result


def prepare(root, research, review):
    if (research["execution"] == review["execution"] or research["completed"] > review["started"]
            or {e["capture"] for e in research["events"]} & {e["capture"] for e in review["events"]}):
        raise ValueError("executions must be separate and sequential")
    edges = [load(p) for p in sorted((root / "sces/records/dependency").glob("*.json"))]
    files = {}
    for name, decision in review["decisions"].items():
        claim = dict(kind="claim", id=name, revision=1)
        bindings = [edge for edge in edges if edge["claim"] == claim]
        first = verification(root, claim, bindings, "research", research, files)
        second = verification(root, claim, bindings, "independent-review", review, files)
        disposition = dict(kind="disposition", id=f"decision-{name}", revision=1,
                           target=claim, evidence="supported", verification="independently-reviewed",
                           research=ref(first), review=ref(second), recorded=review["completed"],
                           finding="none", reason=decision["reasoning"])
        files[record_path(disposition)] = encode(disposition)
    if not files:
        raise ValueError("no decisions")
    append(root, files)


def select(root, selection, policy):
    # Use a separate trusted checkout of the standard, never a path from data.
    validator = [sys.executable, "-I", "-B", str(policy / "tools/sces/validate.py")]
    if subprocess.check_output([*validator, "--policy-only"], text=True).strip() != f"SCES-1.0 {POLICY}":
        raise ValueError("policy mismatch")
    git = ["git", "-C", str(root)]
    if subprocess.check_output([*git, "status", "--porcelain", "--untracked-files=all"]):
        raise ValueError("freeze the clean input commit first")
    if selection["source_commit"] != subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip():
        raise ValueError("incorrect source commit")
    path = Path("sces/publication.json")
    if (root / path).exists():
        raise ValueError("first selection only")
    append(root, {path: encode(selection)})
    try:
        subprocess.run([*validator, "--repo", str(root), "--repository",
                        "software-commons/format-index", "--write-build"], check=True)
    except subprocess.CalledProcessError:
        if (root / path).read_bytes() == encode(selection):
            (root / path).unlink()
        raise


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    commands = parser.add_subparsers(dest="command", required=True)
    binder = commands.add_parser("prepare")
    binder.add_argument("research", type=Path)
    binder.add_argument("review", type=Path)
    builder = commands.add_parser("select")
    builder.add_argument("selection", type=Path)
    builder.add_argument("policy", type=Path)
    args = parser.parse_args()
    if args.command == "prepare":
        prepare(args.root, load(args.research), load(args.review))
    else:
        select(args.root, load(args.selection), args.policy)
