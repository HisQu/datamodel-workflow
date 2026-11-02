# Discrepancies A: v1 code and branches

Static comparison, 2 November 2026. Section 0 of `v2/docs/workflow-design-proposal.md` controls. Original NER, original OPA and the later refactor are distinguished below. A missing contract is a design gap, not proof that deployed code lacks it; deployment behaviour is **not confirmed**.

Owner/level: Johannes decides domain changes and deliberate cuts; the DMW orchestrator owns reconciling the Workflow contract. Retrieval, checking, publication and review belong to their existing components. I would build the modular design again, after resolving these contracts. Only this report was created. No repository edits, checkouts, fetches, builds, application runs or tests were made.

## Findings, ordered by severity

1. **D-A1**
   - **What:** The blanket ban on overlapping annotations rejects cases that v1 explicitly supported.
   - **Evidence:** `legacy/pipelines/NER/src/ner/scripts/llm_and_validation.py:69-77` advances the search cursor by the match start plus one, explicitly allowing overlaps. For example, a longer phrase followed by a token starting inside that phrase can validate. `legacy/pipelines/NER/src/ner/scripts/json_to_inception.py:70-77` preserves overlapping spans too; this is evidence of the annotation contract, not a request to retain INCEpTION. In contrast, `v2/docs/workflow-design-proposal.md:97` requires “no overlaps”. Its later `:403` permits “configured overlap rules”, but section 0 wins.
   - **Severity:** **blocker**.
   - **Options:**
     - **Recommendation:** Validate exact spans and apply an explicit label/ontology overlap policy; preserve valid overlaps, because their existence is not an annotation error.
     - Deliberately forbid all overlaps, with Johannes approving that loss and identifying which nested annotations must be omitted.

2. **D-A2**
   - **What:** Section 0 requires change-set conversations while making their engine prerequisite optional tonight.
   - **Evidence:** `v2/docs/workflow-design-proposal.md:91` requires Talk with the agent through E2; `:126` requires it in modelling review; `:204` makes a talk round part of the required L-A loop. But `:191` puts E2 in “Lands if it fits”. The document itself records that current change-set and result-decision responses lack the required talk field at `:321`, and defines E2 as extending those paths at `:673`. The refactor already treated revision as a real supported operation: `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/generation/prompt_sets/ner_opa_recipe.yaml:149-155` and `:211-221` bind correction feedback to the producing stages.
   - **Severity:** **blocker**.
   - **Options:**
     - **Recommendation:** Make the E2 functionality needed by the canonical reviews mandatory; otherwise tonight's required review loop cannot meet its own acceptance condition.
     - Explicitly defer those review journeys and their acceptance loops together, with Johannes approving the reduced delivery.

3. **D-A3**
   - **What:** Publishing no longer explicitly regenerates and publishes the guideline from the released ontology and label list.
   - **Evidence:** `legacy/dmw/datamodel-workflow/src/datamodel_workflow/routes/ontology.py:463-476` regenerates the guideline during publication. The multi-module branch retains this dependency: `legacy/dmw/datamodel-workflow/src/datamodel_workflow/routes/ontology.py:793-825` at `origin/feature/core-ontology` (`7078beb4e`) processes all modules, resolves the release labels, renders the guideline and includes it in the release files; `:850-854` commits the set and tags it. Section 0 ends modelling with model/questions merge at `v2/docs/workflow-design-proposal.md:127` and makes guideline construction a separate root at `:150-158`, with no publish dependency. Later `:646` says to preserve guideline compatibility during release but does not require regeneration. WI-6.3 records “there needs to be ways to adjust it with the adjustment of the ontology itself” (`v2/docs/workflow-intent.md:202`, source `docs/sources/johannes-intent-2026-10-20.md:93`). Automatic regeneration at each release is therefore missing; actual stale-guideline behaviour is **not confirmed**.
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** Have release invoke the shared deterministic renderer for changed ontology/label inputs and publish the matching artifact with the module set; retain the standalone Workflow for inspection and rebuilding.
     - Require an already reviewed guideline pinned to the exact release inputs and block publication when absent; explicitly name this change from v1's automatic regeneration.

