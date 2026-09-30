# Refactor completion

This is the current status page. The [overall plan](refactor_plan.md) defines intent,
the workpackages define contracts, and [architecture alignment](ArchitectureAlignment.md)
defines ownership. Dated receipts remain in the [archive](archive/RefactorCompletionEvidence-2026-09-29.md).
The [independent review](ReviewFeedback-2026-09-30.md) is preserved unchanged.
The [review work order](ReviewSummary-2026-09-30.md) owns Johannes's latest
decisions and priorities; this page records implementation status against them.

DMW lets researchers build and revise a datamodel alongside their sources, then use
the reviewed model for extraction and integration. Annotation, questions, modelling,
checks and review are reusable workflow steps. Reusing a result preserves its origin;
it does not approve that result.

## Delivery path

| Delivery | Researcher outcome | State |
| --- | --- | --- |
| D1 | Generate, correct and review in private threads | Scripted end-to-end proof and feedback regression checks pass; real-result review remains. |
| D2 | Compose workflows, prompts, materials and reusable results | Shared recipe, prompt and saved-result paths include independent plans, private annotation collections, CQ consolidation sources and explicitly shared CQ examples. Frozen inputs and replay are verified; scientific NER/OPA parity needs review. |
| D3 | Import, correct and integrate a corpus | Revision/import and deterministic field mapping share the extraction/checking contracts. The neutral embedding index producer and DMW entry point are pinned and tested. Real corpus/index quality review remains. |
| D4 | Publish a reviewed model, batch-extract and export checked data | Immutable release decisions, prospective corpus acceptance, recoverable batch work and accepted export are implemented. The complete HTTP/worker/review path passes a second-domain engineering trial; a real Core pilot still needs scientific approval. |
| D5 | Connect personal API keys and local providers | Personal keys, routing and usage guards are implemented. Restricted Claude, Codex and Gemini CLI adapters are integrated. Codex uses ChatGPT sign-in through App Server; Antigravity is a separate unfinished native integration. Windows development packaging works; real profile/application acceptance and signed distribution remain open. |
| D6 | Verify generalisation and retire replaced code | Old NER/OPA/haiu execution dependencies are removed. A second-domain engineering test exercises the same modules; real scientific quality/cost comparisons remain. |
| D7 | Use a visual pipeline laboratory notebook | Dedicated Pipelines tab and XYFlow overview are placeholders for backend testing. Further graph/interface work is deferred to Johannes's frontend rework. |

## Current review cleanup

No new narrow workflow variants are being added. These fixes belong to the existing
deliveries, chiefly D2/D4/D6; they do not create another workpackage series.

