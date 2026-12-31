# FI-1 maintenance and replay

The first data candidate has no predecessor. Dataset, profile projection
and operation rules each started at 1.0.0. The interpretation schema, rules
and reader have independent identities. The release report pins the input
commit. A later protected commit carries the generated files.

The [consumer review](../research/consumer-review.md) covers adapter and
rules 1.1.0. The [1.1.5 adapter](mappings.md#nfc-replay) uses rules 1.1.0
and requires separate review. Before claiming qualification, complete a
brief for each operation, run both pinned checks on the same candidate
and obtain independent approval for the exact artifacts.

Adapter 1.1.5 adds [the database version](mappings.md#nfc-replay) to
NFC mapping results. Keep the original response, original client and
adapter, package digest and runtime for earlier results. A newer replay
cannot establish which database produced an earlier result. The
comparison policy, rules, reader and dataset stay fixed. Recheck the
client guide digest used by the search example after a guide change.

With adapter 1.1.3, a map could omit the references for an unavailable
capability field. The client could also hide a matching observation when
the exclusion list was unavailable. Replay those responses with the
original checkout. Use the matching 1.1.4 client and adapter for a new
explanation and retain both responses separately. The dataset, schema,
rules, policy revision 2 and Engine 1.1.1 stay fixed. The search example
pins the entire client guide, including the adapter version.

## Record ownership

The entity key is f followed by 32 lowercase UUID hex digits. The shard
is the first two hex digits after f. Allocate once. Each c-prefixed
candidate has a distinct permanent key. The registry owns structural
decisions, the claim value owns the presentation label, aliases and
descriptive tuple. See [domain contracts](../schemas/domain). New tuples
must bind the same subject and profile scope. Preserve all contributing
keys on overlapping observations and stop on conflicting values.

Relations are editorial navigation within this window. Each edge binds
both endpoint claims. Follow successor-of from newer to prior sampled
edition of the same profile class. It implies no backward compatibility
or claim about intervening editions. Follow variant-of from a comparison
profile to its selected same-edition reference (CSV header present to
absent and ODF spreadsheet to text). Neither endpoint inherits properties.
Use incoming in the export to reverse a lookup. Family filters enumerate
siblings. There is no inferred symmetry or transitive evidence.

Correct or rename a stable subject by appending a new claim revision and
a history decision, retaining the previous revision. For split, merger or
replacement allocate new identities, record typed events with all targets
and decision references on the old IDs, and change candidate dispositions.
Retire and withdraw via terminal events. Keep their paths. Historical
lookup uses the original snapshot. Never redirect a split to one child.

## Frozen domain inputs

FI-1 distinguishes a variant within an edition from succession across
sampled editions. Changing a relation in the registry and rebuilding
both the product and its expected cases could previously carry the
change through both checks without changing the selected SCES claims.
Treat any such build as unverified. Recheck it against the frozen
inputs and the independently retained product digest.

The [catalog builder](../tools/catalog.py) now checks the 22 files in
the domain inventory before compilation. Projection of an active
selection rechecks the catalog and its outputs before using the export.
The [independent examples](../tests/test_frozen_domain.py) require the
four expected directions and the claim keys of both endpoints in
both projections. No additional documentary authority follows.

To verify the inventory independently, use the Git blobs at source
commit `5cdd22920b37c0ae1fab1a29a0dc106876559582`. List all files in
`registry/entities`, `registry/candidates` and `schemas/domain`, plus
`research/scope.md`. For each repository-relative path with forward
slashes compute the lowercase SHA-256 of the raw bytes. Encode the
path-to-digest object as compact UTF-8 JSON with sorted keys and
one final LF. Compare its SHA-256 with `DOMAIN_SHA256`. This separate
check leaves the original evidence report and prior releases intact.

A new selection needs independent review of its source commit, entire
inventory, dispositions, relationship expectations and resulting product.
Keep the previous checks and inputs available for replay. A digest of
the edited checkout alone cannot establish the new baseline.

## Reproduction

Use separate checkouts of software-commons/.github at the policy and
interpretation commits in [scope](../research/scope.md), called POLICY and
CONTROLS below. Install POLICY/tools/sces/requirements.txt and the reader
from [the exact revision](../client/README.md). Use Python 3.12 or 3.13,
Git and a complete checkout. Substitute the raw SHA-256 of the report for
REPORT and full paths for POLICY and CONTROLS.

```sh
python -I -B POLICY/tools/sces/validate.py --repo .
python -B tools/catalog.py --check
python -B tools/project.py --check
python -I -B CONTROLS/tools/qualification/knowledge.py knowledge/knowledge.json knowledge/cases.json --index . --report-sha256 REPORT
python -B -m unittest discover -s tests -v
python -B -m client.rehearsal
```

Omit --check on the two builders in a clean copy to reproduce outputs.
The first edition selects the entire recorded inventory. Unselected changes
require reassessment. Always run the external validator before either
builder. Neither a matching hash nor an offline result establishes current
authority. There are no Specification Index joins. An isolated synthetic
documentary reference in test_selection.py checks absent, changed and
withdrawn peers followed by original-pin replay.

## Check an internal FI-1 export

The [records schema](../schemas/products/records.json) covers the nine
compiled profiles, evidence, name search, reverse links and selection.
The [coverage schema](../schemas/products/coverage.json) covers both
the current assessment and its immutable snapshot. Both are standalone
JSON Schema Draft 2020-12 documents specific to the internal FI-1 selection.
The XML scope includes its separate media type registration. A null
fact denotes an unavailable field. A missing field violates the contract.

Run the following offline from a clean checkout with the pinned dependencies.

~~~sh
python -B tools/catalog.py --check
python -B tools/project.py --check
python -B -m unittest discover -s tests -p test_products.py -v
~~~

A schema checks shape. Always replay the builders to check identity,
bindings, links, serialized claim values and exact output bytes. The
catalog validates both products and checks an existing snapshot before
writing mutable outputs. An interrupted write can still require rebuilding
in a fresh checkout. Preserve the original snapshot on any mismatch.

The due instant itself passes the SCES time check. Even a microsecond
later the catalog rejects the expired evidence. Use an explicit timezone
for replay. This check cannot establish present authority or rights.
Preserve the frozen domain schemas. A new selection requires a new
assessment of the compiled contracts.

## Correction and refresh

Recheck by 2027-06-29 00:00 UTC or on an earlier trigger in any source or
claim. On a new correction, dispute, stale record or compromised input
stop current use. Remove the active selection, append the SCES advisory
with original report digest and affected revisions, invalidate dependent
outputs and withdraw authorizations. Preserve the historical release.
Review every dependent edge, claim and case, acquire and independently
inspect replacements, append revisions and dispositions, then commit the
new input before selecting. See [evidence preparation](../tools/evidence.md).
Update the first-edition inventory check for the next exact closure,
retain the previous report link, create a new immutable snapshot, and
require fresh reviews and both clean builds. Never reset a clock to make
expired evidence current. Replay archived inputs under their original
identities and distinguish historical answers from current eligibility.

Protect main through pull requests with strict checks from GitHub Actions,
resolved discussions, no bypass actors, no force pushes or deletion. Gate
changes require maintainer inspection. The pinned external jobs run on
pull requests, merge groups and pushes to main.
