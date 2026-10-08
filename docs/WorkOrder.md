# Work order

**Binding. From Johannes, 2026-10-01.**

This replaces `ReviewSummary-2026-09-30.md` and every earlier work order.
[Contracts.md](Contracts.md) says what DMW must be. This document says what to do, in
which order, and how "done" is checked. Read both completely before you start.

---

## 1. The goal in one paragraph

DMW has good building blocks, but they are organised as three separate workflow
families: annotation, modelling and extraction. Each family has its own prepare, run,
store, accept and provenance code. The goal is **one pipeline**: one recipe resolver
over one step registry, one run loop, and one batch service. Every workflow becomes a
recipe, and every human action becomes a step. This makes the system configurable as
intended, and it lets a large amount of duplicated code be **deleted**. Only after that
are the remaining workpackage gaps closed.

---

## 2. Rules for all work

1. **Follow [Contracts.md](Contracts.md).** If the code disagrees, change the code. If
   you think the contract is wrong, write a proposal (section 9). Do not drift.
2. **One implementation per concept.** No second runner, batch engine, scheduler,
   artifact store, or per-workflow copy of anything.
3. **Delete aggressively.** When a unified path exists, delete the old one in the same
   change, together with its tests. Also delete:
   - code with no caller in the contracts
   - compatibility for formats that were never deployed
   - tests that only pin removed internals
4. **Keep what users still need.** Endpoints that Patrick's frontend or the current test
   harness call stay until their callers are replaced.
5. **Small, logical commits.** One change per commit. Every commit passes all gates
   (mypy, ruff, complexity ratchet, API drift, tests). Each commit message states its net
   lines.
6. **No new scope.** Nothing beyond the contracts and the workpackage acceptance
   criteria. No new frontend screens or mockups unless Johannes asks.
7. **No real-model calls**, except the single KISSKI live-tier run explicitly
   requested in Johannes's GTA continuation on 2026-10-02. No other paid or
   subscription AI calls; Johannes performs the broader real-model evaluation.
8. **Cheap CI.**
   - Run the full local gates before each push.
   - Draft PRs do not start cloud jobs. Start a cloud run by hand only at the end of a
     phase:
     ```
     gh workflow run python-ci.yml --ref refactor/datamodel-workflow
     ```
   - Never start `connect-release.yml` unless asked.
9. **Do not mark anything as done yourself.** Report it as ready for review. An
   independent reviewer checks it against the "done when" list.

---

## 2a. How to work (binding from 2026-10-01 evening)

The direction has been right, but the way of working has kept the project in place:
- about 100 worktrees in `.local/`, 67 of them retries named `final-v1` … `final-v9`
- every structural commit adds code
- Phase 2 has not started

From now on:

1. **One checkout, no new worktrees.** Work only in this checkout on
   `refactor/datamodel-workflow`. Before you start, remove the worktrees in `.local/`
   (`git worktree remove`, then `git worktree prune`). If one holds a commit that exists
   nowhere else, list it in the PR description instead of keeping the copy.
2. **At most two attempts per step.** If a step fails twice, stop. Write the blocker in
   at most five lines under "Proposals" (section 9), then continue with the next item.
   Do not start a third attempt in a fresh copy.
3. **Good enough is done.** A step is done when the contract works and its contract
   tests pass. Edge cases, polish and extra hardening go to "Later" (section 10). Do not
   gold-plate.
4. **Test what you change.** Run focused tests while working. Run the full gates once,
   before each push.
5. **Delete, do not move.** Moving code is not progress. Phase 2 commits must reduce
   the code, measured as net lines in the commit message.
6. **No new documents.** `docs/status-review-2026-10-01/` is committed once as written,
   and nothing is added to it. All further reporting goes in the PR description.
7. **Progress is measured by milestones** (section 6), not by commit counts or test
   counts.
8. **Drop the pending candidates.** The isolated Phase 1 candidates are listed in
   `status-review-2026-10-01/VerificationAndHandoff.md`: provider relocation,
   thread/batch storage ports, export, publication and snapshot I/O moves, pure-model
   moves, partial error-precision work and the annotation processor pin.
   - **Integrate only the import-contract check.**
   - **Do not integrate the others.** Most of them touch the middle that the new core
     replaces; the rest is polish for "Later".
   - Record their names in one line in the PR description, then remove the worktrees.
9. **No proof rituals.** The gates are the proof: tests, lint, types, complexity, API
   drift. Do not write receipts, file-hash manifests, parity checks or evidence files in
   `.local/quality/` or anywhere else, and do not re-verify byte hashes of your own
   working copies.