- [x] **Q7/Q11:** automatic strict application/script checking; typed retained backend modules; ontology routes split without losing endpoints.
- [ ] **Q3:** generated item/event/preview contracts replace handwritten frontend payload interfaces; lint and drift checks pass. A4 is ready for independent re-check. The earlier frontend already had CRA ESLint configuration.
- [x] **Q8/Q9/Q10:** recipe text owns correction, finish, interpretation and schema instructions; code supplies selected facts and enforces output/access contracts. GTA owns provider capabilities; shared run limits distinguish workflow policy from engine capacity.
- [x] **P1/P4:** new attempts freeze resolved steps, formatted static inputs and prompt components, bound to the exact input and checkpoint. Extraction records its initial message bytes. Shared blocks are pinned by source/hash. The approved old-format removal is ready for re-check under A8.
- [x] **P5:** CQ and saved-stage reuse share verification. Public accepted examples retain their different visibility and eligibility rules.
- [ ] **Q1/Q2:** typed item bodies, explicit public fields and rule-level rejections are implemented. A3/A4 are ready for independent re-check; these boxes remain open until that review.
- [x] **P3:** common symbolic provenance covers modelling, annotation, extraction, CQ decisions, source corrections and imports. Frozen recipes are plans; unknown historical actors/times stay unknown. P2's FCO mapping is deferred to Lotta.
- [x] **Q6:** reported hotspots are below the complexity threshold; shared scope and limits have one owner. The ratchet checks router assembly and each endpoint; inline `noqa` cannot bypass it. Reviewed catch allowances cover failure boundaries. Q5's recurring parameter/input groups remain open.
- [ ] **Q12:** message-regex assertions and unused auth fakes were removed; rejection tests now assert the exact rule code. A3 is ready for independent re-check.
- [x] **Q13/S4:** one current status page and an ordered review guide with verification receipts in [PR183](https://github.com/HisQu/datamodel-workflow/pull/183).
- [x] **P1/S1 tooling:** evaluation verifies the recorded workflow identity and frozen steps, including the source pin, rather than parsing the current recipe.

The [follow-up review](ReviewFollowUp-2026-09-30.md) is preserved unchanged as
evidence; the newer work order sets the execution order. Its diagnostic-loss finding
**N1** is fixed: HTTP and worker failures share bounded file/line/function and
exception-type diagnostics, correlated with the existing error/attempt identity.
Messages, source lines, locals and provider payloads are excluded. Independent
review and 89 focused checks cover the change.

The current work order sets three phases: cleanup in A2/A3/A4/A5/A8/A9 order,
then the existing D2–D6 backend gaps, then Johannes's manual evaluation setup.
Johannes has approved dropping and reseeding only the two named local refactor
databases; the server database and original checkout are outside that permission.
A9 begins with warm sandbox workers and centralized settings. Real-result
evaluation and a working cloud CI run remain necessary before release; local test
counts do not replace either. The agent makes no paid or subscription model calls;
D7 and additional capabilities remain deferred.

**Ready for independent re-check — A2:** API startup rejects missing, default or
short JWT secrets before database initialization. Signing and verification use one
private immutable settings owner; auth/schema imports stay lazy. The focused
49-test set, full Ruff, mypy and complexity gates pass. This is implementation
evidence, not closure under the work order's section 7.

**Ready for independent re-check — A3:** intentional caller rejections require an
explicit semantic rule code. Parser adapters preserve expected malformed-output
feedback; stored-data and engine invariants remain internal failures. Blanket
modelling/merge rewraps and generic rejection assertions were removed. Sandbox
transport preserves caller codes/subtypes and sanitized worker diagnostics. Domain
tests now assert the exact rule with valid neighboring inputs. This receipt does
not close N2/N4; A4's implementation receipt follows.

**Ready for independent re-check — A4:** all fifteen audit item kinds have typed
bodies. JSON routes have explicit response contracts, and generated thread types
replace handwritten payload definitions. Public transcripts omit private provider
replay state; annotation review retains the exact frozen sections and labels.
Preparations, saved outputs and checkpoints use the existing immutable snapshot
byte store, with verified references and compact pending reservations. Hydration
preserves recorded hashes and messages without rerunning current semantic checks.

A read-only size check used the cached fifteen-module Core closure
`23efb5579913fc4712aeee4cca3574b67bde5a1ce25ea7168c13be7d3c47b7b3`
and cached RG record `10100081`: the fresh current-format attempt was **1,799 BSON
bytes**, its thread including the pending attempt **2,610 bytes**, and the referenced
preparation root **26,220 bytes**. The earlier embedded attempt was 605,264 bytes.
Exact hydration and workflow hashes match. This preparation-only measurement used
an explicit proof target for CQs; it is not a model run or scientific approval.
Focused storage, corruption, recovery, privacy and disposable-Mongo checks pass;
all 85 frontend suites (440 tests), type checking and lint pass. Windows/Linux
backend typing, Ruff, complexity and generated API drift gates pass. The combined
backend suite remains due after A9. No cleanup item is marked closed here.

**Ready for independent re-check — A5:** Docker installs with
`uv sync --frozen --no-dev`. A local image check matched all 95 dependency packages
and Git pins against the lockfile, with no unexpected packages. The default
deployment includes one worker; unused NER/OPA mounts and Torch/Hugging Face cache
settings were deleted. One shared MongoDB 5+ replica-set requirement guards API
and worker startup before storage initialization. The worker checks and reuses
the configured database. The built API refused a temporary standalone MongoDB
with the expected deployment message; all temporary containers were removed.
The 25 startup/JWT checks, three disposable corpus transaction checks, Compose
validation, full Ruff/mypy, complexity and generated API drift gates pass.
Deployment notes record production login throttling as Johannes's later decision.
This receipt does not close A5 or claim a server rollout.

**Ready for independent re-check — A8:** the archived thread reader, its tests,
unused CQ dictionary codecs, legacy draft selector and archived provenance
fixtures were deleted. Current preparations require their recorded workflow,
rendered inputs, prompt/checker identities and managed-output estimate. Frozen
hydration still verifies recorded structure and hashes without today's prompt
authoring checks. Current version-one output envelopes remain current formats;
the obsolete version-one recipe/candidate readers are gone.

Only `dmw_refactor_wp2` and `dmw_research_trial` at `127.0.0.1:27027` were dropped
and reseeded. The existing seed functions restored 100 raw corpus fixtures;
current trial setup recreated its fictional sources, Git recipes and accounts.
No former workflow outputs were retained. Both frontends compile and serve the
app. The ordinary API/worker research journey used exactly six loopback scripted
replies: CQ revision, failed extraction, correction, review and a one-record pilot.
Earlier drafts stayed unchanged; second-user reads were denied; public input
identities and content-addressed symbolic provenance were verified. No real model,
release, export acceptance, server database or original-checkout mutation occurred.

Extraction's 99 tests and final mapping checks, 117 focused generation/thread/
provider tests, 20 related disposable-Mongo tests, and 41 tooling tests pass.
The local Core/source verifier and SHACL/CQ integration checker pass. Full Ruff,
Windows/Linux mypy (316 files), complexity and generated API drift gates pass.
The broad generation/thread run had 750 passes before eight obsolete-fixture
failures; all eight passed targeted reruns. The combined suite remains due after
A9. This is engineering evidence, not scientific approval or user closure.

**Ready for independent re-check — A9, sandbox/settings slice:** a small bounded
warm pool replaces one process per offline-tool call. Leases have deadlines;
timed-out or exited workers are reaped and replaced, and workers recycle after a
configured task count. Network entry points are disabled before task decoding;
unloaded imports fail explicitly. A bounded private mailbox avoids large blocking
pipe transfers. This isolates hostile RDF processing, not arbitrary malicious
Python or stalled kernel filesystem calls. Thirty warmed small parses measured
9.49 ms median and 10.30 ms maximum. Twenty-two focused sandbox checks cover
startup, recycling, shutdown, network/import denial, failure diagnostics and an
8 MB result; 313 related caller tests passed with four intentional skips.

All application environment reads now belong to `application_settings.py`.
Immutable named deployment groups keep defaults on their typed owners; secrets
are excluded from dumps and representations. Stable policy is captured before
private bootstrap, while credential rotation and current corpus grants retain
their existing rechecks. The redundant bootstrap wrapper was removed. Fifty-seven
settings/JWT/isolation checks and forty root composition/schema/publishing checks
pass. Full Windows/Linux mypy (320 files), Ruff, complexity and API drift pass.

The first combined offline run had 1,885 passes and sixteen failures: outdated
rule assertions and typed publishing fixtures, a test-to-test fixture import,
and an actual evaluator bug that discarded typed checker reports. Those causes
are fixed; all 47 tests in the affected files pass together. The evaluator now
preserves the exact checker hashes and CQ outcomes. Shared storage fixtures live
in their support owner. The complete final suite remains due after A9's remaining
dependency, parameter/helper and mechanical formatting changes. This slice does
not close A9 or begin A6.

**Ready for independent re-check — A9, direct dependencies:** unused direct
runtime declarations for Werkzeug and the Python `uv` package, and the optional
Black tooling declaration, were removed. Lock refresh deletes the Python `uv`
package without changing dependency pins or upgrading packages. Werkzeug and
Black remain required transitively by the pinned MongoDBAPI package. The existing
frozen test-requirements export and `uv lock --check` pass; active environments
were not synchronized. Parameter/helper and formatting cleanup remain open.

**CI review receipt:** the cost-control workflow is committed separately and passes
actionlint 1.7.12, including its dynamic OS matrix and concurrency expressions.
Routine PR/dev checks use Linux; manual dispatch and main pushes also use Windows.
The intended head needs a manual Windows run before the final main merge. Markdown
filters examine the complete PR diff, so a Markdown-only update on this existing
code-changing PR still triggers CI. The reported 19 minutes is an estimate, not
observed billing. GitHub's [current paid rates](https://docs.github.com/en/billing/reference/actions-runner-pricing)
are $0.006/min for Linux and $0.010/min for Windows. The latest pre-change run
`36746622786` had zero runner time and the billing/payment-limit annotation;
that message does not establish the organisation's exact quota or reset date.
No billing settings were changed.

## Modular backend completion slice

The following use the existing execution, review and storage owners:

- **Reusable inputs:** CQ consolidation can select a saved CQ or plan stage through
  the common verified selector. Reviewed CQ examples use the existing explicit
  sharing store. Each batch member can supply its own saved inputs; history filters
  identify exact recipes and sources without deriving IDs from RG conventions.
- **Recipe applicability:** optional authored project/corpus scope uses
  [one pure rule](../src/datamodel_workflow/generation/applicability.py) across
  annotation, modelling, extraction and deterministic mapping. Manual preparation
  rejects incompatible sources before execution. Saved revisions and previews
  preserve the metadata; it grants no source access or automatic routing.
- **Corpus adaptation:** [deterministic mapping](../src/datamodel_workflow/corpus/mapping.py)
  maps authored source fields into the same sourced extraction proposal. It does not
  invoke a provider. The [example index entry point](../scripts/build_example_index.py)
  delegates vector/schema work to the pinned Embedding package and requires an
  explicitly installed local encoder; it does not download a model automatically.
- **Release and integration:** [release authority](../src/datamodel_workflow/threads/extraction_releases.py)
  binds a completed publication, reviewed pilot and exact policy/provenance sources.
  [Accepted extraction](../src/datamodel_workflow/threads/acceptance/extraction.py)
  checks the prospective corpus and uses the existing acceptance journal. An owner
  can inspect current revisions and preview the proposed integration through typed
  HTTP contracts before accepting it. Individual-source and corpus CQ answers are
  separate reviewed facts; fixture answers never silently become a new sample's oracle.
- **Export:** [one export service](../src/datamodel_workflow/export/service.py) consumes
  the exact accepted revision and frozen symbolic provenance. It supplies a
  reproducible download or immutable named graphs through the same Fuseki/QLever
  adapter. Recovery retains completed writes and rechecks current grants. Mutable
  live-dataset promotion is explicitly unavailable without atomic target enforcement.
- **Reprocessing:** [one advisory preview](../src/datamodel_workflow/threads/reprocessing.py)
  compares an explicit prior batch with a frozen released preparation. Changed
  release/configuration/source pins and missing or unaccepted results require fresh
  preparation; unavailable sources stay outside the runnable selection. Current
  grants and exact private producer identity are checked without source recovery,
  execution or approval. Ordinary batch preparation remains the execution boundary.
- **Provider policy:** [one metering service](../src/datamodel_workflow/connections/usage.py)
  accounts for personal, installation and local calls under configured connection,
  project, thread and batch allowances. It retains unknown outcomes and never
  presents estimates as money limits or provider credit. Owner-scoped usage APIs
  provide the frontend contract; chart design remains separate.
- **Output choice and provenance:** annotation, modelling, extraction and batches
  use [one per-run output contract](../src/datamodel_workflow/generation/limits.py).
  The existing private receipt ledger records requested models and observed
  response/runtime facts separately. Symbolic provenance uses those frozen facts;
  missing observations stay unknown. The current mapping is required before new
  release execution or acceptance, while already accepted historical graphs remain
  readable without reconstruction.

The new backend slices retain the same worker, checker, source store, acceptance
journal and provider boundary. The second-domain engineering trial goes through
real HTTP, Mongo, validation, review, publication and acceptance journals; only
external model/Git/store transports are substituted. It tests a novel empty record
whose correct answer differs from the published sample, public preview before
acceptance, preserved history after corpus advancement/checker-version changes,
and rejection after source access is revoked.

The expanded backend passed 1,599 offline tests with the source-built GTA session
changes. After the final reviewed GTA commit `3c28ed1` was installed and pinned,
all 560 focused generation/provider/mapping checks and all 400 integration tests
passed, using local Mongo, Fuseki and authenticated QLever. This includes two
200-document batch trials: recovery does not duplicate completed calls, and a
durable eight-call allowance permits eight checked drafts and blocks the remaining
192 provider calls. GTA passed 303 tests and 19 subtests. The offline full-suite
count predates the final GTA error-normalization fix; the focused and integration
counts use the exact committed dependency.

Connect's exact-pin suite passed 117 tests, with one packaging-tool-only check
skipped. The separate packaging environment passed that wheel-resource check.
The transport-only environment passed 112 tests with six expected optional
dependency/tool skips. Pairing and transport still need no GTA installation.
Independent review verified the real temporary Windows file lock, sanitized
sign-in handoff and shared run/update exclusion without installing or logging in.

The reprocessing preview passed 25 HTTP/disposable-Mongo tests and an independent
25-test rerun, including 200-member metadata-only prior comparisons and source
publication races. Sanitized failure diagnostics passed 89 focused checks and
an independent rerun. These additions follow the full integration run above.
After the shared source-read refactor, 266 corpus, batch, acceptance, extraction
and export regression checks passed; four optional external-store checks were
skipped in that focused command. The earlier full integration run included those stores.

Strict Windows/Linux checking covers 299 application/script files. Lint,
complexity, generated API drift and frontend type/lint checks pass. The earlier
frontend production build and four usage-panel checks remain recorded in the
archive; no UI behavior changed in this slice. The isolated-source backend wheel
contains exactly the 264 current modules, excluding retired files from stale output.
No paid completion or original-corpus write was made. GitHub Actions could not
start because of account billing/spending limits. These local engineering checks
are neither scientific approval nor successful cloud CI.

The existing local application at `http://127.0.0.1:3012/app` was refreshed with
the pinned dependencies, preserving accounts and data. Authenticated login,
workflow-stage discovery, the Core closure/module byte checks and the mounted
reprocessing API pass. This smoke check requested neither a model catalogue nor a completion.

## Remaining implementation and release boundaries

- **Local providers (WP18):** Johannes's final direction on 2026-09-30 leaves local
  provider limits with the provider. Explicit provider-managed output now freezes
  a positive usage estimate; numeric cap policies still require an enforceable
  ceiling. Current managed-output preparations require the recorded positive estimate;
  obsolete local preparations were removed under A8. Codex/Gemini native adapters and Connect integration have passed
  independent lifecycle review. Gemini's production adapter also passed six manual
  exact-release loopback scenarios, including invalid cached authentication without
  material submission. Those native fixtures are separate from committed offline
  tests. Real dedicated-profile sign-in, full application acceptance and additional
  platform verification remain. API-key access is available separately.
  Discovery or a signed-in account alone cannot establish readiness.
- **Session optimisation (WP14):** full-transcript execution and retained native
  provider state are supported. Explicit OpenAI Responses retention now reuses a
  verified cursor inside the existing stage loop. Full messages remain the
  authority, and new stages/follow-ups reset the cursor. Missing retained state
  falls back before submission; uncertain submissions never retry automatically.
  Offline tests prove smaller submitted payloads. Real usage/cost comparison
  remains; provider retention does not imply lower billing.
- **Distribution (WP19):** Connect now shares one non-secret configuration and
  run/update lease, has current-user startup registration, and builds a native
  Windows development MSI from the frozen lock. Explicit GTA-owned sign-in and
  verified Windows installer handoff are implemented. Gemini sign-in and macOS
  update remain manual; development builds have no signed-update trust policy.
  These are not signed distribution or clean-machine installation proof. A
  redistribution license, signing identities, supported OS matrix and observed
  installation/recovery tests remain required.
- **Deferred interface (D7):** graph editing and run/batch actions from the Pipelines
  tab remain for the agreed frontend user-story work. Backend availability is not a
  claim that those controls already exist.
- **Optional integrations:** the ODK profile/pilot and CQ-Manager exchange remain
  separate from the functioning shared checker and in-platform CQ consolidation.
  They must not introduce second validation, review or provenance implementations.

Scientific approvals, dependency reviews and deployment credentials are listed under
human and external review below. None is silently replaced by an automated fixture.

Independent plans use the existing result, review and correction contracts; they
cannot authorize extraction or publication. A private annotation stage is reusable
only as its complete ordered source collection, bound to the original completion
event and hash. Saved-result lookup rechecks exact sources, snapshot and current
access. Listing uses already-audited projections; it does not repeat provider calls
or evidence discovery. These capabilities belong to D2, not separate executors.

Patrick's [merge viewer #185](https://github.com/HisQu/datamodel-workflow/pull/185)
and [Core workflow #184](https://github.com/HisQu/datamodel-workflow/pull/184) are
merged into `dev`, in that order, and integrated here. Module-aware viewing and
review retain the current snapshot and workflow owners. Both publication paths
share one Git transport; selected-label guidelines share the processor renderer.
The pinned processor combines module processing with exact class selection and
rejects identifier collisions before producing reproducible release files.
The generation adapter uses the updated per-document patch contract without
changing saved workflow facts or granting writes to imported ontologies.

Lotta's `feature/factoid_extraction` is integrated through the shared symbolic
provenance exporter. Recorded assertions receive exact source-revision links and
position selectors when their evidence validates; unsupported claims remain
unverified. The standalone heuristic script is superseded by this existing
application boundary. [Assertion provenance](workpackage20/AssertionProvenance.md)
documents the mapping and retained contribution. Public namespace/FCO agreement
and scientific acceptance remain open.

The current stored format is the forward baseline. Johannes approved removing the
unreleased old-format readers and resetting the two local refactor databases in A8.
No migration or archive for those deprecated test records is required.

**Retained test choices (Q7/Q12):** tests are linted and behavior-checked, not all
strictly typed. The evaluation-baseline checklist still tests diagnostic strings;
replacing them with generic rejection would lose the reason being checked. I/O and
concurrency tests retain patches where they establish a real boundary or race.
Patch counts have grown with coverage; reducing that number alone is not an
acceptance gate. This is not a claim of zero maintenance debt.

## Human and external review

1. **Scientific quality (S1):** Johannes reviews approximately ten real RG results after
   implementation, including expected CQ answers and SHACL requirements, and
   compares full/ranked context quality and tokens.
   Structural tests cannot approve historical meaning.
2. **Ontology mapping (P2):** Lotta owns the FCO/provenance mapping and adjusts it
   after DMW's implementation is complete. Current PROV-O/URN projection remains
   the development contract; public ontology mapping is deferred.
3. **Final review and dependencies (S3/S4):** Johannes and Patrick review the completed
   refactor as one increment. The dependency branches retain exact tested pins
   until that review; upstream merges precede the final DMW re-pin.
4. **Interface (S6):** current surfaces are placeholders for backend verification.
   Original dialog capabilities remain backend requirements; further UI design
   waits for Johannes's frontend rework and does not block backend completion.
5. **Release infrastructure:** provide a dedicated read-only original-Mongo account
   and accepted RDF-store/provider deployment settings before release.

**Approved A8 scope:** reset and reseed only the loopback databases
`dmw_refactor_wp2` and `dmw_research_trial`, including their deprecated test threads,
accounts and corpus/configuration fixtures. The reset and current reseed are
complete and ready for independent re-check, as recorded above. No export of the
deprecated outputs was made. The server database and original checkout were
excluded.

Continue D2–D6 against their existing contracts and verification gates. Manual
real-model evaluation and D7 follow implementation. Do not close a delivery from
test counts alone.

<a id="d4--release-extract-in-batches-and-export"></a>
Earlier D4 details: [release, extraction and export evidence](archive/RefactorCompletionEvidence-2026-09-29.md#d4--release-extract-in-batches-and-export).

<a id="d6--complete-generalisation-and-legacy-cutover"></a>
Earlier D6 details: [generalisation and legacy-cutover evidence](archive/RefactorCompletionEvidence-2026-09-29.md#d6--complete-generalisation-and-legacy-cutover).
