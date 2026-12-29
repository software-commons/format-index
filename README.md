# Format Index

Format Index answers two questions separately. Can a declared profile
represent a distinction? Does the proposed mapping keep it for these inputs?
The candidate covers nine profiles. It has no live trust approval or public
release. See the [scope](research/scope.md), [acceptance register](research/acceptance.md)
and [terms](LICENSE).

See the [consumer review](research/consumer-review.md) for rules and adapter 1.1.0, with dataset and schema 1.0.0.

## Try the offline client

With Python 3.11+ and the [pinned reader](client/README.md) installed, run
the following commands at the repository root. Use single quotes in PowerShell
or a POSIX shell.

```sh
python -m client
python -m client '{"operation":"identify","hints":{"extension":".csv"}}'
python -m client '{"operation":"identify","hints":{"media_type":"text/csv","header":"present"}}'
python -m client '{"operation":"filter","family":["csv"]}'
python -m client '{"operation":"express","id":"f33c90ca1de8549cbafa7c6551863abf3","distinction":"text"}'
python -m client.rehearsal
```

The [rehearsal](client/rehearsal.py) uses invented invoices. Mapping
`00123` and `123` to the number `123` loses the required text distinction.
Copying the two strings preserves it on this table. Requiring an unassessed
capability leaves the verdict unknown. A change from `1.00` to `1.0` preserves
decimal equality and loses exact spelling. Check [mapping rules](docs/mappings.md)
for domain restrictions, the explicit inverse and handling of missing data.

## Inspect and reproduce

Open [records.json](export/records.json) without running code. Look up a record
by ID, follow its field's `bindings` keys into `evidence`, then inspect each
claim, conditions, limitations, dependency citation and source. A null field
records an unassessed observation. Its binding identifies the relevant scope.
It supplies no assertion of absence. The [actionable product](knowledge/knowledge.json)
and [cases](knowledge/cases.json) are generated from the same selection.
See [maintenance and replay](docs/maintenance.md) for pins and checks.

## Founding charter (historical)

## Purpose

Define what data can be exchanged without loss of required meaning. This domain merits independent stewardship because its identities, evidence, revisions, and maintenance cadence differ from those of its neighbors. A completed index should let a reader identify the relevant subject, distinguish its variants and conditions, trace its evidence, and understand where the answer is unknown. Software Commons can reuse that reference across domains; engineers can use it to make decisions without conflating different meanings or contexts.

## Information coverage

The intended inventory includes: File, container, serialization and data encodings, variants, schema versions, field constraints and representational limits. Records should preserve stable identities and aliases, applicable classifications and relationships, source editions, version or time boundaries, historical changes, and conditions that affect interpretation. Where quantities or results are relevant, record their units, method, context and uncertainty rather than treating a bare value as universal. Expected evidence includes specifications, published schemas, format registries and representative conformance material.

## Examples

These are illustrative modeling examples, not qualified research findings:

- Two formats using the same file extension may have incompatible variants or schemas.
- A format that cannot represent a required invoice identifier cannot preserve that business object in a transfer.

## Scope and ownership boundaries

Task owns business meaning. Language owns expressive notation. Integration owns actual import and export paths, including losses. References to entities governed elsewhere should identify the owner and immutable release or revision; they do not transfer authority. Distinguish an external source citation from a cross-index data dependency.

## Dependencies

Required inputs apply to the named cross-index output at the proposed scope, not to all independent research. Conditional inputs become necessary for the specific assertion or question that activates them. An external source can be consulted without requiring a Commons release.

### Required upstream data

None.

### Conditional upstream data

- [specification-index](https://github.com/software-commons/specification-index) — format standard editions.

### Independent external evidence

Specifications, published schemas, format registries and representative conformance material.

### Direct downstream consumers

- [protocol-index](https://github.com/software-commons/protocol-index) — payload encodings.
- [integration-index](https://github.com/software-commons/integration-index) — directional data exchange.
- [software-atlas](https://github.com/software-commons/software-atlas) — exchange constraints.

## Evidence and methodology

Future work should identify authoritative primary sources for each kind of claim, inspect exact editions and relevant passages, and record provenance, scope, conditions and reuse restrictions. Claims need stable identities and revisions, explicit evidence and independent verification; preserve conflicting evidence and distinguish unknown, untested and inapplicable from negative results. Explain discovery methods, coverage, exclusions and remaining gaps without implying completeness. Publish reproducible versioned outputs with immutable references and qualification evidence only when applicable gates have been satisfied.

The [index policy](https://github.com/software-commons/.github/blob/main/docs/INDEX_POLICY.md), [index repository standard](https://github.com/software-commons/.github/blob/main/docs/standards/INDEX_REPOSITORY_STANDARD.md), and [evidence standard](https://github.com/software-commons/.github/blob/main/docs/standards/EVIDENCE_STANDARD.md) govern future work. SCES adoption is required before substantive research. This charter does not claim those controls have already been implemented or passed.

## Relationship to Software Atlas

[Software Atlas](https://github.com/software-commons/software-atlas) is intended to use independently versioned knowledge to compare existing alternatives and evaluate opportunities for improvement. For example, two formats using the same file extension may have incompatible variants or schemas. Atlas would combine the applicable evidence with a user's requirements and scenario, retaining uncertainty rather than treating this example as a finding.

## Related repositories

- [specification-index](https://github.com/software-commons/specification-index) — Identify an authoritative document independently of what it describes.
- [protocol-index](https://github.com/software-commons/protocol-index) — Specify how endpoints communicate and coordinate behavior.
- [integration-index](https://github.com/software-commons/integration-index) — Determine whether products can run together and exchange the required information.
- [software-atlas](https://github.com/software-commons/software-atlas) — Help managers choose an intervention and developers judge the incremental value of a proposed project.
- [Software Commons governance](https://github.com/software-commons/.github) — shared mission, policies and standards.