---

## 3. Decisions already made (do not ask again)

| Topic | Decision |
|---|---|
| Pipeline | One pipeline creator and runner. Workflows are recipes with automation levels. Batches are the same recipe over many documents. |
| Human actions | Every action by a person, or by the agent on a person's behalf (review, edit, decide, accept), is a step with provenance. |
| Order | Finish the implementation first. Johannes tests real models manually at the end. |
| Frontend | Johannes, 2026-10-08: Patrick's working frontend is the baseline. Delete the separate frontend-next UI and rebuild the workflow integration inside frontend. Keep one application and the proven viewers/editors. |
| Review and merge | One final review of the whole rewrite by Johannes and Patrick. The upstream PRs (GTA, Embedding, MongoDBAPI, Ontology-Development) stay on their branches until then. |
| Provenance vocabulary | Lotta owns the FCO mapping, adjusted at the end. Until then: PROV-O with `urn:dmw:` identifiers, no public export. |
| Old test data | Old-format local data is deprecated; it is already removed. |
| Server | Johannes runs his own MongoDB replica set. The current setup is for testing only; production hardening comes at the end (Phase 5). |
| Cut decisions | The cut decisions in `refactor_plan.md` §12 still apply: no haiu, no select pre-pass, no prefix repair, no mock generation path, no separate preview. |

---

## 4. Phase 0: clean slate

**Done (2026-10-01).** Kept for reference only.

### 4.1 Finish what is in progress

1. Your uncommitted cleanup work (about 250 files) goes into **logical commits**, each
   passing all gates:
   - parameter objects
   - renamed private helpers
   - split functions
   - rule codes
2. The reviewer's change to `.github/workflows/python-ci.yml` gets **its own commit**.
   Do not undo it.
3. Run `ruff format` as **one mechanical commit** with no other change, and add
   `ruff format --check` to CI.

### 4.2 Documentation cleanup

**Keep:**

| Document | Change |
|---|---|
| `refactor_plan.md` | Remove the dated notes at the top ("execution clarification", "amendment", …); keep the intent and decisions |
| `Contracts.md`, `WorkOrder.md` | Keep as they are (this document and its companion) |
| `Status.md` | **New.** Create it from `RefactorCompletionPlan.md`: status per delivery and per workpackage, at most two pages, plain language |
| `Workpackage1–31.md` and `Workpackage9a.md` | Reduce each to purpose, dependencies and acceptance criteria. Remove "historical implementation note", evidence and dated text |
| `references/` | Keep |
| Team docs on `dev` | `annotation-spans.md`, `annotation-labellist-versioning.md`, `ontology_viewer.md`, `ontology_merging.md`, `ontology-branches.md`, `branch_versioning.md`, `SERVER_MAINTAINANCE.md`: keep them unchanged |

**Delete** (Git history keeps them):
- `archive/` (whole folder)
- all `workpackage*/` subfolders. **First** move files that tests read (for example
  `workpackage4/core-catalog.json`) to `tests/fixtures/`, and update the tests.
- `Workpackage26-29-Continuation.md`
- `RefactorCompletionPlan.md` (after `Status.md` exists)
- `ImplementationReview.md`
- `ArchitectureAlignment.md`
- `CleanupAudit-2026-09-24.md`
- `ParallelImplementation.md`
- `RefactorLocalAcceptance.md`
- `IntentCQWorkflow.md` and `ODKIntegration.md`, after moving any still-valid
  requirement into the WP10, WP25 or WP31 acceptance criteria
- `ReviewFeedback-2026-09-30.md`, `ReviewFollowUp-2026-09-30.md`,
  `ReviewRound3-2026-09-30.md`, `ReviewSummary-2026-09-30.md`
- `haiu_merge_hardening_goal.md`, `dmw_backend_api_cli_plan.md`, `UPSTREAM_ISSUES.md`

**Done when:**
- `docs/` holds only the kept documents
- no document describes something as current that is not current
- all links in the kept documents resolve

---

## 5. Phase 1: structure (mechanical, behaviour unchanged)

**Status (2026-10-01):** items 1, 2 and 4 are largely done. Only item 3 remains. Add the
import-contract check with today's baseline in **one commit**, then go to Phase 2.
Remaining Phase 1 polish waits until after Phase 2.

1. **`core` package** (Contracts §3):
   - move the shared basic types into it
   - delete the duplicate `FrozenModel`
   - rename `validation.models.ValidationReport` to `DatasetCheckReport`
   - point all imports to the new homes
