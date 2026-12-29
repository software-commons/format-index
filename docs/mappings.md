# Explicit transfer contracts

Adapter 1.0.0 supplements the Commons Engine projection. The core interpreter compares typed facts and tests capabilities. It cannot group arbitrary input rows by output, apply Unicode or decimal equivalence, parse delimited text or test nested caller constraints. Install the adapter separately by copying the `format_index` directory onto the consumer's Python 3.11+ import path. No third-party dependencies are required. Invoke `from format_index.mapping import evaluate`, then `evaluate(request, records)` with the already validated projected record list. Every record must have its exact id, facts, field bindings and evidence keys. Do not pass unverified raw evidence, stale projections or mixed editions.

All requests are JSON objects with unique keys, Unicode scalar strings, portable integers and no floating-point numbers. The caller must reject duplicate keys before decoding. Invalid request shapes, unsupported rules and absent IDs raise ValueError. All results contain the request, scope, verdict, checks, adapter edition and qualified=false. An empty check evidence list denotes a caller stipulation or local calculation. The profile identity references are separate from that stipulation. Neither a successful sample nor a caller declaration establishes production conformance. No business meaning, real product support or release trust is inferred.

## Identify

```json
{"operation":"identify","hints":{"profile":"csv-present"}}
```

Apply nonempty exact, case-sensitive hints from id, family, edition, profile, extension and media_type conjunctively. Only explicit id or profile can resolve a unique consistent candidate. Other hints can narrow. Multiple known matches remain ambiguous. An unexcluded candidate with missing metadata prevents unique resolution. Conflicting hints and unsupported inventory are separate outcomes. This checks metadata only. A filename cannot prove structure.

## Map

Replace OLD and NEW with exact IDs from one selected edition.

```json
{
  "operation":"map",
  "source":"OLD",
  "target":"NEW",
  "required":[{"field":"id","comparison":"exact"}],
  "rows":[
    {"input":{"id":"00123"},"output":{"id":123}},
    {"input":{"id":"123"},"output":{"id":123}}
  ]
}
```

The table defines the complete finite mapping under test. Each distinct input has one output. This example loses text identity. Both original values yield 123 and the collision check identifies both rows. Supply the reverse table separately to assess reverse transfer. A reverse mapping need not exist. The verdict never extrapolates beyond the supplied table. Establish input and output admissibility separately with validated profiles and applicable declared constraints. Do not claim profile validity from table preservation alone.

Each requirement names one source field and one destination field (optional target_field, otherwise the same name). Additional fields cannot rescue a required difference unless the caller explicitly supplies the corresponding recovered value as the destination field. Empty, absent, null, zero, false and literal strings including "unknown" remain distinct. If the origin of a default matters, pass a separate required field for that origin. Use arrays of pairs for duplicate names and ordered tokens for mixed content.

| Comparison | Admitted values and preservation criterion |
| --- | --- |
| exact | JSON type and value including array order. Object member order is immaterial. |
| utf8 | Exact bytes of the two UTF-8 encoded strings, without a BOM. No wire framing. |
| nfc | Equal strings after Python Unicode NFC normalization. |
| decimal | Equal signed decimal values written as strings without exponent, plus sign or redundant leading zeros. Use exact for lexical scale. |
| instant | Equal UTC instants for YYYY-MM-DDThh:mm:ss with optional 1–6 fractional digits and Z or numeric ±hh:mm. Unknown -00:00, leap seconds and unsupported dates are outside scope. Use exact for lexical offset. |
| fixed-width | Include integer width 1–15. The original must have exactly that many ASCII digits. Reconstruct from a nonnegative integer by left-padding zeros. The inverse must equal the original. |

Optional capability names a required target distinction. The check consults explicitly bound expresses and excludes terms. Unknown or conflicting capability metadata prevents a positive verdict. Absent capability requests leave representation unassessed. A demonstrated collision on the declared field, omission or explicit exclusion defeats preservation even if another check remains unknown. For fixed-width, an out-of-domain value cannot establish a positive verdict. A collision between two raw inputs defeats the caller's broader table even if one is outside the fixed-width subset.

## Validate one instance

```json
{"operation":"validate","profile":"OLD","value":{"n":4},"rule":{"kind":"record","required":["n"],"fields":{"n":{"kind":"integer","min":0,"max":4}},"extensions":"reject"}}
```

Rules are caller constraints, never implied by an identifier. The supported scalar kinds are text (including empty), integer with inclusive min and max, enum with unique nonempty string values, and decimal with precision and exact scale on a decimal string. Record rules require fields mapped to scalar rules, a required name list and an extensions policy of reject, ignore or preserve. Ignoring a field accepts the instance but does not promise preservation. Check the transfer table separately.

For csv, provide a decoded string, columns and a delimiter from comma, semicolon, tab or vertical bar. Declare encoding utf-8. Missing encoding is unknown, other encodings unsupported. Python csv.reader strict mode checks only this parser dialect and the column count. It does not verify pre-decoding bytes or establish standards compliance. For package, provide required members as a list in the rule and an inspected list of member names as the value. Each required name must occur exactly once. A null inspection is unsupported. This does not inspect compressed bytes, validate member content or resolve manifest references.

## Synthetic controls and replay

Run `python -B -m unittest discover -s tests -p test_mapping.py` at the repository root. The first 55 cases in `fixtures/mapping.json` were written before adapter execution by its implementer. These are synthetic inputs and expectations, not independent evidence or reviewer approval. The fixture's old and new records must stay outside the governed inventory. Repeat with the exact original dataset, rules, interpreter, Python and Unicode database versions for historical comparisons. Refresh the validated projection after withdrawals before making current decisions. Adapter results carry no trust authorization.

## Adapter inputs for local tests

Use a list of records. In a synthetic fixture the list can contain this item.

```json
{"id":"a","label":"Example","aliases":[],"facts":{"profile":"alpha","family":"example","expresses":["text"],"excludes":["null"]},"bindings":{"profile":["e"],"family":["e"],"expresses":["e"],"excludes":["e"]},"evidence":["e"],"links":[]}
```

A constraint is one of the following objects. Pass the corresponding value separately.

| Rule | Example value |
|---|---|
| `{"kind":"enum","values":["open","closed"]}` | `"open"` |
| `{"kind":"decimal","precision":5,"scale":2}` | `"123.45"` |
| `{"kind":"package","members":["content.xml","META-INF/manifest.xml"]}` | `["content.xml","META-INF/manifest.xml"]` |
| `{"kind":"csv","delimiter":",","columns":2,"encoding":"utf-8"}` | `"one,two"` |

Identification returns resolved, narrowed, ambiguous, conflict, unsupported or unknown.
Validation returns valid, invalid, unknown or unsupported. Mapping returns preserved,
lossy or unknown. Read each check before acting on the aggregate.
