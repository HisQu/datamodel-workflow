# Review feedback: DMW refactor status and code quality (2026-09-30)

**Audience:** the agent administering the refactor on `refactor/datamodel-workflow`.
**Requested by:** Johannes. **Reviewer:** independent read-only review; no code was changed.

**Reviewed state:** `8400058` plus the uncommitted row-17 working tree (44 files).
The pytest suite was **not** re-run for this review. Metrics come from `ruff`, `mypy`,
line counts and manual reading of the core modules. Commands to reproduce them are at
the end of this document.

**How to use this document.** Each finding has an ID, a severity, evidence and a
"done when" condition. Map the findings onto the existing deliveries D1–D7 in
[RefactorCompletionPlan](RefactorCompletionPlan.md). Do **not** open new workpackages
for them. If you decide not to act on a finding, record the reason in the completion
plan. Severities:
- **High:** blocks a trustworthy merge or rollout.
- **Medium:** debt that grows with every slice.
- **Low:** cleanup.

---

## 0. Verdict

The architecture matches the plan's core decisions:
- one provider/tool/feedback loop (`generation/execution.py::run_stage`), used by
  annotation, modelling and extraction
- GTA as the provider boundary
- durable owner-scoped threads with compare-and-set revisions
- content-addressed snapshots
- one CQ/SHACL checker
- atomic Git publication
- deterministic provenance

New modules pass `mypy --strict`: 0 errors in about 199 of the 214 source files. All 207
errors are in 15 legacy files. Default ruff is clean, and there are no TODO/FIXME markers.

The claim of **zero tech debt** does not hold, though. The main debt is:
1. **Stringly-typed errors and untyped persistence.** `ValueError` is used everywhere,
   and Mongo documents are `dict[str, Any]`.
2. **Internal format versioning inside a branch that was never deployed.** Prompt
   schema v1/v2, legacy example fields and a `legacy_plan` path.
3. **Prompt text hard-coded in Python,** contrary to plan §6.3.
4. **Provider-specific rules in DMW,** contrary to G2.
5. **Quality gates configured by hand-kept file lists,** so new code can escape strict
   checking.
6. **A few very complex validators and builders,** which violate the repository's own
   nesting rule.

At the project level, the biggest risk is not code style. The legacy NER/OPA engines
were removed before the new engine has been shown to produce comparable results on
**real** regests with a **real** model. The cost goal (G3) has not been measured either.

---

## 1. Strategic findings

### S1: No real-model quality or cost evidence, although legacy execution is removed (High)

**Evidence:**
- Every browser proof in [RefactorLocalAcceptance](RefactorLocalAcceptance.md) uses
  scripted replies and fictional records ("no paid calls").
- The only real Core modelling run (KISSKI, RG `10100081`, see
  [RealCoreReview](workpackage11/RealCoreReview.md)) still fails the technical checks.
- No complete DMW modelling thread has run on a real provider.
- WP1 has no approved gold or held-out set.
- Generation still sends the full datamodel context: the WP7 ranked cutoff is not
  enabled.
- Provider sessions (GTA-14/WP14) are not implemented.
- No token measurements exist against the plan §7.1 baseline of 87k–760k characters.

**Action:**
1. Pause feature expansion of D2 after row 17 is committed.
2. Run the existing evaluation tooling (`scripts/evaluate_generation.py`,
   `scripts/benchmark_context.py`) on about 10 real RG records against the pinned Core,
   with one real provider. Compare:
   - full context against ranked context
   - input, output and cached tokens
   - unknown IRIs and reinvented terms
   - SHACL and CQ outcomes
3. Fix whatever makes real outputs fail the checks.

**Done when:**
- A short report with these numbers exists.
- Johannes has reviewed the 10 outputs.
- D6 targets 1–3 are measured.

### S2: Code volume went the opposite way of G5 (Medium)

| | Before | Now | Plan target |
|---|---|---|---|
| Backend | 12.2k lines | 34.9k lines | ~10.5k |
| Tests | 4.3k lines | 35.4k lines | – |
| Frontend (non-goal) | 18.3k lines | 31.0k lines | – |

Part of the growth is authorised new scope: WP26–31, corpus, pipelines, CQ decisions and
provenance. Part of it is avoidable (see Q1–Q5, Q10).

