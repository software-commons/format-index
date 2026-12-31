"""Compile the active SCES profile tuples. Always run the pinned validator first."""
import argparse
from collections import defaultdict
from datetime import datetime, timezone
from graphlib import TopologicalSorter
from hashlib import sha256
import json
from pathlib import Path
import stat

from jsonschema import Draft202012Validator

FIELDS = "family edition profile extension media_type syntax structure constraint packaging preservation expresses excludes".split()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate key")
    return obj


def read(path):
    return json.loads(path.read_bytes(), object_pairs_hook=unique)


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n").encode()


def schema(root, name):
    contract = read(root / f"schemas/domain/{name}.json")
    Draft202012Validator.check_schema(contract)
    return Draft202012Validator(contract).validate


# FI-1 includes all candidates, profiles and domain schemas plus its scope.
# This separate pin protects editorial inputs outside the SCES report. It
# works in shallow CI checkouts and offline source archives without Git.
FROZEN_SOURCE = "5cdd22920b37c0ae1fab1a29a0dc106876559582"
DOMAIN_SHA256 = "c9773759325a0f7053ab8a2102a5150bed49fdcafa86b50b66c677456e99a125"


def domain_inventory(root):
    files = {}

    def inspect(path):
        info = path.lstat()
        require(not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
                "linked domain input")
        require(not stat.S_ISLNK(info.st_mode), "linked domain input")
        return info

    def visit(path):
        info = inspect(path)
        if stat.S_ISDIR(info.st_mode):
            for child in path.iterdir():
                visit(child)
        else:
            require(stat.S_ISREG(info.st_mode), "expected regular domain input")
            files[path.relative_to(root).as_posix()] = sha256(path.read_bytes()).hexdigest()

    for name in ("registry/entities", "registry/candidates", "schemas/domain", "research/scope.md"):
        # Path equality may ignore case. Compare directory entries as strings
        # before following even the fixed components of the frozen paths.
        path = root
        for part in name.split("/"):
            require(any(child.name == part for child in path.iterdir()), "missing exact domain path")
            path = path / part
            if path != root / name:
                require(stat.S_ISDIR(inspect(path).st_mode), "expected domain directory")
        visit(path)
    return files


def check_domain(root, selection):
    require(selection["release"] == "fi-1-0-0" and selection["source_commit"] == FROZEN_SOURCE,
            "unreviewed domain snapshot")
    require(sha256(encode(domain_inventory(root))).hexdigest() == DOMAIN_SHA256,
            "changed FI-1 domain inventory")


def registry(root):
    entities = {}
    candidates = {}
    for kind, dest, folder in (("entity", entities, "entities"), ("candidate", candidates, "candidates")):
        validate = schema(root, kind)
        base = root / "registry" / folder
        for path in sorted(base.rglob("*.json")):
            item = read(path)
            validate(item)
            key = item["id"]
            correct = base / key[1:3] if kind == "entity" else base
            require(path == correct / (key + ".json") and key not in dest, "misplaced or duplicate ID")
            dest[key] = item
    require(entities and set(entities) == {x["entity"] for x in candidates.values()}, "candidate coverage")
    for candidate in candidates.values():
        if candidate["disposition"] != "duplicate":
            require(entities[candidate["entity"]]["subject"] == candidate["subject"], "candidate mismatch")
    graph = {}
    successors = defaultdict(set)
    for key, item in entities.items():
        parents = {edge["target"] for edge in item["links"]}
        for event in item["history"]:
            require(set(event["targets"]) <= entities.keys(), "missing history target")
            if event["event"] in {"replaced", "merged", "split"}:
                successors[key].update(event["targets"])
        require(parents <= entities.keys(), "missing relation target")
        graph[key] = parents
    tuple(TopologicalSorter(graph).static_order())
    tuple(TopologicalSorter(successors).static_order())
    return entities, candidates


def reference(ref):
    return ref["id"], ref["revision"]


