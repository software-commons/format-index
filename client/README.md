# Read Format Index offline

Use Python 3.11 or later with software-commons-engine 1.1.1 from commit
`a86b40ced8a6c064b47033a14bcfcbd16f16a35f`. From the extracted kit root,
use the exact reader on the Python import path or install its reviewed wheel
with `python -m pip install --no-index --no-deps --find-links WHEELS software-commons-engine==1.1.1`.
Replace WHEELS with the wheel directory. The three adapter operations also
require the separate `format_index` directory on the Python import path.
No network calls or dynamically selected imports are required.

```sh
python -m client
python -m client '{"operation":"search","query":""}'
python -m client '{"operation":"search","query":"CSV"}'
python -m client '{"operation":"get","id":"JSON"}'
python -m client '{"operation":"compare","left":"JSON","right":"XML"}'
python -m client '{"operation":"variant-of","id":"JSON"}'
python -m client '{"operation":"successor-of","id":"Apache Avro 1.12.0 binary"}'
python -m client '{"operation":"filter","family":["csv"]}'
python -m client '{"operation":"express","id":"JSON","distinction":"text"}'
python -m client.rehearsal
```

Start with discovery and search. For a stable reference use the exact ID
from search. To enumerate variants, filter using one of the advertised
`family=` options. Siblings need no parent edge. Pass `-` to read one
UTF-8 JSON object from stdin. Use `--package PATH` to select an exact
knowledge document, directory or ZIP and `--sha256 DIGEST` for its expected
canonical document hash. Keep the request bytes, package, interpreter and
response together for replay. This host never supplies a trust approval.
An unqualified decision can support experimentation within its written scope.

