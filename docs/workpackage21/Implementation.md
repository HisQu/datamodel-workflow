# Prospective dataset checks: WP21/WP28 prerequisite

Delivered 2026-09-24 on `refactor/datamodel-workflow`. This is a draft checking
boundary, not completion of [WP21](../Workpackage21.md) batches or
[WP28](../Workpackage28.md) mapping. It implements the checking prerequisite in
WP21 step 5 / W21-AC8 and WP28 step 5. The six-module Core selection and local
`coreApplied` correction are settled; the saved real draft still fails exact
evidence spans and proposed-term checks. A newer local [WP4 resolver replay](../workpackage4/README.md#linked-data-correction-and-core-review-candidate)
clears its inherited DOAP vocabulary failure. [The overall plan](../refactor_plan.md#36-source-preparation-and-integration)
keeps source cleaning, semantic mapping and accepted integration separate.

## What works

Two records may each satisfy a SHACL shape but conflict together. The fictional
local example gives the same person two different names under a deliberately
chosen single-name rule. Each record passes alone; their combination fails.
Previewing removal or replacement of the conflicting record resolves the conflict.
This artificial rule is a test fixture, not a proposed historical requirement.

The authenticated `POST /api/validation/integration/check` takes an explicit
project/corpus, draft contract, reference snapshot and proposed additions,
replacements or removals. It constructs the combined instance graph itself and
runs the existing CQ/SHACL checker at corpus scope. Blank nodes remain isolated
between members; identical inputs produce identical identities. Ontology example
individuals cannot fill missing values in source data.

The snapshot manifest binds exact members. Replacement/removal requires the old
member fingerprint, including its source reference, revision and RDF bytes. The
result binds the prior manifest, snapshot revision, operations, resulting members,
combined graph and checker report. A source-only or destination-revision change
therefore changes the applicable identity even when graph bytes stay the same.

## Ownership and limits

- [Dataset composition](../../src/datamodel_workflow/validation/datasets.py) owns
  member identities and pure operation rules. The existing
  [bounded worker](../../src/datamodel_workflow/bounded_execution.py) isolates RDF
  composition from the server process; network access is disabled there.
- [Validation routes](../../src/datamodel_workflow/routes/validation.py) own typed
  HTTP input and one shared two-job capacity/cancellation guard for both draft
  check endpoints. No scheduler, model execution, storage or acceptance path was
  added. Payloads are capped at 4 MB, 500 members and 500 changes. Composition has
  a 100,000-triple limit and 30-second deadline; parsing is bounded by input size
  and time, not an operating-system memory quota.
- [WP10 checker](../../src/datamodel_workflow/validation/checker.py) remains the
  sole vocabulary, CQ and SHACL authority. The canonical RDF serializer now lives
  in [rdf.py](../../src/datamodel_workflow/rdf.py), reused by
  [model candidates](../../src/datamodel_workflow/generation/candidate.py),
  [publication](../../src/datamodel_workflow/publishing/preparation.py) and dataset
  composition instead of repeating graph serialization.
- The supplied contract and snapshot are **client supplied and unverified**.
  Precondition checks compare against that supplied snapshot; they do not prove
  the current state of an external destination. The response explicitly sets
  `release_eligible: false`. Nothing is stored, approved, published or exported.

## Verification and local use

[Dataset tests](../../tests/validation/test_validation_datasets.py) cover cross-record
conflicts, replacement/removal preconditions, source provenance, destination
revision identity, blank-node isolation, deterministic ordering and scope/byte
checks. [HTTP tests](../../tests/validation/test_validation_route.py) cover authentication,
invalid requests, resource bounds, failed/passing combinations and capacity reuse
after timeout or caller cancellation. A disconnected caller cannot free a slot
while its underlying job still runs; late failures are observed. Existing
candidate/publication tests protect shared serialization.

With the isolated local stack running, from the refactor repository:

```powershell
.venv/Scripts/python.exe scripts/verify_workflow_local.py
```

The [existing local verifier](../../scripts/verify_workflow_local.py) now exercises
both individual records, their failing combination, stable replay, a passing
removal preview and rejection of a stale fingerprint through the actual API.
It uses fictional data and makes no provider call or database write. The dataset
preview currently has an API/test entry point; it is not a completed frontend
extraction flow.

Integrated local verification: the 792-test offline suite passed before the final
cancelled-caller regression was added; all six route tests then passed. All 113
disposable-Mongo tests and 141 frontend tests pass. Targeted Ruff/strict typing,
TypeScript 5.9.3 and the production build pass. The actual local API passes the
individual/combined/removal examples above. Desktop and 390-pixel browser checks
confirm that the saved invalid Core draft offers Request changes, cannot be
approved or refreshed before review, preserves history on reload, and produces no
page errors, horizontal overflow or workflow writes during inspection.

## Next boundary

[WP20](../workpackage20/Implementation.md) has established the immutable draft candidate,
server-authorized source selection, durable execution and inbox correction/review.
These carry draft authority only. After a reviewed WP12 publication, the release
path must select that receipt's exact inputs. WP21 still needs a bounded real
pilot with recorded membership, per-record and prospective-dataset results,
reviewed quality evidence and an explicit release decision. Approved releases,
mapping recipes, batch accounting and semantic acceptance remain open.
[WP22](../Workpackage22.md) owns authoritative destination loading and conditional
integration: recheck when the destination changes before writing. The current
draft endpoint is not evidence that those release or write gates are satisfied.

Design rule: retain one checker, serializer, queue and source store. Keep the
deterministic dataset transformation below I/O and make authority explicit rather
than introducing parallel workflow state or downstream exemptions.

## Return extraction evidence to model design

The thread's current extraction draft now offers **Discuss model**. A reviewer
selects one source passage and explains what needs reconsideration. The command
opens a new Mode A discussion at Needs input, with the exact document revision,
source span, extraction attempt/draft, candidate and observed check outcomes.
Its backlink opens the original draft. This is a question for review, not a finding
that the ontology is wrong. A provider-only failure without source evidence cannot
use this path.

[Extraction handoff](../../src/datamodel_workflow/threads/extraction_handoff.py)
owns evidence selection and diagnostic projection. The shared
[thread fork](../../src/datamodel_workflow/threads/fork.py) now serves both this
command and ordinary modelling continuation, replacing the route's duplicated
creation/recovery sequence. [Modelling context](../../src/datamodel_workflow/threads/modelling.py)
uses the reviewer's reason and labelled diagnostic data in the next prepared run;
compaction and further continuation retain the provenance. Full check details
remain in the original draft rather than being copied into every prompt.

The server verifies owner, branch and exact immutable attempt/source identities.
Interrupted creation and repeated requests recover the same target; a changed
reason or evidence selection cannot reuse that identity. Source extraction history,
accepted graphs and release authority remain unchanged. The command performs no
model call. A later modelling run still requires explicit source/configuration
preparation, and a changed source requires deliberate refresh rather than silent
rebinding. Context exceeding the existing modelling input limit is rejected
before creation.

[Handoff tests](../../tests/extraction/test_modelling_handoff.py) exercise HTTP,
actual Mode A preparation, compaction, access boundaries, differing evidence,
concurrent creation and recovery on either side of the audit append. Frontend
tests cover explicit selection/reason, retry identity and stale navigation. This
implements WP21 step 8's new-discussion path, not W21-AC7's full historical
interpretation/release acceptance.

For local software review, open the [fictional extraction example](http://127.0.0.1:3012/app?view=threads&thread=thread_extraction_handoff_trial_20260925),
expand **Discuss model**, select a passage and enter a question. Opening the new
discussion should make no provider call. Reload it and use the original-draft
link to inspect its evidence. This example is an explicitly labelled offline
reply replay, not a new paid run or historical validation.