def merge_profile(item, claims, validate):
    bindings = defaultdict(list)
    fields = {}
    keys = []
    scopes = []
    for ref in sorted(item["claims"], key=reference):
        claim = claims[reference(ref)]
        require(reference(claim) == reference(ref) and claim["subject"] == item["subject"], "wrong identity")
        require(claim["predicate"] == "profile-definition", "unsupported predicate")
        scopes.append(claim["scope"])
        value = json.loads(claim["value"], object_pairs_hook=unique)
        validate(value)
        data = value.pop("facts", {})
        require(not {"id", "label", "aliases", "evidence", "links"}.intersection(data), "reserved field")
        data.update(value)
        keys.append(claim["id"])
        for field, observed in data.items():
            require(field not in fields or fields[field] == observed, f"conflict on {field}")
            fields[field] = observed
            bindings[field].append(claim["id"])
    require({"family", "profile", "edition", "label", "aliases"} <= fields.keys(), "incomplete identity")
    require(all(all(scope[k] == fields[k] for k in ("profile", "edition")) for scope in scopes),
            "claim and profile scope differ")
    require(not {"unknown", "unsupported", "unresolved", "inapplicable", "n/a"}.intersection(
        name.strip().casefold() for name in [fields["label"], *fields["aliases"]]), "reserved name")
    return dict(id=item["id"], label=fields.pop("label"), aliases=fields.pop("aliases"),
                bindings=dict(bindings), facts=fields, links=[], evidence=keys, history=item["history"])


def compile_records(entities, claims, validate):
    rows = {}
    for key, item in sorted(entities.items()):
        inactive = any(event["event"] in {"withdrawn", "retired", "split", "merged", "replaced"}
                       for event in item["history"])
        if not inactive and all(reference(ref) in claims for ref in item["claims"]):
            rows[key] = merge_profile(item, claims, validate)
    require(len({row["facts"]["profile"] for row in rows.values()}) == len(rows), "duplicate profile")
    require(sum(len(row["evidence"]) for row in rows.values()) == len(claims), "duplicate or inactive binding")
    reverse = defaultdict(list)
    names = defaultdict(set)
    vocabulary = set(FIELDS).union(*(row["facts"] for row in rows.values()))
    for key, row in rows.items():
        for name in [row["label"], *row["aliases"]]:
            names[name.casefold()].add(key)
        for field in vocabulary - row["facts"].keys():
            row["facts"][field] = None
            row["bindings"][field] = row["evidence"]
        for edge in sorted(entities[key]["links"], key=lambda e: (e["relation"], e["target"])):
            peer = rows.get(edge["target"])
            if peer:
                require(row["facts"]["family"] == peer["facts"]["family"], "inconsistent family")
                basis = sorted(set(row["evidence"] + peer["evidence"]))
                row["links"].append(dict(edge, evidence=basis))
                reverse[peer["id"]].append(dict(source=key, relation=edge["relation"], evidence=basis))
    require({k for row in rows.values() for k in row["evidence"]} == {k for k, _ in claims},
            "selected claim without active entity")
    return dict(records=list(rows.values()), incoming=reverse,
                search={k: sorted(ids) for k, ids in names.items()})


