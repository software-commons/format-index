# FI-1 consumer acceptance review · 29 December 2026

The original client at `af0b1cbaa3a862db1d4339acb4f5326b29d99a44`
is the replay baseline. Use that commit's client with its own package and
Commons Engine 1.1.1. Historical results include the defects below.
Keep that package available for investigation only. Use the
[corrected interface](../docs/mappings.md) for new assessments.

Data, projection schema and SCES selection remain 1.0.0. The scoped facts,
their 16 evidence bindings and all seven generic operations are unchanged.
The new knowledge package declares rules 1.1.0 and operation policy
revision 2. Use adapter 1.1.0 with this package. The new client refuses to
apply the new adapter to old rules. All 127 generic cases retain the original
expected answers. Neither edition carries publication approval.

## Before and after

One request per invocation of `python -B -m client -`. Each identification
row gives the hints object. Validation uses the CSV header-present ID,
two columns, a comma delimiter and the integer 17 as the decoded input.

| Request | Original | Corrected |
|---|---|---|
| `{"edition":"RFC7159"}` | unsupported | unsupported |
| `{"edition":"RFC7159","family":"json"}` | conflict | unsupported |
| `{"edition":"RFC4180","family":"json"}` | conflict | conflict |
| `{"edition":"RFC8259","family":"json"}` | narrowed | narrowed |
| CSV with utf-8 | invalid, wrong-type | invalid, wrong-type |
| CSV without encoding | unknown, missing-encoding | invalid, wrong-type and missing-encoding |
| `{"media_type":"text/csv","header":"present"}` | request error | resolved to csv-present |
| `{"media_type":"text/csv","profile":"csv-present"}` | resolved | same result |

Coverage and incompatibility require different witnesses. The unsupported
edition has no positive observation. For the conflicting pair the JSON
row contradicts the edition and both RFC4180 rows contradict the family.
These conclusions refer only to this inventory. Compare per-candidate
checks and their citations. An unsupported extra hint cannot cancel a
contradiction established by the other hints.

A second adverse probe found that a parser failure after a completed
short record masked the known width violation. With two declared columns,
a one-field record followed by an over-limit field originally returned
unsupported with utf-8. The corrected adapter retains the width violation
and the parser limit, and reports invalid. A malformed later row and
missing or unsupported encodings receive the same independent checks.

Mixing a new client with the old separately installed adapter also
reproduced the original coverage defect during review. The host now
checks the installed version before evaluation and the returned version
before attaching the package identity. Missing or incompatible versions
fail explicitly. Use matching code and knowledge for both editions.

## F1 applicability and boundaries

This is an operation policy over the existing profile tuples. The token
in each row names claim profile-T at revision 1. The
[export](../export/records.json) gives the exact locators. The independent
source reviewer reopened all 12 controlling snapshots and matched their
hashes. No raw byte detector, MIME parser or implicit decoding is supplied.

| Profiles T | Declaration and parameter coverage | Signature and scope limits |
|---|---|---|
| csv-present, csv-absent | RFC 4180 §§2–3. Compare text/csv and explicit header present or absent using their own bindings. Omission selects neither. Charset is separate and supplies no default in this contract. | No signature test. Extension and the shape of a first row cannot decide its role. |
| json | RFC 8259 §§6–8 and 11. Match application/json. Do not use a charset parameter to infer an edition. | The scoped sender BOM and encoding rules are syntax constraints. Neither serves as an identity test. |
| xml | XML 1.0 Fifth and the cited registration. Match application/xml as a scoped hint. Do not infer an edition from charset. | Conditional encoding and BOM observations do not establish structure or validity. |
| avro-old, avro-new | The selected binary data require writer-schema context. Media and extension observations are unavailable. Do not infer a media parameter. | Framing and container markers fall outside the two bare-datum profiles. |
| odt-old, odt, ods | Match the recorded document class media type. The text editions share it. No extra parameter supplies edition evidence here. | The stored mimetype and manifest relationship is a package constraint. A wrapper cannot establish payload identity. Member lists alone cannot verify stored bytes. |

Unsupported parameter names and signature requests are rejected. These
exclusions state the implementation boundary. They do not assert universal
absence of a registration or signature. Reopen the selection before
adding external assertions. The evidence deadline remains 2027-06-29
00:00 UTC, subject to the [earlier triggers](../docs/maintenance.md).

## Review controls

[Regression tests](../tests/test_acceptance.py) exercise both public
interfaces, all families, order reversal, explicit gaps, withdrawal,
invalid declarations and multi-finding validation. An independent reviewer
froze 313 entries from the prior export, contract and assignment before
seeing revised answers. Repeated controls and hint permutations are
included. Those entries represent 185 scenarios when order is ignored.
The private kit carries the frozen probes, exact CLI requests and
historical replay controls. Review scope excludes product implementation,
automatic conversion and arbitrary byte inspection.
