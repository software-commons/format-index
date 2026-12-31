"""Offline Format Index host. No package-supplied code runs here."""
from copy import deepcopy

from commons_engine import Engine, VERSION, digest, encode, read_package
from commons_engine.algorithms import dependency_order, require

ADAPTER = ("map", "validate", "identify")
RESERVED = {"unknown", "inapplicable", "n/a", "unresolved", "unsupported"}

# Frozen FI-1 registry and scope. The offline host has no catalog checkout.
FI1_SOURCE = "5cdd22920b37c0ae1fab1a29a0dc106876559582"
FI1_PROFILES = {
    "f03d5dde143b8440ea149101faf5b5dc0": ("odt-old", "odf", "1.2"),
    "f1fe0d582104344b483936f1b15045fb3": ("csv-absent", "csv", "RFC4180"),
    "f33c90ca1de8549cbafa7c6551863abf3": ("json", "json", "RFC8259"),
    "f34a92ec50b6646308fd8e1391e2c0231": ("xml", "xml", "1.0-fifth"),
    "f4d03b3ceab7a41fcb639ef50901920a2": ("avro-old", "avro", "1.11.3"),
    "f61f7b1a71b344fc0af8a8f460dc27153": ("ods", "odf", "1.3"),
    "f64e1cbe2bf09460cb572eab3992dd3e5": ("odt", "odf", "1.3"),
    "f806984f95efb47209e5a499fe5b2986b": ("csv-present", "csv", "RFC4180"),
    "fe13643219fe54dd6bfe34c6a851f0df7": ("avro-new", "avro", "1.12.0"),
}
# Exact labels and sorted aliases are lookup keys in the frozen edition.
FI1_NAMES = {
    "odt-old": ("OpenDocument text 1.2 package", ("ODF", "ODT")),
    "csv-absent": ("CSV (header absent)", ("CSV", "RFC 4180")),
    "json": ("JSON interchange (RFC 8259)", ("JSON", "RFC 8259")),
    "xml": ("XML 1.0 (Fifth Edition)", ("XML", "XML 1.0")),
    "avro-old": ("Apache Avro 1.11.3 binary", ("Apache Avro", "Avro")),
    "ods": ("OpenDocument spreadsheet 1.3 package", ("ODF", "ODS")),
    "odt": ("OpenDocument text 1.3 package", ("ODF", "ODT")),
    "csv-present": ("CSV (header present)", ("CSV", "RFC 4180")),
    "avro-new": ("Apache Avro 1.12.0 binary", ("Apache Avro", "Avro")),
}
# Extension, media type and header from each selected profile claim.
# The projection represents an unassessed field with a cited null.
FI1_HINTS = {
    "odt-old": (".odt", "application/vnd.oasis.opendocument.text", None),
    "csv-absent": (".csv", "text/csv", "absent"),
    "json": (".json", "application/json", None),
    "xml": (".xml", "application/xml", None),
    "avro-old": (None, None, None),
    "ods": (".ods", "application/vnd.oasis.opendocument.spreadsheet", None),
    "odt": (".odt", "application/vnd.oasis.opendocument.text", None),
    "csv-present": (".csv", "text/csv", "present"),
    "avro-new": (None, None, None),
}
FI1_LINKS = {
    ("csv-present", "variant-of", "csv-absent"),
    ("ods", "variant-of", "odt"),
    ("avro-new", "successor-of", "avro-old"),
    ("odt", "successor-of", "odt-old"),
}


def metadata(value):
    require(isinstance(value, str) and value.strip() and value.strip().casefold() not in RESERVED,
            "expected nonblank, available metadata")


def _check_projection(doc):
    """Check raw observations before any evidence masking or operation dispatch."""
    fields = doc["schema"]["fields"]
    require(all(fields.get(name) == "strings" for name in ("expresses", "excludes")),
            "expected capability lists")
    rows = {row["id"]: row for row in doc["records"]}
    for key, row in rows.items():
        yes, no = (row["facts"][name]["value"] or [] for name in ("expresses", "excludes"))
        for terms in (yes, no):
            require(len(set(terms)) == len(terms), f"duplicate distinction in {key}")
            for term in terms:
                metadata(term)
        require(set(yes).isdisjoint(no), f"contradictory expressibility in {key}")
        for link in row["links"]:
            require("external" not in link and link["relation"] in ("variant-of", "successor-of"),
                    f"unsupported link from {key}")
    dependency_order({key: [link["id"] for link in row["links"]] for key, row in rows.items()})

    if doc["source"] != FI1_SOURCE and FI1_PROFILES.keys().isdisjoint(rows):
        return
    require(rows.keys() == FI1_PROFILES.keys(), "changed FI-1 inventory")
    if doc["source"] != FI1_SOURCE:
        # tools.project.build without a selection uses this exact content digest.
        content = {"records": doc["records"], "evidence": doc["evidence"]}
        require(doc["source"] == digest(encode(content)), "unexpected FI-1 source")
    links = set()
    for key, (name, family, edition) in FI1_PROFILES.items():
        row = rows[key]
        require((row["label"], tuple(row["aliases"])) == FI1_NAMES[name],
                f"changed identity names for {key}")
        claim = "profile-" + name
        require(row["evidence"] == [claim], f"changed identity evidence for {key}")
        entry = doc["evidence"][claim]
        require(entry["locator"] == "sces:claim/" + claim and entry["revision"] == "1",
                f"changed identity claim for {key}")
        extension, media_type, header = FI1_HINTS[name]
        for field, value in (("profile", name), ("family", family), ("edition", edition),
                             ("extension", extension), ("media_type", media_type), ("header", header)):
            require(row["facts"].get(field) == {"value": value, "evidence": [claim]},
                    f"changed identity field {key}.{field}")
        for link in row["links"]:
            peer = FI1_PROFILES[link["id"]][0]
            require(set(link["evidence"]) == {claim, "profile-" + peer}, f"changed link evidence for {key}")
            links.add((name, link["relation"], peer))
    require(links == FI1_LINKS, "changed FI-1 links")