4. **D-A4**
   - **What:** The example filter drops v1's explicit version-selection and minimum-version rules without replacing them with a precise policy.
   - **Evidence:** `legacy/pipelines/NER/src/ner/scripts/data_loading.py:66-94` applies the optional minimum version and chooses the closest version to the guideline target, otherwise the highest version; `:314-324` weights semantic-version distance 1000/10/1. `legacy/pipelines/OPA/src/opa/nlp_ont_pipeline.py:576-595` instead chooses the newest-created ontology result and applies its minimum version. Section 0 says only “incompatible model versions” at `v2/docs/workflow-design-proposal.md:45`, with `pool` and `count` at `:50`; later `:428` adds explicit renewal but does not specify either historical selection rule or a replacement cutoff. WI-5.3 asks for “the cut off deprecation way for older versions or not renewed examples like we had in v1” (`v2/docs/workflow-intent.md:182`, source `docs/sources/johannes-intent-2026-10-26.md:839`).
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** Specify one versioned eligibility/renewal policy and the choice among multiple accepted versions of one source; expose its cutoff and explain the deliberate replacement of the two historical policies.
     - Retain the NER and OPA policies as named configurable retrieval policies, rather than treating them as one historical default.

5. **D-A5**
   - **What:** Shared retrieval has no specified replacement for OPA's per-subentry ranking and selection logic.
   - **Evidence:** `legacy/pipelines/NER/src/ner/scripts/example_retrieval.py:45-60` mean-pools the target and candidate vectors. OPA's path instead calls per-subentry search and `selection_logic` at `legacy/deps/Embedding/src/embedding/lemma_similarity_search.py:123-139`; `legacy/deps/Embedding/src/embedding/selection_logic.py:20-29` and `:46-124` give longest subentries their best hits first and fill remaining slots from a length/score candidate pool. Section 0 specifies only top `count` at `v2/docs/workflow-design-proposal.md:48` and index lookup at `:72`. Later `:424-426` preserves segment-aware encoding and counts, but not the rank aggregation. A switch to mean pooling is **not confirmed**; preserving OPA's behaviour is also not specified.
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** Keep a ranking-policy input on the one shared retrieval owner, with the OPA subentry policy available for modelling; this preserves modular reuse without silently flattening the ranking.
     - Choose one replacement policy explicitly and compare its selected examples with both historical rankers before claiming parity.

6. **D-A6**
   - **What:** The new corpus index leaves unclear whether subentry vectors retain the header context used in v1.
   - **Evidence:** `legacy/deps/Embedding/src/embedding/lemma_embedding.py:177-188` encodes `header_text + " " + subentry_text` for each subentry. Section 0 says “encoding header and subentries separately” at `v2/docs/workflow-design-proposal.md:65`, following the same formulation at `:47`. Later `:424` instead explicitly says to reuse “header-plus-subentry support”. Header-only and subentry-only encoding would change the retrieval input; that interpretation and any runtime loss are **not confirmed**.
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** State in section 0 that every subentry vector includes its vita header, with a separately addressable header vector where needed; record this in the index manifest.
     - Deliberately encode subentries without their headers, name the changed policy and measure the retrieval effect before adopting it.

7. **D-A7**
   - **What:** The merge review keeps add/merge/reject but loses the explicit post-generation candidate matching and per-field merge choices.
   - **Evidence:** `legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py:129-163` matches the actual generated terms against compatible target entities, with five scored candidates by default. `:426-465` validates the chosen target and per-predicate field actions. The UI exposes ranked candidates and their scores at `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/OntologyMergeEntityCard.tsx:100-129` and source/target comparison at `:147-166`. Section 0 matches terms before generation at `v2/docs/workflow-design-proposal.md:112-116` and gives only the three operations at `:126`. Later `:510` preserves operation names and ABox remapping, but does not restore those review choices. Earlier matches cannot cover every new term subsequently generated. WI-10.3 says “we shoudl have at least the same amount of choices but better packed for the ui/ux view ofc” (`v2/docs/workflow-intent.md:318`, source `docs/sources/johannes-intent-2026-10-20.md:586`).
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** Reuse the matcher after each proposal revision and expose type-compatible scored targets plus per-predicate conflict choices in review.
     - Keep pre-proposal matching as assistance, but make post-proposal manual target search and field decisions an explicit equivalent contract.