def instant(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    require(isinstance(value, datetime) and value.utcoffset() is not None, "expected an aware instant")
    return value


def active(root, now):
    now = instant(now)
    base = root / "sces"
    selection = read(base / "publication.json")
    release = selection["release"]
    require(release.isascii() and release.replace("-", "").isalnum(), "bad release")
    require(not (base / f"advisories/{release}.json").exists(), "withdrawn release")
    folder = base / "releases" / release
    report = read(folder / "qualification.json")
    # FI-1 selects the entire evidence inventory. New material requires a new
    # assessment, including a new disposition or a changed receipt.
    inputs = [base / "adoption.json"]
    for directory in ("records", "artifacts"):
        inputs.extend(p for p in (base / directory).rglob("*") if p.is_file())
    identities = {p.relative_to(root).as_posix(): sha256(p.read_bytes()).hexdigest() for p in inputs}
    require(sha256(encode(identities)).hexdigest() == report["inputs_sha256"], "evidence inventory changed")
    require(report["selection_sha256"] == sha256((base / "publication.json").read_bytes()).hexdigest()
            and report["policy_sha256"] == read(base / "adoption.json")["policy_sha256"]
            and not report["synthetic"] and report["outcome"] == "structure-and-recorded-review-qualified",
            "invalid selection")
    raw = (folder / "claims.json").read_bytes()
    require(report["artifacts"] == [dict(path=f"sces/releases/{release}/claims.json",
                                         sha256=sha256(raw).hexdigest())], "changed artifact")
    claims, ledger = {}, {}
    for entry in json.loads(raw, object_pairs_hook=unique):
        claim = entry["claim"]
        key, rev = reference(claim)
        require(read(base / f"records/claim/{key}--{rev}.json") == claim, "changed claim")
        claims[key, rev] = claim
        sources = []
        for edge in entry["dependencies"]:
            ref = edge["basis"]
            require(ref["kind"] == "source", "only direct evidence supported")
            source = read(base / "records/source" / f"{ref['id']}--{ref['revision']}.json")
            sources.append(source)
        due = min(r["revalidation"]["due"] for r in [claim, *sources])
        require(instant(due) >= now and key not in ledger, "expired or duplicate selection")
        ledger[key] = dict(locator=f"sces:claim/{key}", revision=str(rev), status="supported",
                           due=due, claim=claim, dependencies=entry["dependencies"], sources=sources)
    require(sorted(claims) == sorted(map(reference, selection["claims"])), "claim selection mismatch")
    return selection, claims, ledger


def generate(root, check, *, report=True):
    now = datetime.now(timezone.utc)
    selection, claims, ledger = active(root, now)
    check_domain(root, selection)
    entities, candidates = registry(root)
    product = compile_records(entities, claims, schema(root, "profile"))
    product.update(evidence=ledger, selection=selection, schema="1.0.0")
    admitted = {row["id"] for row in product["records"]}
    for entry in candidates.values():
        require((entry["entity"] in admitted) == (entry["disposition"] in {"admitted", "duplicate"}),
                "disposition inconsistent with selection")
    coverage = dict(cutoff=selection["research_cutoff"], source=selection["source_commit"],
                    method="research/scope.md", exclusions=selection["exclusions"],
                    candidates=list(candidates.values()), selected=sorted(admitted),
                    withheld=sorted(set(entities) - admitted), predecessors=[],
                    observed={row["id"]: sorted(k for k, v in row["facts"].items() if v is not None)
                              for row in product["records"]})
    # These contracts describe compiled products. Domain inputs retain the
    # original selection's inventory and digest.
    for title, document in (("records", product), ("coverage", coverage)):
        contract = read(root / f"schemas/products/{title}.json")
        Draft202012Validator.check_schema(contract)
        Draft202012Validator(contract).validate(document)

    snapshot = f"registry/coverage/snapshots/{selection['release']}.json"
    coverage_bytes = encode(coverage)
    outputs = {"export/records.json": encode(product),
               "registry/coverage/current.json": coverage_bytes, snapshot: coverage_bytes}

    # Reject a stale snapshot before updating either mutable file. Exclusive
    # creation also avoids replacing a snapshot created after this check.
    frozen = root / snapshot
    if check:
        for name, data in outputs.items():
            require((root / name).read_bytes() == data, "stale output " + name)
    else:
        if frozen.exists():
            require(frozen.read_bytes() == coverage_bytes, "stale output " + snapshot)
        else:
            frozen.parent.mkdir(parents=True, exist_ok=True)
            with frozen.open("xb") as stream:
                stream.write(coverage_bytes)
        for name, data in outputs.items():
            if name != snapshot:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
    if report:
        for name, data in outputs.items():
            print(sha256(data).hexdigest(), name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    generate(Path.cwd(), parser.parse_args().check)