**Action:** report net lines per delivery, as the plan's quality gate requires. Close
Q4/Q5/Q10 before adding new artifact kinds.

**Done when:** each new slice's PR text states net lines and names what was deleted.

### S3: Dependencies are pinned to unmerged upstream branches (High for merge)

| Dependency | Pinned branch | Upstream PR |
|---|---|---|
| GTA `e20de8e` | `refactor/completion-contract` | PR #25, open |
| Embedding `22cc250` | `refactor/query-index` | PR #25, open |
| MongoDBAPI `991f38e` | `fix/port-mongodb-credential-redaction` | PR #15, open |

**Action:** get these reviewed and merged by their maintainers, then re-pin DMW to their
main-branch commits.

**Done when:** `pyproject.toml` and `uv.lock` reference only commits reachable from each
upstream's default branch.

### S4: One draft PR with 99 commits, +116k/−20k lines, against a moving `dev` (High for merge)

**Action:** agree a review and merge strategy with the team. Options:
- stacked PRs by package (foundation → threads → generation → corpus → UI)
- a review guide listing the entry points

Rebase or merge `dev` regularly. The original checkout is already behind.

**Done when:** a human reviewer has a documented path through the change.

### S5: The narrow-slice pattern is expanding scope sideways (Medium)

Rows 9–17 of the completion plan each prove one narrow case, for example:
- "one question"
- "same owner only"
- "preview only, zero provider calls"

Each row leaves the general case open. This multiplies special-purpose resolvers and
tests (see P5) without closing user journeys.

**Action:** for the rest of D2, implement the **general** contract once and migrate the
special cases onto it, rather than adding another bounded variant.

### S6: Frontend ownership (Medium, coordination)

About 6.4k lines of new `components/threads` and related UI were added. That is a large
change to Patrick's frontend (plan non-goal, WP9a authorisation).

**Action:** get Patrick's explicit review of the thread UI structure before merge.

---

## 2. Code quality findings

### Q1: One exception type for every failure; blanket HTTP 422 (High)

