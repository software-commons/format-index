# FI-1 acceptance register · 2026-12-29

For the corrected operation decision see [consumer review](consumer-review.md). The original review below describes the initial candidate.

The [frozen scope](scope.md) governs this first internal candidate.
Nine of nine candidates selected, none withheld, across seven family
editions and five families. No prior dataset. The two CSV rows share one
edition and the two 1.3 package classes share another. Four owned navigation
edges use both endpoints. No documentary join or external trust is asserted.
[Coverage](../registry/coverage/current.json) lists populated fields by ID.
Null marks unavailable information, including media and extension for bare
binary data. No parser default is supplied for those cells.

## Discovery and source decisions

The text and package pilots opened RFC 8259 and ODF 1.3 Part 2 first.
The issuer route checked specifications and document schemas. The second
route checked registrations, errata and release notices. The
[discovery log](discovery.json) separates supporting sources from leads.
Related sources share an issuer chain and do not count as corroboration.
Both executions inspected the same frozen issuer bytes. Reviewers saw
the proposed claims. Independent scientific review reopened all twelve
controlling sources before using research reasoning. The profile tuples
are descriptive, with modality retained in their wording. The six narrower
predicates in adoption are reserved for independently revisable facts.
No new absence claim follows from an omitted attribute.

In the table, each token T denotes claim profile-T revision 1. Follow
its [claim](../sces/records/claim), [citation](../sces/records/dependency)
and [verification](../sces/records/verification) files for the exact
clauses, risk, limitations, contrary reading and independent decision.
Run identifiers are SHA-256 references to private execution identities.
Capture IDs remain individually recoverable. Raw source bytes stay private.

| Coverage and subjects | Decision and adverse case | Independent evidence and remaining limits |
|---|---|---|
| F1–F3, F6 · csv-present, csv-absent | Header parameter distinguishes interpretations. Shared extension and media type alone remain ambiguous. Test conflicting declarations. | Both supported. No universal charset default, inference from first line or null token. |
| F1–F4, F6 · json | Contrast string and integer grammar, arrays, repeated names and missing values. | Supported. No universal numeric precision or duplicate-key recovery. |
| F1–F4, F6 · xml | Test mixed content, uniqueness within a tag and defaults. | Supported. Restrict encoding rules to their specified declarations. |
| F1–F4, F6 · avro-old, avro-new | Compare two writer-schema editions and logical types. Check integer limits, decimal scale, offsets and evolution. | Both supported for binary data. No container recognition or implementation guarantee. |
| F1–F6 · odt-old, odt, ods | Compare actual schema editions and package body choices. Challenge missing manifest, compression and incompatible payload. | Three supported scoped packages. No inference from the ZIP wrapper. Member-list inspection alone cannot establish content validity. |

Packaging outside the three selected document classes is outside the
question for bare data. The five common areas across nine subjects and
three packaging questions give 48 applicable area assessments. These
are bounded investigations, not 48 independent claims. Scope remains
unchanged. See [the report](../sces/releases/fi-1-0-0/qualification.json)
for the exact 9 claims, 16 bindings, review hashes and artifact identities.

## Operations and challenge crosswalk

The [operation briefs](../client/README.md#operation-contract) and
[adapter contract](../docs/mappings.md) describe inputs, outputs, logic,
evidence and exclusions. The machine ledger is in export/records.json.
Rules about caller preferences, comparison, grouping and traversal are
local policies. Product behavior, ranking, conversion and arbitrary
schema solving have no admissible local premise. Reject unsupported
operations. Evidence-backed capability vocabularies are profile-specific.
Positive mapping verdicts apply only to the complete submitted table.

| Challenge | Implementation and proof |
|---|---|
| Identification | identify, filter, get, search. Mapping fixtures 1–5 and client rehearsal use explicit discriminators. |
| Invoice identity | map, fixtures 6–11, test_reversible_width. For width w the admitted strings are exactly w ASCII digits. Decimal conversion followed by left zero padding to w inverts the conversion for integers from zero through 10^w−1. No general claim outside that domain. |
| Missing, null and literal content | map and express, fixtures 12–16 and independent pair checks. Presence is tested before normalization. Defaults require explicit origin. |
| Syntax and text | validate and map, fixtures 17–19 and 34–37. Unicode normalization is a declared comparison only. |
| Numeric and temporal limits | validate and map, fixtures 20–33. Declared constraints and exact spelling tested separately. |
| Evolution | successor-of, compare, validate and both map directions. Fixtures 38–47 separate acceptance, rejection and preservation. |
| Structure and packaging | variant-of, map and validate. Ordered tokens and fixtures 48–55 distinguish missing members from unavailable inspection. |

[Registered cases](../knowledge/cases.json) cover the seven declarative
operations. [Domain tests](../tests) add adverse requests and synthetic
adapters. The independent technical pass replayed all 127 cases through
the reader and client, 81 ordered profile pairs and 10,298 bounded collision
checks. Separate consumer review froze expectations before execution.
It passed 637 client, 548 raw, 311 malformed switch, three CLI and 201
adapter probes. The first harness treated link objects as strings.
Correcting extraction preserved expected answers. These counts overlap
in subject matter and do not enlarge the research denominator.

## Defects and decision boundaries

| Reproducer | Repair and regression |
|---|---|
| Withdraw identity or operation policy before map | Reject affected inputs, allow unaffected inspection. Also reject mismatched adapter rules and dataset. Projection tests and independent replay passed. |
| Change scope, reuse a claim or mark an identity withdrawn | Validate both scope dimensions and unique ownership, suppress terminal identities and edges. Registry probes passed. |
| Invalid decimal with destination omitted | Report known omission before comparison. Repeat across six modes in adapter tests. |
| Reserved aliases or unavailable capabilities | Reject reserved metadata while retaining literal data. Test missing peers and explicit exclusions. |
| Conflict cases selected by position | Select shared names and incompatible criteria. Retain rejected requests in side tests. |
| Add numeric-only or empty capabilities | Skip unavailable case-swapped witness. Both new profiles replayed successfully. |

The release is for internal qualification. Independent reviewer logs,
additional tests, disagreements and candidate digests are retained
privately. Current use ends at the earliest trigger in the
[maintenance plan](../docs/maintenance.md).
