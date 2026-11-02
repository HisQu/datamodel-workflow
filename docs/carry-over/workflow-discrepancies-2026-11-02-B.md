# B — historical design-note discrepancies

Owner/level: Johannes decides retained behaviour and deliberate cuts; the DMW orchestrator owns the Workflow specification. This is a read-only specification comparison, not implementation acceptance. I would build the shared Workflow structure again, with the omissions below resolved or explicitly deferred.

Only this output file was created. All nine Markdown files in `legacy/notes/harness/` and both in `v2/docs/notes/` were read. Images and backups were excluded. The agreed comparison target is `v2/docs/workflow-design-proposal.md:9-208` (section 0), including its 19:46 correction. Later sections do not silently repair omissions in section 0. `workflow-intent.md` and `carry-over/v1-workflow-traced.md` were also read. References are relative to DMW. An omission below means absent from section 0; absence from the running application is **not confirmed**.

## Source authority, before the findings

| Note | Johannes's decisions or agent proposal? | Workflow comparison |
|---|---|---|
| `legacy/notes/harness/DMW-Workflow-System-Design.md` | Mixed synthesis. Its decision table explicitly attributes decisions 1, 2 and 4 to “your answer” (`:125-128`); other “forced” rules cite contracts, not direct owner words. | Binding recorded decisions: semver, per-node example ranges, selective impact and migration. Other lifecycle rules are historical requirements, not newly established owner decisions. See B1–B9. |
| `legacy/notes/harness/ReviewModularity-2026-10-01.md` | Agent review (`:3-5`), with proposed target architecture and measured historical claims. | Shared typed steps, one runner, artifact-based acceptance and saved-result reuse (`:191-216`, `:247-260`, `:323-349`) agree with the redesign's direction. No authority to impose its Python package layout on v2. Deterministic mapping is omitted; see B10. |
| `legacy/notes/harness/DMW-Codex-Steering-Prompt.md` | Explicitly “From Johannes” (`:3`), hence owner instructions for that historical work. | Owner/layer separation and reuse agree. Historical branch, gates, demo and Part C instructions concern their named work, not tonight's Workflow. Sampling and capability checks remain relevant: B11. |
| `legacy/notes/harness/DMW-UX-Foundation.md` | Draft for review (`:3`); distinguishes forced, derived and questions (`:9-12`). Some entries explicitly attribute decisions to Johannes (`:374-377`, `:401-417`, `:452`). Do not treat all derived UI proposals as approved. | Review, source evidence and generic views mostly agree. Workflow capabilities omitted from section 0 are below. Pane/link/thread-bar details are historical UI proposals or recorded UI decisions, not proof of a Workflow execution discrepancy. |
| `legacy/notes/harness/DMW-Backend-Review-2026-10-03.md` | Agent audit and proposals, not direct owner decisions (`:3-7`, `:71-83`). | Important negative evidence: example ranges, reusable semver steps and impact queries were missing then (`:31-37`). They must not be described as already working v1 capabilities. |
| `legacy/notes/harness/DMW-PartC-Audit.md` | Agent audit (`:3`) with a specifically labelled “Provenance target (Johannes)” (`:120-137`). | Structural proposals are not binding design. The owner-labelled provenance target is a requirement; see B11. |
| `legacy/notes/harness/DMW-WP-Recheck-2026-10-03.md` | Agent re-check and historical test claims (`:3-9`), not owner decisions. | Highlights question revision diffs and expired-session fallback as historical gaps (`:32-33`), not proven existing behaviour. See B12; session resume is mentioned outside section 0 and cannot establish execution evidence. |
| `legacy/notes/harness/DMW-Codex-Prompt-Frontend-MVP.md` | Handoff prompt; author not explicitly identified. Calls the UX brief binding (`:4`) but that alone does not prove Johannes authored or approved every proposal. | Generic runner, typed client, neutral naming and component reuse agree. Explicitly says semver ranges require a contract amendment (`:40`). No independent owner decision inferred. |
| `legacy/notes/harness/DMW-Frontend-Rebuild-Assessment.md` | Agent assessment and recommendation (`:60-89`), with narrowly attributed owner points (`:29`, `:91`). | Generic corpus/step/result concepts agree (`:31-49`). Framework and shell choices are outside this execution comparison. |
| `v2/docs/notes/README.md` | Instructions inviting Johannes to write notes, not substantive owner intent (`:3-10`). | No additional Workflow decisions. |
| `v2/docs/notes/system.md` | Empty heading template (`:1-21`). | No owner decisions or proposals to compare. |

## Findings

### D-B1

