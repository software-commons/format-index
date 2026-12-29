# Evidence preparation

The first edition uses one immutable claim revision per scoped tuple.
Each exact citation is a separate dependency. Preparation consumes two
safe JSON exports outside Git, produced by the research execution and
the later independent execution. Never send raw material to Git by this
route. Manually inspect every exported field, including all trace events.

Each export supplies execution, agent, harness, model, started, completed,
events (the safe SCES direct-inspection entries) and decisions keyed by
claim ID. Each decision supplies claim_sha256, conclusion, reasoning,
limitations, a targeted challenge for the reviewer, and bindings keyed by
dependency ID. For every binding supply source_sha256 and
dependency_sha256 of the **record files**, capture, outcome, reasoning,
and checks matching the SCES assessment schema. The receipt's sha256
instead identifies the inspected **document bytes**. Use separate
captures even if those bytes are identical. Keep the original inspection
events under private custody. Verify invocation, timestamps, targeted
challenge, scientific scope and rights independently of this adapter.

Run from the checkout with the pinned SCES environment.

    python tools/evidence.py prepare ../research.json ../review.json
    python -I -B ../policy/tools/sces/validate.py --repo .

This import is deliberately restricted to reviewed affirmative support
for first revisions. Supply only reviewed claims to prepare. It cannot
adjudicate conflicting assessments, import failure states or extend an
existing chain. Preserve failed executions and withheld decisions in
the investigation log. Record opposing bindings, conflicts, corrections,
withdrawals and revisions directly under the pinned SCES contracts.
Never change prior record bytes or reuse an earlier endorsement.

Commit reviewed inputs through the protected workflow. At the clean
source commit, supply an explicit selection outside Git matching the
pinned SCES selection schema. Use the exact HEAD SHA and list every
approved claim reference. Check the exclusions, coverage, recheck
deadlines, and actual UTC evaluation time. The policy directory must be
a separately verified checkout of the repository pin in AGENTS.md.

    python tools/evidence.py select ../selection.json ../policy
    python -I -B ../policy/tools/sces/validate.py --repo . --base FULL_TRUSTED_SHA

The selector runs the upstream validator with --write-build. Inspect
the generated report, coverage and bytes, and qualify interpretation
on the same revision before accepting an internal candidate. Neither
command grants redistribution or establishes live trust. For later
editions link previous_report and use the SCES upgrade procedure.
