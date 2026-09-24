# WP20/21: frozen extraction candidate and durable draft execution

This implements WP20 step 4 and the first executor boundary in step 5, together
with WP21 step 1. It is a local one-record preview, not the queued, historically
reviewed pilot or an extraction release. Daniel's Core baseline remains pinned
through `coreApplied`; the included fictional fixture is independent of it.

## Implemented boundary

[Candidate preparation](../../src/datamodel_workflow/extraction/candidate.py) freezes
the exact snapshot, prompt text and revision, SHACL bytes, CQ catalogue records,
checking policy and regression fixtures. Supplied CQs must match their pinned
catalogue even when their expected answers are not reviewed. Candidate identity
does not assert publication, historian review or source access authority.

[Execution](../../src/datamodel_workflow/extraction/engine.py) runs one installed
`extract` prompt stage through the existing GTA-backed `run_stage`. It records a
separate run identity for source revision/text/segments, intent, provider/model and
budgets. Provider output contains instance data and source evidence, with no
ontology, shape or query edits. New instance identifiers are allowed; new schema
terms and schema axioms are rejected. Each assertion needs an exact selected-source
quote and offset. Interpretation remains labelled and requires human judgment.
An empty extraction is assessed by the same fixed CQs and shapes.

The existing checker runs on the proposed instance data with the frozen contract.
Unreviewed CQ comparisons remain visible as unassessed; passing mechanics never
confers historical accuracy or approval. Call count, aggregate estimated tokens,
per-request tokens and provider deadline are bounded. RDF/evidence preprocessing
runs in the shared socket-disabled, killable subprocess boundary; offline checker
operations retain their own deadlines. These limits are not a provider billing
guarantee or a single wall-clock deadline covering all local checks.

## Run the free local example

From the refactor folder, run:

```powershell
.venv\Scripts\python.exe scripts\preview_extraction.py scripts\testdata\extraction-preview\job.json --response-file reply.json
```

The fictional source says **Anna is a person**. The supplied reply names Anna and
links both assertions to exact source passages. The command uses GTA's existing
mock adapter and returns JSON: `authority: draft`, `release_eligible: false`,
`provider_called: false`, with the checker and source-evidence results.

To try a failure, copy the fixture directory somewhere local, change a `quote` in
`reply.json`, and run against that copy's `job.json`. It should return
`invalid_source_span` and exit code 1. Changing pinned model bytes without updating
the manifest fails integrity checks with exit code 2. The unchanged example exits 0.
The [CLI regression](../../tests/extraction/test_extraction_cli.py) exercises these same cases.

This command replays a supplied model reply; it does not demonstrate that a live
model will generate a good extraction. Local input files are unverified assertions
of provenance, so they cannot authorize publication or acceptance.

## Reuse and deliberate limits

- One provider/feedback loop, one CQ/SHACL checker, one exact-source evidence rule.
  Modelling and extraction share strict proposal parsing, assertion evidence and
  contract-error conversion. No additional retry loop, job store or acceptance path.
- Canonical JSON hashing lives in the existing content-hash module. Publication
  retains its existing import name while using that same function.
- The checker CLI and extraction CLI share
  [local artifact loading](../../src/datamodel_workflow/validation/local_inputs.py).
  A local file may carry an explicit `source_id` for a frozen HTTP dependency;
  this never turns its URL into a filesystem path or permits a path escape.
- The first preview supplies full frozen ontology/shape/CQ context and rejects
  requests above its token budget. Large-Core context selection must reuse WP6/7
  before live pilot activation; no competing retrieval pipeline was introduced.
- Assertions require named subjects and URI or literal objects for exact evidence references; blank
  node assertions are explicitly unsupported here. User-configured tools, corpus
  search and grants remain WP29, not an implicit permission from a prompt.

## Remaining gates and next slice

Verification for this slice: **864 offline backend tests and 113 disposable-Mongo
integration tests passed**. Ruff, undefined-name checks and strict typing passed
for the changed boundaries (43 source files and both CLI adapters). The actual
local HTTP workflow checks and the supplied-reply preview passed with checker
`wp10-checker-8`. The source/fixture hash tests preserve byte identity across
platforms; pytest now configures its source path explicitly so focused test files
do not depend on collection order. No frontend files changed.

The next integration must prepare candidates from authorized server-side reviewed
artifacts, use existing source loading and the existing durable thread queue, then
show results in the current review workspace. A direct CLI does not prove these.
Aggregate pilot membership and reviewed quality evidence remain open. Generic
thread acceptance currently has no extraction task registration.

The approved provenance RDF mapping, D18 acceptance/breaking-version policy,
historian review, WP12 staging publication rehearsal and explicit release decision
are still required. No provenance vocabulary IRIs were invented. The local Core
DOAP endpoint diagnostic remains in [Core inputs](../workpackage4/CoreReleaseInputs.md).
No Core or original Mongo data was mutated by this slice.

## Durable worker boundary and architecture review (2026-09-25)

The [prepared extraction contract](../../src/datamodel_workflow/extraction/prepared.py)
now survives serialization through the existing thread work envelope. The shared
worker runs the same extraction engine and stores its bounded draft, checks and
source evidence in ordered thread history. Candidate integrity is verified before
provider credential access. The report stores turns once rather than duplicating
their messages and usage in separate transcript fields.

Task dispatch is explicit. Annotation edit/copy/accept operations reject modelling
and extraction drafts; the acceptance service also enforces its annotation-only
authority. A rate-limited extraction is not automatically replayed after possible
provider spending. Retry retains the frozen candidate and exact source revision.
These behaviors are exercised with the existing disposable Mongo worker path.

This is an internal integration boundary, not a user-facing real Core pilot.
There is no extraction preparation HTTP endpoint or new review screen yet. The
next slice must select authorized exact model artifacts on the server and connect
the existing UI. A modelling review and a precommit publication candidate do not
constitute an approved extraction closure. No release, automatic acceptance or
export was enabled.

Feature expansion paused for the requested [architecture review](../ArchitectureAlignment.md#module-contracts-and-independent-use).
It removed shared-rule duplication, enforced independent module imports, grouped
publication code and categorized the tests before another workflow is activated.
