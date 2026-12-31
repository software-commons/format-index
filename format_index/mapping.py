"""Format Index 1.1 adapter for explicit, bounded consumer contracts."""

import csv
import io
import json
import re
import unicodedata
from datetime import datetime, timezone
from decimal import Decimal

VERSION = "1.1.5"


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def require_csv_field_size_limit(expected):
    """Check a saved CSV limit without changing the interpreter's parser settings."""
    _require(type(expected) is str and expected == str(csv.field_size_limit()),
             "CSV field size limit mismatch")


def require_unicode_version(expected):
    """Check the saved NFC database version before replaying a mapping."""
    _require(type(expected) is str and expected == unicodedata.unidata_version,
             "Unicode database version mismatch")


def _keys(obj, required, optional=()):
    _require(isinstance(obj, dict) and set(required) <= obj.keys() <= set(required) | set(optional),
             f"expected keys {required} and optional keys {optional}")


def _text(value):
    _require(isinstance(value, str) and value.strip(), "expected nonblank string")
    return value


RESERVED = {"unknown", "inapplicable", "n/a", "unresolved", "unsupported"}


def _metadata(value):
    _require(_text(value).strip().casefold() not in RESERVED, "expected available metadata")
    return value


def _names(value, allow_empty=False):
    _require(isinstance(value, list) and (allow_empty or value), "expected list")
    _require(len({_text(v) for v in value}) == len(value), "duplicate name")


def _data(value):
    if isinstance(value, dict):
        for name, item in value.items():
            _require(isinstance(name, str), "expected string key")
            _data(name)
            _data(item)
    elif isinstance(value, list):
        for item in value:
            _data(item)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif type(value) is int:
        _require(abs(value) <= 9007199254740991, "non-portable integer")
    else:
        _require(value is None or type(value) is bool, "non-portable value")


def _check(field, expected, supplied, verdict, role, reason, evidence, **details):
    return dict(field=field, expected=expected, supplied=supplied, verdict=verdict,
                role=role, reason=reason, evidence=sorted(set(evidence)), **details)


def _result(request, scope, checks, order):
    verdict = next(v for v in order if any(c["verdict"] == v for c in checks))
    # Snapshot both JSON trees without sharing quoted values or imposing
    # deepcopy's lower recursion limit on nested extension fields.
    return dict(operation=request["operation"], request=json.loads(json.dumps(request)), verdict=verdict,
                scope=scope, checks=json.loads(json.dumps(checks)), qualified=False, adapter=VERSION)


def _record(records, key):
    _require(_metadata(key) in records, "unknown profile id")
    _require(records[key].get("evidence"), "missing profile identity evidence")
    return records[key]


def _hint(record, name, supplied):
    observed = record["id"] if name == "id" else record["facts"].get(name)
    evidence = record["evidence"] if name == "id" else record["bindings"].get(name)
    reason = None
    if name == "header":
        # Null outside CSV is not a declaration of header absence.
        family = record["facts"].get("family")
        basis = record["bindings"].get("family")
        if not family or not basis:
            evidence = []
        elif family != "csv":
            reason, evidence = "outside-csv", basis
        elif evidence:
            evidence = [*basis, *evidence]
    if not record.get("evidence") or not evidence:
        status = "unknown"
    elif reason == "outside-csv":
        status = "mismatch"
    elif not observed:
        status = "unknown"
    else:
        status = "match" if supplied == observed else "mismatch"
    return _check(name, None if status == "unknown" else observed, supplied,
                  status, "hint", reason or status, evidence or [], candidate=record["id"])


