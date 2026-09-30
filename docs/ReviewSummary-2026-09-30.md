# Review summary and work order (2026-09-30)

**Audience:** the agent administering `refactor/datamodel-workflow`.
**From:** Johannes, based on two independent read-only reviews and his decisions on them.

This page is the single entry point. It states what is closed, what is open, in which
order to work, and how the result will be checked. The two detailed reviews are the
evidence behind it:
- [First review](ReviewFeedback-2026-09-30.md): findings S1–S6, Q1–Q13, P1–P5
- [Follow-up review](ReviewFollowUp-2026-09-30.md): verification of the fixes, new findings N1–N10

Where this page and the two reviews differ, this page wins: it includes Johannes's
decisions (section 2).

**State reviewed:** `ba89977` plus an uncommitted working tree that was still changing.

Map all work onto the existing deliveries D1–D7 in
[RefactorCompletionPlan](RefactorCompletionPlan.md). Do not open new workpackages. If
you decide not to do an item, write the reason into the completion plan.

---

## 1. Where the project stands

- **The architecture is right.** One engine loop serves annotation, modelling and
  extraction. GTA owns provider access. Threads, snapshots, the CQ/SHACL checker,
  atomic publishing and deterministic provenance follow the plan.
- **Code quality improved substantially after the first review,** and the improvements
  were confirmed by independent measurement.
- **Output quality and token cost are not measured yet.** Johannes will test this
  himself once the implementation is finished (decision 2 below).
- **Cloud CI is not running,** for this branch and for `dev` and Patrick's branches.

---

## 2. Johannes's decisions

| # | Topic | Decision |
|---|---|---|
| 1 | Order of work | **Finish the implementation first.** Real-model testing comes afterwards and is done manually by Johannes. No paid or subscription calls by the agent until he says so. |
| 2 | Frontend | **The thread and Pipelines UI is a placeholder.** Johannes will rework it completely. It does not need to be good. **The backend contract is what matters.** |
| 3 | Merge and review | **One increment.** The refactor is a whole rewrite; Johannes and Patrick review it when it is done. No reviewers are needed now, and the upstream pins stay on their branches until then. |
| 4 | Provenance vocabulary | **Lotta owns the FCO mapping.** Her branch is integrated and current. The mapping is adjusted to newer FCO versions when the rest of DMW is done. |
| 5 | Old test data in the local database | Open, see A6. Recommended: drop it. |

What follows from these decisions:
- The earlier "freeze features until the evaluation has run" is withdrawn. Instead:
  finish D2–D6 against their existing contracts, and add nothing beyond them.
- Do not spend effort polishing the frontend. Keep only what is needed to exercise the
  backend. Do not grow frontend tests for UI that will be replaced.
- Because the backend contract is the deliverable, typed responses and error codes
  (A3, A4) matter more, not less.

---

## 3. Closed: verified, do not rework

| Item | What was verified |
|---|---|
| Q7 quality gates | One `ruff check` and one `mypy` in CI, configured in `pyproject.toml`. 0 strict type errors in 296 files. |
| Q6 complexity | Functions above McCabe 15: 40 → 12, all router factories checked per endpoint by `scripts/check_complexity.py`. |
| Q8 prompt text | No model-facing prose in `src/`. Feedback and finish messages are in the prompt sets. |
| Q9 provider rules | DMW reads GTA capabilities; no branching on provider names. |
| Q10 limits | One `RunLimits` model in `generation/limits.py`. |
| P1 provenance source | New attempts freeze `ResolvedModellingWorkflow`; the projector reads recorded facts and is versioned. |
| P3 provenance coverage | One shared core for modelling, annotation, extraction, CQ decisions, corrections and imports. |
| P4 prompt templates | Shared blocks pinned by source and hash. |
| P5 reuse resolvers | CQ and saved-stage reuse share one selector; the separate public-example path has a documented reason. |
| Q13 documentation | One status page; evidence logs archived. |
| Q11 legacy modules | `routes/ontology.py` split; retained modules pass strict typing. |
| S6 frontend review | Not needed: the UI is a placeholder (decision 2). |

---

## 4. Open work, in this order

### A1. Get cloud CI running again, and make it cheaper

**What is wrong.** This is about GitHub **Actions minutes**, not about fetching data from
GitHub. The repository is private, and the organisation's included Actions minutes for
the month are used up. Since 09:01 UTC on 30 Sep, GitHub refuses to start any job, on
this branch, on `dev` and on Patrick's branches. The message is "job was not started
because recent account payments have failed or your spending limit needs to be
increased".

