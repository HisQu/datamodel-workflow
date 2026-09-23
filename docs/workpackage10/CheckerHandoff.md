# WP10 checker handoff

Status: preparation, 2026-09-23. This records the implementation boundary from
[WP10](../Workpackage10.md), [the intent flow](../IntentCQWorkflow.md) and
[the optional WP25 pilot](../Workpackage25.md). It is not a catalogue, a checker,
or an approval of any historical answer.

Reuse the [WP4 resolver](../../src/datamodel_workflow/datamodel_snapshots/resolver.py)
and [derived-result identity](../../src/datamodel_workflow/datamodel_snapshots/models.py).
The [WP5 attempt model](../../src/datamodel_workflow/threads/models.py) already pins
intent item IDs and CQ/shape revisions; do not duplicate that provenance store.

## One input and one report

The offline checker takes a pinned WP4 closure (manifest and the bytes identified
by it), candidate ABox bytes, the applicable CQ/shape catalogue revisions, fixture
bytes, and an explicit validation policy. It must not fetch imports, query remote
SPARQL services, depend on app startup, or choose a moving branch. The worker, CLI,
merge review and eventual publisher invoke this same core with the same policy;
their adapters own loading and presentation, not new validation rules.

The report records separately: syntax and identity, shape syntax, SHACL data
conformance, CQ execution, expected-answer comparison, catalogue consistency,
and optional ontology logic/build checks. Every section says `passed`, `failed`,
`skipped` or `unavailable` with a reason. A check that ran without a reviewed
expectation has an observed answer and an `unassessed` comparison; it is never a
passing regression. Malformed queries/shapes, forbidden query operations, timeout
and missing required tools are explicit failures under the selected policy.

The derived report key includes the WP4 `closure_sha256` **and** exact ABox,
catalogue/fixture, policy, inference profile, checker version and optional tool
recipe/image hashes. The snapshot hash continues to identify source closure only.
Changing an accepted example or strictness policy invalidates a report even if
the TBox did not change. The receipt names all inputs so local and CI results can
be compared without repurposing a source hash as a validation hash.

## CQ and fixture semantics

Preserve the user's initial message and its source references as WP5 thread items.
WP11 proposes plain-language questions linked to those item IDs and draft revision;
it may subsequently propose executable queries and example answers. An empty
catalogue is valid at this point. A proposal has no reviewed oracle. Do not copy
its observed result into `expected` or alter an accepted expectation to make a
draft pass. Follow-ups create a new attempt/revision with links to retained intent.

Each executable fixture needs a CQ ID, query revision, exact dataset/graph scope
(document, segment or corpus), applicability decision, inference profile and a
reviewed expectation revision. The comparator distinguishes:

| Case | Expected result | Outcome |
|---|---|---|
| `ASK` | Explicit `true` or `false` | Compare boolean equality. `false` can pass. |
| `SELECT` | Explicit bindings, possibly empty | Compare RDF terms and multiplicity; ignore row order unless order is part of the question and fixture policy. An unrelated nonempty answer fails. |
| Not applicable | Reviewed scope decision and reason | Record exclusion; do not count as a pass or as an empty result. |
| No reviewed expectation | None | Preserve the observed result as unassessed; exploratory draft can reach review, required release regression cannot pass. |

Use explicit RDF term kind, datatype and language in binding expectations; avoid
comparing display strings. Decide any blank-node matching and numeric-value
normalization in the versioned comparator policy before using such fixtures. A
corpus-only CQ is not run as a per-document failure. A reviewed empty result means
the scoped fixture supplies no match; it does not assert that an event never
happened. The WP1 evaluation manifest's `expected_cqs` are reviewer evidence and
do not themselves execute SPARQL or replace this fixture contract.

## Review and rollout boundary

Derive shape suggestions only from supported constructs. `rdfs:domain` or
`rdfs:range` alone never becomes a required property/minimum count. Keep each
proposal, explicit coverage exemption and review provenance visible. Draft checks
may be incomplete; catalogue publication and extraction release use their selected
policy and reviewed inputs. D18 still decides strictness and authorization, so this
preparation does not grant automatic acceptance.

Use a small independently reviewed positive/negative fixture set for checker
tests, including ASK false, empty SELECT, wrong-but-nonempty SELECT, invalid SHACL,
and changed fixture/policy cache keys. Synthetic fault fixtures prove mechanics,
not historian-approved gold. The pinned English and RG catalogues are candidate
sources until reviewed. WP25 may reuse this offline checker through one optional
ODK/ROBOT adapter with the identical pinned closure and explicit tool receipt; it
must not create a parallel evaluator or become a required dependency for ordinary
SHACL/CQ checks.
