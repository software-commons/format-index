"""Build the interpretation product from the governed export."""
import argparse
from pathlib import Path

from commons_engine import Engine, VERSION, digest, encode, parse
from commons_engine.algorithms import dependency_order, require

if __package__:
    from .reference_cases import cases
else:
    from reference_cases import cases

STANDARD = "2db0a594e7dbc50c62659c9e306e9c2e3c48a0da"
BASIS = "format-operation-policy"
RELATIONS = ("variant-of", "successor-of")
SETS = ("expresses", "excludes")
SELECTORS = ("family", "edition", "profile", "extension", "media_type")
RESERVED = {"unknown", "inapplicable", "n/a", "unresolved", "unsupported"}


def operation(kind, explanation, **definition):
    return dict(kind=kind, explanation=explanation, evidence=[BASIS], **definition)


def combine(operator, terms):
    """Group associative booleans without flattening mixed expressions."""
    require(terms and operator in ("all", "any"), "empty or unsupported condition")
    if len(terms) > 256:
        return combine(operator, [{operator: terms[i:i + 256]} for i in range(0, len(terms), 256)])
    return {operator: terms}


def filters(rows):
    inputs, clauses = {}, []
    for name in SELECTORS:
        values = sorted({row["facts"][name]["value"] for row in rows} - {None})
        if not values:
            continue
        selected, matches = [], []
        for value in values:
            key = f"{name}={value}"
            inputs[key] = "boolean"
            selected.append({"input": key})
            matches.append({"all": [{"input": key}, {"eq": [{"field": name}, {"const": value}]}]})
        # Lazy branch prevents omitted fields contributing gaps or negative verdicts.
        clauses.append({"if": [combine("any", selected), combine("any", matches), {"const": True}]})
    return operation("filter", "Match one selected alternative per field. All false omits that field.",
                     inputs=inputs, expression=combine("all", clauses))


def rules(fields, rows):
    def contains(name):
        return {"contains": [{"field": name}, {"input": "distinction"}]}

    return {
        "get": operation("get", "Exact ID, otherwise unique folded label or alias. Returns raw observations."),
        "search": operation("search", "Literal substring of ID, label or alias, ignoring case. Empty enumerates."),
        "compare": operation("compare", "Compare each observed field exactly. Missing values have no equality.",
                             fields=sorted(fields)),
        **{rel: operation("traverse", f"Follow only explicit {rel} links, one step.", relation=rel)
           for rel in RELATIONS},
        "filter": filters(rows),
        "express": operation("rule", "An explicit exclusion rules out this distinction. Otherwise require explicit "
                             "support. Consult profile constraints before applying a mapping.",
                             inputs={"distinction": "string"}, output="string",
                             expression={"if": [contains("excludes"), {"const": "excluded"},
                                                {"if": [contains("expresses"), {"const": "expressible"},
                                                        {"const": "unresolved"}]}]}),
    }


def names(values):
    require(isinstance(values, list) and all(isinstance(x, str) and x.strip() for x in values)
            and len(values) == len(set(values)), "expected unique nonempty names")
    return sorted(values)


def project(row):
    aliases = names(row["aliases"])
    for name in [row["label"], *aliases]:
        require(isinstance(name, str) and name.strip() and name.strip().casefold() not in RESERVED,
                "blank or reserved identity name")
    bindings = row["bindings"]
    facts = {}
    for key, value in row["facts"].items():
        if key in SETS:
            if value is not None:
                value = names(value)
                require(not RESERVED.intersection(x.casefold().strip() for x in value), "reserved distinction")
        elif value is not None:
            require(isinstance(value, str) and value.strip() and value.strip().casefold() not in RESERVED,
                    f"invalid metadata {row['id']}.{key}")
        facts[key] = {"value": value, "evidence": names(bindings[key])}
    yes, no = (facts[k]["value"] for k in SETS)
    require(not set(yes or ()).intersection(no or ()), "contradictory expressibility")
    links = []
    for link in row["links"]:
        require(link["relation"] in RELATIONS, "undeclared relationship")
        links.append({"relation": link["relation"], "id": link["target"], "evidence": names(link["evidence"])})
    # A separate fact-only citation is not a premise of an unrelated observation.
    identity = set()
    for field in ("label", "aliases", "family", "edition", "profile"):
        require(bindings[field], f"unbound identity field {field}")
        identity.update(names(bindings[field]))
    require(identity <= set(names(row["evidence"])), "unlisted identity citation")
    return dict(id=row["id"], label=row["label"], aliases=aliases, facts=facts,
                links=sorted(links, key=lambda x: (x["relation"], x["id"])), evidence=sorted(identity))


