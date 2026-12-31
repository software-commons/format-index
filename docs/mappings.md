# Explicit transfer contracts

Adapter 1.1.5 supplements the Commons Engine projection. The core interpreter compares typed facts and tests capabilities. It cannot group arbitrary input rows by output, apply Unicode or decimal equivalence, parse delimited text or test nested caller constraints. Install the adapter separately by copying the `format_index` directory onto the consumer's Python 3.11+ import path. No third-party dependencies are required. Invoke `from format_index.mapping import evaluate`, then `evaluate(request, records)` with the already validated projected record list. Every record must have its exact id, facts, field bindings and evidence keys. Do not pass unverified raw evidence, stale projections or mixed editions.

All requests are JSON objects with unique keys, Unicode scalar strings, portable integers and no floating-point numbers. The caller must reject duplicate keys before decoding. Invalid request shapes, unsupported rules and absent IDs raise ValueError. All results contain the request, scope, verdict, checks, adapter edition and qualified=false. A check can have an empty evidence list for a caller stipulation, a local calculation or a gap in available observations. Profile identity references are separate. Neither a successful sample nor a caller declaration establishes production conformance. No business meaning, real product support or release trust is inferred.

The 1.1.1 patch keeps the 1.1.0 rules and uses a separate copy of the
request for replay. Reusing an input table or editing a returned check
leaves the saved request intact. Returned identity evidence is independent
of the caller's profile records. Treat the saved request as read-only
when verifying its digest.

## Identify

```json
{"operation":"identify","hints":{"media_type":"text/csv","header":"present"}}
```

Supply exact nonblank id, family, edition, profile, extension, media_type or header values. Supply the media type and parameter separately. Header takes exactly `present` or `absent`. The example selects the CSV profile whose first record names the fields. Change only header to `absent` to select the other interpretation. Omit header to retain ambiguity. The host does not parse Content-Type strings or infer file contents.

Each hint yields match, mismatch or unknown per active candidate. A candidate survives unless a known observation contradicts a hint. More than one complete match is ambiguous. A surviving evidence gap prevents definitive resolution. An exact ID or profile, or a CSV header with consistent context such as text/csv, family, extension or edition, can resolve a unique complete match. Header alone and filenames alone can only narrow or leave uncertainty. The header predicate is scoped to CSV by the family binding. Never interpret a null observation as the parameter value absent.

If none survive, require the independently observed hints alone to exclude every candidate before reporting conflict. An explicit ID pins a record, so a direct mismatch on it also establishes conflict. Otherwise report unsupported. An unrecognized edition with a known family cannot manufacture a conflict or erase a separately established contradiction. Unknown IDs are errors. The client rejects an explicit withdrawn ID separately, lists inactive identities and evaluates only the active inventory. Direct adapter callers must supply the same validated active records. See [review and limits](../research/consumer-review.md).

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

### NFC replay