8. **D-A8**
   - **What:** The computed mapping alternative to LLM extraction disappears from the Workflow design.
   - **Evidence:** `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/steps/kinds/map.py:13-30` calls `map_source` with a frozen mapping recipe, declares computed execution and reuses the extraction output/checker. `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/generation/prompt_sets/map_recipe.yaml:1-9` composes mapping with acceptance. Section 0 provides only an agent producer at `v2/docs/workflow-design-proposal.md:135-140`; its retired/deferred lists at `:160-165` and `:191-196` do not name mapping as a cut or follow-up.
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** Allow the extraction producer slot to bind a deterministic mapping tool with the same ABox/evidence/check/review contract; do not create a second pipeline.
     - Explicitly defer mapping and retain its recipe/contract as a named capability to restore, with Johannes approving that scope reduction.

9. **D-A9**
   - **What:** Annotation and extraction no longer explicitly receive the historian's research intent.
   - **Evidence:** `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/generation/prompt_sets/annotation_recipe.yaml:60-64` includes `{intent}`. Its extraction recipe includes research intent at `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/generation/prompt_sets/extraction_recipe.yaml:38-45`. Original OPA gives historian directives highest domain priority at `legacy/pipelines/OPA/src/opa/create_prompt.py:874-887` and `:1550-1564`. Section 0 retains intent for modelling (`v2/docs/workflow-design-proposal.md:109-116`) but omits it from annotation's enumerated inputs at `:96` and extraction's context at `:136-138`. Later `:369` requires Intent only for build-out and CQ authoring; `:547` mentions instructions without saying that the Run's research intent is carried through. An implementation that forwards it anyway is **not confirmed**.
   - **Severity:** **gap**.
   - **Options:**
     - **Recommendation:** Declare visible, editable research-intent/directive inputs for annotation and extraction and propagate them through revisions; keep source text and retrieved examples as evidence rather than instructions.
     - Explicitly limit these producers to a fixed task and record that historian intent affects only modelling/CQs, with Johannes approving the restriction.

10. **D-A10**
    - **What:** Generated ontology terms no longer have a stated contract for the trigger forms that feed the guideline.
    - **Evidence:** `legacy/pipelines/OPA/src/opa/create_prompt.py:1184-1198` specifies labels, definitions, examples and `:stringInRG` for concrete source forms/abbreviations; `:1352-1353` carries these into term suggestions. The guideline consumes both namespace variants of `stringInRG` and `stringInRGX` at `legacy/deps/Ontology-Development-guidelines/src/rg_ontology_processor/generate_annotation_guidelines.py:17-25` and `:273-287`; `:529-538` deliberately creates no highlighted examples from subclass fallback when a label has no own trigger. Section 0's producer contract at `v2/docs/workflow-design-proposal.md:116-118` and renderer/coverage at `:150-158` do not state these requirements. Later `:578-585` names term properties and trigger edits but does not define which forms a newly modelled term must supply or preserve.
    - **Severity:** **gap**.
    - **Options:**
      - **Recommendation:** Retain explicit term metadata for raw trigger forms, examples and definitions, including the no-inherited-trigger fallback rule; keep trigger coverage advisory as the design deliberately chose.
      - Adopt a new trigger vocabulary and renderer rule explicitly, with a lossless mapping from the existing properties and an explanation of changed examples.

11. **D-A11**
    - **What:** The canonical reviews do not require the requested source-linked regest view for inspecting the ABox before merge.
    - **Evidence:** v1 exposes an editable ABox inside merge review at `legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/OntologyReviewPanel.tsx:273-337`. WI-9.5 asks “how can the ABox review be done based on the design proposed by Daniels Regest viewer before merging anything” (`v2/docs/workflow-intent.md:301`, source `docs/sources/johannes-intent-2026-10-27-frontend.md:1435`) and says ontology links should “open the ontology besides it” (`v2/docs/workflow-intent.md:300`, source `docs/sources/johannes-intent-2026-10-27-frontend.md:1057`). Section 0 specifies term decisions at `v2/docs/workflow-design-proposal.md:126` and generic unit/vita reviews at `:140-143`. Later `:508` keeps ABox inspection and `:549` keeps raw passages, so ABox review itself is retained; the requested regest-oriented view with adjacent ontology navigation is still unspecified. Its absence from the running app is **not confirmed**.
    - **Severity:** **gap**.
    - **Options:**
      - **Recommendation:** Make the existing review placement explicitly show raw passages, ABox assertions and their anchors, with ontology terms opening beside them, for modelling examples and extracted vitae alike.
      - Name a simpler temporary ABox review view and obtain agreement that the requested regest view follows; keep pre-merge instance inspection mandatory.

