# Format Index

Format Index answers two questions separately. Can a declared profile
represent a distinction? Does the proposed mapping keep it for these inputs?
The candidate covers nine profiles. It has no live trust approval or public
release. See the [scope](research/scope.md), [acceptance register](research/acceptance.md)
and [license scope](NOTICE).

The [consumer review](research/consumer-review.md) covers rules and adapter 1.1.0,
with dataset and schema 1.0.0. [Adapter 1.1.4](docs/mappings.md#representation-checks)
shows which target fields have evidence gaps and which available lists
match the requested distinction. It keeps the 1.1.1 request snapshots,
1.1.2 literal enum handling and 1.1.3 [CSV replay](docs/mappings.md#csv-replay).
These adapter changes require separate review.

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

## Check a package before using its answers

Use the full option names `--package` and `--sha256` at most once each
with `python -m client` and `python -m client.rehearsal`. The
[CSV replay command](docs/mappings.md#csv-replay) takes the saved response
digest as a positional argument and accepts one optional `--package`.
Repeated options, even with identical values, cause a usage error before
the command reads the request, saved response or package. Usage errors
omit argument values so an inline request or local path stays private.

Give `python -m client` the expected `--sha256` from an independently
retained copy. Recomputing the digest after an edit only identifies the
edited document. The client also checks each profile before answering.
For example, a profile listing `text` under both `expresses` and `excludes`
fails with `contradictory expressibility`, even for an unrelated lookup.
Two different profiles can disagree. Missing lists still represent gaps.

The FI-1 source revision or any of its nine IDs triggers checks of the
complete identity inventory, including each label and its sorted aliases.
Swapping the JSON and XML aliases would redirect a lookup for `JSON`.
Swapping the CSV header values could make `text/csv` with `header=present`
select the header-absent profile. Before dispatch the client checks each profile's
family, edition, profile name, extension, media type and header against
the frozen values and their single owning claim. This includes nulls.
Withdrawing the owning claim makes the identity unavailable to the adapter. The client
also verifies four directed links with both endpoints cited.
A build without a selection must retain
the [builder's](tools/project.py) records and evidence digest as its source.
These checks leave the adapter at 1.1.4 and apply only in the client.
Use the original checkout to replay an older client's behavior.

On failure, set the file aside and [reproduce the projection](docs/maintenance.md#reproduction)
from the reviewed inputs. A consistent edit to other observations can
still pass these local checks. Keep the independently recorded digest,
verify the selection and check for withdrawals. A successful read gives
no approval or assurance of current authority.

## Why did a search skip a profile?

From a complete FI-1 checkout with the [pinned reader](client/README.md)
and [schema dependencies](.github/workflows/domain.yml), try the
[offline inspection example](tools/explain_search.py).

```sh
python -m tools.explain_search "apache avro"
python -m tools.explain_search "RFC 4180"
python -m tools.explain_search --json "outside-fi-1"
```

The first query matches two labels and their second alias. The second
finds both CSV profiles through aliases alone. Positions start at zero
in the original claim, before projection sorts its aliases. Spaces count.
An empty string lists all nine profiles.

The JSON keeps the unqualified client response in `answer`. Its trace
cites the operation policy and matching claims. The separate `decisions`
list shows every ID, label and alias tested, plus the claim revision,
scope, conditions and limits. The last query omits all nine. It establishes
only that none of those names or IDs contain the literal after case folding.
It says nothing about other editions or what a format can represent.

The example checks the pinned report, evidence, domain inventory, document
and [operation policy](client/README.md#operation-contract) before comparing
the complete client response. It accepts LF or CRLF in the policy file.
A changed input, local withdrawal, expired selection or disagreement stops
the inspection. The optional `sces/advisories` must be a local directory.
Keep the [release checks and independent review](docs/maintenance.md)
in place. A local replay supplies no approval.

## Inspect and reproduce

Open [records.json](export/records.json) without running code. Look up a record
by ID, follow its field's `bindings` keys into `evidence`, then inspect each
claim, conditions, limitations, dependency citation and source. A null field
records an unassessed observation. Its binding identifies the relevant scope.
It supplies no assertion of absence. The [actionable product](knowledge/knowledge.json)
and [cases](knowledge/cases.json) are generated from the same selection.
See [maintenance and replay](docs/maintenance.md) for pins and checks.

For historical context see the [original founding charter](https://github.com/software-commons/format-index/blob/d0c6f10981ee5f9840d2cd73ae638d1461150656/README.md#founding-charter-historical). For current scope across projects see the [Software Commons knowledge architecture](https://github.com/software-commons/.github/blob/main/docs/KNOWLEDGE_ARCHITECTURE.md).

## License and attribution

For authorized original contributions, [Apache-2.0](LICENSE) covers code and tests. [CC BY 4.0](LICENSE-DATA) covers data and documentation. Credit Software Commons Format Index contributors and retain individual credits. See [NOTICE](NOTICE) for attribution, exclusions and upstream terms. Existing grants and specific notices remain in effect.