def _identify(request, records):
    _keys(request, ["operation", "hints"])
    hints = request["hints"]
    _keys(hints, [], ["family", "edition", "profile", "extension", "media_type", "id", "header"])
    _require(hints, "no hints")
    for value in hints.values():
        _metadata(value)
    if "header" in hints:
        _require(hints["header"] in ("present", "absent"), "expected header present or absent")
    if "id" in hints:
        _record(records, hints["id"])
    checks, possible, definite = [], [], []
    supported, rejected = set(), []
    for key, record in sorted(records.items()):
        row = [_hint(record, name, value) for name, value in sorted(hints.items())]
        checks.extend(row)
        supported.update(c["field"] for c in row if c["verdict"] == "match")
        rejected.append({c["field"] for c in row if c["verdict"] == "mismatch"})
        if not rejected[-1]:
            possible.append(key)
            if all(c["verdict"] == "match" for c in row):
                definite.append(key)
    if not possible:
        # A novel token cannot supply a contradiction. The known subset
        # must itself exclude every candidate, unless an exact ID binds it.
        incompatible = len(supported) >= 2 and all(supported & failures for failures in rejected)
        if incompatible or "id" in hints:
            verdict, reason = "conflict", "conflicting-hints"
        else:
            verdict, reason = "unsupported", "outside-inventory"
    elif len(definite) > 1:
        verdict, reason = "ambiguous", "shared-hint"
    elif possible != definite:
        verdict, reason = "unknown", "incomplete-metadata"
    elif "id" in hints or "profile" in hints:
        verdict, reason = "resolved", "explicit-profile"
    elif "header" in hints and len(hints) > 1:
        verdict, reason = "resolved", "csv-header"
    else:
        verdict, reason = "narrowed", "hint-only"
    checks.append(_check("identity", "consistent identity or scoped CSV header",
                         hints, verdict, "resolution", reason, [], candidates=possible))
    return dict(_result(request, "inventory metadata only", checks, [verdict]),
                candidates=possible)


_DECIMAL = re.compile(r"-?(0|[1-9][0-9]*)(?:\.([0-9]+))?")
_TIMESTAMP = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-5][0-9]:[0-5][0-9]"
    r"(?:\.[0-9]{1,6})?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _normalize(value, comparison):
    if comparison in ("exact", "fixed-width"):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    if not isinstance(value, str):
        raise ValueError
    if comparison == "nfc":
        return unicodedata.normalize("NFC", value)
    if comparison == "utf8":
        return value.encode("utf-8")
    if comparison == "decimal" and _DECIMAL.fullmatch(value):
        return Decimal(value)
    if comparison == "instant" and _TIMESTAMP.fullmatch(value) and not value.endswith("-00:00"):
        return datetime.fromisoformat(value).astimezone(timezone.utc)
    raise ValueError


def _state(obj, name):
    return {"present": True, "value": obj[name]} if name in obj else {"present": False}


def _mapping(request, records):
    _keys(request, ["operation", "source", "target", "required", "rows"])
    source = _record(records, request["source"])
    target = _record(records, request["target"])
    rows, requirements = request["rows"], request["required"]
    _require(isinstance(rows, list) and rows and isinstance(requirements, list) and requirements,
             "supply a nonempty mapping table and requirements")
    seen = {}
    for row in rows:
        _keys(row, ["input", "output"])
        _require(all(isinstance(obj, dict) for obj in row.values()), "rows require records")
        key = json.dumps(row["input"], sort_keys=True)
        output = json.dumps(row["output"], sort_keys=True)
        _require(seen.setdefault(key, output) == output, "nonfunctional mapping table")

    checks, replay = [], {}
    for requirement in requirements:
        _keys(requirement, ["field", "comparison"], ["target_field", "width", "capability"])
        field, mode = _text(requirement["field"]), requirement["comparison"]
        dest = _text(requirement.get("target_field", field))
        _require(mode in ("fixed-width", "exact", "nfc", "decimal", "instant", "utf8"),
                 "unsupported comparison")
        if mode == "nfc":
            replay.setdefault("unicode_version", unicodedata.unidata_version)
        width = requirement.get("width")
        if mode == "fixed-width":
            _require(type(width) is int and 1 <= width <= 15, "width must be 1..15")
        else:
            _require("width" not in requirement, "width only applies to fixed-width")
        if "capability" in requirement:
            cap = _metadata(requirement["capability"])
            # Keep the references that explain a gap separate from the
            # evidence of available observations. Never match a masked value.
            bindings = {k: sorted(target["bindings"].get(k) or [])
                        for k in ("expresses", "excludes")}
            available = [k for k in bindings if isinstance(target["facts"].get(k), list) and bindings[k]]
            matches = [k for k in available if cap in target["facts"][k]]
            verdict, reason = {
                ("expresses",): ("preserved", "included-capability"),
                ("excludes",): ("lossy", "excluded-capability"),
                (): ("unknown", "unresolved-capability"),
            }.get(tuple(matches), ("unknown", "conflicting-capability"))
            if "excludes" not in available:
                verdict, reason = "unknown", "unresolved-capability"
            checks.append(_check(field, cap, matches, verdict, "representation", reason,
                                 [e for k in available for e in bindings[k]],
                                 available=available, bindings=bindings))
        groups = {}
        for index, row in enumerate(rows):
            left, right = row["input"], row["output"]
            before, after = _state(left, field), _state(right, dest)
            details = dict(row=index, rule=requirement)
            presence_changed = before["present"] != after["present"]
            if presence_changed:
                checks.append(_check(field, before, after, "lossy", "mapping",
                                     "omitted" if before["present"] else "introduced", [], **details))
            try:
                original = (True, _normalize(left[field], mode)) if field in left else (False,)
                encoded = json.dumps(after, sort_keys=True)
                prior, witness = groups.setdefault(encoded, (original, index))
                if prior != original:
                    checks.append(_check(field, [rows[witness]["input"], left], after,
                                         "lossy", "mapping", "collision", [],
                                         witnesses=[witness, index], **details))
                if presence_changed:
                    continue
                if mode == "fixed-width":
                    if not isinstance(left.get(field), str) or not re.fullmatch(
                            rf"[0-9]{{{width}}}", left[field]):
                        raise ValueError
                    number = right.get(dest)
                    if type(number) is not int or not 0 <= number < 10**width:
                        verdict, reason = "lossy", "invalid-inverse"
                    elif left[field] == str(number).zfill(width):
                        verdict, reason = "preserved", "equal"
                    else:
                        verdict, reason = "lossy", "changed"
                elif dest not in right or original[1] == _normalize(right[dest], mode):
                    verdict, reason = "preserved", "equal"
                else:
                    verdict, reason = "lossy", "changed"
            except (ValueError, OverflowError):
                verdict, reason = "unknown", "outside-domain"
            checks.append(_check(field, before, after, verdict, "mapping", reason, [], **details))
    if replay:
        require_unicode_version(replay["unicode_version"])
    return dict(_result(request, "all entries in supplied finite table only", checks,
                        ["lossy", "unknown", "preserved"]),
                identity_evidence={r["id"]: list(r["evidence"]) for r in (source, target)},
                product_behavior="unassessed", **replay)