12. **D-A12**
    - **What:** The extraction contract omits v1's explicit check separating permitted source evidence from forbidden interpretation.
    - **Evidence:** `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/generation/prompt_sets/extraction_recipe.yaml:18-35` requires source-supported assertions and preserves uncertainty. `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/steps/kinds/extract.py:90-114` separately checks evidence and rejects assertions marked as interpretation when the frozen policy forbids it. Section 0 requires ABox-only output and evidence anchors at `v2/docs/workflow-design-proposal.md:138-147`, but its reused check list at `:120-125` does not name an interpretation policy. Later `:630` validates anchors, which does not by itself establish that a quoted passage explicitly supports the asserted relation. WI-9.4 says “The interpretative part should be split and is later on defined through rules and axioms and reasoning layers on top of the extracted data model” (`v2/docs/workflow-intent.md:294`, source `docs/sources/johannes-intent-2026-10-20.md:560`).
    - **Severity:** **gap**.
    - **Options:**
      - **Recommendation:** Pin an explicit-evidence-only extraction policy, distinguish explicit/interpretive/unresolved claims in the typed output and enforce the policy before acceptance.
      - Define a separate later interpretation Workflow; preserve uncertainty in extraction and prohibit silently promoting inferred claims to extracted facts.

## Coverage and exclusions

- **S1–S4:** Corpus preparation, raw/derived text separation and the persistent shared corpus index are retained. Header conditioning is D-A6. The source importer’s storage details are not Workflow redesign requirements by themselves.
- **S5–S7:** Counts 5/3, self-exclusion, raw examples and versioned review/save are retained. The accepted-only filter is a refactor/v2 improvement, not an original NER guarantee. Version policy, ranking and overlaps are D-A1/D-A4/D-A5.
- **Validation/correction rounds:** Original NER performs an initial attempt, one validation-feedback correction and then fails (`legacy/pipelines/NER/src/ner/scripts/llm_and_validation.py:199-245`; `legacy/pipelines/NER/src/ner/scripts/ner_pipeline.py:73-96`). The refactor's common loop records and bounds feedback (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/generation/execution.py:521-542`). Section 0 shows only check/person-review edges, but compatible later text explicitly retains bounded in-turn correction (`v2/docs/workflow-design-proposal.md:436`). Therefore automatic correction is **not confirmed lost** and is not another finding. Its exact default correction budget is not specified there.
- **S8–S10, plan then Turtle:** The original coder uses the supplied Stage-1 plan and the same assistant session (`legacy/pipelines/OPA/src/opa/nlp_ont_pipeline.py:1173-1209`). Moving planning off the mandatory main line is an explicit design choice (`v2/docs/workflow-design-proposal.md:129`, `:165`), so it is not counted as a silent cut. Later `:434` retains existing-session continuation with a recorded API reconstruction fallback. Exact native-session identity between an optional plan and initial Turtle generation is **not confirmed**; the design should not claim that as demonstrated parity.
- **S10, edits and ABox remapping:** Not counted as lost. Later compatible safeguards explicitly recheck edits and remapped IRIs (`v2/docs/workflow-design-proposal.md:397`, `:510`, `:644`). They preserve the intent evidenced by `legacy/dmw/datamodel-workflow/src/datamodel_workflow/ontology_merge_review.py:324-332` and exact-result acceptance in `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/steps/kinds/accept.py:25-44`.
- **Modular ontologies/namespaces:** Branch content was read, not inferred only from the inventory: `legacy/dmw/datamodel-workflow/docs/multi-file-ontology-versioning-plan.md:13-20` at `origin/feature/label-versioning` (`5d5c30e60`), and the module-set publisher at `origin/feature/core-ontology` cited in D-A3. Multiple module patches, a pinned closure and project namespaces survive in compatible later contracts (`v2/docs/workflow-design-proposal.md:344`, `:351`, `:508`); decision 2A chooses one separate project pattern module (`:245`, `:748`). Section 0's “RG's namespace” (`:116`) must be read consistently with those module namespaces, not as permission to overwrite imported vocabularies. A contrary single-module implementation is **not confirmed**. Atomic release/guideline coupling is the concrete omission raised in D-A3.
- **S11:** Frozen ABox-only extraction and shared checks survive; the computed mapping producer is D-A8. Multi-vita calls, grouped cache savings and production throughput are not established historical facts and were not inferred from the old per-regest batch runner.
- **Named cuts excluded:** INCEpTION, STRICT/SUGGEST modes, historical accounts/threads/annotations and main-line optional agents. Raw-only trigger coverage and dropping automatic ontology trigger deletion are also explicitly named changes in the design (`v2/docs/workflow-design-proposal.md:332`, `:563`, `:687`), so they are not findings. Removing all labels not present in the entry was never a valid description of NER's guideline filter.
- **Shared refactor engine:** Recipes, installed step kinds, context, codecs, feedback, checking and acceptance already shared one engine; no second runtime is recommended. Mapping should bind that same producer/output/check boundary. The default legacy extraction recipe did not activate example retrieval; v2's explicit retrieval is an upgrade.

