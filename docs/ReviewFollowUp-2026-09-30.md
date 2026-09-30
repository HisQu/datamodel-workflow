# Follow-up review: what changed since the first review (2026-09-30, evening)

**Audience:** the agent administering `refactor/datamodel-workflow`, and Johannes.
**Reviewer:** the same independent read-only reviewer as
[ReviewFeedback-2026-09-30](ReviewFeedback-2026-09-30.md). No code was changed.

**Reviewed state:** `ba89977` plus the uncommitted working tree. The tree was being
edited during this review (41 changed or new files at the last check), so counts can
shift slightly.

**What was run for this review:**

| Check | Result |
|---|---|
| `python -m mypy` (repository config) | 0 errors in 296 files |
| `ruff check src tests scripts` | clean |
| `scripts/check_complexity.py` | passed, 6 documented exceptions |
| `scripts/generate_thread_api.py --check` | generated API types match |
| `npm run lint` (frontend) | exit 0 |
| pytest, offline, `tests/generation`, `validation`, `publishing`, `export`, `extraction` | 711 passed in 10 min 33 s |

The full offline suite was **not** completed: it exceeded a 10-minute limit while another
test run was active on the same machine. The integration suite was not run.

Finding IDs from the first review keep their names (S1–S6, Q1–Q13, P1–P5). New findings
are N1–N10. The "done when" rule stays the same: map work onto D1–D7, no new
workpackages.

---

## 0. Verdict

The first review was taken seriously. Most code-quality findings are fixed in substance,
and the fixes hold up when measured independently. Three things did not improve, or got
worse:

1. **The real-model evaluation (S1) has still not been run,** and about 6,400 lines of
   new backend features were added on the same day instead of pausing.
2. **The error-handling fix removed almost all diagnostics.** Failures are now logged by
   exception type name only (N1).
3. **Merge readiness declined.** The PR grew to +148k/−24k lines, a fourth dependency is
   pinned to an unmerged branch, and cloud CI has not run since 10:45 UTC.

---

## 1. First-review findings: verified status