**Why it ran out.** One CI run takes about 33 runner minutes: Linux offline 10,
Windows offline 14, Mongo integration 8, frontend 1. Windows minutes are billed double,
so one run costs about 47 billed minutes. There were 110 runs in September, 76 of them on
this branch. The workflow has no `concurrency` group, so a superseded run is not
cancelled.

**Already changed in the working tree** (uncommitted, by the reviewer, in
`.github/workflows/python-ci.yml`):
- Markdown-only changes (`**/*.md`) no longer trigger CI. No test reads Markdown from the
  repository; `docs/workpackage4/core-catalog.json` is JSON, so it still triggers CI.
- A newer push to the same pull request cancels the running check (`concurrency` group,
  cancelling on `pull_request` events only).
- The Windows offline job runs only on manual dispatch (`workflow_dispatch`) and on pushes
  to `main`. Every other run is Linux only, about 19 billed minutes instead of about 47.
- `dev` has no required status checks, so skipped runs block nothing.

**Action for the agent:**
1. Commit this workflow change on its own, and do not undo it.
2. Before a merge to `main`, start the workflow manually once to get the Windows result.
3. Push less often: finish a logical change locally, run the local gates, then push once.
4. When jobs start again, get all jobs green on the current head.
5. `connect-release.yml` runs only on manual dispatch, but on Windows and macOS. macOS
   minutes are billed at ten times the Linux rate, so start it only when a package is
   actually needed.

**For Johannes:** the quota resets with the billing cycle, normally at the start of the
month. Nothing to do unless CI is needed sooner; then raise the spending limit in the
organisation's billing settings.

**Done when:** the latest run on the branch head is green, and a push costs at most about
20 billed minutes.

### A2. Restore diagnostics without leaking content (N1)

Failures are logged by exception type name only (`routes/error_contracts.py`,
`threads/worker.py:147,226,249`), and 104 `raise … from None` drop the cause. A failed
run cannot be investigated. This has to be fixed before Johannes starts manual testing,
otherwise every failure he hits is a dead end.

- **Action:** log the `error_id` or attempt id together with the stack frames (file,
  line, function) and the type names in the exception chain. Do not log the message or
  local variables. Keep the cause chain internally; redact only at the HTTP and log
  boundary.
- **Done when:** an operator can find the raising file and line from the log alone, and
  a test asserts that no message text is logged.

### A3. Finish the error model with rule-level codes (N2), then fix the tests (N4)

610 `raise ValueError` remain, 430 of them outside validators. `InvalidRequest` and
`ValueError` are mixed for the same kind of rule (`generation/modelling.py:134–157`
versus `200–240`; `generation/execution.py:240` versus `242`).
`generation/modelling.py:149–150` re-wraps any `ValueError` as `InvalidRequest`. There
are three error codes in total, and the messages are English only.

- **Action:**
  1. Give each rejection rule a stable code, carried by `InvalidRequest`. The codes are
     part of the backend contract; a future frontend translates by code.
  2. Classify the remaining raises in `generation/`, `validation/` and `extraction/`:
     caller mistake → `InvalidRequest`, broken invariant → `IntegrityViolation`.
     `ValueError` stays inside pydantic validators and parsers.
  3. Remove the blanket re-wrap.
  4. In the tests, assert the rule code. Today 458 of 828 `pytest.raises` checks assert
     only the exception type.
- **Done when:** no `except ValueError` re-wrap remains, and a rejection test fails if a
  different rule rejects first.

### A4. Type the thread item payloads and the responses (N3)

This is the core of the backend contract. `ThreadItemRecord.body` is `dict[str, Any]`;
only 3 of 15 item kinds are validated. There are 186 `body["…"]` accesses, mostly in
provenance and reuse. 98 route handlers return `dict[str, object]`, so the OpenAPI
schema has no structure for them.

- **Action:** one pydantic body model per item kind (discriminated on `type`), validated
  at the repository boundary; typed response models for item and preview routes. The
  generated OpenAPI schema is then the contract for the future frontend. Delete the
  hand-written payload interfaces in `frontend/src/threads/types.ts` that the schema
  replaces.
- **Done when:** `body[` appears only in repository and codec modules, and every route
  has a typed response model.

### A5. Finish D2–D6 against their existing contracts

Use [RefactorCompletionPlan](RefactorCompletionPlan.md) for what remains. Rules for this
work:
- Implement the general contract once; do not add further narrow variants.
- Nothing beyond the existing D2–D6 contracts. New ideas go into the completion plan as
  proposals for Johannes, not into code.
- D7 (visual pipeline editor) waits for Johannes's frontend rework.
- D5 signed installers and guided setup stay last.

### A6. Remove the code that reads old-format test data (N5)