2. **Adapters into `runtime`:**
   - thread → publication candidate preparation (`publishing/preparation.py`)
   - corpus import worker and runtime glue (`corpus/imports/runtime.py`,
     `corpus/imports/worker.py`)
   - prompt repository and credential reading (`generation/prompt_repository.py`,
     `generation/credentials.py`)
   - the `runtime` uses in `github_io.py`
   - remove `runtime → routes` and `threads/worker.py → runtime`
   - make package `__init__` files light
3. **Import contracts in CI:** a layers contract and an independence contract, for
   example with `import-linter`. Start from a baseline of today's violations; the
   baseline may only shrink.
4. **Finish the error model:**
   - every caller-facing rejection is an `InvalidRequest` with a rule code; `ValueError`
     stays only inside pydantic validators and parsers
   - rejection tests assert the rule code, not only the exception type

**Done when:**
- no import cycle between packages
- 0 upward imports
- `validation/checker.py` and `generation/prompts.py` load only core and capability
  modules
- no `except ValueError` re-wrapping into `InvalidRequest`

---

## 6. Phase 2: one pipeline (the main step)

### 6.0 Approach: build the new core, then delete the old middle in one sweep

Do **not** migrate the three workflow families step by step. Instead:

1. **Build the new core next to the old code,** in its own small package (for example
   `src/datamodel_workflow/pipeline/`):
   - the step registry
   - recipe resolution
   - one `PreparedRun`
   - one run loop with checkpoints, human steps and tools
   - one batch service
   - acceptance per result type
2. **Reuse the proven parts as they are:**
   - `run_stage` and GTA
   - the existing parse and check functions per kind
   - the validation checker
   - snapshots and knowledge context
   - the corpus model
   - the provenance core
   - connections and usage
   - the publication and export cores
3. **Switch** the worker and the run and batch API to the new core.
4. **Delete the old middle in one sweep,** together with its tests:
   - annotation, modelling and extraction preparation and run
   - the per-workflow thread and acceptance modules
   - the family assembly in `runtime`
   - the task concept
   - the old start endpoints that no current caller needs

   Do not port the old tests. Write tests for the new contracts: one per contract rule,
   plus one end-to-end test per recipe.

**Milestones.** Report each one in the PR description when you reach it, then
**continue directly** with the next one. Do not wait for a review. The reviewer checks
your milestone reports while you work and will tell you if something must change. Stop
only if Johannes says so, or if a blocker remains after two attempts (section 2a).

- **M1: proof.** The **NER & OPA** recipe (`annotate` → `plan` → `model` → `review` →
  `accept`) runs through the new core with the scripted test provider:
  - on one document and as a batch of three, through the same code
  - pausing at `review`, resuming without repeating AI calls, and ending in an accepted
    result with provenance
- **M2: coverage.**
  - CQ & SHACL (including `verify_abox`) runs through the new core
  - extraction under a release runs, including `verify_abox` inside the extraction
    recipe
  - rule-based `map` runs
  - automatic acceptance follows the batch checkbox (only fully valid results)
- **M3: switch and delete.**
  - the worker and the API use only the new core
  - the old middle is deleted
  - backend statements clearly lower than today's 29,300 (guideline: 10,000–14,000 for
    the full core), and tests no larger than the code
  - all gates pass

The numbered list below is the content of the new core, not a migration order.

1. **Step registry** (Contracts §5). Create a `StepSpec` for every existing kind, reusing
   the existing parse and check functions; no rewrite. Replace the tables in
   `generation/pipelines.py` and the `if kind == …` chains in `modelling_evaluation.py`,
   `modelling_render.py`, `modelling_output.py`, `saved_artifacts.py` and the thread
   modules with registry lookups. Delete the old branches.
2. **Context providers** (Contracts §6.2). Each step declares `needs`. Replace the
   41-field `ModellingInput` with per-step frozen inputs.
3. **One prepared run and one loop** (Contracts §6.3). Checkpoints, pauses, tools and
   corpus search work for every recipe.
4. **`annotate`, `extract` and `map` become ordinary step kinds.** Annotation-only,
   extraction and mapping become recipes. Delete:
   - `prepare_annotation` and `run_annotation`
   - the extraction engine's own loop
   - the `mapping_recipe` flag
   - the three prepared-run types
   - the executor's `isinstance` dispatch
5. **Human steps** (`review`, `edit`, `decide`, `accept`) become step kinds with
   provenance. They replace the `review_after` flag and the separate review and
   correction paths per workflow.
