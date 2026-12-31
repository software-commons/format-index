"""Offline Format Index host. No package-supplied code runs here."""
from copy import deepcopy

from commons_engine import Engine, VERSION, digest, encode, read_package
from commons_engine.algorithms import require

ADAPTER = ("map", "validate", "identify")
RESERVED = {"unknown", "inapplicable", "n/a", "unresolved", "unsupported"}


def metadata(value):
    require(isinstance(value, str) and value.strip() and value.strip().casefold() not in RESERVED,
            "expected nonblank, available metadata")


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