**What this is.** It is not about Git history. While the refactor was developed, test
threads were created in the **local MongoDB**. The storage format changed several times
since then. To keep those old test threads readable, the code now carries a separate
read path for old formats: `threads/history.py`, `ResolvedPromptSet` versions 1 and 2,
and the `legacy` flag in `extraction/candidate.py`. No deployment and no other user has
data in those formats.

**Recommended:** drop the old test data. Reset the local refactor database once,
recreate the fixtures with the current seed scripts, and delete the old-format read
path. That removes permanent code that serves nothing but past test runs.

**Needs Johannes's confirmation,** because it deletes the test threads in his local
refactor database, including the one real KISSKI run on RG `10100081`. Export that
thread first if he wants to keep it.

**Done when:** the read path is deleted, or the completion plan records that it stays on
purpose.

### A7. Keep the branch reviewable for the final review (S3, S4, N7)

Review happens once, at the end, by Johannes and Patrick (decision 3). To make that
possible:
- **Commits:** one logical change per commit. `432fe29` (487 files) and `2346a7b`
  (163 files) cannot be read by a person.
- **Size:** state net lines per commit in the PR text, and name what was deleted.
- **Pins:** GTA #25, Embedding #25, MongoDBAPI #15 and Ontology-Development #69 stay on
  their branches for now. Keep each of those PRs in a reviewable state too, and keep
  `pyproject.toml`, `uv.lock` and the status page naming the same commit. At the end
  they merge first, then DMW re-pins to default-branch commits.
- **Done when:** the PR text lists the dependency PRs in merge order and the review path
  is current.

### A8. Smaller cleanups (N8–N10, rest of Q5)

- Adopt `ruff format` in one mechanical commit and add it to CI; enable `B`, `UP`, `SIM`
  and `RUF` (ignore `B008`). Today 219 of 261 files are not format-clean.
- Replace long parameter lists with small frozen parameter objects. 42 functions take
  nine or more parameters, e.g. `threads/batches.py::start` (18).
- `ModellingInput` still has about 50 fields; group them into sub-models.
- Rename shared private names (`_digest`, `_now`, `_require_sections`, …) to public ones.
- Check `pytest --durations=25`: 711 offline tests took 10.5 minutes.

### A9. Prepare Johannes's manual testing (S1)

Do this last, when A1–A6 are done. The agent does not run real-model calls itself.

- **Action:** make the evaluation ready to run by hand:
  - a short guide: which records, which recipe, which buttons or CLI commands
  - the existing tooling (`scripts/evaluate_generation.py`,
    `scripts/benchmark_context.py`) working against the pinned Core, for full and for
    ranked context
  - a results template: input, output and cached tokens; unknown IRIs; reinvented
    terms; SHACL results; CQ outcomes
- **Done when:** Johannes can run about 10 RG records from the guide without help and
  fill in the template.

### Deferred

- **P2 provenance namespace and FCO mapping:** Lotta, after the rest of DMW is done
  (decision 4). Until then the plain PROV-O projection with `urn:dmw:…` identifiers
  stays, and nothing is exported publicly.

---

## 5. Working rules from now on

1. Nothing beyond the existing D2–D6 contracts.
2. No real-model calls by the agent.
3. No frontend polish; the backend contract is the deliverable.
4. One logical change per commit, with net lines in the PR text. Push once per finished
   change.
5. An item on this page is closed only after independent re-checking (section 7), not by
   ticking it in the status page.
6. Human decisions are never replaced by fixtures. Keep listing them as open.

---

## 6. Still needed from Johannes

| # | What | Needed for |
|---|---|---|
| 1 | Confirm: drop the old test data in the local refactor database? | A6 |
| 2 | Only if CI is needed before the quota resets: raise the Actions spending limit | A1 |

---

## 7. How this will be re-checked

The next review runs these and compares against today's values:

| Check | Today | Target |
|---|---|---|
| Latest GitHub Actions run on the head | not started (minutes used up) | green |
| Billed minutes per push | about 47 | about 20 |
| `python -m mypy`, `ruff check src tests scripts`, `scripts/check_complexity.py` | pass | pass |
| Log lines for a forced failure | type name only | file and line, no message text |
| `raise ValueError` outside validators and parsers | 430 | rare and deliberate |
| Distinct error codes | 3 | one per rejection rule |
| `pytest.raises` asserting only the type | 458 of 828 | rejection tests assert the code |
| `body["…"]` accesses outside repository and codecs | 186 | 0 |
| Routes returning `dict[str, object]` | 98 | 0 |
| Old-format read path (`threads/history.py` etc.) | present | deleted, or kept on purpose |
| `ruff format --check src` | 219 files differ | clean |
| Manual test guide and results template | none | ready for Johannes |