When any required comparison is `nfc`, adapter 1.1.5 records Python's
`unicodedata.unidata_version` in the response as `unicode_version`.
The field applies to the complete request, including unknown and lossy
answers. A text capability check does not choose a normalization version.
For example, a character unassigned in an earlier Unicode database can
become a combining mark in a later database. The same spellings may then
compare differently. See [Unicode normalization stability, section 11.3](https://www.unicode.org/reports/tr15/tr15-58.html#Guaranteeing_Process_Stability)
and compare [Python 3.13](https://docs.python.org/3.13/library/unicodedata.html)
with [Python 3.14](https://docs.python.org/3.14/library/unicodedata.html).

For a saved NFC map, verify the original response against its independently
retained digest first. Use the matching client, adapter, reader and runtime.
Check the version before evaluating any row, even if the expected answer
looks obvious. Here `saved` is the verified response and `path` is the
original package.

```python
from client import execute
from commons_engine import encode
from format_index.mapping import require_unicode_version

require_unicode_version(saved.get("unicode_version"))
actual = execute(path, saved["request"], sha256=saved["identity"]["sha256"])
if encode(actual) != encode(saved):
    raise ValueError("NFC replay differs")
```

A missing or mismatched version raises `ValueError`. The helper leaves
Python's database unchanged. A matching version alone does not establish
that two implementations behave identically. Keep earlier responses
with their original software and separate runtime records. Never fill a
missing version from the replay environment.

### Representation checks

Since 1.1.4 each `representation` check keeps the target's evidence keys
in `bindings`, grouped by `expresses` and `excludes`. Follow the keys into
the client's top-level `evidence` for status, revision and locator. A field
can be unavailable because its value is null or one of its references
is unresolved. Its bindings explain the gap and confer no support.

The check's `available` names the usable lists. Its `evidence` combines
their keys. Its `supplied` names only the available lists that contain
the requested term. For example, if `expresses` lists `text` and the
reference for `excludes` was withdrawn, both `available` and `supplied`
contain just `expresses` for a `text` request. The check stays `unknown`.
An available exclusion remains decisive when `expresses` is missing.

Direct callers must pass only active identities, set unavailable facts
to null and keep the original field bindings. The adapter receives no
status ledger. Keep that ledger with the validated records for replay.

## Validate one instance

```json
{"operation":"validate","profile":"OLD","value":{"n":4},"rule":{"kind":"record","required":["n"],"fields":{"n":{"kind":"integer","min":0,"max":4}},"extensions":"reject"}}
```

Rules are caller constraints, never implied by an identifier. The supported scalar kinds are text (including empty), integer with inclusive min and max, enum with unique nonempty string values, and decimal with precision and exact scale on a decimal string. Record rules require fields mapped to scalar rules, a required name list and an extensions policy of reject, ignore or preserve. Ignoring a field accepts the instance but does not promise preservation. Check the transfer table separately.

Since 1.1.2 the adapter compares enum values literally, including whitespace. For
`{"kind":"enum","values":[" ","\t","A"]}`, a single space, a tab and
`"A"` are valid. Two spaces and the empty string are invalid inputs.
An empty string in the declaration itself is a request error. Use the
matching client and adapter from the same checkout for replay.

For csv, provide a decoded string, columns and a delimiter from comma, semicolon, tab or vertical bar. Declare encoding utf-8. Omission, null and reserved metadata (unknown, unresolved, unsupported, inapplicable, n/a, ignoring case and outer whitespace) leave the encoding check unknown. A different named encoding is unsupported. An empty or ill-typed declaration is a request error. Literal content is never replaced. Decoded type, parsing and completed row widths are independently checked. An invalid result takes precedence over unknown, then unsupported, then valid. A partial table after a parser error can establish a violation on completed rows but cannot establish validity. Python csv.reader strict mode checks only this parser dialect and the column count. It does not verify pre-decoding bytes or establish standards compliance. For package, provide required members as a list in the rule and an inspected list of member names as the value. Each required name must occur exactly once. A null inspection is unsupported. This does not inspect compressed bytes, validate member content or resolve manifest references.

### CSV replay

Since 1.1.3, when validation parses decoded CSV text, the adapter records
`csv_field_size_limit` on the result, including on parser failure. This is
the decimal text of `csv.field_size_limit()` so even large limits round-trip
exactly. It is absent when the parser did not run. The client still hashes
only the canonical request in `input_sha256`. For two columns, delimiter
`;` and encoding `utf-8`, the same `x;abcde` is valid at limit 5 and
unsupported with `parser-limit` at 4.

Use an isolated worker where no other code changes the limit. Given a
saved client result for decoded CSV text and the original package path,
check the setting before replay and compare the complete response.

```python
from client import execute
from commons_engine import encode
from format_index.mapping import require_csv_field_size_limit

require_csv_field_size_limit(saved["csv_field_size_limit"])
actual = execute(path, saved["request"], sha256=saved["identity"]["sha256"])
if encode(actual) != encode(saved):
    raise ValueError("CSV replay differs")
```

The preflight raises `ValueError` on mismatch. Neither it nor the adapter
sets the limit. The adapter checks again after parsing and rejects observed
drift. These checks cannot detect a change that is reversed between reads.
For CLI replay, compare the setting in the response as well. Earlier adapters
need a separate record of the limit and their original checkout. A missing
record gives no basis to assume a default.

#### Replay one response from a checkout

Run this example in a fresh process from the trusted repository root
with the [pinned reader](../client/README.md) installed. It captures the
limit-4 case above in a new file. Retain the printed digest separately.

```python
import csv
from client import execute
from commons_engine import digest, encode

request = {
    "operation": "validate", "profile": "f33c90ca1de8549cbafa7c6551863abf3",
    "rule": {"kind": "csv", "columns": 2, "delimiter": ";", "encoding": "utf-8"},
    "value": "x;abcde",
}
previous = csv.field_size_limit(4)
try:
    saved = execute("knowledge/knowledge.json", request)
finally:
    csv.field_size_limit(previous)
raw = encode(saved)
with open("saved.json", "xb") as stream:
    stream.write(raw)
print(digest(raw))
```

Run the [replay command](../tools/replay_csv.py) in a separate Python
process. Replace RESPONSE_SHA256 with
that retained digest. Use `--package PATH` for a different local path to
the same document. The default is `knowledge/knowledge.json`.

```sh
python -I -B tools/replay_csv.py saved.json RESPONSE_SHA256
```

The worker checks the exact response bytes, then sets the recorded field
limit inside that process. It verifies the input digest and document pin
and compares the entire regenerated response, including evidence and checks.
It restores the interpreter setting on exit. Exit code zero means the
response matched. The limit-4 example above still reports `unsupported`.
Replaying malformed CSV can reproduce a verdict of `invalid`. A mismatch
exits with code one and omits the row from the error.

Use canonical UTF-8 output from `encode`, including its final LF. The
worker accepts up to 16 MiB of response bytes and 1 MiB of canonical
request bytes. For decoded CSV validation, the command line enforces
1 MiB on both the raw input and the canonical request, including the
final LF in the latter. A compact input exactly at the raw limit can
exceed the canonical limit. Callers of the Python API must check both
worker limits themselves before relying on replay.

An unrepresentable field limit fails replay. Keep the same
Python, Unicode database, client, adapter and reader for historical work.
Use trusted local files and code. A digest computed from a replacement file
cannot authenticate the original, and a match grants no approval.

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
