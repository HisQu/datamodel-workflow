# Local review: source-led modelling, continuation and checked publication

For the delivery order and definition of complete, use the
[completion plan](RefactorCompletionPlan.md). The checks below are existing
partial-flow evidence. D1 will consolidate them into one repeatable software
journey; they do not yet establish full end-to-end acceptance. The newer
[CQ decision walkthrough](workpackage31/LocalAcceptance.md) is available now.

Updated 2026-09-25 for the existing refactor PR. Use
`C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow-refactor`, branch
`refactor/datamodel-workflow`. The original checkout remains separate.

UI: [localhost:3012](http://127.0.0.1:3012/app?view=threads).
API: [localhost:8012/docs](http://127.0.0.1:8012/docs).
Mongo: `127.0.0.1:27027/dmw_refactor_wp2`. Corpus and thread writes use this isolated
local database. Ontology publication and personal-prompt saving have separate,
explicit Git destinations. Personal recipe saves and a synthetic staging
publication have been exercised; check the selected repository/branch before a
write. A saved personal recipe is not an ontology release.

## Five useful office checks for Johannes

The first **real-source** conversation is now available in the
[Core/RG review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_rg_mainpath_20260924).
It contains two model-generated CQ proposals, the first failed response and a saved
correction with a populated draft. It still has validation errors and cannot be
marked reviewed. Read the request, questions and the linked original record; assess
whether the questions fit the research intent and whether abbreviations/uncertainty
are treated appropriately. Do not use this draft as an accepted historical model.
The [execution note](workpackage11/RealCoreReview.md) separates model errors, checker
findings and remaining acceptance work. Opening/reloading it makes no model call.

Sign in as `wp3-reviewer` with the local password in `.local/wp3/login.json`.
The `wp2-reader` account remains read-only. Johannes represents both operator and
historian; machinery tests do not approve historical meaning.

1. Open the [synthetic two-source conversation](http://127.0.0.1:3012/app?view=threads&thread=thread_wp11_synthetic_review_20260924).
   Read both assistant replies, the proposed question and the saved correction.
   Reload and open a cited source: history should persist and the Sources view
   should open the exact document ID. These are invented records and mock replies, clearly labelled.
2. Open **Context for the next attempt**, then **Preview context**. Check whether the original
   intent, active corrections, pending notes and reviewed proposal are distinguished
   clearly. **Save context snapshot** preserves the audit. **Continue in new thread**
   starts another conversation with those decisions; **Open previous conversation**
   takes you back to its full history. Neither operation generates or publishes.
3. Open [Threads](http://127.0.0.1:3012/app?view=threads), switch between linked records
   and conversations, and check whether the active work is obvious. Batch status
   should remain compact. The delivered batch also prepares draft extraction on
   the same worker; it does not authorize accepted export.
4. Open [Profile](http://127.0.0.1:3012/app/profile) → **This computer** → **Refresh device status**.
   The client is online and ready after a tested restart with the same OS keyring
   identity and connection mode. The model picker lists five exact Claude models
   for its local connection. Reading status or
   the catalogue makes no model request. **Model connections** also shows personal
   API usage and optional limits; unknown cost or quota is not zero.
5. Open the [current synthetic model draft](http://127.0.0.1:3012/app?view=threads&thread=thread_saved_draft_trial_20260925)
   and its [extraction trial](http://127.0.0.1:3012/app?view=threads&thread=thread_saved_extraction_trial_20260925).
   Check the saved questions, cited fictional source, assistant reply and pilot
   status. The trial keeps its failed attempts visible. **Try extraction with this
   draft** prepares a new thread from the exact saved model; it does not approve
   or publish that model. Opening history and preparing inputs make no model call;
   starting extraction does. Use this current-format fixture for the handoff,
   rather than the older synthetic or invalid real Core drafts.

Focus feedback on whether evidence, pending instructions and review decisions are
clear, and whether continuation preserves what matters. No immediate domain sign-off
is needed to continue engineering. The real-source comparison remains a release gate.

The latest slice adds registered draft-pilot progress and replaces partial batch
scheduling with atomic creation. Local annotation batches need a pinned annotation
prompt and compatible pinned label guidelines. Configured-catalog extraction still
needs its own pinned candidate and prompt. A separate saved-modelling-draft trial
uses a pinned extraction prompt and the exact saved proposal, without final
review or publication. The local prompt is pinned to commit `81d11dfb6fe4f825597eb54f505ed6332c1369f0`;
the snapshot Git cache fetched and parsed its one `extract` stage without a
provider call. Runtime reports `saved_extraction_ready=true`. One local Haiku
extraction attempt on the fictional source passed through HTTP, the durable worker
and the paired client. Its valid JSON was wrapped in a Markdown code block, which
the live decoder rejected. The shared decoder now accepts one complete JSON fence.
An offline replay of that exact stored reply passed the checker without another
model call; one proposed CQ remains unassessed. The original failed attempt and
pilot status remain unchanged. This is software-path evidence, not a successful
reviewed live pilot or historical approval.
For the Core-only first proposal, explicit new owned
`target_shapes_path` and `target_cqs_path` supply proposed shape/CQ source paths;
they are hashed and checked against the frozen Git head before any write. These
are proposed artifacts, not approved baseline content. The same proposal revision
identifies checker, draft extraction and publication inputs. Automated tests cover
the mechanics; do not interpret them as a completed real Core pilot.

## Local runner and personal connection check

On **Profile**, the personal runner panel offers a one-time pairing code, status
refresh and revoke. Use the [DMW Connect source-build steps](../connect/README.md)
on the same machine; install and sign-in steps shown in the profile are guidance,
not a signed installer or in-app provider login. The local client has been paired
to this website and observed online/ready. The shared model picker received five
exact Claude model entries from the SDK capability probe with `local` connection
mode. A neutral Haiku SDK request succeeded with zero tools/MCP; a second neutral
request passed through the website, paired client and remote adapter with usage.
A saved-draft extraction trial has since called Claude with a fictional source,
as recorded above; a complete DMW modelling thread has not. Restart recovery
passes a malformed-HTTP-handshake then valid-WebSocket test.
The live restart trial exposed an unexpired socket lease being reported as a bad
credential. The gateway now distinguishes a busy session from revoked credentials;
the client retries temporary disconnects without replaying delivered calls. A
controlled API/worker restart then recovered using the same client process and
pairing after the old lease expired, with a fresh ready heartbeat. These checks
are not an uptime claim.

For a personal API key, **Profile → Connections** shows owner-scoped usage and
optional limits. Four personal provider credentials were imported into encrypted,
owner-scoped storage and their metadata was verified. API inference after migration
has not yet been verified. The separate installation catalogue is test-only here
and reports zero shared API models.
Tests cover reservation before each provider attempt, duplicate
delivery, cancellation, exhausted limits, unknown usage and revoked-key readback.
Displayed cost depends on provider-reported facts; unknown cost or quota is not
zero. These tests and the neutral Claude requests do not establish production cost
or remaining subscription credit. Full-suite verification passed **945 offline backend
tests, 174 disposable-Mongo tests with two Fuseki skips, 225 frontend tests in 53
suites, TypeScript, the production build, 19 independent DMW Connect tests and 13
configured quality commands**. The scan date-label follow-up passed 20 focused
frontend tests and TypeScript. The subsequent session-lease correction passed all
eight runner tests and the 19 client tests on Python 3.12 and 3.13.
GTA `ee3b3d3` in [PR #25](https://github.com/HisQu/GTA/pull/25)
passed all four CI jobs. Current DMW CI results are attached to
[the refactor PR](https://github.com/HisQu/datamodel-workflow/pull/183/checks). Real paired
WebSocket/catalogue and neutral website-to-Claude checks do not replace a full
modelling thread, WP18/19 OS and installer acceptance, or historical review.

## Independent checks while Core vocabulary review is pending

An invalid model draft now offers **Request changes**. It cannot be marked reviewed.
After that decision, **Manage linked records → Use current source versions** can
refresh the same thread for its next attempt. A reviewed draft can likewise be
continued and then refreshed. Earlier attempts still cite their original source
revisions. Try this on a synthetic thread; keep the saved real Core example intact
until its interpretation is reviewed.

The second-project automated proof uses a non-RG corpus with nonnumeric IDs and
the existing worker/review path; see [WP16](workpackage16/Implementation.md).
For the new combined-data check, run from the refactor repository:

```powershell
.venv/Scripts/python.exe scripts/verify_workflow_local.py
```

The script sends fictional records through the local API: individually they pass,
together they fail a declared SHACL rule, and a removal preview resolves the
conflict. It also checks replay and stale member identities. No provider calls,
data writes or approvals occur. This is an API prerequisite, not the finished
extraction UI; [WP21's record](workpackage21/Implementation.md) states the limits.

## Edit and validate a modelling recipe

Open the [Core review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_activation_review),
then **Generate datamodel proposal → Recipe and prompts → Customize copy**.
Edit a prompt section or add a supported model stage, then **Validate recipe**.
Unsaved changes block generation. **Use installed recipe** restores the configured
selection. Validation is free of model calls; personal saving needs an explicit
Git write branch and is disabled locally. See [the short WP29 guide](workpackage29/LocalAcceptance.md).

## Source correction review on the seeded synthetic record

For the new upload and original-Mongo preview flow, use the
[WP27 guide and fictional example](workpackage27/LocalAcceptance.md).
**Sources** reuses the source revision editor and record threads; imported IDs
do not have to follow RG's numbering conventions. Import activation saves source
evidence only, before the separate ontology mapping and SHACL integration gate.
If sources change between pages, **Refresh list** restarts the list and preserves
the open record. An import preview also needs review again after a corpus change.
The local Mongo replica set already meets this publication requirement.

At [local app port 3012](http://127.0.0.1:3012/app), sign in as `wp3-reviewer`
and open Regest `99992601` in the existing record viewer. The new **Source
revisions** panel shows its captured original and current revision. The synthetic
`Petcr` → `Peter` correction is already saved. Compare those versions first; for
your own save, choose another obvious fictional typo, enter a reason and preview
the diff before saving.
Reload and compare the current text with the original revision: both exact texts
and their references should remain available. Open the
[synthetic source-review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_wp26_browser_review),
use **Use current source versions** for its next attempt and check that older
results still cite the old source. The existing Regest results below the panel
remain on original `RG_raw` and can change through the legacy path; the managed
revision history is the stable correction record. A text correction does not run
generation or require SHACL approval. Automated local browser checks passed
correction, original comparison, reload and explicit thread refresh at 1440, 986
and 375 px without overflow or JavaScript errors. Historian review remains open.

## What is implemented and what is still gated

- The shared provider catalogue, immutable ontology snapshots, owner-scoped threads,
  durable worker, supported annotation/modelling recipes and CQ/SHACL checker are implemented.
- WP12 adds exact-candidate preparation and recoverable Git commit/tag publication.
  Independently reviewed CQ answers and shape requirements are required; an earlier
  **Mark reviewed** action does not publish. The publication UI is available only
  when a project publication repository is configured. This local instance has not
  activated real Core publication.
- WP13 adds durable, bounded annotation and draft-extraction batches on the same
  queue with atomic child creation and exact frozen inputs. The older scheduling
  retry path has been retired; interrupted jobs retain their existing attempt audit.
- WP14 adds context snapshots and new-thread continuation. Provider-native session
  reuse remains pending GTA adapter support; no token-saving claim is made.
- WP15 removes the duplicate HTTP cache and blocks legacy release bypasses when the
  new project contract is enabled. OPA/NER/haiu dependencies still serve active old
  consumers, so full deletion and production cutover are not complete.
- WP26 now persists exact source-section revisions, first-read RG baselines and
  correction history behind scoped read/edit policy. The Regest entry hosts a neutral
  correction panel; linked sources can be refreshed explicitly for the next attempt.
  Legacy generation still uses original `RG_raw`, as the UI notes. Named lemma and
  segmentation versions remain open. WP27 now preserves upload bytes/provenance and
  supports reviewed bounded activation; durable whole-source refresh remains open.
  WP29 now edits and validates supported recipes in-app; broader pipeline
  composition, new stage types and corpus tool grants remain open. The read-only
  CQ display and profile/status/navigation refinements are delivered. Versioned CQ
  editing and a flow view remain planned in [WP30](Workpackage30.md), over the
  existing recipe and checker rather than a second executor.
- WP16 unifies current source reads for preparation, linked records and accepted
  examples, with a configured versioned non-RG store. The upload/connector sample UI
  is available; a real second-domain run remains pending. Selected sources do not
  grant corpus search.

Daniel's six-module Core at commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is the
chosen starting baseline. Its [pinned 15-module closure](workpackage4/CoreActivationDraft.md)
is now active locally for exploratory modelling. The current/historical snapshot APIs
and preparation against record `10100081` passed without a provider call. Initial
CQs still come from intent. Annotation on this baseline awaits its guidelines; real
publication remains disabled. Old-version compatibility is not a refactor acceptance goal.
The read-only [Core preview](http://127.0.0.1:3012/app?view=ontology&ontology_source=core)
remains available. A blocked real run does not silently substitute a mock.

## Office feedback to resolve

- The Core hierarchy currently warns about the anonymous OWL superclass expressions on
  `fco:Participation` and `rgo:Marriage`. Both are valid, defined classes. Show the
  named parent and explain that the restriction/intersection is omitted from the flat
  hierarchy; shorten the separate warning that the six-module read-only preview does
  not resolve external imports. Generation uses its pinned import closure.
- Replace the verbose provider usage panel with compact usage history and limit
  bars, expandable detail and collapsed revoked connections. This presentation
  remains pending. Never infer a quota, credit balance or percentage from missing
  provider facts.
- Raw threads and their messages remain owner-only; reviewed accepted evidence is
  deliberately shared within the project and is not a shared transcript.

## Repeat automated checks locally

```powershell
.\.venv\Scripts\python.exe scripts/local_wp2.py start
.\.venv\Scripts\python.exe scripts/local_wp2.py status
.\.venv\Scripts\python.exe scripts/verify_workflow_local.py
.\.venv\Scripts\python.exe scripts/verify_corpus_local.py
.\.venv_test\Scripts\python.exe scripts/run_tests.py -q
.\.venv_test\Scripts\python.exe -m pytest -q -m integration --allow-hosts=127.0.0.1,::1
```

`verify_workflow_local.py` signs in to the actual API and checks correct and wrong CQ
answers, invented vocabulary and missing required SHACL data. It also checks that
ontology example facts cannot fill missing data, subclass constraints apply, and
unsupported inference fails explicitly. It creates no thread,
makes no model call and publishes nothing. Integration tests use uniquely named
disposable databases and delete only those databases, never the application database.
`verify_corpus_local.py` uses separate synthetic record `99992602` and a pinned
thread to check exact CRLF text, original comparison, save replay, explicit refresh
and history. It passed twice against the local API without model calls.
`local_wp2.py stop` also stops local Mongo; do not run it during integration tests.

The review account's API credentials are encrypted in owner-scoped Mongo records;
manage them in **Profile → Model connections**. The encryption keyring stays in
ignored local configuration, separately from Mongo. The older
[environment credential guide](workpackage3/LocalTesting.md#update-local-provider-credentials)
describes the retained original setup, not the personal connection path.
Google labels omit `models/` while exact API identifiers retain it. Discovery and
completion support do not establish subscription authentication; WP17-19 own that work.

## Evidence and remaining acceptance

The [current execution record](workpackage15/ExecutionReview.md) records combined tests,
browser checks, source counts and their limits. That earlier browser exercise uses synthetic
records and made no provider call; the separate neutral GTA Haiku check above did.
Publisher tests use fake Git boundaries plus real
disposable Mongo; actual staging GitHub publication/recovery is still pending.

Before a real release: review the exploratory Core identities/pins, CQ expected answers
and mandatory data requirements with the ontology owner, rehearse publication in a
disposable staging repository, verify viewer/generation consumption and preserve
unfinished work during cutover. WP20/21 extraction release is a separate gate.
Optional ODK remains optional; the same shared checker owns validation.

Remote Python CI reuses the existing GitHub App through Actions variable
`APP_ID` and secret `APP_PRIVATE_KEY` (PEM contents, not a local path). These map to
the existing local App credentials; Actions reserves names starting with `GITHUB_`.
The shared install action requests Contents read access only for repositories in
`tests/requirements.txt`. The App installation must include all those repositories.
No separate `DEPENDENCY_READ_TOKEN` is needed. Local credentials are not copied to
GitHub automatically. The GitHub App setup was verified by the earlier
[four-job CI run](https://github.com/HisQu/datamodel-workflow/actions/runs/36013429362)
at `48103e2`; the new branch state still needs its post-push CI run. See the
[cleanup audit](CleanupAudit-2026-09-24.md) for that earlier evidence.