def _rule(rule, nested=False):
    _require(isinstance(rule, dict), "expected a rule object")
    kind = _text(rule.get("kind"))
    fields = {
        "integer": ["min", "max"], "text": [], "enum": ["values"],
        "decimal": ["precision", "scale"], "record": ["fields", "required", "extensions"],
        "csv": ["delimiter", "columns"], "package": ["members"],
    }
    _require(kind in fields and not (nested and kind in ("record", "csv", "package")),
             "unsupported constraint")
    _keys(rule, ["kind", *fields[kind]], ["encoding"] if kind == "csv" else [])
    for name in ("min", "max", "precision", "scale", "columns"):
        if name in rule:
            _require(type(rule[name]) is int, f"expected integer {name}")
    if kind == "integer":
        _require(rule["min"] <= rule["max"], "invalid range")
    elif kind == "decimal":
        _require(0 <= rule["scale"] <= rule["precision"] and rule["precision"] > 0,
                 "invalid precision or scale")
    elif kind == "enum":
        values = rule["values"]
        _require(isinstance(values, list) and values, "expected enum values")
        _require(all(isinstance(v, str) and v for v in values), "expected nonempty strings")
        _require(len(set(values)) == len(values), "duplicate enum value")
    elif kind == "package":
        _names(rule["members"])
    elif kind == "csv":
        _require(rule["delimiter"] in (",", ";", "\t", "|") and rule["columns"] > 0,
                 "invalid dialect")
        if rule.get("encoding") is not None:
            _text(rule["encoding"])
    elif kind == "record":
        _require(rule["extensions"] in ("ignore", "reject", "preserve"), "extension policy")
        _require(isinstance(rule["fields"], dict), "expected fields")
        _names(rule["required"], allow_empty=True)
        _require(set(rule["required"]) <= rule["fields"].keys(), "undeclared required field")
        for name, sub in rule["fields"].items():
            _text(name)
            _rule(sub, nested=True)


