# WP20/21: frozen extraction candidate and durable draft execution

This implements WP20 candidate preparation and WP21's one-record and bounded
draft-batch workflows: server selection, durable execution, correction and human
review in the thread UI.
It is not an approved extraction release. Daniel's six-module Core baseline and the local `coreApplied`
correction are selected; the fictional fixture is independent of them. The
[saved real Core draft](../workpackage11/RealCoreReview.md) still needs model
correction and review before a WP12 publication can supply the extraction release.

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

## Durable worker and review boundary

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

The [server adapter](../../src/datamodel_workflow/runtime/extraction.py) loads the
configured pinned Core closure, SHACL/CQ artifacts and extraction prompt. It also
accepts a saved Mode A modelling proposal as draft input, loading its exact
persisted owner- and branch-scoped bytes with the same pinned extraction prompt.
The [commands](../../src/datamodel_workflow/routes/thread_extraction.py) expose a
candidate summary and enqueue only an owner's saved intent and linked source.
Changed candidate or source identities require a refresh. Configuration and saved
attempts share `ExtractionLimits`; execution consumes the attempt directly, and
its input fingerprint also binds the review receipt.

The saved-draft path freezes `model_draft = {model_thread_id, draft_item_id,
draft_revision}` on the extraction thread at intent creation. Candidate GET takes
the same three query fields; extract and pilot registration carry the object.
The server resolves the persisted proposal and checks thread binding and the
candidate hash. The existing inbox offers **Try extraction with this draft** on a
valid saved modelling proposal, preloads its saved source IDs and latest intent
into the existing extraction composer, and shows draft authority. It does not
require a final model review before this software trial. The separate configured
catalogue path remains intact. Neither path grants publication, semantic approval,
automatic acceptance or export through a draft response.

The initial Core-only proposal may have no approved target SHACL/CQ files in its
pinned base. Explicit `target_shapes_path` and `target_cqs_path` designate proposed
owned source files; candidate building validates and hashes their exact bytes,
using one shared proposal revision across checker, draft extraction and publisher.
Publication checks a new owned source path is absent at the frozen Git head before
any write. This closes the first-catalogue software gap without treating proposed
questions or shapes as approved ontology content.

The existing inbox can create extraction threads, select one of several linked
records, show the sourced ABox draft and its checks, and record Reviewed or Request
changes. A new saved instruction after Request changes can start another attempt;
previous drafts remain in history. A failed run uses the existing frozen retry.
Technical output stays in expandable details, with source evidence shared by the
modelling and extraction review components. Reviewed is a draft decision, not
semantic acceptance, release or export.

Behavioral proof covers owner isolation, stale candidate/source rejection, queued
input identity, corrections, immutable history, frozen retry and draft-only review.
Frontend tests cover selection, failed requests, correction/retry, and review.
The free CLI fixture remains a mechanics test; no fictional result is presented
as a historically reviewed Core extraction.

## Registered draft pilots

The [pilot service](../../src/datamodel_workflow/threads/pilots.py) freezes the
candidate hash and all source references from the requested thread revision.
Later link edits do not change that membership. Registration pins the revision
observed by the command; it does not lock the discussion or approve its contents.
The existing inbox can register another pilot after design changes and inspect
previous plans without overwriting them.

For each registered source, the view selects the latest matching persisted
extraction attempt in the same owner/project/branch. It checks exact source,
candidate and run identities and reports its draft and review receipt. Missing,
failed and changes-requested members remain visible; an older reviewed success
cannot hide a newer failed attempt. Unassessed questions remain separate facts.
The denominator is the registered membership, not just successful outputs.

The projection reuses the stored attempt and extraction input hash; it does not
load another model, run a checker or grant release/export authority. UI verification
uses synthetic fixtures. The real Core candidate still needs configured, reviewed
model/shape/CQ inputs before this becomes a historically meaningful pilot.

## Durable draft extraction batches

The existing [thread batch service](../../src/datamodel_workflow/threads/batches.py)
also schedules up to 20 extraction drafts from one exact saved Mode A modelling
draft. The request names that draft, its server-derived candidate hash, source
IDs, intent and model selection. The server resolves the owner- and branch-scoped
candidate once, verifies its hash, prepares each exact source revision, and
publishes the manifest and ordinary queued child threads in one transaction.
An identical batch ID replays the stored result before resolving the candidate
or source again. Browser reload does not restart the work.

Each child uses the same extraction executor, limits, audit and review command as
the one-record pilot. Batch status shows every child, including failures and
draft IDs; a failed child does not replay or suppress siblings. The manifest
reports `authority: draft` and `release_authorized: false`. No batch outcome is
automatically accepted or exported. Tests use fictional documents and GTA's mock
provider; they prove queue and review mechanics, not real Core quality.

This is a WP20/21 draft batch for exercising software before a release decision.
It does not restore the former browser workflow that autoaccepted annotation and
per-record ontology results, and it is not an approved released extraction batch.

## Remaining release and real-pilot gates

The installed Core configuration still needs the reviewed modelling outputs and
pinned extraction prompt/shapes/CQs before a real pilot can run. Server readiness
reports missing configuration instead of constructing a substitute baseline.
The release path must consume a reviewed WP12 publication receipt; the current
configured candidate carries draft authority only.

Reviewed quality evidence for the registered pilot, the approved provenance
RDF mapping, D18 acceptance/breaking-version policy, historian review, WP12 staging
publication rehearsal and an explicit release decision remain open. Generic
thread acceptance remains annotation-only. No Core or original Mongo data was
mutated. The [architecture contract](../ArchitectureAlignment.md#module-contracts-and-independent-use)
continues to require one checker, source store, completion loop and durable queue.