For decoded CSV text, also compare the returned `csv_field_size_limit`.
The request digest alone cannot identify the parser settings. Follow the
[CSV replay procedure](../docs/mappings.md#csv-replay) in an isolated worker.

For a map using `nfc`, check the saved `unicode_version` before replay.
See [NFC replay](../docs/mappings.md#nfc-replay) for the version check
and the final comparison of the complete response.

For a map with a required capability, inspect the
[representation check](../docs/mappings.md#representation-checks). Follow
each target field's `bindings` into the response's `evidence` by key.
Only fields in `available` can contribute a match to `supplied`.
A match in `expresses` leaves the check unknown if `excludes` is unavailable.

The rehearsal uses the client's public calls on a single pinned package.
It checks a Protocol request for a text payload, CSV ambiguity, resolution
and conflicting hints. An Integration caller tests a finite text mapping,
a collision of 00123 and 123, and an unassessed distinction. An Atlas
consumer can explain why 1.00 to 1.0 passes decimal comparison and fails
lexical equality using the returned field checks. The final calls retrieve
both Avro editions and check the direct successor edge. These illustrative
invoices and mappings do not claim conformance of actual products.

## Operation contract

FI-1 interpretation policy revision 2. The document identity states the
dataset, edition, source, schema, rules, canonical digest and engine. The
consumer controls package location and edition. No lookup substitutes a
newer package. Schema `format-index/profile` 1.0.0 and rule edition 1.1.0
use Software Commons 1.0. The shared controls at
`2db0a594e7dbc50c62659c9e306e9c2e3c48a0da` apply alongside the
[SCES policy pin](../AGENTS.md) and [research scope](../research/scope.md).

| Operation and caller question | Decision rule and scope | Basis and adverse controls |
| --- | --- | --- |
| describe · Which operations exist? | With no arguments, list engine input types, projection fields and identity. Adapter names describe the host API and require a separate import. | Discovery only. Unknown capabilities fail validation. |
| search · Which names match? | Literal case-folded substring of ID, label or alias. Empty query enumerates. Sort by folded label then ID. | Identity citations. No hits is a valid empty search. Substrings cannot establish uniqueness of structure. |
| get · Which profile is this? | Exact opaque ID takes priority. Otherwise require one case-folded label or alias. Preserve original values and citations for inspection. | Record, field and link evidence. Unknown and ambiguous identities give distinct errors. An unresolved raw observation is unsuitable for inference. |
| compare · Which fields agree? | Compare corresponding string and canonical string-list values exactly. Neither lexical similarity nor list intersection implies equality. | Each side's own evidence. Equality is null if either side is unavailable, even for the same ID. |
| variant-of, successor-of · Which direct links exist? | Follow one explicit local edge type outward. No implied inverse or transitive edge. Empty means no recorded direct targets. | Edge and endpoint citations. A missing target or dependency cycle fails the build. Consult the incoming view in the export for reverse lookup. |
| filter · Which profiles meet these criteria? | Optional lists of exact alternatives for family, edition, profile, extension and media_type. Match any choice per field and require all specified fields. Omission or [] ignores a field. | Field evidence. One known contradiction excludes despite other gaps. Unknowns without a contradiction remain unresolved. Unsupported alternatives produce errors. |
| express · Can this profile encode a distinction? | Supply one exact distinction token and an ID. An explicit exclusion gives excluded. Otherwise explicit support gives expressible. Unlisted terms yield the literal verdict unresolved. Missing decisive evidence gives null and an unknown field. | Bound excludes and expresses observations, scoped by the profile's constraints. Contradictory lists fail compilation. No verdict establishes preservation by a mapping. |
| identify · Are hints decisive? | Apply the [adapter contract](../docs/mappings.md) to exact hints including the CSV header parameter. Separate incompatible known hints from unsupported coverage. | Profile metadata and identity evidence. Include ambiguous, contradictory and incomplete hints. |
| validate · Does one instance satisfy the caller's constraints? | Check the supplied rule and instance. Retain independent text, width and encoding findings. | Profile identity plus the caller's declaration. Test boundaries, omissions and unsupported inspections. |
| map · Does this declared table retain the required distinctions? | Evaluate every supplied row and required field. Supply reverse transfer independently. | Optional profile capability evidence, caller's input pairs and local comparison policy. Check both witnesses for collisions. Product behavior stays unassessed. |

For raw `Engine.run("filter", **switches)`, initialize every key in the
advertised filter inputs to false. Set the exact `field=value` choices to
true. Split at the first equals sign only. The client converts the lists
to this form and returns the exact engine inputs. Other common operations
take their advertised inputs directly. The raw reader treats search text
literally, including spaces. Metadata controls in the client reject blank
or reserved selectors. They never rewrite data values in a transfer.

Common results include `value`, `unknown`, identity, rule explanation,
request and evidence trace. A missing attribute never proves a negative.
Follow a field's evidence keys into the trace, then each
`sces:claim/ID` with its decimal revision into
`sces/records/claim/ID--REVISION.json`. The claim and source records
control scope, exceptions, exact locators and reuse restrictions.
`export/records.json` retains the direct identity bindings, inverse index
and richer provenance omitted by the common format. The operation policy
is editorial. A caller's comparison, table or constraint has no source
authority. The client reports an error object and exit 1 for invalid
requests, malformed packages and absent adapters.

## Verification and replacement

```sh
python -B tools/project.py --check
python -B -m unittest discover -s tests -p test_projection.py
python -B -m unittest discover -s tests -p test_mapping.py
```

Use `python -B tools/project.py` to regenerate from a freshly validated
export. With a selection, generation also pins the raw qualification report
in the protected caller. Without one it uses a content digest and cannot
establish a selected release. Run the pinned SCES and knowledge verifiers
on the same revision. Compare generated files byte for byte. Case answers
in `tools/reference_cases.py` use direct field observations, membership
and set comparison without running the interpreter. Conflict probes search
a shared alias, use unambiguous IDs or labels to inspect its owners,
contrast their fields, challenge token case and combine incompatible
filters. Boundary cases include an empty search, folded lookup and
self-comparison with a missing observation. Negative retrieval preserves
the gap. Negative traversal checks the absence of a direct edge. Where
the edition has no edge of a given kind, its positive traversal checks
successful named lookup with an empty result. Synthetic graph tests
cover actual edges in that case. The common cases require successful
return objects, so separate tests check rejection of ambiguous or
reserved names, missing targets, cycles and malformed inputs. These
checks do not substitute for independent review.

Invalidate current use after expiry, withdrawal or a material change to
source, selection, scope, reader, rule or policy. Regenerate from a newly
reviewed selection and refresh the external trusted list before restoring
any authorization. Preserve previous bytes for historical replay. The
adapter 1.1.5 accepts format-index data 1.0.0 and rules 1.1.0 under operation
policy revision 2. Use the original checkout for historical adapter behavior.
The client rejects explicit use of unresolved identities and
limits hint matching to the remaining inventory. See
`unavailable_identities` for omitted IDs and evidence keys. Isolated
field gaps do not disable the entire identity. The
private review process must supply independent decisions and reproduction
receipts. No cross-index references or live approval are required to run
this host. It cannot establish actual product behavior, infer business
requirements, solve arbitrary schemas or authorize publication.
