# Verification, pending work and pause point

Source: **`65477c96034cb94e2240e2f94b769652976ee6b2`**, branch `refactor/datamodel-workflow`, checkout `C:\Users\Johannes\Documents\MEPHISTO\datamodel-workflow-refactor`.

## Committed baseline verification

Main was clean before report creation. All **1,089 tracked raw file hashes** matched the saved post-commit proof. Remote branch/PR head also matched `65477c9`. Candidate test results are not credited to this baseline.

| Gate | Recorded result |
|---|---|
| Offline suite | 2,023 passed; 431 integration cases deselected |
| Common integration | 425 passed against disposable loopback services |
| RDF integration | 6 passed; Fuseki/QLever test scope |
| Ruff lint/format | Passed across `src`, `tests`, `scripts` |
| Strict mypy | Application/scripts passed with Windows and Linux platform settings |
| Complexity ratchet | Passed; seven reviewed outer-boundary `BLE001` allowances remain |
| Generated API | Mounted FastAPI contracts match frontend API types |
| Evaluation manifest | Structurally valid; `reviewed_ready=false` |
| Actionlint, compile, offline build | Passed |
| Retained frontend | 440 tests/85 suites; 2 Node tests; lint/types pass; exact 324-file parity in the tested candidate |
| Connect | 117 passed, 1 optional packaging proof skipped; exact 28-file parity in the tested candidate |

The RDF source was gated before promotion. Its receipt's `head_after=f4cd2d4` describes then-main, not the tested candidate. That candidate source map is the one promoted as `65477c9`.

Evidence remains ignored at `.local/quality/phase1-rdf-linear-final-v3-final-gates.json`, referenced logs and `.local/quality/phase0-main-pre-adoption.json`. These are engineering receipts, not scientific results.