| ID | Status | Evidence (before → now) |
|---|---|---|
| Q7 lint/type gates by file list | **Done** | CI has one `ruff check` and one `mypy`; `[tool.mypy] strict = true` covers `src` and `scripts`. 207 strict errors in 15 files → 0 in 296 files. |
| Q6 complexity | **Done** | Functions above McCabe 15: 40 → 12. All 12 are router factories, which the ratchet measures per endpoint. Too-many-branches 49 → 0, commented-out code 19 → 0, blind `except` 35 → 6 (each with a recorded reason). |
| Q8 prompt text in code | **Done** | No model-facing prose left in `src/`. Every prompt set has `feedback` and `finish` messages; `run_stage` takes them as data. |
| Q9 provider rules in DMW | **Done** | `execution.py` reads `connection_capabilities(...)` from GTA. Remaining provider names are configuration, types and the adapter registry. |
| Q10 scattered limits | **Done** | One `RunLimits` model in `generation/limits.py`; `RunBudget` and `ToolRuntime` read from it. |
| Q11 legacy modules | **Mostly done** | `routes/ontology.py` (1,462 lines) is split, and all retained modules pass strict typing. `routes/regests.py` (703), `auth.py` (558) and `routes/ner.py` (442, historical copy/review/accept only) remain. |
| Q13 documentation | **Mostly done** | `RefactorCompletionPlan.md` went from 64 KB to a 200-line status page; evidence logs moved to `docs/archive/`; the plan header lost its dated notes. Still 103 Markdown files and about 14.5k lines. |
| Q1 error model | **Partly done** | Typed `InvalidRequest`, `ResourceNotFound`, `IntegrityViolation`; unexpected errors become sanitised 500s with an `error_id`. See N1 and N2 for what is missing. |
| Q2 typed persistence | **Partly done** | `ThreadRecord` is typed and the public thread view is an allow-list. Raw key access on thread documents 272 → 18. Item **payloads** are still untyped, see N3. |
| Q3 frontend types and lint | **Partly done** | `api.generated.ts` with a CI drift check; ESLint in CI. `threads/types.ts` still has about 58 hand-written payload interfaces (479 lines), because of N3. |
| Q4 internal format versions | **Changed, not removed** | Authoring is v2 only and `legacy_plan` is gone. A read-only "historical" layer was added instead, see N5. |
| Q5 overloaded input model | **Partly done** | The validator is split into eight helpers and the scope rule exists once (`require_evidence_scope`). `ModellingInput` itself still has about 50 fields. |
| Q12 test suite | **Changed** | Message-text matching 499 → 1. See N4 for the side effect. `monkeypatch.setattr` rose 383 → 584. |
| P1 projection re-derives from current code | **Done** | New attempts freeze a `ResolvedModellingWorkflow`; `threads/provenance.py` no longer parses prompts or resolves pipelines; the projector is versioned. |
| P3 provenance coverage | **Done** | A shared core (`provenance.py`) serves modelling, annotation, extraction, CQ decisions, corrections and imports. |
| P4 prompt templates | **Done** | Shared blocks are referenced by source and hash (`block_sources`), and follow-up prompts are data. |
| P5 parallel reuse resolvers | **Mostly done** | CQ and saved-stage reuse share one selector. Accepted annotations and public examples stay separate, with the reason documented. |
| P2 provenance identifiers and vocabulary | **Open** (human decision) | Recipes are now `prov:Plan`. IRIs are still `urn:dmw:…`, and the FCO mapping needs the ontology owner. |
| S1 real-model evaluation | **Open** | No new evaluation evidence. Full context is still the default (`knowledge_mode = "full"`). |
| S2 code volume | **Worse** | See section 3. |
| S3 unmerged upstream pins | **Worse** | 3 → 4: GTA #25, Embedding #25, MongoDBAPI #15 and now Ontology-Development #69. |
| S4 PR reviewability | **Partly done** | The PR text is a clear, honest review guide. The PR itself grew (section 3). |
| S5 narrow slices | **Partly done** | The status page says no new variants, but see N6. |
| S6 frontend ownership | **Open** (human) | Listed for Johannes and Patrick. |

**Correction to the first review:** it said the frontend had no ESLint configuration. That
was wrong. The CRA configuration (`eslintConfig` in `package.json`) already existed; what
was missing was running it in CI, which is now done.

---

## 2. New findings

### N1: Failures are logged without message or stack trace (High)

**Evidence:**
- `routes/error_contracts.py::server_failure` logs only `code`, `error_id` and the
  exception type name.
- `threads/worker.py:147,226,249` log `"Generation failed: %s", type(error).__name__`.
- There are 104 `raise … from None` in `src/`, which drop the original cause.
- `exc_info` or `logger.exception` is used twice in the whole backend, both in legacy
  `branch_storage.py`.

**Why it matters:** 430 plain `ValueError`s remain outside validators (N2). When one of
them fails a run, the log says `ValueError` and nothing else. An `error_id` that points
to no file, line or cause cannot be investigated. The motive (keep source text and
secrets out of logs) is sound; the result is over-corrected.

**Action:** log the stack frames (file, line, function) and the exception chain's type
names with the `error_id`, but not the message or local variables. For example, format
`traceback.extract_tb(...)` instead of `exc_info=True`. Keep cause chaining (`from
error`) internally and redact only at the HTTP and log boundary.

**Done when:** given an `error_id` or a failed attempt, an operator can find the raising
file and line from the log alone, and a test asserts that no message text is logged.

### N2: Error classification is incomplete and inconsistent (Medium)

**Evidence:**
- 610 `raise ValueError` remain; 430 are in plain functions, 242 of those in
  `generation/`.
- The same kind of rule uses different types side by side:
  - `generation/modelling.py:134–157` raises `InvalidRequest`, lines 200–240 raise
    `ValueError` for equivalent recipe mismatches.
  - `generation/execution.py:240` raises `InvalidRequest`, line 242 raises `ValueError`
    for the same capability check.
