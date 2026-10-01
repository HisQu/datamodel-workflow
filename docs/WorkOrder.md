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
7. **No real-model calls.** No paid or subscription AI calls; Johannes tests real models
   himself at the end.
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

## 3. Decisions already made (do not ask again)

| Topic | Decision |
|---|---|
| Pipeline | One pipeline creator and runner. Workflows are recipes with automation levels. Batches are the same recipe over many documents. |
| Human actions | Every action by a person, or by the agent on a person's behalf (review, edit, decide, accept), is a step with provenance. |
| Order | Finish the implementation first. Johannes tests real models manually at the end. |
| Frontend | Patrick's merged work is the current frontend contract. The thread, pipeline and import screens are a test harness. The real frontend is designed later with Johannes and Patrick. |
| Review and merge | One final review of the whole rewrite by Johannes and Patrick. The upstream PRs (GTA, Embedding, MongoDBAPI, Ontology-Development) stay on their branches until then. |
| Provenance vocabulary | Lotta owns the FCO mapping, adjusted at the end. Until then: PROV-O with `urn:dmw:` identifiers, no public export. |
| Old test data | Old-format local data is deprecated; it is already removed. |
| Server | Johannes runs his own MongoDB replica set. The current setup is for testing only; production hardening comes at the end (Phase 5). |
| Cut decisions | The cut decisions in `refactor_plan.md` §12 still apply: no haiu, no select pre-pass, no prefix repair, no mock generation path, no separate preview. |

---

## 4. Phase 0: clean slate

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

Do it in this order. Every step keeps all existing behaviour tests passing.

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

## 7. Phase 3: complete the workpackage contracts

1. **Write numbered acceptance criteria for WP26–31**, from their prose, in the same
   style as WP1–25. Submit them for Johannes's review before implementing against them.
2. **WP23 neutral naming** in the backend. RG names stay only in the RG adapter.
   Includes EMB-5 (neutral vector IDs).
3. **WP28 cleaning recipes** as `map`-type steps; **WP26** lemma scope (propose, then
   implement); **WP31** sharing CQ decisions between owners.
4. **WP27** full scan of the original corpus, once the read-only account exists.
5. **WP19** signing and macOS, once a signing identity and licence exist.

**Done when:** every WP acceptance criterion is met, or explicitly listed in `Status.md`
as waiting for a named person or external input.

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

*(none yet)*