6. **Remove the task concept** (`annotation | datamodel | extraction`) from threads,
   batches, routes and the resolver. Threads and batches reference a recipe. One batch
   service: `start_batch(recipe, documents, automation policy)`. One endpoint prepares
   and runs a recipe; one starts a batch.
7. **One result resolver and acceptance policies per result type** (Contracts §6.4,
   §7.4). Delete the per-workflow thread and acceptance modules they replace.
8. **Typed item bodies** in threads, one model per item kind. **Provenance mapping** and
   the **UI step catalogue** are derived from the registry.
9. **Close the OPA gap:** when annotations are supplied, the plan must account for each
   one, used or omitted with a reason. Enforce it in the `plan` step's check.

**Done when:**
- no code branches on a workflow, task or step-kind name outside the registry
- adding a step kind needs one module plus one registry entry
- one prepared-run type and one run loop
- an extraction recipe can include `verify_abox` or `ai_review` with no new code
- the "NER & OPA" recipe runs on one document and as a batch through the same code
- the annotation-coverage check is enforced
- net lines for the phase are clearly negative

---

## 7. Phase 3: finish the core contracts

Directly after M3:

1. **The OPA annotation-accounting check,** if it is not already done in M2 (section 6,
   item 9).
2. **WP28 cleaning recipes** as `map`-type steps.
3. **Numbered acceptance criteria for WP26–31,** written from their prose in the same
   style as WP1–25, so they can be checked. Johannes reviews them; implementing the
   non-core parts waits for "Later" (section 10).
4. **`Status.md` brought up to date:** per workpackage, either met, or waiting for a
   named person or external input, or "Later".

Items listed in section 10 (neutral naming, document/index preparation, full scan, signing, ResearchSpace,
…) are **not** part of this phase.

**Done when:** every core contract in `Contracts.md` works, and `Status.md` shows for
each workpackage criterion whether it is met, waiting for a named person, or Later.

---

## 7a. The end state you work towards

The core rewrite is **finished** when all of these hold:
1. M1, M2 and M3 are reached: one pipeline, the old middle deleted, code clearly smaller.
2. Phase 3 is done.
3. The two Phase 5 preparations exist: the manual test guide with its results template,
   and the deployment checklist.
4. All gates pass, and one cloud run on the head is green.
5. The PR description says "core complete, ready for Johannes's manual testing", with
   the net size change.

Then stop and wait for Johannes. Everything after that (his real-model test and its
fixes, the frontend design, the Later items) starts on his instruction.

---

## 8. Phases 4 and 5 (not for the agent alone)

- **Phase 4, frontend:** Johannes and Patrick design the real frontend against the
  contracts. The agent implements only what they decide.
- **Phase 5, evaluation and release.** The agent prepares:
  - a manual test guide and results template for Johannes's real-model test (about 10
    RG records; full versus ranked context; tokens; quality)
  - a deployment checklist (MongoDB TLS and firewall, login throttling, read-only
    corpus account)

  Then the agent fixes what the evaluation finds. One final review by Johannes and
  Patrick follows, then the merge.

---

## 9. Reporting and proposals

**After each phase**, report in the PR description:
- what changed
- what was deleted
- net lines
- gate and test results
- what is still open

Keep it short. Do not create new documents for evidence.

**Proposals:** if you think a contract or this order should change, add it here, under
this heading, in at most ten lines: what, why, and what it deletes. Johannes decides.

### Proposals

Browser verification (rechecked 2026-10-08): T3 reports access enabled, but snapshots fail.
Navigation returns the demo URL while the actual document is an empty
`chrome-error://chromewebdata/` page. J1/J2 browser proof stays open; HTTP/worker
and component tests do not replace it. Restore the preview client, then run the
fictional journeys. No alternate browser or successful screenshot proof is claimed.
The focused technical error is in Electron's sandbox startup: `binding.startupData`
is null while the preview tries to load `preloadScripts`.

Windows cloud gate (2026-10-03): run 37123146835 passes the route-inventory fix,
but the sandbox concurrency/recycling test exceeds its 20-second lease deadline.
All local gates and Linux/Mongo/frontend cloud jobs pass; a lifecycle fault is unproven.
Under the two-attempt stop rule, no third cloud retry or test-limit change is made.
Next: one bounded queue/start/reap timing diagnosis, then fix the identified owner.

Project configuration save boundary (resolved by Johannes, 2026-10-03): retain
validation on save and expose backend project settings plus administrator-managed
roles/task permissions. Use one versioned project aggregate; installed capabilities
and credentials stay deployment-owned. Saved policy is consumed by runtime and
managed runs pin configuration while current permissions remain live. The frontend
panel is designed against this contract, not a new backend configuration mechanism.