- **What:** Section 0 checks a proposal before review but allows edits and term merges after those checks without explicitly checking the resulting revision before saving it.
- **Evidence:** Historical requirement: `legacy/notes/harness/DMW-UX-Foundation.md:208` says edits invalidate acknowledgement and rerun checks; `legacy/notes/harness/DMW-Workflow-System-Design.md:55-59` permits automatic passage only when every check passed. New sequence: `v2/docs/workflow-design-proposal.md:120-127` checks, then permits edit/add/merge/reject, then merges; only Talk explicitly loops to checks. Annotation similarly checks before editable review at `:98-99`. The trace confirms old acceptance rechecked validity: `v2/docs/carry-over/v1-workflow-traced.md:88`. A running bypass is **not confirmed**.
- **Severity:** blocker.
- **Options:**
  - **Recommendation:** require checks and approval to name the exact final content revision, and rerun after every edit or term mapping; stale success cannot authorise changed output.
  - Make review read-only and send all edits through the existing checked revision loop; safer but less convenient.

### D-B2

- **What:** Example selection loses the owner's per-input version-range control.
- **Evidence:** `legacy/notes/harness/DMW-Workflow-System-Design.md:73` defines exact/minor/major/any ranges and `:126` attributes the choice to “your answer”; `legacy/notes/harness/DMW-UX-Foundation.md:375` repeats “your decision”. Section 0 exposes only pool/count at `v2/docs/workflow-design-proposal.md:45-51`, retained as eligible/rank at `:70-73`; “incompatible” has no user-set rule. Historical implementation was not established: `legacy/notes/harness/DMW-Backend-Review-2026-10-03.md:32` calls it a contract conflict.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** expose a pinned compatibility/range input per invocation; retain safe defaults while preserving his explicit choice.
  - Defer range selection explicitly and state the exact fixed compatibility rule and lost flexibility.

### D-B3

- **What:** Section 0 filters incompatible examples but omits the owner's selective impact assessment and migration of previously accepted results.
- **Evidence:** `legacy/notes/harness/DMW-Workflow-System-Design.md:102-119` specifies breaks/check/unaffected, changed-term checks and a migration Workflow; `:128` attributes this to “your answer”. Section 0 mentions incompatible/deprecated examples at `v2/docs/workflow-design-proposal.md:45`, affected-example checks at `:122`, and ends the modelling chain at `:127`, without impact categories or migration. His later words say “updating to newer versions meaning either updating or dropping old examples” (WI-5.3, `v2/docs/workflow-intent.md:183`, chat anchor there). The old audit explicitly says impact queries were missing (`legacy/notes/harness/DMW-Backend-Review-2026-10-03.md:37`), so this is lost recorded intent, not proven old implementation.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** specify a release-change impact process and a migration route, with examples disabled only under the relevant compatibility rule.
  - Explicitly defer migration and show which results require human renewal; avoid silently discarding all older work.

### D-B4

- **What:** Extraction has no explicit reviewed release candidate and pilot gate before a large batch.
- **Evidence:** `legacy/notes/harness/DMW-UX-Foundation.md:268-272` separates candidate, no-auto-accept/no-export pilot, pilot review and release approval. `legacy/notes/harness/DMW-PartC-Audit.md:58` reports existing release/pilot machinery. Johannes says “Extraction runs will first be vetted on a view runs” (WI-9.2, `v2/docs/workflow-intent.md:288`, original source anchor there). Section 0 goes directly from batch planning/review to `run_units` at `v2/docs/workflow-design-proposal.md:132-140`; its batch-plan review does not say it reviews pilot evidence or approves a pinned extraction release.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** bind extraction to an approved release and identify the pilot Workflow and evidence checked before large runs.
  - Explicitly limit tonight's root to pilot/small-run use and defer production release authorisation.

### D-B5

- **What:** The batch automation option disappears behind mandatory person steps.
- **Evidence:** `legacy/notes/harness/DMW-Workflow-System-Design.md:55-61`, `:131` specifies per-batch auto-accept only for automatable human nodes and fully valid results; `legacy/notes/harness/DMW-UX-Foundation.md:366` repeats it. Johannes expects “maybe one last review step at the end” as inputs become defaults (WI-2.7, `v2/docs/workflow-intent.md:113-114`, source `docs/sources/johannes-intent-2026-10-26.md:1863`). Section 0 says person steps wait (`v2/docs/workflow-design-proposal.md:31`) and extraction includes unit and vita person reviews (`:140-146`), with no automation setting.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** retain explicit per-batch automation policy for eligible review nodes, with final checks as its precondition.
  - Declare human-only extraction a deliberate temporary limitation and give its scaling consequence.

### D-B6