def build(records, evidence, operations=None, *, publication=None):
    require(VERSION == "1.1.1", "install the pinned Commons Engine 1.1.1")
    require(records and BASIS not in evidence, "empty inventory or reserved evidence key")
    rows = sorted(map(project, records), key=lambda row: row["id"])
    dependency_order({r["id"]: [x["id"] for x in r["links"]] for r in rows})
    fields = {k: "strings" if k in SETS else "string" for k in rows[0]["facts"]}
    ops = rules(fields, rows)
    for name, op in (operations or {}).items():
        require(name not in ops, f"duplicate operation {name}")
        ops[name] = op
    ledger = {k: {attr: v[attr] for attr in ("locator", "revision", "status")} for k, v in evidence.items()}
    ledger[BASIS] = dict(locator="client/README.md#operation-contract", revision="2", status="policy")
    if publication is None:
        publication = dict(dataset="format-index", dataset_version="1.0.0",
                           source_commit=digest(encode({"records": rows, "evidence": ledger})))
    else:
        selected = {(f"sces:claim/{ref['id']}", str(ref["revision"])) for ref in publication["claims"]}
        mapped = [(v["locator"], v["revision"]) for v in ledger.values() if v["status"] == "supported"]
        require(mapped and len(mapped) == len(set(mapped)) == len(publication["claims"])
                and set(mapped) == selected, "SCES mapping differs from selection")
    document = {
        "contract": "software-commons/1.0", "dataset": publication["dataset"],
        "edition": publication["dataset_version"], "source": publication["source_commit"],
        "requires": sorted({op["kind"] for op in ops.values()}),
        "coverage": {
            "scope": "Structured record exchange under the listed editions and profile constraints",
            "limitations": ["Only listed distinctions are assessed. Raw observations do not imply approval.",
                            "Consult export/records.json for identity bindings, source scope and exceptions."],
            "exclusions": {"product": "Implementation behavior belongs to Integration.",
                           "conversion": "No general converter or solver for arbitrary schemas.",
                           "mapping": "Instance and pair checks require the separate Format adapter."},
        },
        "schema": {"id": "format-index/profile", "edition": "1.0.0", "fields": fields},
        "rules": {"edition": "1.1.0", "operations": ops},
        "records": rows, "evidence": ledger,
    }
    Engine(document)
    return document


def workflow(report):
    return f"""name: Actionable knowledge
on:
  pull_request:
  merge_group:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  qualification:
    uses: software-commons/.github/.github/workflows/knowledge.yml@{STANDARD}
    with:
      standard: "{STANDARD}"
      report-sha256: "{digest(report)}"
""".encode()


def generate(root, check=False):
    if (root / "sces/publication.json").exists():
        # A matching selection header cannot establish that the export still
        # describes the selected registry. Verify it before using its rows.
        if __package__:
            from .catalog import generate as verify_catalog
        else:
            from catalog import generate as verify_catalog
        verify_catalog(root, check=True, report=False)
    data = parse((root / "export/records.json").read_bytes())
    selection = root / "sces/publication.json"
    publication = parse(selection.read_bytes()) if selection.exists() else None
    require(data.get("selection") == publication, "stale export selection")
    require(data.get("schema", "1.0.0") == "1.0.0", "unsupported export schema")
    doc = build(data["records"], data["evidence"], publication=publication)
    outputs = {"knowledge/knowledge.json": encode(doc), "knowledge/cases.json": encode(cases(doc))}
    if publication:
        release = publication["release"]
        require(release.isascii() and release.replace("-", "").isalnum(), "invalid release path")
        report = (root / "sces/releases" / release / "qualification.json").read_bytes()
        qa = parse(report)
        require(qa["synthetic"] is False and qa["outcome"] == "structure-and-recorded-review-qualified"
                and all(qa[k] == v for k, v in publication.items())
                and not (root / "sces/advisories" / f"{release}.json").exists(), "inactive selection")
        outputs[".github/workflows/knowledge-ci.yml"] = workflow(report)
    for relative, content in outputs.items():
        path = root / relative
        if check:
            require(path.read_bytes() == content, f"stale product: {relative}")
        else:
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(content)
        print(digest(content), relative)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    generate(Path.cwd(), parser.parse_args().check)