The earlier phase-end [cloud run](https://github.com/HisQu/datamodel-workflow/actions/runs/36827749151) passed Linux, Windows, Mongo and frontend at its own source. It does not certify later Phase1 commits. This sweep started no cloud run. Draft suppression, Markdown skips, timeouts and manual phase-end runs remain in [CI](../../.github/workflows/python-ci.yml).

### Limits of the evidence

- Platform-specific mypy is not a fresh behavioral run on both operating systems. Current local suites ran on this Windows machine.
- Strict mypy covers application/scripts, not every test fixture. Tests share Ruff and behavioral gates.
- Technical validation is not historical endorsement or full OWL reasoner certification.
- Generic store checks do not certify every product/version or live dataset promotion/CAS.
- Scripted providers prove engineering paths, not real-model quality/cost or subscription login.
- Existing boundary tests are not exhaustive cycle/layer enforcement; the import checker is pending.

## Final loose end: provider correction

The unapplied provider-boundary candidate passed offline tests but failed **26 common integration tests**. Public response models still imported GTA `Usage`/`ToolCall` while stored records used new DMW recording types. Projection rejected successfully saved results.

The frozen correction changes the import and strengthens existing draft/checkpoint response tests. Canonical runtime validation/schema remain intact. Relative to the provider candidate, production is **+1/-1**, tests **+23/-2**, net **+21**. That is not the total provider relocation relative to main.

Candidate manifest: `.local/phase1-provider-linear-final-v4-unit/manifest.json`, SHA-256 `111bb720babec117f7ef8dd00feeb8212760ce73195dea18e80ecc5252ce5620`. The whole provider relocation remains **unintegrated** at `65477c9`.

Final candidate result: **2,037 offline tests, 425 common integration tests and 6 RDF-store tests passed**. Eight static gates, compilation and offline package build passed; frontend/Connect receipt reuse matched exact files. All 1,092 candidate/worktree hashes matched before and after. Evidence: `.local/quality/phase1-provider-linear-final-v4-offline-gates.json` and `.local/quality/phase1-provider-linear-final-v4-integration-gates.json`.

An initial RDF invocation failed one token-path guard because its argument did not match the working directory; it failed before QLever token use/writes. Correcting the test invocation produced the successful six-test result, with no production source change. The initial failed log was overwritten; the receipt explicitly identifies a later captured reproduction separately, rather than claiming it is the original. QLever's existing loopback test container had stopped and was restarted. The original checkout/server database were untouched. These candidate results do not change the committed baseline or authorize integration during the pause.

Failed v3 evidence is retained. Its offline pass is not presented as an integration pass.

### Later test-cleanup state

During the sweep, another agent committed `388d2d868430720eb49af4cd7874f8afd2a17399`: nine local-tooling test files deleted, net -2,773 lines, with product implementation unchanged. The source-size table below remains the explicitly dated `65477c9` baseline; the later Python test/support inventory is 281 files / 80,918 physical lines. WorkOrder also has an uncommitted evening revision, retained unchanged by this report.

Fresh checks on that exact main checkout:

| Gate | Result at `388d2d8` |
|---|---|
| Offline suite | 1,963 passed; 416 integration cases deselected |
| Common integration | 410 passed |
| RDF-store integration | 6 passed against loopback Fuseki/QLever |
| Static/build gates | Ruff lint/format, Windows/Linux mypy, complexity, API drift, evaluation manifest, actionlint, compilation and offline build passed |
| Frontend | Fresh run: 440 tests/85 suites, 2 Node tests, lint/types passed |
| Connect | Fresh run: 117 passed, 1 optional packaging proof skipped |

The initial format check found mixed LF/CRLF in three Windows working-copy files. Normalizing their line endings made the check pass; normalized bytes, AST and Git-filtered blobs are unchanged. There is no tracked source change or formatter commit. Earlier frontend/Connect receipts match current content after line-ending normalization, but not all raw hashes; fresh runs above avoid relying on that qualification.

Current receipts: `.local/quality/status-review-main-388d2d8.json`, `status-review-main-388d2d8-integration-gates.json`, `status-review-main-388d2d8-frontend-connect-gates.json` and `status-review-main-388d2d8-format-normalization.json`. The first receipt preserves its initial format failure; the last records the correction and passing check. No real-model or subscription call was made.

## Pending candidates versus delivered code

Isolated candidates have overlapping ancestors. Their line counts are not additive. Clean main does not mean they are delivered. The evening WorkOrder supersedes the previous plan to compose every pending boundary move: integrate the import checker once, defer remaining polish, and move to the new-core milestones. This table is inventory, not an adoption queue.

| Candidate family | Purpose | Pause-state qualification |
|---|---|---|
| Provider / connections | Recorded completion types/runtime GTA port; keyring/usage/runner/catalogue adapters move to runtime | Corrected provider fully tested separately; successor composition/full gates remain |
| Thread/batch storage | Semantic persistence ports, runtime Mongo/blob/receipt owners; remove unshipped batch migration | Peer review covered scope/CAS/order/atomicity; isolated v4 fixes redundant release-reader construction; integrated gates remain |
| Export/publication I/O | Repositories, Graph Store/HTTP clients and journals move to runtime | Focused/static checks; combined gates remain |
| Snapshot I/O | Runtime Git/cache owners; two-method source and seven-method content ports | 174 focused offline cases/static checks; combined gates remain |
| Pure models / preview codec | Lower shared types/applicability; remove preview's FastAPI dependency | Focused/schema/identity proofs; combined gates remain |
| Import contracts | Layer/independence/adapter checks, shrinking raw-cycle baseline, source-root guard | Frozen tooling; not committed; baseline tolerance is not Phase1 completion |
| Precise errors | Exact request/cursor/parser/limit ownership and code assertions | Partial frozen corrections; remaining SHACL/CQ/helper-fault work incomplete |
| Annotation processor pin | Precise ambiguous-class error instead of swallowing resolver faults | Upstream `9809b94` pushed/unmerged; selective DMW pin/lock tests, not integrated |

Manifests preserve corrected and original snapshots. They are not production source or 55 independent unfinished features. Partially prepared release-storage work is outside main and not claimed ready. There are 103 registered worktrees. Before implementation resumes, evening WorkOrder requires removing/pruning them and reporting unique commits, then working in one checkout. Inspect before cleanup; a frozen source candidate is not necessarily committed. This report did not delete pending worktrees or source.

## Code size and review burden

Metric: physical LF lines including blanks/comments, tracked files at baseline. Source rows exclude locks, generated frontend API, `.local`, venvs and build/cache. Python test support/fixtures are included.

| Area | Files | Lines |
|---|---:|---:|
| Backend production Python | 310 | 70,376 |
| Backend tests/support Python | 290 | 83,691 |
| Scripts Python | 35 | 8,521 |
| Frontend TS/TSX/JS/JSX/CSS excluding generated API | 299 | 37,526 |
| Connect production Python | 11 | 1,554 |
| Connect tests Python | 10 | 1,968 |

GitHub inspection: **+198,081/-24,932**, net **+173,149**, 1,044 changed files. These are diff totals, not the current LOC table. Formatting alone is net +44,508 with executable AST unchanged. Locks, generated API, locales, fixtures/docs explain additional volume; handwritten production/tests still form a substantial amount.

Largest production files: [corpus repository](../../src/datamodel_workflow/runtime/corpus/repository.py) 1,217; [thread repository](../../src/datamodel_workflow/threads/repository.py) 1,182; [import service](../../src/datamodel_workflow/runtime/corpus/imports/service.py) 965; [acceptance](../../src/datamodel_workflow/threads/acceptance/service.py) 947; [prompts](../../src/datamodel_workflow/generation/prompts.py) 915. They warrant ownership review, not arbitrary splitting/deletion.

Tests have feature folders and shared `support`/`fixtures`. Several route/engine suites remain large. Future tests should follow unified contracts and delete superseded internals with the old implementation.

At the later `388d2d8` state, backend production has **29,271 executable AST statements** and tests/support **31,688**. There are **39 production files and 42 test/support files above 500 lines**. AST statements avoid formatter line-wrap inflation and provide a useful baseline for M3's deletion target; they are a size measure, not a complexity or quality score.

## External inputs versus internal work

| External input / acceptance | Owner and useful action |
|---|---|
| Gold/held-out expectations and historical quality | Johannes: review examples and test about ten real records after the backend path is complete |
| Full original-corpus scan/release connector | Johannes/Mongo administrator: dedicated read-only account in private configuration; existing read/write account remains test-only |
| Provenance vocabulary | Lotta: agree final FCO mapping; public provenance export stays deferred |
| Signed/native distribution and macOS evidence | Johannes: signing identity/licence and suitable test environment |
| Production settings | Operator: TLS/firewall, throttling, keyring backup/rotation, authorized store settings |
| Final interface | Johannes/Patrick: user stories/design against generated backend contracts |
| Model/release strictness and lemma scope | Johannes/domain/ontology reviewers: decisions prescribed by WorkOrder |

Registry/runner/context/reuse/human-step/batch unification is internal work, not blocked by these inputs. Optional ODK remains a separate pilot.

## Resume without recreating work

1. Read the latest Contracts/WorkOrder. The evening working-copy update supersedes the earlier incremental move/merge sequence.
2. Record unique worktree commits and inspect uncommitted candidates before the required worktree removal/prune. Work in one checkout; no new worktrees.
3. Add import-contract enforcement with today's shrinking baseline in one commit. Defer remaining Phase1 polish as directed.
4. **M1:** build a small new core using proven primitives. Prove NER & OPA on one document and a batch of three, pause/resume at review without repeat calls, and accept with provenance. Obtain milestone review before advancing.
5. **M2:** cover CQ/SHACL, released extraction with verification, deterministic map and fully valid automatic acceptance under the batch policy.
6. **M3:** switch worker/API to the core and delete the old middle and its tests in one sweep. Keep required current callers; test contracts and recipe journeys rather than porting obsolete internal tests. Report net deletion and AST statement counts, then pass gates and obtain review.
7. Keep optional integrations, UI, extra hardening and the listed Later items deferred until M3 review. Real-model/domain and release evaluation follow.

Implementation is paused. This audit added a dated explanation, finished pending validation and preserved implementation candidates; it started no new code slice.