- **What:** The revised roots have no stated semver publication and suggested-bump behaviour for Workflows and saved steps.
- **Evidence:** `legacy/notes/harness/DMW-Workflow-System-Design.md:22-23`, `:125` records semver and diff-based bump suggestion as Johannes's answer; `legacy/notes/harness/DMW-UX-Foundation.md:258` specifies save/diff/default protection. Section 0 specifies revised versions, derived roots and temporary names at `v2/docs/workflow-design-proposal.md:24-26`, but no semantic version names or bump decision. The old feature was missing (`legacy/notes/harness/DMW-Backend-Review-2026-10-03.md:35`); this is a recorded-intent gap.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** name the existing version-publication process and retain the owner's semver/bump decision for reusable definitions.
  - Explicitly replace semver with another user-facing version scheme on Johannes's decision, keeping immutable identities.

### D-B7

- **What:** Section 0 omits the frozen-input preview and in-place inspection of the actual selected examples before a paid call.
- **Evidence:** `legacy/notes/harness/DMW-Workflow-System-Design.md:74-76` requires the same retrieval query and inspectable source/output/acceptance/version/similarity; `legacy/notes/harness/DMW-UX-Foundation.md:183`, `:367` requires preview with zero LLM calls. Johannes asks for filled inputs to be expandable and changeable before execution (WI-11.2, quote at `v2/docs/workflow-intent.md:358`, source `docs/sources/johannes-intent-2026-10-27-frontend.md:1884`). Section 0's auto-start at `v2/docs/workflow-design-proposal.md:30` and selection/agent sequence at `:95-97` specify neither a preview/run boundary nor example-selection explanations.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** state that preview resolves the same pinned retrieval and input assembly without starting an agent, with a run-to boundary the user controls.
  - Make preview an explicit optional preflight step; do not require it on every automated batch.

### D-B8

- **What:** Section 0 does not preserve the explicit rerun-from-a-step contract that reuses completed frozen results.
- **Evidence:** `legacy/notes/harness/DMW-Workflow-System-Design.md:65-69`, `:130` requires a new attempt reusing earlier artifacts; `legacy/notes/harness/DMW-UX-Foundation.md:224` exposes it. Johannes says a Run “can be forked at any given output” (WI-12.4, `v2/docs/workflow-intent.md:394`, source `docs/sources/johannes-intent-2026-10-19.md:26`). Section 0 specifies feedback loops at `v2/docs/workflow-design-proposal.md:91`, `:99`, `:126`, but no arbitrary completed-step fork or preservation/reuse contract.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** explicitly inherit the engine's immutable-attempt/artifact-reuse contract and expose rerun from any output.
  - Defer the control explicitly; state which recovery paths remain and whether they repeat paid work.

### D-B9

- **What:** The modelling merge no longer explicitly refreshes the guideline from the newly published ontology and label list.
- **Evidence:** `legacy/notes/harness/DMW-UX-Foundation.md:85`, `:234`, and `legacy/notes/harness/DMW-Workflow-System-Design.md:21` tie guideline and labels to the ontology release. Historical automatic regeneration is traced at `v2/docs/carry-over/v1-workflow-traced.md:90` to `legacy/dmw/datamodel-workflow/src/datamodel_workflow/routes/ontology.py:451-581`. Section 0 ends modelling with model/questions merge (`v2/docs/workflow-design-proposal.md:127`) and defines guideline construction separately (`:150-158`), with no refresh dependency or stale-guideline guard.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** trigger the shared guideline Workflow on relevant ontology/label-list publication and pin its output to that release.
  - Require manual regeneration, visibly mark stale guidelines and block selecting an incompatible version.

### D-B10

- **What:** The extraction root omits the deterministic mapping alternative supported by the historical shared pipeline.
- **Evidence:** `legacy/notes/harness/ReviewModularity-2026-10-01.md:238`, `:248-249`, `:347` calls for mapping as a computed step; `legacy/notes/harness/DMW-WP-Recheck-2026-10-03.md:49-50` discusses reviewed mapping into the same extraction path. Actual support is traced at `v2/docs/carry-over/v1-workflow-traced.md:98` to `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/steps/kinds/map.py:1-31` and its map recipe. Section 0's extraction producer is always an agent (`v2/docs/workflow-design-proposal.md:138`); mapping is neither retained nor named as a cut.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** retain a typed producer slot allowing deterministic mapping to feed the same checks/review/assembly.
  - Explicitly defer structured-data mapping and retain its library definition for later use.

### D-B11