## Branch and verification record

All branch groups listed in `v2/docs/carry-over/v1-branches.md` were inspected through read-only `git log`, `git show` or `git ls-tree`; no checkout or fetch was used. Focused content reads covered the core/module publisher, label-versioning plan, merge-review viewer and prompt-library recipes. The prompt-library branch retains the historian/evidence distinction and uncertainty policy (`core_ner_opa_review_20260925.yaml:63-68`, `:97-110`, and `cq_consolidation_review_20260928.yaml:45-59` under that branch's `prompts/personal/` recipe directory); no personal content is reproduced here. The other branch groups concern search, credentials, deployment/bootstrap, provenance or execution diagnostics, or are documented superseded copies. No additional knowledge-work discrepancy was established from their commit evidence; that is not an implementation audit of every file on every branch.

Evidence commands: numbered UTF-8 `Get-Content` reads, focused `rg -n`, `git log`, `git show`, `git ls-tree`, `git rev-parse HEAD` and `Get-FileHash`. Successful output chunks include `008b49`, `ba2617`, `5aed48`, `39f861` (exit 0). Two guessed branch paths did not exist; tree/log listings identified the actual paths before the corrected reads (`008b49`, `219516`, `39f861`). The missing assigned output file was checked before creation (`1378c7`, exit 0). These were discovery-path issues, not application failures. No application or test behaviour was executed.

Observed source heads: NER `f465114b0d61844ee8d68372d2a1f5e12c58c563`; OPA `6455aeda2cf1b3680ee261d261153c70e9481827`; Embedding `bd7b237879b55507b2f5c68a9672ad46997461c8`; Ontology-Development-guidelines `f81074ae75815e36cf5f51fe2431e7eb994f7cad`; datamodel-workflow `847dbd441a6069c07f92094bbb9c0ef95d6d9f77`; refactor `d5a84cc5ac2ceb96858fac75cc98f66301ec04e0`. The original app checkout had a pre-existing tracked edit to `docs/design/README.md`; it was not changed. The refactor's tracked status was empty. Other source-tree cleanliness was not asserted.

Input SHA-256 at read time: proposal `39190BDF279590CBDDF04240913967CCBF788E5214CD0786964889B82539C901`; intent `C1815D751C22D45B6C0737017007F48F3C5E8AB8EDA8B47339CCE4405AFC29E3`; trace `B265A676062825BDEF2340A30D021BEC01AB20E6D73A71516CBB23BA81AAF069`; branch inventory `927D29B684A8491FCF714DEF6B62DC7B4EB941C5666380D2C8A0020F15C42AF0` (chunk `39f861`, exit 0). The shared v2 head observed during the reads was `98b798d27c22dbae22103a6603a87b89686d3db0`; this report concerns the read document bytes, not a claim that its checkout was clean.

Report validation: the read-only citation checker examined 53 full path/line references, resolving the one branch-only file through `git show`; zero missing or out-of-range references (chunk `46c791`, exit 0). The first check had treated that historical branch path as a checkout file; the branch-aware check corrected the validation method without changing the evidence. The ID/severity scan found D-A1 through D-A12, two blockers and ten gaps (chunk `5a74d3`, exit 0). The proposal hash was unchanged at that final read. These checks establish citation bounds and counts, not the truth of a runtime behaviour.

Cost/level check: one helper, local read-only text and Git-object inspection, no delegated children, provider calls, builds or fleet jobs. No runtime cost estimate or performance claim was made. Remaining decisions belong to the orchestrator/Johannes; this helper changed no design or shared memory.

**Counts: 2 blocker; 10 gap; 0 minor.**