- `generation/modelling.py:149–150` catches `ValueError` and re-raises
  `InvalidRequest(str(error))`. That is the old blanket mapping in a smaller place.
- There are only three error codes in total (`invalid_request`, `not_found`,
  `integrity_violation`). Every rejection has the same code.
- Backend messages are English only, while the frontend is translated (de/en).

**Action:**
1. Give each rejection rule a stable code (e.g. `recipe.missing_workflow_context`),
   carried by `InvalidRequest`.
2. Finish the classification in `generation/`, `validation/` and `extraction/`: caller
   mistakes are `InvalidRequest`, broken invariants are `IntegrityViolation`, and
   `ValueError` stays inside pydantic validators and parsers.
3. Let the frontend translate by code.

**Done when:** no `except ValueError → InvalidRequest(str(error))` remains, and plain
`ValueError` outside validators and parsers is rare and deliberate.

### N3: Thread item payloads are still untyped (Medium; rest of Q2/Q3)

**Evidence:**
- `threads/records.py`: `ThreadItemRecord.body: dict[str, Any]`, and only 3 of 15 item
  kinds are validated (`user_message`, `attempt`, `draft`). `WorkState.prepared` is
  also a raw dict.
- 186 `body["…"]` / `body.get("…")` accesses, 181 of them in `threads/`. The largest
  users are `event_provenance.py` (29), `provenance.py` (27) and `saved_artifacts.py`
  (20).
- 98 route handlers return `dict[str, object]`, so the generated OpenAPI types carry no
  structure for them. That is why `frontend/src/threads/types.ts` still hand-writes
  `StageCheckpoint`, `DatamodelDraft` and similar.
- `PublicThreadItemView.body` passes the whole stored body to the client.

**Why it matters:** provenance and reuse, the two features that must be exact, read
their facts from string-keyed dictionaries.

**Action:** one pydantic body model per item kind (a discriminated union on `type`),
validated at the repository boundary; typed response models for the item and preview
routes; then delete the hand-written frontend payload interfaces.

**Done when:** `body[` no longer appears outside the repository and codec modules, and
`types.ts` contains only UI-side types.

### N4: Tests lost precision when message matching was removed (Medium)

**Evidence:**
- Of 828 `pytest.raises` checks, 458 assert only the exception type; 154 of those expect
  a generic type (`ValueError`, `RuntimeError`, `ValidationError`, `Exception`).
- 132 checks expect `InvalidRequest`, which has one code for every rule (N2).
- A test named "rejects X" now passes if anything at all rejects the input.

The status page says positive controls guard against this. That helps, but it does not
show that the intended rule fired.

**Action:** after N2, assert the rule code in each rejection test.

**Done when:** a rejection test fails if a different rule rejects first.

### N5: A "historical" compatibility layer replaced the v1 paths (Medium; Q4)

**Evidence:**
- `threads/history.py` (`HistoricalModellingRun`, `RecordedModellingInputs`)
- `ResolvedPromptSet.schema_version: Literal[1, 2]` (`generation/prompts.py:224`)
- `extraction/candidate.py:140–216` has a `legacy` flag and schema versions 1 and 2
- `PreparedModellingRun | HistoricalModellingRun` unions run through
  `threads/modelling_drafts.py`, `threads/prepared.py` and `threads/provenance.py`

This code exists only to read local development history on a branch that was never
deployed.

**Decision for Johannes:** is that local history worth keeping? If not, reset the local
database once and delete this layer. If yes, keep it, but record that it is permanent
product scope, not temporary.

### N6: Feature scope kept growing during the cleanup (Medium; S1, S5)

**Evidence:** on the same day as the cleanup, these were added: accepted export, extraction
release authority, deterministic corpus mapping, a usage metering service, Codex and
Gemini adapters, Connect packaging, the Pipelines tab, recipe applicability and retained
provider sessions. The first review's action 1 was to pause feature expansion until the
real-model evaluation had run.

