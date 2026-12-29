"""Reference answers using set membership and direct observations, without a reader.

Category labels schedule coverage. For retrieval and traversal, errors cannot be
encoded by the common case schema. Side tests cover failures and cycles.
"""
from commons_engine import digest, encode


LABELS = ("positive", "negative", "boundary", "conflict")


def cases(doc):
    rows = doc["records"]
    indexed = {r["id"]: r for r in rows}
    ledger = doc["evidence"]
    out = []

    def add(operation, label, inputs, result, *, refs=(), missing=False):
        states = {ledger[k]["status"] for k in refs}
        status = "unqualified"
        if missing or states - {"supported", "policy", "provisional"}:
            status = "unresolved"
        if "conflicting" in states:
            status = "conflicting"
        expect = {"status": status}
        if operation in ("get", "compare"):
            expect["sha256"] = digest(encode(result))
        else:
            expect["value"] = result
        out.append(dict(operation=operation, case=label, inputs=inputs, expect=expect))

    def raw(row, name):
        return row["facts"][name]["value"]

    def read(row, name, refs):
        keys = [*row["evidence"], *row["facts"][name]["evidence"]]
        refs.update(keys)
        if all(ledger[key]["status"] in {"supported", "policy", "provisional"} for key in keys):
            return raw(row, name)
        return None

    owners = {}
    for row in rows:
        for name in (row["label"], *row["aliases"]):
            owners.setdefault(name.casefold(), set()).add(row["id"])
    shared = next(name for name in sorted(owners) if len(owners[name]) > 1)
    collision, peer = sorted(owners[shared])[:2]
    gap = next(row["id"] for row in rows if any(raw(row, name) is None for name in row["facts"]))

    def compare(row, other, label):
        refs = set()
        result = {}
        for name in row["facts"]:
            a, b = read(row, name, refs), read(other, name, refs)
            result[name] = dict(left=a, right=b, equal=None if None in (a, b) else a == b)
        add("compare", label, {"left": row["id"], "right": other["id"]}, result, refs=refs,
            missing=any(v["equal"] is None for v in result.values()))

    compare(indexed[collision], indexed[peer], "conflict")
    compare(indexed[gap], indexed[gap], "boundary")
    for row in rows:
        key = row["id"]
        different = next(other for other in rows if raw(row, "family") != raw(other, "family")
                         and (key, other["id"]) != (collision, peer))
        compare(row, different, "negative")
        if key != gap:
            compare(row, row, "positive")
        refs = set(row["evidence"])
        vals = [read(row, k, refs) for k in row["facts"]]
        for link in row["links"]:
            refs.update(link["evidence"])
        add("get", "conflict" if key == collision else "positive", {"id": key}, row,
            refs=refs, missing=None in vals)
        if key == gap:
            add("get", "negative", {"id": row["label"]}, row, refs=refs, missing=True)
            add("get", "boundary", {"id": row["label"].swapcase()}, row, refs=refs, missing=True)
        for rel in ("variant-of", "successor-of"):
            linked = []
            refs = set(row["evidence"])
            for link in row["links"]:
                if link["relation"] == rel:
                    target = indexed[link["id"]]
                    refs.update(link["evidence"], target["evidence"])
                    linked.append(dict(link=link, resolved=True, label=target["label"]))
            add(rel, "positive" if linked else "negative", {"id": key}, linked, refs=refs)
            if key == collision:
                add(rel, "conflict", {"id": row["label"]}, linked, refs=refs)
            if key == peer:
                add(rel, "boundary", {"id": row["label"].swapcase()}, linked, refs=refs)
            if row is rows[0] and not any(edge["relation"] == rel for r in rows for edge in r["links"]):
                # No real positive edge in this edition. Verify named lookup only.
                add(rel, "positive", {"id": row["label"] if key != collision else row["label"].swapcase()},
                    linked, refs=refs)

        terms = sorted(set((raw(row, "expresses") or []) + (raw(row, "excludes") or [])))
        outside = "outside-fi-1"
        while outside in terms:
            outside += ":other"
        mismatch = next((t.swapcase() for t in terms if t.swapcase() not in terms
                         and t.swapcase() != outside), None)
        for term in [*terms, outside] + ([mismatch] if mismatch else []):
            refs = set()
            no = read(row, "excludes", refs)
            verdict = None
            if no is not None:
                if term in no:
                    verdict = "excluded"
                else:
                    yes = read(row, "expresses", refs)
                    if yes is not None:
                        verdict = "expressible" if term in yes else "unresolved"
            kind = {"expressible": "positive", "excluded": "negative"}.get(
                verdict, "conflict" if term == mismatch else "boundary")
            add("express", kind, {"id": key, "distinction": term}, verdict, refs=refs, missing=verdict is None)

    ordered = sorted(rows, key=lambda r: (r["label"].casefold(), r["id"]))
    queries = [rows[0]["id"], "outside-fi-1", "", shared]
    for label, q in zip(LABELS, queries):
        matches = [r for r in ordered if any(q.casefold() in term.casefold()
                                            for term in (r["id"], r["label"], *r["aliases"]))]
        add("search", label, {"query": q}, [r["id"] for r in matches],
            refs=[key for r in matches for key in r["evidence"]])

    family = next(raw(row, "family") for row in rows if raw(row, "family"))
    profile = next(raw(row, "profile") for row in rows if raw(row, "profile") and raw(row, "family") != family)
    tests = [{"family": [family]}, {"profile": [profile]}, {}, {"family": [family], "profile": [profile]}]
    for label, criteria in zip(LABELS, tests):
        result = {"matched": [], "excluded": [], "unresolved": []}
        refs = set()
        gap = False
        for row in rows:
            refs.update(row["evidence"])
            values = {name: read(row, name, refs) for name in criteria}
            gap |= None in values.values()
            if any(v is not None and v not in criteria[k] for k, v in values.items()):
                bucket = "excluded"
            elif None in values.values():
                bucket = "unresolved"
            else:
                bucket = "matched"
            result[bucket].append(row["id"])
        args = {key: key.partition("=")[2] in criteria.get(key.partition("=")[0], [])
                for key in doc["rules"]["operations"]["filter"]["inputs"]}
        add("filter", label, args, result, refs=refs, missing=gap)
    return out
