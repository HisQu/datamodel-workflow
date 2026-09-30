# Local review: source-led modelling, continuation and checked publication

For the delivery order and definition of complete, use the
[completion plan](../RefactorCompletionPlan.md). D1's complete deterministic software
journey and the D2 question-only, model-parts, verification, assessment,
human-stage review and prompt/material/example journeys, plus D3 reviewed
line preparation and missing-row decisions, have passed through the current
interface. The trials below establish software behaviour, not historical
quality or release approval. The
[CQ decision walkthrough](../workpackage31/LocalAcceptance.md) is available now.

The previous cohort/viewer slice's latest full offline backend run passed
1,134 tests, with 253 integration tests deselected. Later cache-owner fixes
passed 85 focused cache/viewer/settings/tooling tests, strict typing and changed-file lint.
Its latest full frontend run passed 332 tests across
65 files, TypeScript 5.9 and the production frontend build; a later viewer
type addition did not change behavior. The full disposable-Mongo/Fuseki
integration run passed 253 tests with no skips. Nine local HTTP checker cases
passed without publication. The current search/access/starter slice passed 259
disposable-Mongo/Fuseki integration tests, 41 late affected Mongo tests, 94
affected nonintegration tests, 337 frontend tests across 66 files, TypeScript
5.9, production build, changed-file Ruff and affected strict mypy. Its broad
offline run passed 1,156 tests with one stale starter assertion; 19 focused
prompt-route tests passed after correction. No all-pass full offline rerun is
claimed. These results establish software behavior only.

Updated 2026-09-28 for the existing refactor PR. Use
`C:/Users/Johannes/Documents/MEPHISTO/datamodel-workflow-refactor`, branch
`refactor/datamodel-workflow`. The original checkout remains separate.