Recipe frontend contract (2026-10-08, ready for independent re-check): the schema-2
editor and its obsolete fixtures are deleted. The single frontend graph editor uses
generated schema-3 `steps`, no-run validation and exact preview/start contracts.
No legacy backend representation was restored.

Retained-session expiry (2026-10-03): the pinned GTA exposes generic invalid-request
errors, without distinguishing an expired cursor from other failures. Requirement:
GTA must expose a typed expired-session rejection that guarantees no generation took
place. DMW's conversation-state recovery clears the cursor once and replays the full
transcript through its existing budgets and access checks; the port is tested.
Real-provider mapping stays pending that upstream signal; generic errors are not retried.

Store-check recording (2026-10-03): the authorized backend-contract sweep now
retains the full typed check report through the shared result/checkpoint contract,
including model, extraction and human edits. Recording, generated responses and
symbolic provenance use that same evidence. Ready for independent re-check;
real-store evaluation remains separate.

Part C stop-rule (2026-10-02): two bounded ownership/reuse audits leave +57 net lines
(backend -48 lines, +23 statements); runtime 18,094 lines and 15 root modules remain.
Authentication/source I/O now has honest owners; relocating it cannot meet the 9,000-line aim.
Proposal: review the remaining mixed roots and runtime target separately; no bulk moves or
coverage cuts to manufacture savings. Targets stay open.
Johannes reauthorized targeted Part C continuation on 2026-10-02: merge recorded-agent
provenance, complete its export/Connect/supersession targets, and continue ownership/reuse cleanup.

Provenance route ownership: two layouts preserve the HTTP contract and remove one
repeated prepared-run read, but each adds two lines overall. Neither is integrated
under Part C's move-only-when-it-removes-code rule. The sandbox fix is retained;
thin transport remains a target for a later combined result-selector cleanup.

GTA structured output remains an upstream requirement; DMW must not repair model JSON.
Reported sampling is stored in checkpoints, ready for independent re-check.
The authorized KISSKI results are recorded in PR #183; no further live calls were made.

Actual-attempt budgets (2026-10-02 audit): one frozen call can currently cause two GTA retry attempts.
GTA requirement: a request-scoped per-completion adapter wrapper, without mutating the service.
It must surround every retry/emulated repair and expose successful replies even if a later attempt fails.
DMW will reuse its run/stage budget to reserve before each attempt and retain its recorded facts.
No transport override or scoped mutable binding is added; actual-attempt caps stay unproven until a new pin.

Store execution boundary (Johannes's direction, 2026-10-02): use a capability-based
API for any suitable triplestore; NRESE is one possible independently owned backend.
Keep accepted writes behind `ExportDestination`; draft checks need one isolated,
non-publishing executor at the shared checker. No backend may silently mix inputs
or treat unsupported axioms as complete reasoning evidence.
Request pinned data/TBox/imports/shapes/queries, scope, profile and resource limits.
Return terminal status, completeness/unsupported findings, typed answers, exact
input/build/semantics identity and effective limits; required incomplete checks block.
DMW keeps answer comparison, decisions and provenance. No duplicate store/reasoner.
Define/test the API with mock replies now; real backend integration comes later.

Cleanup blocker: Git removed 96 local worktrees and pruned four stale registrations.
Deletion of the remaining ignored candidate/receipt folders, including `.local/quality`,
was rejected twice by automatic approval review with the reason "blocked by policy".
No further deletion attempt will be made; Johannes can remove those folders manually.
Core work continues in the main checkout without reading or reusing the discarded artifacts.

---

## 10. Later: ideas kept, not part of the core

These stay in the specification as ideas. They are **not** built before the end state
(section 7a) is reached and Johannes asks for them:
- signed installers, macOS and guided setup for DMW Connect (WP19)
- ResearchSpace integration (WP24)
- neutral naming polish (WP23)
- CQ-Manager capture and cross-owner CQ sharing (WP31)
- the ODK/ROBOT pilot (WP25)
- the pipeline graph editor (WP30)
- document/segment and index preparation (WP26); "lemma" means a document entry, not linguistic lemmatisation (Johannes, 2026-10-02)
- the full original-corpus scan (WP27)
- extra hardening and edge cases found while building the core
- a paired prompt comparison over exported `PreparedRun` + checkpoints (replaces the
  deleted `scripts/evaluate_generation.py`, which read the old modelling run format)

Add new ideas here in one line each instead of implementing them.