- **What:** Section 0 requires evidence anchors but drops the explicit run/assertion provenance and export contract recorded under Johannes's provenance target.
- **Evidence:** `legacy/notes/harness/DMW-PartC-Audit.md:120-137` labels the target Johannes's and retains export, runner identity and supersession work; `:139-154`, `:169-212` specifies activity delegation, exact source selectors, stable versioned agents, observed call facts and sampling. Johannes's steering prompt also requires checkpoint sampling and store capability blocking (`legacy/notes/harness/DMW-Codex-Steering-Prompt.md:125-133`). Section 0 mentions provenance for definition delivery at `v2/docs/workflow-design-proposal.md:19` and statement anchors at `:147`, but does not bind generated results/exports to this contract. Evidence anchors alone do not express it. Actual loss in v2 is **not confirmed**.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** explicitly inherit the existing generic provenance/recording/export contract for every changed-data step, including automatic decisions.
  - Defer export and runner-specific additions explicitly, while retaining immutable observed provenance on results now.

### D-B12

- **What:** Competency-question review omits the added/revised/dropped diff with reasons and the human merge/split/defer decisions in the old brief.
- **Evidence:** `legacy/notes/harness/DMW-UX-Foundation.md:204`, `:243` requires those choices; `legacy/notes/harness/DMW-WP-Recheck-2026-10-03.md:32` specifically identifies the missing revision diff. Section 0's consolidation reuses exact IDs and flags possible duplicates without merging (`v2/docs/workflow-design-proposal.md:89`); review at `:91` does not specify human consolidation choices or a diff. “Never merges” can safely constrain the tool, but should not silently prohibit a person's merge decision. That prohibition is **not confirmed**.
- **Severity:** gap.
- **Options:**
  - **Recommendation:** keep automatic consolidation conservative and explicitly allow reviewed merge/split/defer, with a revision diff and reasons.
  - Defer advanced consolidation and show duplicates as unresolved, with no claim the question set has been consolidated fully.

### D-B13

- **What:** Section 0 makes Talk-with-the-agent necessary for its acceptance loop while making the supporting E2 feature optional tonight.
- **Evidence:** `v2/docs/workflow-design-proposal.md:91` explicitly requires Talk with E2, `:126` requires the modelling review loop, and L-A must exercise one Talk round at `:204`; yet `:191` says E2 “lands if it fits”. Historical feedback is expected at `legacy/notes/harness/DMW-UX-Foundation.md:207`; Johannes requires it after any review (WI-10.4, quote at `v2/docs/workflow-intent.md:322`, source `docs/sources/johannes-intent-2026-10-27-frontend.md:1558`). A functioning existing fallback for change-set review is **not confirmed** by section 0.
- **Severity:** minor.
- **Options:**
  - **Recommendation:** make the required review Talk capability mandatory, or identify an already working equivalent satisfying L-A.
  - Explicitly defer that acceptance scenario and state the resulting incomplete owner intent.

## Boundaries and rejected discrepancies

- Raw agent text, separate bulk corpus embedding, 5/3 example counts, annotation as a nested Workflow, ABox-only extraction, review nodes, reasoning/SHACL/question order, optional planning/assessment and empty pools are stated choices in section 0. Their differences from older proposals are deliberate or corrected by later owner decisions.
- The trace's M1–M4 warn against attributing expanded agent inputs, a universal three-example default, universally enforced accepted-only original pools, or label removal to v1. None was used as a lost-capability finding here.
- M5's old trigger checker searched raw and resolved fields and rewrote ontology triggers. Section 0 keeps only raw-text coverage (`:153`); later proposal text explicitly calls the report-only approach a redesign (`workflow-design-proposal.md:332`). This is flagged for the lead's scope judgement, not counted as an unnamed cut: it is named outside section 0 and the brief asks to exclude named deliberate cuts. Its changed coverage recall remains unmeasured.
- One shared rank owner need not preserve both historical NER mean pooling and OPA length-priority algorithms. Section 0 says only top count. Exact aggregation/ranking policy and preservation of their quality are **not confirmed**; the trace distinguishes them at S5/S8. This needs a measured retrieval contract, not an invented owner preference for either algorithm.
- UI layout, unread/order controls, neutral route migration, framework choices, package restructuring and old test totals are not evidence that tonight's five Workflow chains execute wrongly. Their historical requests remain visible in the source inventory; no broad UI audit was performed.
- No application tests, builds, LLM calls, database queries or legacy scripts were run. Historical pass claims in notes were not reused as current passing evidence. Read commands exited 0; numbered reads and searches are retained in tool results including `bdf852`, `998ec3`, `2ae979` and `615230` (some large combined reads were truncated and followed by narrower reads).

Counts: **1 blocker, 11 gaps, 1 minor — 13 findings.** Implementation absence is not confirmed; the findings identify specification omissions or ambiguity, except D-B13's direct schedule/acceptance conflict.