def observations(engine, doc, inactive):
    """Translate a validated product to the adapter API, respecting field availability."""
    for record in doc["records"]:
        if record["id"] in inactive:
            continue
        result = engine.run("get", id=record["id"])
        require(result["value"] is not None, "record retrieval unavailable")
        unavailable = {entry["field"] for entry in result["unknown"]}
        facts = result["value"]["facts"]
        available = {key: None if key in unavailable else item["value"] for key, item in facts.items()}
        # The rule tests exclusions first. If that field is unavailable,
        # preserve observed matches for explanation. The adapter still
        # requires an available exclusion list before affirming support.
        if available.get("expresses") and available.get("excludes") is not None:
            available["expresses"] = [term for term in available["expresses"]
                                      if engine.run("express", id=record["id"], distinction=term)["value"]
                                      == "expressible"]
        yield dict(id=record["id"], evidence=record["evidence"],
                   facts=available,
                   bindings={key: item["evidence"] for key, item in facts.items()})


def execute(path, request, *, sha256=None):
    require(VERSION == "1.1.1", "expected Commons Engine 1.1.1")
    doc = read_package(path)
    engine = Engine(doc, sha256=sha256)
    require(doc["schema"]["id"] == "format-index/profile" and doc["schema"]["edition"] == "1.0.0",
            "unsupported Format Index schema")
    _check_projection(doc)
    require(isinstance(request, dict), "expected a JSON object")
    args = request.copy()
    name = args.pop("operation", None)
    metadata(name)
    if name == "describe":
        require(not args, "describe takes no arguments")
        return {**engine.describe(), "adapter_operations": list(ADAPTER)}
    if name in ADAPTER:
        from format_index import mapping

        require(getattr(mapping, "VERSION", None) == "1.1.4", "unsupported installed adapter version")
        require(doc["dataset"] == "format-index" and doc["edition"] == "1.0.0",
                "unsupported adapter dataset or edition")
        require(doc["rules"]["edition"] == "1.1.0", "unsupported adapter rule edition")
        require(doc["evidence"].get("format-operation-policy") == {
            "status": "policy", "locator": "client/README.md#operation-contract", "revision": "2"
        }, "unavailable adapter policy")
        inactive = {
            row["id"]: row["evidence"] for row in doc["records"]
            if any(doc["evidence"][key]["status"] not in {"supported", "provisional", "policy"}
                   for key in row["evidence"])
        }
        ids = [args.get(key) for key in ("source", "target", "profile")]
        if name == "identify" and isinstance(args.get("hints"), dict):
            for value in args["hints"].values():
                metadata(value)
            ids.append(args["hints"].get("id"))
        for key in ids:
            if isinstance(key, str):
                require(key not in inactive, f"unavailable identity evidence: {key}")
        result = mapping.evaluate(request, list(observations(engine, doc, inactive)))
        require(result.get("adapter") == mapping.VERSION, "adapter response version mismatch")
        return dict(result, identity=engine.identity, input_sha256=digest(encode(request)),
                    unavailable_identities=inactive, evidence=doc["evidence"])
    if name == "filter":
        switches = dict.fromkeys(engine.describe()["operations"][name]["inputs"], False)
        for key, values in args.items():
            require(key in {s.partition("=")[0] for s in switches}, f"unsupported filter field {key}")
            require(isinstance(values, list), f"{key} requires a list of alternatives")
            for value in values:
                metadata(value)
                selector = f"{key}={value}"
                require(selector in switches, f"unsupported filter alternative {selector}")
                switches[selector] = True
        args = switches
    if name == "express":
        metadata(args.get("distinction"))
    result = engine.run(name, **args)
    return {**result, "inputs": deepcopy(args), "request": deepcopy(request)}