UI: [localhost:3012](http://127.0.0.1:3012/app?view=threads).
API: [localhost:8012/docs](http://127.0.0.1:8012/docs).
Mongo: `127.0.0.1:27027/dmw_refactor_wp2`. Corpus and thread writes use this isolated
local database. Ontology publication and personal-prompt saving have separate,
explicit Git destinations. Personal recipe saves and a synthetic staging
publication have been exercised; check the selected repository/branch before a
write. A saved personal recipe is not an ontology release.
The local backend and worker were refreshed while idle after this slice; the
maintained UI and API returned HTTP 200 without paid model calls.

## Same-owner saved stage inputs

2026-09-29, bounded row 17: successful datamodel stage outputs from exact
same-owner drafts/checkpoints bind declared typed external recipe aliases through
the existing resolver and worker. Frozen producer identities, inherited exact
source text/access evidence and symbolic PROV lineage remain distinct from aliases.
Affected tests cover revocation, owner denial, review separation, and the same
bound plan for model editing/extraction. These are bounded software checks.

The maintained-browser trial selected saved inputs, previewed recipient
`thread_5869906e64a643fb984874cc43337355` with recipe `754b954b`, retained the
original plan/source, and checked Clear plus reload invalidation. A second owner's
private read returned 404. There were no browser errors or model POSTs; scripted
provider usage stayed 2 before and 2 after with no paid calls. This proves UI selection/preview,
not a newly generated recipient result. The dark-app screenshot is retained at
`.local/research-trial/saved-inputs-app-dark.png`.

Affected disposable-Mongo checks passed 49 tests (6 deselected), including saved
source/flow, review, provenance, model-edit, extraction and cohort boundaries;
the final nine saved-input checks also passed. Frontend passed 411 tests in 78
suites, TypeScript 5.9, production build and maintainability. The final full
offline run passed 1,134 tests (301 integration tests deselected), after correcting
a stale exact stage-catalogue expectation without changing the production guard.
The baseline CI below does not cover this later saved-input slice; subsequent
CI is tracked on [PR #183](https://github.com/HisQu/datamodel-workflow/pull/183/checks).
General row 17 and D2-D7 remain open: cross-owner private outputs,
failed/provisional evidence, historical adoption and broader artifact kinds are
pending. Published accepted annotation/CQ reuse retains its existing authority.

## MongoDBAPI dependency security receipt

2026-09-30: [MongoDBAPI PR #15](https://github.com/HisQu/MongoDBAPI/pull/15)
ports the original PR #14 sensitive-logging/cleanup fix to current main, retaining
its authorship and current annotation spans. DMW pins MongoDBAPI 1.0.2 at
`991f38ee3cfea14a8d908a64d53f6e4374374a0b` in its dependency, lockfile and generated
test requirements; no other dependency changes are included. Eight isolated
upstream checks and 46 DMW dependency/offline/layout/local-launch checks passed
after the pin, with no real provider calls. The final post-pin affected Mongo
rerun passed 49 tests (6 deselected), covering saved inputs, review, PROV,
modelling/edit, extraction, sharing and cohorts. Strict mypy passed for 71 affected
generation/thread/runtime/route files; corresponding Ruff and `uv lock --check`
also passed.

The Sept 30 main-app refresh found no running/queued executable threads and
preserved shared Mongo, accounts and data. Backend `8012`, worker and frontend
`3012` were ready with the exact MongoDBAPI 1.0.2 pin installed. Read-only UI/deep-
link, API/auth, saved-artifact catalogue and viewer/snapshot checks passed,
including anonymous 401 and cross-project 403. The pinned 15-module closure has
six owned Core modules matching `workflow.knowledge.modules`; imports remain
read-only and viewer bytes match generation. The smoke harness's initial six-total
expectation was corrected to six owned plus imports; production was unchanged.
No completion calls, original-checkout writes or publication occurred.

## Repeatable research loop without API charges

The developer trial uses the current frontend, worker, storage and checks. Only
provider replies and Git hosting are local fixtures: prompts are saved in a real
local Git repository, and the existing provider adapter calls a scripted loopback
server. These fictional records and replies establish software behaviour, not
historical accuracy or approval of Core. Nothing is published to GitHub.

Keep the existing local Mongo service running. From the refactor checkout:

```powershell
.venv\Scripts\python.exe -m scripts.research_trial setup
.venv\Scripts\python.exe -m scripts.research_trial start
.venv\Scripts\python.exe -m scripts.research_trial accounts
```

Open [the trial](http://127.0.0.1:3013/app?view=sources&source_document=99993101)
in a separate browser profile or private window. Cookies are shared across ports;
using the same browser session can replace the sign-in for port 3012. Sign in as
`research-trial-owner` with its password from `.local/research-trial/accounts.json`.
The other account is `research-trial-other`. Setup activates these accounts only
in `dmw_research_trial`; it does not grant access in the original application.

The trial has two fictional records: `99993101` ("Alice petitioned.") and
`99993102` ("Bob petitioned."). Use the wording below because the scripted provider
checks the requested stage, selected material and revision before replying.

1. Open Alice in **Sources**, choose **New** in the thread column, then
   **Datamodel discussion**. Add Bob using the record picker. Save this request:
   "Compare the fictional petitions by Alice and Bob. Model each petitioner and
   the record that names them."
2. Choose **Run workflow**. Select the **Research trial fixture**
   connection and `meta-llama-3.1-8b-instruct`. Keep example selection automatic.
   **Preview inputs**, inspect the two source references, then start generation.
   The saved draft should reach **Needs review**.
3. Open **Consolidate questions**, select the initial plan's question and reword
   it to "Who petitioned in each record?". Give a reason and **Save decision**.
   Reload: the decision and original draft must both remain visible.
4. Open **Workflow and prompts**, choose the **CQ & SHACL** starter and
   **Use workflow**. Select the reviewed question input (`prepared.cqs`) for its
   planning step. Give the recipe a fresh personal ID, validate, then
   **Save and use revision**. This save goes to the trial's local Git repository.
5. Choose **Run workflow**, explicitly select the saved CQ decision, and use
   the fixture connection again. Preview must show that exact decision and the
   new question. Run the revision; the first draft must remain in history.
6. Choose **Try extraction with this draft**, remove Bob from this new selection,
   and save the extraction request with Alice only.
   Its starting intent and record IDs come from the saved model attempt. You can
   edit this new selection; extraction resolves the selected records' current
   revisions and freezes them for that attempt.
7. **Prepare extraction draft**, select Alice, then run with the fixture
   connection. The first scripted reply deliberately lacks a citation supporting
   its type assertion: expect **Needs input**, and **Mark reviewed** disabled.
   **Request changes**, save "Keep Alice's petition separate in the extraction.
   Include the source evidence for its type.", and run extraction again.
   The corrected reply should pass its checks; the first result must remain in
   history.
8. **Mark reviewed** and **Register pilot**. This single-record pilot should show
   one reviewed result and no missing records. Review of this draft does not
   authorize a model release or accepted export.
9. Open **Discuss a model question**, select Alice's evidence, give a reason, and
   **Discuss model**. Reload the new modelling thread and follow its source
   extraction link. Return to Alice in **Sources** and reopen a connected thread.
10. In another private session, sign in as `research-trial-other`. The first
    account's private conversations must not appear or open by their direct URL.

The provider supplies exactly six replies: initial plan/model, revised plan/model,
and two extraction attempts. Its cursor survives a restart. To repeat the whole
walkthrough, stop the trial, reset only its replies, and start it again:

```powershell
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial reset-replies --scenario research-loop
.venv\Scripts\python.exe -m scripts.research_trial start
```

Create a fresh thread and personal recipe ID. Previous accounts, records, drafts,
decisions and Git revisions are preserved. A transport failure after a scripted
reply was consumed can desynchronise the sequence; use this same fresh-walkthrough
procedure. Durable retry/cancellation behaviour is verified separately by the
existing worker tests. `status` reports the four trial services. Private files,
logs and browser receipts stay under ignored `.local/research-trial`.

## Research-loop evidence

The fresh browser journey passed on 2026-09-28 with six loopback replies and no
paid provider calls. All workflow mutations used the maintained UI; setup alone
provisioned the local sources, Git repository and accounts. Read-only API checks
verified the saved identities and second-user denial. There were no browser errors.

- [Model thread](http://127.0.0.1:3013/app?view=threads&thread=thread_34cc2d310a2443e6a55ac054881be8fe):
  Alice and Bob stay linked; the first saved draft is unchanged after revision.
- CQ decision `cq_f4ea543f81be49219a6aff063859df26`, result hash
  `baaafa56ea02e08ac3c8f7b465d556c302229693ec98b7205e4cb01b14556f08`, was explicitly
  selected for the revised attempt. Personal recipe commit
  `f82f9fcb14c246a89fb3cf3c27734a604409bf0b` consumes those selected questions.
  Both model submissions used their preview's exact prepared-input hash; saved
  draft input hashes matched their own frozen attempts.
- [Extraction thread](http://127.0.0.1:3013/app?view=threads&thread=thread_38d0f2a165a84e28991e8a22e71a2578):
  Bob was removed through the editable handoff. The first draft was rejected for
  missing type evidence; a saved correction produced a valid second draft.
  Pilot `91ae1a7a7a8145689193364399cec950` records one reviewed result. Its CQ is
  still unassessed and it does not authorize release.
- [Return to modelling](http://127.0.0.1:3013/app?view=threads&thread=thread_74f08512c0874b8da62b46c07b22e422)
  carries the extraction evidence. Reload, reopening from Alice, discovery from
  Bob and second-account denial all passed.

The local receipt and ten screenshots are in `.local/research-trial`. Earlier
diagnostic failures remain in their original threads. Source references are
resolved from prepared material; no frozen source alias or approval was patched.

Regression checks: **1,030 offline backend tests, 207 Mongo integration tests and
264 frontend tests passed**, plus the trial's local HTTP-provider test and focused
Git/setup checks. Two unconfigured Fuseki tests skipped. TypeScript 5.9 checking,
strict typing of the changed runtime module, Ruff and the production frontend
build passed. The connected [HTTP regression](../../tests/extraction/test_research_loop_http.py)
reuses the existing thread fixture. Existing [preview](../../tests/threads/test_thread_run_previews.py),
[worker](../../tests/threads/test_thread_worker.py), [CQ decision](../../tests/threads/cq/test_decisions.py)
and [handoff](../../tests/extraction/test_modelling_handoff.py) tests retain the focused
stale-input, cancellation, retry and access checks rather than duplicating them
in the browser script.

## Question-only workflow

This D2 trial generates and revises questions without requiring an ontology draft.
It uses the same trial app, two fictional sources, worker and local prompt Git
repository described above. To select its two scripted replies, first stop the
trial (leave the main local Mongo service running):

```powershell
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial reset-replies --scenario cq-only
.venv\Scripts\python.exe -m scripts.research_trial start
```

1. Start a fresh **Datamodel discussion** from Alice (`99993101`), add Bob
   (`99993102`), and save: "Compare the fictional petitions by Alice and Bob.
   Develop questions about the named petitioner in each selected record."
2. **Consolidate questions â†’ Initial saved request** lets you author a question
   before generating a draft. Use "Which petitioner is named in each selected
   record?", rationale "Each selected record names a petitioner.", and reason
   "Start question development from the saved research intent." **Save decision**.
   Its source is the exact saved request, not an editable copy of the latest note.
3. Under **Workflow and prompts**, choose **Propose questions â†’ Use workflow**.
   Set **Proposed questions** to **Selected CQ decision** (`prepared.cqs`). Append
   `Selected CQ decision: {input.cqs}` to its prompt. Give it a fresh personal
   recipe ID, validate and **Save and use revision**.
4. **Run workflow**, explicitly select that authored decision, then select the
   fixture connection/model from the earlier walkthrough. **Preview inputs**
   must show the selected sources and decision. **Run workflow** produces
   "Who petitioned?" as a question-only draft.
5. **Request changes** and save "Who petitioned in each record?". If you reload,
   verify the saved personal recipe and exact commit are restored before continuing.
   **Run revised workflow**,
   choose the same authored decision, preview and run. The revised question
   must reflect the correction while the first draft remains in history.
6. **Mark questions reviewed**. Reload and inspect both drafts, the decision and
   **Question review** events. There must be no extraction/publication action
   for this question-only result. Another account cannot open the conversation.

The fixture provides two replies; restarting preserves its consumed cursor.
To repeat generation, stop/reset/start and use a fresh thread and recipe ID.
History remains readable after the replies are exhausted. No paid provider calls
or remote Git writes are needed. Real model quality and expected CQ answers still
require separate review.

The browser trial passed on 2026-09-28 in
[this CQ thread](http://127.0.0.1:3013/app?view=threads&thread=thread_af59c6df8a04438f947165eb33d89572).
The authored decision `cq_4de2d16befa54a1c8c7ead36bbf95472` records the initial
request's SHA-256, and both runs use personal recipe commit
`7573325a45073ea1a3b287361bde9b1371209837`. Both preview hashes matched their frozen
attempts; the first draft was unchanged, revision/review survived reload and
second-account denial passed. The prior research-loop histories remained readable.
There were no browser errors. Exact identities and read-only history screenshots
are in ignored `.local/research-trial/browser-cq-only-receipt.json` and
`cq-history-*.png`. A question review is not a model release or assessment of query
answers. The shared runner, parser, CQ decision service and review controls own
this path; no second execution engine or CQ store was added.

Regression checks for this slice: **1,043 offline backend, 212 Mongo integration
and 268 frontend tests passed**; two unconfigured Fuseki tests skipped. The final
34-case continuation/CQ suite also passed after boundary review. Strict typing of
all 14 changed runtime modules, TypeScript 5.9 checking, Ruff and the production
frontend build passed. The existing frontend maintainability check still reports
nine large legacy components and five repeated UI patterns outside this slice;
it found no new CQ-specific size problem. These warnings remain part of legacy
cutover, not evidence that the entire refactor is complete.

Review consolidated prior-proposal construction, shared CQ rendering and draft
review lookup. The two initial offline failures were incomplete synthetic
continuation fixtures: they lacked the saved recipe and step IDs of actual
attempts. Fixtures now represent that contract, and missing frozen recipe history
explicitly fails instead of silently dropping questions. Six adverse cases cover
that boundary. The main API/worker/frontend at port 3012 have been refreshed while
preserving local Mongo and existing work.

## Same-thread multi-source CQ merge

The maintained browser selected `q1` from each of two exact CQ stages in one
private thread, merged them into a fresh question, and retained the unselected
question from the first (base) stage. The saved links distinguish the two
identical IDs with `source_selection_index` 0 and 1. Decision
`cq_1a0be21c621e4c069c5057b215b02f84` has result hash
`524e9b52eb479868fff6df2b07ac64cd1786e612c01a9ac8c8e565bc8b68e374`.
Reload showed the reason and both source-qualified links; a new plan/model
attempt explicitly selected that result, while the earlier CQ attempt and
draft retained their exact hashes. The resulting draft was reviewed, and a
second owner could not read the private thread or items. The completed
`.local/research-trial/browser-cq-merge-receipt.json` records 4/4 scripted
replies and no browser errors or paid calls. Current focused verification
passed 51 affected nonintegration and 45 affected integration tests. The full frontend
run passed 339 tests across 66 files and a production build before a final
display-only history refinement; afterward, 11 focused UI/locale checks and
TypeScript passed. This is software evidence, not historical CQ agreement or
approval of expected answers, ontology publication or extraction release.

## One pinned catalogue CQ adapted before generation

The maintained browser started a fictional HYP-001 thread before its first
generation, opened the pinned module CQ menu and reworded **one** question
about the petitioner and reported previous holder. Decision
`cq_dc0ccf9d2100495a81c99e627e528db7` has result hash
`b66c25afc8a53eec5e6673c6354c5175e81ae863bc11a788bb4c57ed6c97be04`.
The saved source retained the complete original row and exact catalogue
closure/module Git source; its query, expectation and reviewed-revision fields
were null in this fixture. The derived local question had its own ID and stayed
**Unassessed**. After reload, the owner saw both wordings and the revision
evidence, saved an exact plan/model recipe, explicitly selected this decision,
and previewed its hash before running. The new attempt froze the same decision
ID/hash; its model draft was reviewed. A second owner could not read the
private thread.

The completed `.local/research-trial/browser-cq-catalogue-receipt.json` records
2/2 scripted provider replies, no paid calls and no browser errors. Two harness
interruptions before generation (native option visibility and a transient
frontend rename overlay) retained the same saved decision and provider cursor;
there was no duplicate call. To repeat, choose one pinned question in the
thread's CQ decision editor, save a reasoned local reword, reload its history,
then select the decision in a saved recipe's new-attempt preview before running
the scripted model and reviewing the draft. The final focused checks passed
24 CQ/runtime offline tests, 12 Mongo tests, 18 tooling tests and 24 boundary
checks. The frontend passed 353 tests in 67 files, TypeScript and a production
build; after a narrow TypeScript 4.9 fix, 13 focused UI tests and TypeScript
passed. Eight affected source files passed strict mypy and changed Python files
passed Ruff. This proves one local fictional adaptation, not the five-question
HYP-001 comparison, historical agreement, catalogue promotion or release.

## Same-owner CQ decision from another thread

The maintained browser reused the fictional HYP donor decision from a separate
Bob datamodel thread owned by the same person. Donor result hash
`b66c25afc8a53eec5e6673c6354c5175e81ae863bc11a788bb4c57ed6c97be04`
remained unchanged. The recipient reworded one selected question, saved local
decision `cq_b738cf737bf542fb8d0cf8b4c0656845` with **decision result** hash
`d1870d91ad14ac5148405e02d89749b0e501e08e62a49b90a5f3b8811e203c39`,
then reopened both wordings and the source-qualified lineage. The owner chose
the result in the same pinned plan/model recipe; its **preview** hash was
`6a426385502e1edca2b473194c64fa976b75f968dbc1ee8bc7aa0d147ce1c842`.
No attempt was started and no provider reply was used. Another account could
neither read the donor thread nor reuse its decision, and the previous NER
fixture cursor stayed at 1/1.

The complete `.local/research-trial/browser-cq-other-thread-receipt.json` has
`privateDonor=true`, `donorUnchanged=true`, zero provider calls and no browser
errors or harness interruption. To repeat, open a fresh owner datamodel thread,
choose **another thread** as a CQ source, select one exact saved donor decision,
reword and save locally, reload its history, then explicitly select that local
decision in a pinned recipe preview. Check both hashes and denied second-owner
read/reuse; stop before Run. Focused checks passed 46 Mongo tests (including the
late grant case), 22 offline tests, 372 frontend tests in 71 suites, TypeScript
and production build; after a UI transport refinement, another 30 focused
checks and TypeScript passed. Four affected source files passed scoped strict
mypy and changed Python passed Ruff. A plain mypy run following imports still
reports 13 pre-existing issues in unchanged `branch_storage.py`, `auth.py` and
`github_io.py`; this slice makes no repo-wide typing claim. This is owner-only
preview evidence, not cross-owner collaboration, a generated model, historian
agreement or the full five-question HYP-001 comparison.

## Independent model parts and composed workflow

The same isolated trial now scripts eight replies: one each for independent
TBox, ABox and SHACL proposals, then plan, TBox, ABox, SHACL and model completion
for one composed run. Leave the shared Mongo service and main app running. From
the refactor checkout, switch only the trial services:

```powershell
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial reset-replies --scenario artifact-parts
.venv\Scripts\python.exe -m scripts.research_trial start
```

Start four fresh **Datamodel discussion** threads from Alice (`99993101`), adding
Bob (`99993102`) to each. Run them in this order. Use the intent prefix shown,
followed by "Compare Alice and Bob's fictional petition records and identify their
named petitioners." and a unique trial suffix; the scripted provider checks the
prefix and both selected fixture records.

| Run | Intent prefix | **Workflow and prompts** starter |
| --- | --- | --- |
| 1 | `D2 standalone TBox trial:` | **TBox proposal** |
| 2 | `D2 standalone ABox trial:` | **ABox proposal** |
| 3 | `D2 standalone SHACL trial:` | **SHACL proposal** |
| 4 | `D2 composed model trial:` | **CQ & SHACL** |

For each thread choose **Use workflow**, assign a fresh personal recipe ID,
**Validate recipe**, then **Save and use revision**. Reload and check that the
exact saved recipe remains selected. Choose **Run workflow**, the **Research trial
fixture** connection and `meta-llama-3.1-8b-instruct`; **Preview inputs** should
show both records and the pinned recipe. Run only after that preview. The first
three results must be independent, valid one-stage proposals with separate
**Mark reviewed** decisions. They expose no extraction or publication action.
The composed run must show five stage results and a checked full model. Its
terminal provider reply contains only summary and queries; the saved model
uses the exact TBox, ABox, SHACL and evidence from its bound stages. Marking any
draft reviewed records that review only. Technical checks establish structural
validity, not ontology or historian quality, and review does not publish.

The maintained-UI trial passed on 2026-09-28 with **8/8 loopback replies and
zero paid calls**. Each submission matched its preview hash, and all four hashes
were recomputed from the durable frozen attempts after the run. The saved
personal recipe selection survived reload at its exact commit. All four threads
remain linked from both fictional Sources records; `research-trial-other` cannot
read their threads or items. The earlier research-loop and CQ histories remain
readable, and the main app at port 3012 stayed available.

| Result | Thread | Saved personal recipe |
| --- | --- | --- |
| TBox | [thread_54787e4f1d7c465bb3d7521a36fada89](http://127.0.0.1:3013/app?view=threads&thread=thread_54787e4f1d7c465bb3d7521a36fada89) | `research_trial_tbox_1790608068513` |
| ABox | [thread_08ac87e295444105a22f4e8f5a3f0b68](http://127.0.0.1:3013/app?view=threads&thread=thread_08ac87e295444105a22f4e8f5a3f0b68) | `research_trial_abox_1790608077665` |
| SHACL | [thread_90e36b69bf004828b1909d7a993fa108](http://127.0.0.1:3013/app?view=threads&thread=thread_90e36b69bf004828b1909d7a993fa108) | `research_trial_shacl_1790608085789` |
| Composed | [thread_c968d271b8ca47d5a86d8abb4933e7ab](http://127.0.0.1:3013/app?view=threads&thread=thread_c968d271b8ca47d5a86d8abb4933e7ab) | `research_trial_composed_1790608094372` |

The exact hashes, commits and review identities are in ignored
`.local/research-trial/browser-artifact-parts-receipt.json`; the eight
`parts-01-*` through `parts-04-*` screenshots show draft and review states.
The ignored `browser-artifact-parts.cjs` drives a fresh UI walkthrough, and
`verify-artifact-parts.py` checks its saved receipt through read-only API calls.
Archive the previous receipt before a fresh automated replay. Resetting replies
preserves all earlier trial threads, accounts and local Git revisions.

## Offline verification, cited assessment, and reviewed source segments

The isolated trial has a `verification-assessment` cursor with nine loopback
replies: four for **Verify proposed data** and five for **Assess proposed data**.
Each workflow proposes plan, TBox, ABox and SHACL from Alice (`99993101`) and
Bob (`99993102`). The offline ABox verifier consumes no provider reply. The
assessment workflow then makes one provider call over its exact bound ABox and
verification report. To repeat with fresh threads, leave Mongo and main app
3012 running and switch only the trial services:

```powershell
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial reset-replies --scenario verification-assessment
.venv\Scripts\python.exe -m scripts.research_trial start
```

From Alice in **Sources**, start two **Datamodel discussion** threads and add
Bob to each. Use `D2 verification trial:` then `D2 assessment trial:` as their
respective intent prefixes, followed by the fictional petition comparison.
In **Workflow and prompts**, choose the matching starter, **Use workflow**,
assign a fresh personal recipe ID, **Validate recipe**, and **Save and use
revision**. Reload within that browser session to check the selection. Choose
**Run workflow**, the **Research trial fixture** connection and
`meta-llama-3.1-8b-instruct`. **Preview inputs** must show both selected records,
the pinned recipe and five or six stages; run only after its exact hash is
shown. A later new browser session may require selecting the saved recipe
again; the frozen attempt still records its exact commit and input hash.

The scripted SHACL proposal raises its minimum count to two while the proposed
ABox contains one petitioner. The saved verifier reports **does not conform**
with a `MinCountConstraintComponent` finding, exact TBox/ABox/SHACL producer
references, and unassessed current question expectations. The assessment has
a critical finding that cites `/contract_report/shacl/detail` with the exact
quote `Less than 2 values` and `/abox` with its source assertion. **Mark
reviewed** acknowledges each report; it neither approves the underlying
model nor enables extraction or publication. These checks establish exact
inputs and structural behavior, not historical or ontology quality.

| Report | Reviewed thread | Saved recipe | Frozen recipe commit | Preview = attempt SHA-256 |
| --- | --- | --- | --- | --- |
| Verification | [thread_2bd4dacb696f4f83a1adbda059e0f09e](http://127.0.0.1:3013/app?view=threads&thread=thread_2bd4dacb696f4f83a1adbda059e0f09e) | `research_trial_verification_1790610851704` | `540de32b4f0595ae8451fb23eb7df0b1317d814e` | `62fa25537eb79833995b91c6323399a9bf79d83ce442307f9cd67ca7725aedc8` |
| Assessment | [thread_f67312883c0244f585a30fd83e440716](http://127.0.0.1:3013/app?view=threads&thread=thread_f67312883c0244f585a30fd83e440716) | `research_trial_assessment_1790610872368` | `59edb307aa3152edfe44967e0aa1dde2f5700ff3` | `e6bd953c1628e651a653a505e855d7d31c40d7ccfb804ba3f082a2ab9c756743` |

After the reports, stay in **Sources** on Alice. Open **Prepared segments**,
enter a new **Name**, choose **Lines**, **Preview segments**, inspect exact
text and character spans, enter **Reason for review**, and **Save reviewed
segments**. Reload and inspect the saved row. In **Source revisions**, append
a second line through the textarea, enter **Reason for correction**, **Preview
changes**, then **Save revision**. The earlier reviewed segments must show
**Earlier source revision** and remain readable with their original parent
and span hashes; a new save against that old revision is rejected with 409.
Then use **Source revisions** once more to restore the exact
`Alice petitioned.` text as a new audited revision so later scripted trials
can reuse the fixture. The reviewed derivative remains stale because its
parent revision is still distinct. The original source reference stays
unchanged. This workflow uses a reviewed, deterministic line split, not a
lemmatization claim.

The maintained-UI run passed on 2026-09-28 with **9/9 scripted replies and
zero paid calls**. Both report attempts matched their preview hashes and
exact saved producer references. The reviewed Lines derivative
`trial_lines_1790610891529` has revision
`e438965cb2609e85b7d7ec0c824249615b3b13755d1ccd014d8dd4f55d20f8ff`,
parent source revision
`75ac59cae267842001ed7666558106d87da95d8bcd7673c84f721d8b049b29ce`,
and one `0â€“17` segment containing `Alice petitioned.`. The UI correction
created revision `edit-05d96cee469e58821e040cd060101f4828313b39c3451d132222cb70bdd07c11`
and the restoration created
`edit-627108d11eb9f6d9885417f058e15b5f57ca43572064a19d0df46681d13a5c9e`,
returning the current text and text hash to the fixture while keeping the
historical derivative stale. Both report threads remain linked from Alice
and Bob; the other trial account cannot read their private thread history.
The corpus itself is shared among authenticated trial editors, while an
anonymous derivative read is denied. All eight earlier trial threads remained
readable after the restart, and main app 3012 stayed available.

The exact receipt is ignored
`.local/research-trial/browser-verification-assessment-receipt.json`. Its
`browser-verification-assessment.cjs` driver can replay a fresh cursor and
`verify-validation-trial.py` recomputes both frozen preview hashes and bound
producer identities through read-only API calls. The
`capture-validation-reports.cjs` helper captures the reviewed cards without
provider calls. Inspect `validation-01-verification-report.png`,
`validation-02-assessment-report.png`, `validation-03-segments-saved.png`, and
`validation-04-segments-stale.png` in that ignored folder for visual evidence;
`validation-05-fixture-restored-stale.png` shows the final replayable source state.

## Paused workflow review and installed-source absence decisions

This later isolated trial uses the same app, worker, personal recipe Git store and
loopback provider. It adds only a fictional installed Mongo source collection,
`dmw_research_trial.research_trial_import_source`, separate from `RG_raw`. To
repeat it with fresh thread and recipe IDs, leave shared Mongo and main app
3012 running, then use only the trial helper:

```powershell
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial setup
.venv\Scripts\python.exe -m scripts.research_trial source-fixture --phase full
.venv\Scripts\python.exe -m scripts.research_trial reset-replies --scenario human-gate
.venv\Scripts\python.exe -m scripts.research_trial start
.venv\Scripts\python.exe -m scripts.research_trial accounts
```

The ignored browser drivers share one receipt. For an automated repeat after
resetting replies, give both a new receipt path so earlier evidence remains
intact:

```powershell
$env:RESEARCH_TRIAL_RECEIPT = ".local/research-trial/gate-absence-$(Get-Date -Format yyyyMMddHHmmss).json"
node .local/research-trial/browser-import-absence.cjs
node .local/research-trial/browser-human-gate.cjs
Remove-Item Env:RESEARCH_TRIAL_RECEIPT
```

In **Sources â†’ Import sources**, select **Fictional trial source** under
**Configured MongoDB source**, then **Start full capture**. Once terminal,
**Open generation review**, inspect the three fictional records and **Activate
reviewed import**. After that activation, run `source-fixture --phase missing`:
it removes Bea and Cleo only from the separate fictional connector collection.
Start another full capture and open its generation review. The two
**unresolved absence** rows show **Prior source text** and **Current source
text**, with no proposed upstream text. Enter a distinct **Reason for
decision** for each, choose **Keep in current corpus** for Bea and **Exclude
from current corpus** for Cleo. Activation stays disabled while either row is
unresolved. An attempt to activate with the old preview hash is rejected;
activate only after both decisions produce the new hash. The sealed import's
record detail retains each exact prior source revision after activation. Run
`source-fixture --phase full` afterward to restore the fictional connector for
future trials; this does not reactivate excluded Cleo in the reviewed corpus.

For the human gate, start a **Datamodel discussion** from Alice (`99993101`)
and add Bob (`99993102`). Save an intent beginning `D2 human-gate continuation
trial:`. In **Workflow and prompts**, choose **CQ & SHACL â†’ Use workflow**,
check **Pause for review after this step** on the plan and model nodes, assign
a fresh personal recipe ID, **Validate recipe**, then **Save and use revision**.
Reload to check the saved selection. Under **Run workflow**, choose the local
fixture connection and model, **Preview inputs**, and submit that exact preview
hash. After the plan succeeds, **Review paused step** shows its frozen source,
output and checkpoint; reload and restart only the trial services to confirm
the same gate persists. **Continue workflow** resumes the same attempt through
TBox, ABox, SHACL and model without rerunning the plan. The terminal model gate
still has no model review decision or draft approval; continue it to produce a
normal draft that requires its own **Mark reviewed** decision.

Start a second fresh thread with intent prefix `D2 human-gate changes trial:`
and a saved **CQ & SHACL** recipe gated only after plan. At its plan gate,
enter a reason and **Request changes**. The thread returns to needs-input with
the checkpoint and reason in history, and no suffix provider call. Another
trial account cannot read the paused review or submit a decision.

| Result | Exact saved identity |
| --- | --- |
| Continued [thread](http://127.0.0.1:3013/app?view=threads&thread=thread_5df37e8f5fb740a58c31045a20bf12ba) | Recipe commit `96b28ddf253da4befe12d9d1d74d5a819f9d1b0f`; preview/frozen envelope `71be990d27546241ac59a59530663e113559ec862a31800578d1601d75d6a264`; plan checkpoint `9ac9eb66e214b8e38ce3e5c8ba407fb10a5ba4ead901a2cd8f800cc44c4e867b`; model checkpoint `5856eb81b25d2f2b46e3e6f20da98b2c69b9d29f2f899077912c6eea9e88c402`. |
| Changes-requested [thread](http://127.0.0.1:3013/app?view=threads&thread=thread_3c63de55f5c543d19bbd942aedd22ad7) | Recipe commit `616bfcce05094133215b37b38c27557b4556c41f`; preview/frozen envelope `38e1b812e712588b53580a089ae0a06c9997e2d17257912787520c3cf8430de4`; one plan checkpoint and a saved reason, with no later provider reply. |
| Installed-source refresh | Initial scan `b98ed9d4d4e43729bb03c586ed01027c129ac6aecaf327b578cb398dca7c462f`; missing-member scan `f95c97eab9f1c282d8370310e1d9c210325b93439205a870917120dab78e5dd2`; old preview `cc88bab5657f75f58c6fd27b1b2b409c2089efc9a9620c3723db596d319aae6f` rejected; activated preview `2e3cdd380624855b053950685853cce948f45c763923a8dc58706874425c38e5`. |

The maintained-UI trial passed on 2026-09-28 with **6/6 loopback replies,
zero paid calls and no browser errors**. A full trial-service/worker restart
between the first checkpoint and continuation did not replay the plan. The
five checkpoint leaves extend one frozen attempt, and continuing the terminal
gate made zero calls. The second thread's changes request consumed no call.
The absence decisions changed the preview hash twice; old-hash activation
returned 409, fresh all-resolved activation kept Bea and excluded Cleo, and
both decision receipts pin their prior `DocumentRef`. The fictional source
collection was restored without editing `RG_raw`; earlier research, CQ,
artifact and report threads remain readable. This is review of fictional
evidence and workflow behavior, not approval of historical interpretation,
ontology quality or a model publication.

The exact ignored receipt is
`.local/research-trial/browser-human-gate-absence-receipt.json`. The paired
`browser-import-absence.cjs` and `browser-human-gate.cjs` drivers use the
maintained UI; `verify-gate-absence.py` independently recomputes frozen hashes
and audits saved checkpoints and import records through read-only calls.
Screenshots `gate-absence-01-initial-activated.png` through
`gate-absence-04-activated.png` show the import review, and
`gate-absence-01-plan-paused.png` through `gate-absence-04-changes-request.png`
show the two gates and final draft. All are under ignored `.local/research-trial`.
Those paused-card images precede a small presentation change that abbreviates
visible source revision labels and calls the optional/required input **Review
note (required for changes)**; the exact references still expand in **Inspect
source revisions**. That presentation change passed 45 focused UI tests and
TypeScript checking without another generation call. The independent audit
confirmed all ten prior trial threads and unchanged Alice/Bob `RG_raw` rows;
main app 3012 returned HTTP 200 after its frontend-only refresh.

## Ordered prompts, historical material and accepted examples

This 2026-09-28 software trial used the isolated app 3013, API 8013, worker,
local Git and scripted provider 8023. It reused fictional Alice (`99993101`),
Bob (`99993102`), Ada (`trial-import-a`) and Bea (`trial-import-b`) in the
reviewed trial corpus. It did not write `RG_raw`, use a paid model or alter the
main app 3012. The ignored local receipt
`.local/research-trial/browser-template-material-example-receipt.json`
contains exact refs and hashes; screenshots `template-01` through `template-16`
are in the same ignored folder.

To repeat with new IDs, first retain or activate the three fictional installed
records through **Sources â†’ Import sources â†’ Start full capture â†’ Open
generation review â†’ Activate reviewed import**, as in the preceding section.
Then stop only the trial services and prepare its named scripted sequence:

```powershell
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial setup
.venv\Scripts\python.exe -m scripts.research_trial source-fixture --phase full
.venv\Scripts\python.exe -m scripts.research_trial reset-replies --scenario template-material-example
.venv\Scripts\python.exe -m scripts.research_trial start
.venv\Scripts\python.exe -m scripts.research_trial accounts
.venv\Scripts\python.exe -m scripts.research_trial example-index
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial start
.venv\Scripts\python.exe -m scripts.research_trial accounts
```

`example-index` writes a deterministic, isolated `DocumentIndex` for Alice,
Bob and Ada's exact current refs. It tests accepted-example selection and
provenance, not semantic ranking. If Ada is not yet activated, finish the
fictional full capture before running it. The second account gets its own
loopback fixture connection for a preview without a provider call. Use new
receipt and thread IDs for a repeat; the existing 6/6 evidence is preserved.

In the maintained UI, start an **Annotation** thread for Ada, preview its
guideline and exact source, run the first scripted reply, inspect the valid
`Person: Ada` draft, then **Accept draft**. Start a **Datamodel discussion**
from Alice and add Bob. Correct Bea's source text through **Source revisions**
with a reason, preserving its earlier activated revision. Under **Workflow
and prompts**, choose **CQ & SHACL â†’ Use workflow**. Add one reusable text
component named `evidence_rules`; insert `{block.evidence_rules}` in ordered
developer messages of both plan and model. For the plan message, type
`@trial-import-b`, open **Earlier revisions**, and **Choose revision** to pin
Bea's original exact `DocumentRef` as reference material. Add `{examples:1}`
to the plan user message. **Validate recipe**, **Save and use revision**, and
reload. **Preview inputs** must show Alice and Bob as primary targets, Bea as
one pinned reference, and Ada as one accepted annotation example. Run only
the matching scripted preview hash. The resulting composed draft still needs
human review; no publication or extraction authority follows from it.

The saved [model thread](http://127.0.0.1:3013/app?view=threads&thread=thread_c30a2f6a97544c05956c5b1a38d4e7a4)
used recipe commit `04c58cdcc65e6f5bae463c4c1d670df7130bcb08`, prompt hash
`1dd55a5e82570eb78ad58a22a9b19d9a1d109d5aae70448d0a9acb8570062b46`
and matching preview/run hash
`ff60c651711f4d44c5f19fe1d4941f4ccd0033c3e42f3955badae7abf35586c5`.
Its five model-stage replies plus Ada's one annotation reply exhausted the
named provider at **6/6**. The immutable attempt retains the original Bea
material and Ada's accepted producer provenance.

The same UI then exercised a sealed missing-source scan using only
`dmw_research_trial.research_trial_import_source`. Bea's absence row pinned
her corrected current revision, showed prior/current text and no proposed
upstream text, and saved an **Exclude from current corpus** reason. The old
preview hash `376423588730a4851198e24e37f5b49d8d7d5863f758b63ac2d47ba013056a19`
could not activate (409); the resolved hash
`766a7a037855539a15f6b084dc1ecd43fa9ba18201177cea859f739a1e3ecb4b`
activated. Bea then had no current source (404), and a new UI workflow preview
using the pinned material failed with 422, `prompt material is no longer
visible`, before provider work. The completed model draft remained visible
after reload, while another account could not read its private thread. A
fresh reviewed full capture restored Bea's current membership and retained
the corrected text. The historical exclusion receipt remains auditable.

After a trial-only service restart, a second account saved its own copy of
the validated recipe and used the maintained UI to preview a new thread
without running it. The [second-account thread](http://127.0.0.1:3013/app?view=threads&thread=thread_386c3ce7b1dd496fb3abe1bc49e636a8)
showed Ada **1/1 accepted examples**, historical Bea material and Alice/Bob
primary targets. Its preview hash was
`53fe45c83e4706981a5fc37ed3ff4951ccceca4e60a20d0a94f67711d7046a1c`.
The fresh accepted-output hash
`8d01afb3e66b9071b6e95b9436e786b19d5ad69d59c39d9a43f6d6a1dc640500`
is the canonical hash of only `draft`, `report` and `section_spans`; the old
completed attempt's different frozen hash was preserved. The second account
received 404 for Ada's producer thread, and its rendered prompt contained no
producer intent or private turns. Provider usage stayed **6/6** throughout.
These checks establish scoped software behavior with fictional evidence, not
historical quality or release approval.

For an automated repeat after the setup above, the three ignored drivers use
the same new receipt. They exercise the maintained UI and read-only API
assertions; only the isolated fictional connector fixture is changed:

```powershell
$env:RESEARCH_TRIAL_RECEIPT = ".local/research-trial/template-$(Get-Date -Format yyyyMMddHHmmss).json"
node .local/research-trial/browser-template-material-example.cjs
node .local/research-trial/browser-template-exclusion.cjs
.venv\Scripts\python.exe -m scripts.research_trial stop
.venv\Scripts\python.exe -m scripts.research_trial start
node .local/research-trial/browser-template-privacy.cjs
Remove-Item Env:RESEARCH_TRIAL_RECEIPT
```

## Same-recipe datamodel cohort

The existing batch route now previews one frozen datamodel run per selected
source under the same saved recipe and context choice. The ordered cohort hash
binds those child input hashes. A changed recipe invalidated the first hash
before any children were created; a fresh preview created two ordinary,
owner-scoped child threads atomically. Annotation and draft-extraction batches
retain their existing paths.

The isolated fictional Alice/Bob browser run used a CQ-only recipe with a
review gate after questions. The original aggregate hash
`5e9cb63339ecd6d17768facfea771c7f232bbf80b651252204d5b1e700f1a54d`
was rejected with 409 after the recipe changed, creating no children. The
fresh hash `3aecd46c924500d4fa4bd82e8ff1880f82debc038125aa739045805a5645bdfe`
created batch `batch_35b9c51433704e4eb183642c83a7065d` and one child per
record. Both paused at separate CQ gates, survived reload, continued
independently without replaying the sibling and saved distinct reviewed CQ
drafts. A second account could not read the private children. The trial used
2/2 scripted replies and no paid model calls. The completed local receipt is
`.local/research-trial/browser-cohort-cq-gates-receipt.json`; a read-only
`verify-cohort-cq-gates.py` check recomputed the two frozen child envelopes and
confirmed the prior pinned preview. Screenshots include
`cohort-01-two-paused.png` in the same ignored folder. The earlier 6/6
prompt/material/example receipt remained intact. These are software checks,
not historical CQ approval or extraction release.

## Scoped managed corpus search

An installed `workflow.modelling.corpus_search` policy lets a selected model
stage request more material from its authorized managed corpus. Corpus-owned
search uses a native index on the existing revision collection, then checks
the effective-current revision and visibility version. It does not search
uncaptured original `RG_raw` records. Search ranks matches for any normalized
literal Unicode term (`terms_any`); it makes no phrase or semantic-match claim.
A reply freezes the query and its normalized form,
ranked exact source revisions and sections, visibility version, and explicit
limits or incomplete reasons. `candidate_count` means distinct effective-current
matches considered within the bounded index scan; the candidate cap also counts
old or staged indexed rows, so an incomplete zero-hit reply is not an exhaustive
no-match claim. The stage transcript/checkpoint owns the successful paired call
and reply. An interrupted in-flight stage has no automatic search replay.

The selected saved recipe and installed policy determine whether the tool is
available; current corpus access is checked again for each dispatch. Discovered
sources can support checked citations in a draft but cannot silently become
primary annotation or CQ targets. Earlier owner audit remains readable under
its protected history rules; a new source read, continuation or promotion needs
current authorization. Reusing a saved CQ decision or prior draft for a new
attempt reopens its exact source lineage and checks current access again; reading
the old decision or draft remains historical audit. The maintained-browser
trial saved a cited draft and review gate, retained that gate after reload,
denied a second owner access to the thread, items and gate, then continued to
a separately reviewable final draft. It used 3/3 scripted replies, with no
paid model calls or browser errors. The exact personal recipe commit was
`aae876d0d65177a8ba646dd3678c28c463f54b62`; preview hash
`384d00ccf947037f0ee97b0bef9e3a241d6068cd1664ccf55bc65134a114a762`
bound the run, and gate hash
`ad487812a030bada188c305adc892369faa74a7e4e32ee768a288008f809fd53`
survived reload. The frozen search found Bea's managed revision as
`source-b121fa261680e313225423c6e117347b`; five effective-current
candidates were considered and the `result_limit` omission made coverage
explicitly incomplete. The local receipt is
`.local/research-trial/browser-scoped-search-receipt.json`. This is software
evidence, not historian approval of the citation or ontology. The latest broad
offline run passed 1,156 tests and found one stale starter expectation; 19
focused prompt-route checks passed after its correction. The broad run is not
reported as an all-pass result.

Affected closing checks passed 41/41 Mongo integration tests and 94/94
nonintegration tests. Earlier current-tree checks passed 259/259 integration,
20/20 CLI module and three late starter/CQ-lineage tests, plus the 337 frontend
tests, TypeScript and build noted above. Changed/new Python files passed Ruff;
affected production files passed strict mypy. These checks close the bounded
search/access/starter software slice, not D2 or a real release.

## Pinned NER and OPA and decomposed CQ and SHACL starters

The maintained UI saved two exact personal starter recipes, restored each after
reload, previewed the selected thread inputs and ran both through the ordinary
worker. **NER & OPA** used the pinned annotation prompt for each of two source
records, then the pinned plan and full Mode-A model instructions; its stage
order was annotate, annotate, plan, turtle. Recipe commit
`ad8dcf561c47fa87e4a506286694fb417de6c949` and preview hash
`103fe22e86b780e545cb51ca77793bc7953e039fb2241f07d7c7e9de64a2e9ed`
bound that run. **CQ & SHACL** kept the decomposed plan, TBox, ABox, SHACL and
model-completion stages at recipe commit
`63828c65d0eca0e7dfe2eee885d8e9bed197de17` and preview hash
`a62251a2901352459ff24f25b6b73a47c9e48401c8a5509d0cc5b46f30005922`.
Both drafts had valid reports and were reviewed. The local
`.local/research-trial/browser-starter-proofs-receipt.json` is complete with
9/9 scripted replies, no paid calls and no browser errors. This proves the
bounded starter instruction path; accepted model-example production has its
separate trial below. Historian quality and retirement of the legacy NER/OPA
dialogs remain open.

## Accepted model examples in one NER and OPA starter

The maintained-browser trial used fictional Dora as the sole primary source
for a valid full-model producer. The owner reviewed its draft, then explicitly
chose **Share as example** at accepted revision 1. A second account could not
read the producer thread or items, but used the public plan explanation, TBox
and ABox in a separate Bob thread. It saved/reloaded an NER & OPA v2 recipe,
previewed one Ada annotation example and one Dora model example in distinct
`{examples.annotation:1}` and `{examples.datamodel:1}` groups, then reviewed
the generated draft. The preview and frozen attempt retained the exact source
and accepted identities without the producer's private message.

The local `.local/research-trial/browser-model-example-receipt.json` has
`coreComplete=true`, reviewed producer and consumer, second-owner denial and
no browser errors. A fixture-only legacy-text assertion failed after three
accepted scripted replies; its failed attempt remained in history. An explicit
retry ran three further replies and reached the reviewed draft: **6 total**, no
paid calls. Do not describe this as an uninterrupted run. In the separate
source-exclusion leg, the owner excluded Dora's **primary** source from current
membership; a fresh preview reported `no_current_accepted_examples`, while
the prior frozen attempt stayed readable. The same exact Dora revision was
restored. This browser leg did not exercise auxiliary-reference exclusion.

To repeat, use the isolated fictional source/index fixture, review and Share a
one-primary full-model draft, then save/preview the NER & OPA v2 starter as a
second owner before running its matching scripted replies. Check distinct
example groups, accepted revisions, private-thread denial and frozen attempt;
then exclude/restore the primary source through reviewed import activation and
preview a fresh thread. Backend checks separately cover auxiliary historical
evidence at Share, recovery, reuse and provider dispatch, later Share of an
immutable reviewed draft with a new output hash, and CAS recovery. Closing
verification passed **201 affected offline**, **12 module-boundary** and **82
serialized Mongo** tests; the frontend passed **347 tests in 67 files**,
TypeScript and production build, with strict mypy on 27 affected source files
and changed-file Ruff. The main app/worker/frontend were refreshed with Mongo
and the session preserved. This is bounded software evidence, not model
publication, historian acceptance, cross-thread CQ sharing or legacy NER/OPA
replacement.

## Individual record annotation Generate in threads

In the maintained browser, the fictional Alice record's **Generate in thread**
action opened the existing annotation composer with that exact record selected.
The owner saved a pinned recipe, ran one scripted reply, reviewed and accepted
the draft, then reloaded and found the accepted result from the record's
threads. The historical **Copy prior version** action remained visible; new
accepted thread output was not shown as a legacy annotation version. The
completed `.local/research-trial/browser-ner-record-receipt.json` records one
provider call, `accepted=true`, `recordRediscovered=true`,
`historicalCopyVisible=true` and no browser errors. A fixture-only assertion
stopped the harness after the valid draft; its correction resumed that same
draft without replay or provider reset. This was not a second generation run.

To repeat, open an authorized record, choose **Generate in thread**, save and
preview its annotation recipe, run a matching scripted reply, review/accept the
draft, then reload and reopen the record's thread list. Also open the historical
copy/review dialog to confirm the old version workflow remains available.
Focused verification passed 77 backend offline and 39 Mongo tests, plus 19/19
tooling checks. The frontend passed 361 tests across 70 suites, TypeScript and
the production build; changed Python files passed Ruff. Historical Copy/Retry
tests cover the retained dialog separately. This verifies the individual
browser caller cutover, not historical annotation quality, synchronous E2E/OPA
replacement or production rollout.

## Individual record Ontology Generate in threads

The maintained-browser fictional Alice ontology record's **Generate in thread** action
opened the source-prefilled datamodel composer, including through the retired
`ontology-generate` URL. The owner saved a personal recipe and confirmed it
survived a same-tab reload, previewed one exact source and recipe, ran a pinned
plan/model attempt with two scripted replies, reviewed the resulting draft,
then reloaded and rediscovered its thread from the record. The completed
`.local/research-trial/browser-ontology-record-receipt.json` records the source
revision and text hash, recipe commit, preview hash, attempt and draft IDs,
`sameTabRecipeReloadRestored=true`, `reviewed=true`,
`recordRediscovered=true`, `providerCalls=2`, and no uncaught page errors. This is
software evidence for the record caller and draft path, not a published model
or historian judgement.

The first cold-entry trial exposed a navigation bug: the filtered Threads view
kept `new_thread=1` without opening the composer. The harness stopped before
creating a thread or making a provider call; the entry behavior was corrected
and the trial resumed. A later driver-only assertion interruption restarted
the browser in a new context without session storage, so the saved recipe was
explicitly loaded there; the same-tab reload check had already passed. These
interruptions did not consume scripted replies. To repeat the workflow, open
an authorized ontology record, choose **Generate in thread**, confirm the source in the
inline composer, save and preview a datamodel recipe, run scripted plan/model
replies, review the draft, and reload the record's thread list. Historical
ontology review/edit/merge remained separate at this caller trial; this fixture
had no legacy ontology version, so the browser did
not exercise historical review/edit/merge. Focused tests cover retained Retry.
This trial does not prove equivalence of every old dialog control, accepted
historical annotation selection, full OPA parity or release.

The final read-only
`.local/research-trial/cold-generation-bookmarks-receipt.json` verifies cold
`ner-generate` and `ontology-generate` bookmarks selected their respective
tasks and source, consumed the one-shot URL flag and remained stable through
Back/Forward. It added zero provider calls; the main `3012` page returned HTTP
200 with no uncaught page errors. The ontology bookmark did log two metadata/
detail fetch console errors. The isolated trial also logged a legacy tags-route
500 because its allowlisted profile intentionally lacked GitHub App settings;
this is a fixture limitation, not evidence of release readiness or a thread
source failure. The historical-version selector was not browser-proven.

Verification passed 1,157 offline backend tests (285 integration tests
deselected), 12 affected disposable-Mongo tests (4 deselected), and 11 CLI
checks. The full frontend run passed 379 tests across 72 suites; a final
three-line history-only URL fix then passed 8 focused inbox tests, TypeScript
5.9 and the production build. Changed-source lint and the global undefined-name
check passed. An exploratory strict mypy run across five legacy files still
fails on existing diagnostics; baseline comparison found no introduced
normalized file/error diagnostics. This bounded evidence does not close
repository-wide typing or production acceptance.

## Accepted source annotation in a datamodel attempt

In the maintained-browser fictional Alice trial, the owner selected an exact
published annotation for the same managed source as a datamodel input. The
preview froze its source revision, snapshot hash, accepted revision and content
hash; the pinned recipe survived a same-tab reload. A plan/model attempt used
two scripted replies, produced a reviewed draft and was rediscovered from the
record. It made **no annotation-generation call**. The completed
`.local/research-trial/browser-accepted-annotation-receipt.json` records the
exact selection and `providerCalls=2`. A second authorized owner could preview
the published annotation but was denied the private producer thread. No paid
provider call or browser page error was recorded.

To repeat, accept an annotation for a visible source, create a datamodel thread
for that exact source, choose the published annotation as an input, preview the
frozen recipe and source identity, run and review the model, then reload and
reopen the thread. In a second authorized account, check public accepted reuse
and private producer denial separately. This proves one typed accepted-input
path, not arbitrary saved-artifact inputs, historical version adoption or
publication authority.

## Inline model RDF correction and review

The maintained browser continued the same fictional model thread from its
accepted draft into the inline RDF editor. Saving `not Turtle` produced a new
revision with one real checker issue and `needs_input`; reload preserved the
blocked review state. Repaired Turtle produced another revision with
`needs_review`, then a fresh review accepted it. The original provider draft
remained unchanged. Each human revision retained its exact parent, editor,
hash and checker evidence; the attempt, transcript, usage and frozen
input/prompt hashes did not change. The completed
`.local/research-trial/browser-manual-model-edit-receipt.json` records the
invalid and repaired output hashes, `providerCallsBefore=2`,
`providerCallsAfter=2` and no browser page errors. Both replies were scripted;
there were no paid calls.

To repeat, review a generated model draft, continue into inline correction,
save invalid Turtle and confirm review is blocked after reload. Repair the RDF,
confirm it returns to `needs_review`, then make a fresh human review decision.
This browser trial proves correction and revalidation of one model draft, not
multi-version RDF merge or model publication. Saved annotation download,
failed-run Retry and exact producing-attempt display have separate focused
checks; they were not browser steps in this trial. Final broad test counts for
the cutover are recorded below.

## Saved model-draft provenance RDF

The maintained browser opened the repaired model draft's owner-only provenance
download twice. Both canonical N-Triples files had SHA-256
`ba1a9da96b0e3bc3663b1e075500f59098e16fe7d9ff35d496340e30f8b713b6`;
the 73 parsed triples connected the original model stage to its plan, human
revisions 2 and 3 to separate edit activities and their parents, and the fresh
review to revision 3. Raw source text, prompt text and model RDF were absent.
The second owner received 404. The completed
`.local/research-trial/browser-provenance-receipt.json` records both downloads,
`browserErrors=[]` and unchanged 2/2 scripted provider calls. Two initial
cookie/login harness mistakes were corrected without generation or database
changes. Main app/API smoke returned HTTP 200 without an overlay or page error.

To repeat, open an owned saved model draft at its exact revision and download
provenance twice; parse and compare the `.nt` files, then request the same URL
as a different owner. The endpoint projects verified persisted attempt, input,
source, prompt, snapshot, stage, review and human-edit facts into PROV-O; it
does not parse a model's RDF as provenance or invent an actor for an acceptance
receipt that records none. Backend checks separately cover old owner audit
remaining readable after source exclusion while a new edit/use rechecks access.
This bounded private draft view is not general saved-artifact reuse, public
accepted-result export or complete FAIR provenance. At `b20b99d`, 43 affected
offline and 41 affected disposable-service integration tests passed, including
paused/resumed provenance; changed production files passed Ruff and strict mypy
(four files). The maintained frontend passed 404 tests across 77 suites,
TypeScript 5.9 and the production build. These are slice checks, distinct from
the earlier full NER/OPA cutover runs below.

## NER and OPA execution cutover checks

At local checkpoint `f185d5a`, the exact cutover code passed **1,109 offline
tests**, **291 disposable Mongo/Fuseki tests with no skips**, and **393 frontend
tests across 76 suites**, plus TypeScript 5.9, the production build, changed-file
Ruff and strict mypy on 28 backend files. The clean environment had no NER,
OPA or HAIU installation. The owned main services were refreshed without a
Mongo restart; the app deep link returned HTTP 200 with no overlay or uncaught
page error, the model-draft route was present and unauthenticated access
returned 401. No paid model call was made. This verifies the modular DMW
execution/dependency cutover, not remaining historical-data adoption, generic
project support, accepted/public provenance export, real release or production rollout.

The subsequent bounded no-caller cleanup at `cadb03d` removes
retired generation metadata helpers, a shadowed singular random route, orphan
UI sections and obsolete setup/E2E fixtures while retaining used historical
review/merge/copy/read paths, active cohorts and source/provenance/retry/owner
checks. The [deletion inventory](../workpackage1/DeletionInventory.md) records
the exact disposition. Its full offline run passed **1,110 tests** with 292
integration tests deselected ([local log](../../.local/legacy-pruning-offline.log)).
A fresh Python 3.12.10 offline install had 104 packages, no Socket.IO, NER,
OPA or HAIU packages, and passed 58 focused checks. The frontend passed 404
tests across 77 suites, TypeScript 5.9 and the production build; changed-file
Ruff and repository-wide F821 passed. This verifies bounded removal without
claiming a full disposable-service integration rerun or a completed PR-wide
redundancy audit.

## Pinned Core module viewer

The read-only [Core preview](http://127.0.0.1:3012/app?view=ontology&ontology_source=core)
now uses the snapshot closure already selected for generation and reads exact
module bytes from it. The [local viewer receipt](../../.local/wp2/core-viewer-smoke-receipt.json)
records closure `e2779fd365dc41dafbf4058ea639f42df45f20c5be780c75d60054da7bb8b5d7`.
In the maintained browser, combined view switched to `rgo_core` at module
commit `0147610afa1aa88aba2f2d1293f38295a796650a`; Raw and Structured views
worked, warnings began collapsed and expanded on request, and reload returned
to unpinned combined view. The selected module stayed on the same closure;
the receipt has no browser errors. This is a viewer proof, not approval of a
Core change or model publication. Local profiles using the retired
`project.core_preview` key must use the existing `snapshot_catalog` instead;
the trial and main profiles now load that catalogue without a separate viewer
source setting.

## Earlier checks with Core and local providers

The first **real-source** conversation is now available in the
[Core/RG review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_rg_mainpath_20260924).
It contains two model-generated CQ proposals, the first failed response and a saved
correction with a populated draft. It still has validation errors and cannot be
marked reviewed. Read the request, questions and the linked original record; assess
whether the questions fit the research intent and whether abbreviations/uncertainty
are treated appropriately. Do not use this draft as an accepted historical model.
The [execution note](../workpackage11/RealCoreReview.md) separates model errors, checker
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
4. Open [Profile](http://127.0.0.1:3012/app/profile) â†’ **This computer** â†’ **Refresh device status**.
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
refresh and revoke. Use the [DMW Connect source-build steps](../../connect/README.md)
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

For a personal API key, **Profile â†’ Connections** shows owner-scoped usage and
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
passed all four CI jobs. Pushed DMW CI results are attached to
[the refactor PR](https://github.com/HisQu/datamodel-workflow/pull/183/checks). Real paired
WebSocket/catalogue and neutral website-to-Claude checks do not replace a full
modelling thread, WP18/19 OS and installer acceptance, or historical review.

## Independent checks while Core vocabulary review is pending

An invalid model draft now offers **Request changes**. It cannot be marked reviewed.
After that decision, **Manage linked records â†’ Use current source versions** can
refresh the same thread for its next attempt. A reviewed draft can likewise be
continued and then refreshed. Earlier attempts still cite their original source
revisions. Try this on a synthetic thread; keep the saved real Core example intact
until its interpretation is reviewed.

The second-project automated proof uses a non-RG corpus with nonnumeric IDs and
the existing worker/review path; see [WP16](../workpackage16/Implementation.md).
For the new combined-data check, run from the refactor repository:

```powershell
.venv/Scripts/python.exe scripts/verify_workflow_local.py
```

The script sends fictional records through the local API: individually they pass,
together they fail a declared SHACL rule, and a removal preview resolves the
conflict. It also checks replay and stale member identities. No provider calls,
data writes or approvals occur. This is an API prerequisite, not the finished
extraction UI; [WP21's record](../workpackage21/Implementation.md) states the limits.

## Edit and validate a modelling recipe

Open the [Core review thread](http://127.0.0.1:3012/app?view=threads&thread=thread_core_activation_review),
then **Generate datamodel proposal â†’ Recipe and prompts â†’ Customize copy**.
Edit a prompt section or add a supported model stage, then **Validate recipe**.
Unsaved changes block generation. **Use installed recipe** restores the configured
selection. Validation is free of model calls; personal saving needs an explicit
Git write branch and is disabled locally. See [the short WP29 guide](../workpackage29/LocalAcceptance.md).

## Source correction review on the seeded synthetic record

For the new upload and original-Mongo preview flow, use the
[WP27 guide and fictional example](../workpackage27/LocalAcceptance.md).
**Sources** reuses the source revision editor and record threads; imported IDs
do not have to follow RG's numbering conventions. Import activation saves source
evidence only, before the separate ontology mapping and SHACL integration gate.
If sources change between pages, **Refresh list** restarts the list and preserves
the open record. An import preview also needs review again after a corpus change.
The local Mongo replica set already meets this publication requirement.

At [local app port 3012](http://127.0.0.1:3012/app), sign in as `wp3-reviewer`
and open Regest `99992601` in the existing record viewer. The new **Source
revisions** panel shows its captured original and current revision. The synthetic
`Petcr` â†’ `Peter` correction is already saved. Compare those versions first; for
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
  Independently reviewed current-sample CQ answers for applicable IDs,
  catalogue/fixture answers and shape requirements are required; an earlier
  **Mark reviewed** action does not publish. The publication UI is available only
  when a project publication repository is configured. This local instance has not
  activated real Core publication.
- WP13 runs durable annotation, draft-extraction and datamodel recipe cohorts
  on the same queue with atomic child creation and exact frozen inputs. CQ-only
  browser review and full NER & OPA starter composition checks have distinct
  evidence; interrupted children retain their attempt audits.
- WP14 adds context snapshots and new-thread continuation. Provider-native session
  reuse remains pending GTA adapter support; no token-saving claim is made.
- WP15 removed the duplicate HTTP cache and blocks legacy release bypasses when
  the new project contract is enabled. The NER/OPA/haiu executor and dependency
  cutover passed in a clean environment at `f185d5a`; historical read/review
  compatibility remains distinct from execution. Production cutover and full
  semantic capability parity are still open.
- Saved model drafts now have a private, deterministic PROV-O download tied to
  exact persisted attempts and human reviews. It does not yet cover every
  intermediate artifact or publish accepted provenance RDF.
- WP26 now persists exact source-section revisions, first-read RG baselines and
  correction history behind scoped read/edit policy. The Regest entry hosts a neutral
  correction panel; linked sources can be refreshed explicitly for the next attempt.
  Historical Regest results still read original `RG_raw`; new thread generation
  uses managed source revisions. Named exact-line
  segmentation now retains its parent source revision and recipe version; linguistic
  lemmatization scope remains open. WP27 now preserves upload bytes/provenance and
  supports reviewed bounded activation and reasoned missing-row decisions;
  full original-source capture and human review remain open. WP29 now edits and
  validates composed recipes in-app, including named text blocks, exact material
  references and accepted annotation examples. Scoped managed-corpus search has
  maintained-browser and offline proof; additional accepted-example producers,
  full semantic capability parity and broader corpus tool
  grants remain open. The read-only CQ display and profile/status/navigation
  refinements are delivered. Versioned
  CQ decisions and independent question proposals are available through
  [WP31](../Workpackage31.md); the full flow editor remains in [WP30](../Workpackage30.md)
  over the existing recipe and checker.
- WP16 unifies current source reads for preparation, linked records and accepted
  examples, with a configured versioned non-RG store. The upload/connector sample UI
  is available; a real second-domain run remains pending. Selected sources do not
  grant corpus search.

Daniel's six-module Core at commit `ebb982a48ba0caa76fc6456d8fcbaba8fe0210d4` is the
chosen starting baseline. Its [pinned 15-module closure](../workpackage4/CoreActivationDraft.md)
is now active locally for exploratory modelling. The current/historical snapshot APIs
and preparation against record `10100081` passed without a provider call. Initial
CQs still come from intent. Annotation on this baseline awaits its guidelines; real
publication remains disabled. Old-version compatibility is not a refactor acceptance goal.
The read-only [Core preview](http://127.0.0.1:3012/app?view=ontology&ontology_source=core)
now loads the same pinned closure and exact selected module bytes as generation.
A blocked real run does not silently substitute a mock.

## Office feedback to resolve

- The Core hierarchy has valid anonymous OWL superclass expressions on
  `fco:Participation` and `rgo:Marriage`. Its flat named-class view should show
  the named parent and explain that the restriction/intersection is omitted.
  The viewer now uses generation's pinned import closure; the former
  six-module import warning is no longer a pending viewer requirement.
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
manage them in **Profile â†’ Model connections**. The encryption keyring stays in
ignored local configuration, separately from Mongo. The older
[environment credential guide](../workpackage3/LocalTesting.md#update-local-provider-credentials)
describes the retained original setup, not the personal connection path.
Google labels omit `models/` while exact API identifiers retain it. Discovery and
completion support do not establish subscription authentication; WP17-19 own that work.

## Evidence and remaining acceptance

The [current execution record](../workpackage15/ExecutionReview.md) records combined tests,
browser checks, source counts and their limits. That earlier browser exercise uses synthetic
records and made no provider call; the separate neutral GTA Haiku check above did.
Publisher tests use fake Git boundaries plus real disposable Mongo. A separate
synthetic staging publication and recovery trial passed; real Core release
acceptance remains pending. See the [completion plan](RefactorCompletionEvidence-2026-09-29.md#d4--release-extract-in-batches-and-export).

Before a real release: review the proposed ontology meaning, current-sample CQ
expected answers and mandatory data requirements with the ontology owner,
verify the actual release's viewer/generation consumption and preserve
unfinished work during cutover. WP20/21 extraction release is a separate gate.
Optional ODK remains optional; the same shared checker owns validation.

Remote Python CI reuses the existing GitHub App through Actions variable
`APP_ID` and secret `APP_PRIVATE_KEY` (PEM contents, not a local path). These map to
the existing local App credentials; Actions reserves names starting with `GITHUB_`.
The shared install action requests Contents read access only for repositories in
`tests/requirements.txt`. The App installation must include all those repositories.
No separate `DEPENDENCY_READ_TOKEN` is needed. Local credentials are not copied to
GitHub automatically. The [four-job run 36541384238](https://github.com/HisQu/datamodel-workflow/actions/runs/36541384238)
passed at baseline `798eca9`; the [cleanup audit](../CleanupAudit-2026-09-24.md)
retains earlier setup evidence. At `c948700`, [run 36551623530](https://github.com/HisQu/datamodel-workflow/actions/runs/36551623530)
passed Mongo and frontend jobs, while both offline jobs each had one stale CQ
fixture failure (1,112 passed, 1 failed). The current cleanup corrects that
fixture without weakening the production guard. The local offline,
fresh-install and frontend checks above passed at `cadb03d`. On 2026-09-29,
[run 36556222226](https://github.com/HisQu/datamodel-workflow/actions/runs/36556222226)
passed all four jobs at exact baseline `84000587658e58926d6b21f1bb723fa60dcf8686`.
That baseline CI does not cover the later saved-input slice; subsequent CI is
tracked on [PR #183](https://github.com/HisQu/datamodel-workflow/pull/183/checks).