**Action:** stop adding capabilities until S1 has results. The evaluation will most
likely change priorities.

### N7: Commits are too large to review, and cloud CI is not running (High for process)

**Evidence:**
- `432fe29` changes 487 files (+22.5k/−11.4k). `2346a7b` changes 163 files (+10k/−0.9k).
- The last green GitHub Actions run was `f02902c` at 08:19 UTC. Every run since 10:45 UTC
  fails in 2–4 seconds with "job was not started because recent account payments have
  failed or your spending limit needs to be increased". About 12k lines landed after that.

**Action:**
- **Johannes:** fix the GitHub billing or spending limit.
- **Agent:** one logical change per commit, and do not stack further feature work on a
  branch without a green cloud run.

### N8: No formatter, minimal lint rules (Low)

**Evidence:** `ruff format --check src` would reformat 219 of 261 files. The lint selection
is `E4, E7, E9, F` only. 97 lines exceed 120 characters, 13 exceed 160.

**Action:** adopt `ruff format` in one mechanical commit and add it to CI. Enable `B`,
`UP`, `SIM` and `RUF` (ignoring `B008` for FastAPI `Depends`).

### N9: Long parameter lists (Low)

**Evidence:** too-many-arguments findings rose 110 → 157, and 42 functions take nine or
more parameters, for example `threads/batches.py::start` (18),
`generation/verification.py::verify_abox` (15), `generation/examples.py::select_examples`
(14). Part of the complexity reduction was achieved by splitting functions and passing
the state along.

**Action:** group recurring argument sets into small frozen parameter objects, as was
done for `RunLimits`.

### N10: Small items (Low)

- **Private names imported across modules:** about 20 places, e.g. `_digest`, `_now`,
  `_revision_key` from `corpus/revision_encoding.py`, and `_require_sections` in
  `threads/event_provenance.py`. Rename what is shared to public names.
- **Slow offline tests:** 711 tests took 10.5 minutes here (another run was active at the
  same time). Check `pytest --durations=25`; the sandboxed child processes are a likely
  cause.
- **Pin in flux:** `HEAD` pins GTA `8d699a1`, while the working tree and `uv.lock` pin
  `3c28ed1`. Make sure the status page names the pin that is actually committed.

---

## 3. Size

| | Original | First review | Now |
|---|---|---|---|
| Backend `src` | 12.2k lines | 34.9k | 41.3k |
| Tests | 4.3k | 35.4k | 45.6k |
| Frontend `src` | 18.3k | 31.0k | 37.3k (4.4k generated) |
| PR #183 | – | +116k/−20k, 862 files | +148k/−24k, 1,010 files |

---

## 4. Ordered next steps

1. **Johannes:** restore GitHub Actions (billing). **Agent:** get a green cloud run on the
   current head before anything else (N7).
2. **S1:** run about 10 real RG records against the pinned Core with one real provider.
   This needs Johannes to approve paid calls and name the provider. Record tokens for
   full versus ranked context, unknown IRIs, reinvented terms, and SHACL and CQ
   outcomes. No new capabilities until this is done (N6).
3. **N1:** restore diagnostic logging without leaking content.
4. **N2, then N4:** rule-level error codes; tests assert them.
5. **N3:** typed item payloads and response models; shrink `types.ts`.
6. **N5:** decide on the historical layer, then delete or document it.
7. **S3:** get the four upstream PRs reviewed and merged; re-pin to default branches.
8. **N8–N10:** formatter, parameter objects, small items.

## 5. Decisions only Johannes can make

- GitHub billing, so CI runs again.
- Approval and provider for the paid evaluation run (S1).
- Keep or drop local development history (N5).
- Who reviews the upstream PRs: GTA #25, Embedding #25, MongoDBAPI #15,
  Ontology-Development #69.
- Patrick's review of the thread and Pipelines UI (S6).
- Provenance namespace and FCO mapping with the ontology owner (P2).