def _validate(request, records):
    _keys(request, ["operation", "profile", "value", "rule"])
    profile = _record(records, request["profile"])
    rule, value = request["rule"], request["value"]
    _rule(rule)
    checks = []
    replay = {}

    def report(field, expected, supplied, verdict, reason, **extra):
        checks.append(_check(field, expected, supplied, verdict, "caller constraint", reason,
                             [], **extra))

    def scalar(name, rule, value):
        kind = rule["kind"]
        if kind == "integer":
            ok = type(value) is int and rule["min"] <= value <= rule["max"]
            reason = "in-range" if ok else "out-of-range" if type(value) is int else "wrong-type"
        elif kind == "enum":
            ok = value in rule["values"]
            reason = "listed" if ok else "not-listed"
        elif kind == "decimal":
            match = _DECIMAL.fullmatch(value) if isinstance(value, str) else None
            ok = (match and len(match[2] or "") == rule["scale"]
                  and len(match[1].lstrip("0")) <= rule["precision"] - rule["scale"])
            reason = "decimal-fit" if ok else "decimal-mismatch"
        else:
            ok = isinstance(value, str)
            reason = "text" if ok else "wrong-type"
        report(name, rule, value, "valid" if ok else "invalid", reason)

    kind = rule["kind"]
    if kind == "package":
        if value is None:
            report("$", rule, value, "unsupported", "uninspected")
        else:
            _require(isinstance(value, list), "supply an inspected member list")
            for name in value:
                _text(name)
            for name in rule["members"]:
                count = value.count(name)
                reason = "present" if count == 1 else "missing-member" if not count else "duplicate"
                report(name, 1, count, "valid" if count == 1 else "invalid", reason)
    elif kind == "csv":
        encoding = rule.get("encoding")
        if encoding is None or encoding.strip().casefold() in RESERVED:
            report("encoding", "utf-8", encoding, "unknown", "missing-encoding")
        elif encoding != "utf-8":
            report("encoding", "utf-8", encoding, "unsupported", "unsupported-encoding")
        # Input is already decoded. Type and dialect are independently testable.
        if not isinstance(value, str):
            report("$", "decoded text", value, "invalid", "wrong-type")
        else:
            table = []
            complete = False
            # Keep even limits outside the portable JSON integer range exact.
            replay["csv_field_size_limit"] = str(csv.field_size_limit())
            try:
                table.extend(csv.reader(io.StringIO(value, newline=""),
                                        delimiter=rule["delimiter"], strict=True))
                complete = True
            except csv.Error as error:
                if "field larger" in str(error):
                    report("$", rule, value, "unsupported", "parser-limit")
                else:
                    report("$", rule, value, "invalid", "malformed")
            require_csv_field_size_limit(replay["csv_field_size_limit"])
            # A later parser failure cannot erase completed records.
            bad_rows = [i for i, row in enumerate(table) if len(row) != rule["columns"]]
            if bad_rows or (complete and not table):
                report("$", rule, value, "invalid", "column-count", parsed=table,
                       complete=complete, rows=bad_rows)
            elif complete:
                report("$", rule, value, "valid", "parsed", parsed=table)
    elif kind == "record":
        if not isinstance(value, dict):
            report("$", rule, value, "invalid", "wrong-type")
        else:
            report("$", "object", "object", "valid", "matches")
            for name in sorted(set(rule["required"]) - value.keys()):
                report(name, rule["fields"][name], {"present": False}, "invalid", "required")
            for name, item in sorted(value.items()):
                if name in rule["fields"]:
                    scalar(name, rule["fields"][name], item)
                else:
                    policy = rule["extensions"]
                    report(name, policy, item, "invalid" if policy == "reject" else "valid",
                           {"ignore": "ignored", "reject": "forbidden", "preserve": "retained"}[policy])
    else:
        scalar("$", rule, value)
    return dict(_result(request, "one instance under caller rule only", checks,
                        ["invalid", "unknown", "unsupported", "valid"]),
                identity_evidence=list(profile["evidence"]), **replay)


def evaluate(request, records):
    """Evaluate against a validated list of projected records. Inputs must be JSON values."""
    _data(request)
    _require(isinstance(request, dict), "expected request")
    registry = {r["id"]: r for r in records}
    _require(registry and len(registry) == len(records), "empty or duplicate profile inventory")
    operations = {"identify": _identify, "map": _mapping, "validate": _validate}
    operation = _text(request.get("operation"))
    _require(operation in operations, "unsupported operation")
    return operations[operation](request, registry)