**Evidence:**
- There are 925 `raise ValueError(...)` in `src/`.
- `routes/thread_contracts.py:157` maps **any** `ValueError` to `422` with its message.
  That includes internal invariant failures, for example
  `generation/modelling_inputs.py:369` ("prepared modelling inputs changed after
  preparation").
- As a result:
  - bugs surface as client errors
  - internal messages reach the client
  - callers cannot tell validation failures, scope violations and integrity faults apart
- 499 of 652 `pytest.raises` checks match on message text, so tests are coupled to
  wording.

**Action:**
1. Introduce a small typed hierarchy in one module, for example `InvalidRequest`,
   `ScopeViolation`, `StaleRevision` (existing `ThreadConflict`), `IntegrityViolation`
   and `Unavailable`. Each type carries a stable `code`.
2. Map the types explicitly in `thread_errors()` and the other route error mappers.
3. Let unexpected `ValueError`s become 500s with a logged correlation id.
4. Keep pydantic validators raising `ValueError`; that is the pydantic contract.
5. Migrate tests to assert on type and code.

**Done when:**
- No route maps bare `ValueError`.
- Integrity failures return 500 or 409, not 422.
- New tests assert codes, not prose.

### Q2: Untyped persistence and a deny-list public projection (High)

**Evidence:**
- `threads/repository.py:20` defines `MongoDocument = dict[str, Any]`.
- There are about 272 string-key accesses on thread, item and work documents in
  `threads/`.
- `public_thread()` (`routes/thread_contracts.py:161`) hides internal fields with a
  **deny-list**. Any new internal field is therefore exposed by default. For a design
  whose premise is private threads, this is the wrong default.
- Route return types are `MongoDocument | None`, so the OpenAPI schema carries no
  structure.

**Action:**
1. Define typed pydantic models for the thread document and each item kind, validated at
   the repository boundary (read and write).
2. Build public responses from an **allow-list** response model, and set
   `response_model=` on the routes.

**Done when:**
- `threads/` code no longer indexes raw dicts outside the repository adapter.
- A new internal field is not public unless it is added to the response model.

### Q3: Frontend API types are hand-written; no lint config (Medium)

**Evidence:**
- `frontend/src/threads/types.ts` (543 lines) mirrors the backend models by hand.
- There is no ESLint or Prettier configuration.
- 13 `any` casts in the thread UI.
- `App.tsx` has 989 lines, and 10 components exceed 400 lines.

**Action:**
1. After Q2, generate TypeScript types from FastAPI's OpenAPI (e.g. `openapi-typescript`).
2. Add ESLint with `@typescript-eslint` recommended rules to the frontend CI job.

**Done when:** `types.ts` is generated or reduced to UI-only types, and CI lints the
frontend.

### Q4: Format versioning inside an unreleased branch (Medium, contradicts "zero debt")

**Evidence:**
- Prompt schema v1 and v2 coexist (`generation/prompts.py:176`), with branching on
  `schema_version == 2` in:
  - `generation/modelling.py:112,124`
  - `generation/modelling_output.py:447,516,519`
  - `generation/prompts.py:188–233`
- "Legacy" example fields coexist with typed example groups
  (`generation/modelling_inputs.py:241,333`).
- `legacy_plan` is threaded through `modelling.py`, `modelling_checkpoint.py` and
  `modelling_evaluation.py`.
- The branch was never deployed, so these compatibility paths only serve local
  development data.

**Action:**
1. Migrate the installed starters and local fixtures to v2 and typed example groups.
2. Delete v1, the legacy example fields and `legacy_plan`.
3. If stored local attempts must stay readable, convert them once with a script rather
   than keeping dual code paths.

**Done when:** `grep -ri "legacy\|schema_version == 1" src/datamodel_workflow/generation`
finds nothing.

### Q5: Overloaded input model and validator (Medium)

**Evidence:**
- `ModellingInput` (`generation/modelling_inputs.py:128`) has about 45 fields.
- Its single `scoped_inputs` validator has McCabe complexity 43 and mixes:
  - source scope
  - example groups
  - annotation offsets
  - manifest shapes
  - CQ target paths
- The same corpus-scope comparison, `(project_id, corpus_id) != (self.project_id,
  self.sources[0].document.corpus_id)`, is repeated five times.

**Action:**
1. Split the model into cohesive sub-models, each validating itself: e.g.
   `SourceSelection`, `ExampleSelection`, `SelectedInputs`, `TargetModule` and
   `RunLimits`.
2. Keep only the cross-cutting checks in the parent, using one `_in_scope(ref)` helper.

**Done when:** no validator exceeds complexity 15, and the scope rule exists once.

### Q6: Complexity hotspots; the documented nesting rule is not enforced (Medium)

[ArchitectureAlignment](ArchitectureAlignment.md) says more than two nesting levels is a
review trigger. The following functions exceed McCabe 20, excluding router factories:

| Function | Complexity |
|---|---|
| `generation/modelling_inputs.py::scoped_inputs` | 43 |
| `datamodel_snapshots/builder.py::build_snapshot` | 40 |
| `generation/prompts.py::known_sources_and_dependencies` | 36 |
| `datamodel_snapshots/linked_data.py::discover_linked_data` | 34 |
| `generation/examples.py::select_examples` | 26 |
| `corpus/imports/service.py::stage` | 26 |
| `publishing/preparation.py::build_publication_candidate` | 24 |
| `corpus/repository.py::save` | 22 |
| `generation/execution.py::run_stage` | 22 |
| `generation/pipelines.py::resolve_installed_pipeline` | 21 |

Legacy: `routes/ontology.py::create_ontology_router` 108 and `routes/regests.py` 67.

**Action:**
1. Add a `[tool.ruff.lint]` section enabling `C901` (max-complexity 15), `PLR0912`,
   `PLR0915`, `BLE001` and `ERA001`, with per-file ignores listed for the current
   offenders.
2. Refactor the offenders and shrink the ignore list over time.

**Done when:** the ignore list contains only the legacy files that are scheduled for
deletion.

### Q7: Quality gates use hand-kept file lists (Medium)

**Evidence:**
- `.github/workflows/python-ci.yml` runs `ruff check` and `mypy --strict` on explicit
  per-workpackage file lists (lines 46–200).
- The broad step only checks `--select F821`.
- `pyproject.toml` has no `[tool.ruff]` or `[tool.mypy]` section.
- A new module that nobody adds to a list gets no strict checking.

**Action:**
1. Invert the rule: strict ruff and mypy apply to all of `src/` and `tests/` via
   `pyproject.toml`.
2. Exclude the 15 legacy files explicitly, each with its deletion trigger:
   - `auth.py`
   - `routes/ontology.py`, `routes/regests.py`, `routes/ner.py`
   - `branch_storage.py`, `api_models.py`, `app.py`, `github_io.py`
   - `services/ontology_viewer.py`, `annotation_entities.py`, `i18n.py`,
     `routes/issues.py`, `annotation_spans.py`, `services/ontology_identity.py`,
     `runtime_bootstrap.py`
3. Collapse the CI steps to one `ruff check .` and one `mypy`.

**Done when:** CI configuration contains no file lists.

### Q8: Prompt text is hard-coded in Python (Medium, contradicts plan §6.3)

**Evidence:** correction and finish instructions are English literals in code, and they
are duplicated three times with different wording:
- `generation/engine.py:271`
- `generation/modelling.py:219`
- `extraction/engine.py:158`
- `generation/execution.py:335` ("No further tool requests. Finish now…")

These strings are sent to the model. They are therefore prompts, but they are not
versioned, not editable, not recorded in the prompt identity, and not available in
German.

**Action:**
1. Move them into the prompt sets as stage-level `feedback` and `finish` messages, with a
   registered `{issues}` placeholder.
2. Keep one shared issue formatter.

**Done when:** no model-facing prose remains in `src/`, and the prompt hash covers these
messages.

### Q9: Provider-specific rules inside DMW (Medium, contradicts G2)

**Evidence:**
- `generation/execution.py:264–281`: local Anthropic rejects `temperature`, and
  `provider == "test"` is rewritten to `connection_mode="mock"`.
- `generation/context.py:49–53`
- `runtime/generation.py:401,421`
- `routes/model_catalog.py:36–39`

**Action:**
1. Express these as GTA capabilities (GTA-4): `supports_temperature`,
   `connection_modes`, and a mock provider selected by configuration.
2. DMW should read the capabilities, not branch on provider names.

**Done when:** DMW source contains no provider-name string comparisons outside
configuration defaults.

### Q10: Limits are scattered and inconsistent (Low/Medium)

**Evidence:**
- `feedback_limit` is bounded `le=3` in `ModellingInput` but `<= 8` in `run_stage`.
- Tool and provider-call limits are validated in `ModellingInput`, `ToolRuntime` and
  `RunBudget`, each with its own bounds.
- Literal caps are inline: 500_000, 16_000, 200_000, 4096.
- 22 hand-rolled `type(x) is not int` checks in dataclasses duplicate what pydantic does.
- [ArchitectureAlignment](ArchitectureAlignment.md) states "no competing defaults or
  hidden clamps".

**Action:**
1. One `RunLimits` pydantic model owns the defaults and bounds, and is passed down.
2. `ToolRuntime` and `RunBudget` consume it instead of re-validating.
3. Named constants for the wire and storage caps.

**Done when:** each limit has exactly one definition.

### Q11: Legacy modules still carry most of the complexity and all type errors (Medium)

**Evidence:**
- `routes/ontology.py` (1,462 lines), `routes/regests.py` (720), `auth.py` (602),
  `routes/ner.py` (495) and `branch_storage.py` (487) remain.
- Plan §11 planned to split `routes/ontology.py` by topic and to delete the NER routes
  after cut-over.
- The [DeletionInventory](workpackage1/DeletionInventory.md) lists retained historical
  callers.

**Action:** for each retained legacy route, record in the inventory:
- the concrete frontend caller
- the replacement owner
- the deletion trigger

Split `routes/ontology.py` into viewer, merge-review and publication modules.

**Done when:** every legacy module has a dated deletion condition, or is split and typed.

### Q12: Test suite shape (Low/Medium)

**Evidence:**
- 35k test lines for 35k source lines; 1,130 test functions.
- 383 `monkeypatch.setattr` calls.
- Heavy message matching (Q1).
- Large scenario files: `threads/test_thread_routes.py` (955 lines) and
  `tooling/research_trial/test_provider.py` (724 lines).

**Action:**
1. After Q1/Q2, move assertions to error codes and typed models.
2. Prefer contract tests at module APIs over patching internals.
3. Delete tests that only pin removed mechanics.

**Done when:** the monkeypatch count falls and no test matches on human-readable error
text.

### Q13: Documentation has become process debt (Medium)

**Evidence:**
- There are about 15k lines of docs.
- Status is recorded in at least five places: `refactor_plan.md` header notes,
  `ImplementationReview.md`, `ArchitectureAlignment.md`, `RefactorCompletionPlan.md`
  (64 KB) and `RefactorLocalAcceptance.md` (87 KB). On top of that come 32 workpackage
  files and their sub-folders.
- Statuses contradict each other. `Workpackage15.md` line 5 still says "OPA generation
  remain(s)", while the completion plan records the cut-over at `f185d5a`.
- The prose is dense with repeated qualifiers ("bounded software proof", "owner",
  "exact"). Johannes and Patrick cannot use it as a status overview.

**Action:**
1. Keep **one** status page (≤ 2 pages, plain language): delivered / in progress / open,
   with links.
2. Keep `refactor_plan.md` as intent, without dated execution notes in its header.
3. Move the dated evidence logs and superseded reviews to `docs/archive/`.
4. Stop adding per-slice narrative to the plan documents; the evidence belongs in PR
   descriptions.

**Done when:** a reader can find current status in one file, and no two files disagree.

---

## 3. What is good and should be kept

- **One provider loop.** `run_stage` is shared by annotation, modelling and extraction,
  with budgets, a deadline, tool rounds and feedback. G1 is structurally met.
- **Clear package map.** `corpus/`, `datamodel_snapshots/`, `generation/`, `threads/`,
  `validation/`, `publishing/`, `extraction/`, `runtime/` and `routes/` match the plan.
  Most files are under 400 lines, and the new route handlers mostly just translate HTTP.
- **Strict typing on new code.** Boundary tests
  (`tests/application/test_module_boundaries.py`) prevent storage imports in reusable
  modules.
- **Integrity primitives are centralised:**
  - `content_hash`
  - `rdf` canonicalisation
  - compare-and-set revisions
  - atomic batch creation
  - sandboxed `bounded_execution` for untrusted RDF, SHACL and SPARQL
- **The legacy stack is really gone.** OPA, NER, haiu, LightRAG and requests-cache
  appear in neither dependencies nor imports.

---

## 4. Provenance, reusable workflows and prompt templates

**What the plan now proposes.** See [refactor_plan §3.7 and §4.2](refactor_plan.md),
[WP8](Workpackage8.md), [WP20](Workpackage20.md), [WP29](Workpackage29.md) and
completion-plan row 17.

1. **The protected run audit is the single source of truth.** It lives in the
   `threads`/`thread_items` history.
2. **A deterministic PROV-O projection** is generated from persisted facts, never
   authored by a model. It goes into a separate provenance graph, and only authorised
   content is exported.
3. **Reusable recipes.** Prompt set v2 provides named text blocks, ordered role messages,
   typed external input aliases and exact material references. Each run freezes the
   recipe's Git commit and hash.
4. **Reuse of saved intermediate results.** Checkpoints, drafts, decisions and accepted
   slots can seed new workflows. Their producer identities are frozen, and reuse never
   implies approval.

**Assessment:** the direction is right and consistent with good practice: event-sourced
audit, provenance derived from it, content-addressed identities, and plans separated from
executions. The concerns:

- **P1: The projection depends on current code (Medium).**
  - **Evidence:** `threads/provenance.py` imports `parse_prompt_set`,
    `resolve_installed_pipeline` and `restore_checkpoint_prefix`, and re-interprets stored
    YAML and checkpoints with today's code.
  - **Problem:** when parsers or pipelines change, old drafts may fail to project, or may
    project differently. This is also the real reason v1 code lingers (Q4).
  - **Action:** freeze the resolved pipeline (stage list, bindings, prompt ids and
    hashes) in the attempt record at preparation time, so the projector reads facts
    rather than re-deriving them. Version the projector, and add golden-file tests on
    stored fixtures.
- **P2: Identifiers and vocabulary are not decided (Medium, needed before any export).**
  - **Evidence:** IRIs are minted as `urn:dmw:provenance:…`
    (`threads/provenance.py:31`). The graph uses plain PROV-O, with no `fco_extraction`
    mapping yet (WP20 step 1 is open).
  - **Action:**
    - Decide the IRI scheme: an installation base IRI plus content-hash or ULID paths,
      stable across re-projection.
    - Agree the mapping with the ontology team.
    - Consider modelling recipes and prompt templates as `prov:Plan` (P-Plan/ProvONE
      pattern), with attempts linked via `prov:qualifiedAssociation`/`prov:hadPlan`.
      That makes "which reusable workflow produced this" queryable, which is exactly the
      reuse question.
- **P3: Coverage is limited to saved modelling drafts (Medium).**
  - **Missing:** annotation drafts, extraction results, CQ decisions, corpus corrections
    and import activations.
  - **Risk:** adding one projector per artifact kind duplicates the mapping.
  - **Action:** define one event-kind → PROV mapping table and one projector for all item
    kinds.
- **P4: Prompt templates are only partly data (Medium).**
  - Named blocks and placeholders are well bounded (no template language, which is
    good). However, correction and finish prompts are still in code (Q8).
  - Blocks live inside one prompt-set file, so reusing a block in another recipe means
    copying it.
  - **Question for Johannes:** should blocks be referenceable across recipes
    (`block_id@commit`)? If so, specify it once in WP29 before more starters are written.
- **P5: Reuse has several parallel resolvers (Medium, main redundancy risk).**
  - **Evidence:** each of these is a separate special-purpose path, with its own
    authorisation and freezing logic:
    - accepted-annotation input (`runtime/modelling.py::_selected_source_annotations`)
    - cross-thread CQ decisions (`threads/cq/sources.py`)
    - model research examples (`generation/examples.py`)
    - saved artifacts (`threads/saved_artifacts.py`, `generation/saved_artifacts.py`)
  - Row 17 says the published annotation and CQ contracts "remain distinct".
  - **Action:** make row 17's typed artifact reference → resolved input contract the
    only resolver. Express the other paths as artifact kinds with their own access
    policy, then delete the special cases. If a path must stay separate, document the
    semantic reason.

---

## 5. Ordered action list

1. **Commit row 17.** Then freeze new D2 variants (S5).
2. **Real-model evaluation on about 10 RG records** (S1). Fix real-output failures first.
3. **Q7 then Q6:** config-based strict lint and types, complexity limits with a ratchet.
4. **Q1 and Q2:** typed errors, typed documents, allow-list responses. Then Q3
   (generated frontend types, ESLint).
5. **Q4, Q5, Q10:** remove internal v1/legacy paths, split `ModellingInput`, one limits
   model.
6. **Q8 and Q9:** prompt text into prompt sets, provider rules into GTA capabilities.
7. **P1, P3, P5:** frozen resolved pipeline, one projector, one reuse resolver. P2 before
   any export work.
8. **S3 and S4:** merge the upstream PRs and re-pin; agree the PR split and review path
   with the team and Patrick (S6).
9. **Q13:** one status page; archive the evidence logs.
10. **Q11 and Q12:** legacy deletion schedule, test clean-up.

---

## 6. Reproducing the metrics

```powershell
# strict typing over all source (errors are all in legacy files)
$env:MYPYPATH="src"; .\.venv\Scripts\python.exe -m mypy --strict --follow-imports=silent src/datamodel_workflow
# complexity and smell counts
.\.venv\Scripts\ruff.exe check src --select C901,PLR0912,PLR0913,PLR0915,BLE001,ERA001,ARG001 --statistics --exit-zero
.\.venv\Scripts\ruff.exe check src --select C901 --config "lint.mccabe.max-complexity=15" --exit-zero --output-format concise
# error-model indicators
Select-String -Path (Get-ChildItem src -Recurse -Filter *.py).FullName -Pattern "raise ValueError\(" | Measure-Object
Select-String -Path (Get-ChildItem tests -Recurse -Filter *.py).FullName -Pattern "pytest\.raises\([^)]*match=" | Measure-Object
# upstream pins not on default branches
git -C ..\GTA-refactor branch -r --contains e20de8e7d20c98b15b4790cd1a5a9c6caa66a002
```
