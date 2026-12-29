"""Exercise the FI-1 consumer path using only the shipped package and client."""
import argparse
import sys

from commons_engine import encode
from commons_engine.algorithms import require

from . import execute


def rehearse(package, sha256=None):
    results = {}
    pin = execute(package, {"operation": "describe"}, sha256=sha256)["sha256"]

    def call(name, operation, **args):
        answer = execute(package, {"operation": operation, **args}, sha256=pin)
        results[name] = answer
        return answer

    def profile(token):
        matches = call(token, "filter", profile=[token])["value"]["matched"]
        require(len(matches) == 1, f"expected one {token} profile")
        return matches[0]

    source = profile("json")
    target = profile("csv-present")
    require(call("protocol", "express", id=target, distinction="text")["value"] == "expressible",
            "missing text representation")
    require(call("discovery", "identify", hints={"extension": ".csv"})["verdict"] == "ambiguous",
            "extension alone cannot decide")
    require(call("discriminator", "identify", hints={"extension": ".csv", "profile": "csv-present"})
            ["verdict"] == "resolved", "missing profile resolution")
    require(call("contradiction", "identify", hints={"extension": ".csv", "profile": "json"})
            ["verdict"] == "conflict", "inconsistent declarations")

    def transfer(name, verdict, comparison, capability, pairs):
        result = call(name, "map", source=source, target=target,
                      required=[dict(field="invoice", comparison=comparison, capability=capability)],
                      rows=[{"input": {"invoice": x}, "output": {"invoice": y}} for x, y in pairs])
        require(result["verdict"] == verdict, f"unexpected outcome for {name}")
        return result

    pair = [("00123", "00123"), ("123", "123")]
    transfer("integration", "preserved", "exact", "text", pair)
    transfer("unassessed", "unknown", "exact", "unassessed-detail", pair)
    loss = transfer("coercion", "lossy", "exact", "text", [("00123", 123), ("123", 123)])
    require(any(check["reason"] == "collision" and check["witnesses"] == [0, 1]
                for check in loss["checks"]), "missing witness pair")
    spelling = [("1.00", "1.0")]
    transfer("numeric", "preserved", "decimal", "text", spelling)
    lexical = transfer("lexical", "lossy", "exact", "text", spelling)
    require(any(check["reason"] == "changed" for check in lexical["checks"]),
            "missing explanation for lexical loss")
    old, new = profile("avro-old"), profile("avro-new")
    require(call("old", "get", id=old)["value"]["facts"]["edition"]["value"] == "1.11.3",
            "unexpected prior edition")
    require(call("new", "get", id=new)["value"]["facts"]["edition"]["value"] == "1.12.0",
            "unexpected successor")
    require(any(item["link"]["id"] == old for item in call("edge", "successor-of", id=new)["value"]),
            "missing edition link")
    return {"document": pin, "results": results}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", default="knowledge/knowledge.json")
    parser.add_argument("--sha256")
    args = parser.parse_args()
    sys.stdout.buffer.write(encode(rehearse(args.package, args.sha256)))
