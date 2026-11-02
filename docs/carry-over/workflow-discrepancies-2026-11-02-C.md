# Task C — discrepancies against Johannes's words

Scope: the five supplied sweeps, `v2/docs/workflow-intent.md` (WI), and section 0 of `v2/docs/workflow-design-proposal.md` (Design), lines 9–208. Paths below are relative to DMW unless a sweep filename is given; sweep filenames refer to this report's directory. Quotes retain their supplied anchors. These are document-contract findings, not claims that the running app lacks the feature. Implementation and runtime behaviour: not confirmed; tests not run. The 19:46 corpus-index correction supersedes the four-step per-Run retrieval table. Named deliberate cuts and the five accepted recommendations are not findings.

Owner/level: the DMW design orchestrator owns reconciliation of the Workflow contracts; Johannes owns remaining domain choices. Engine, library and view requirements should remain at their respective owners. I would retain the modular design, but would not build from section 0 alone until the missing contracts are explicitly carried forward or deferred. No repository changes, builds, commits or shared-memory writes. Only this output file was created.

## Findings (ordered by severity)

1. **D-C1 — Modelling lacks the explicit source-to-statement provenance contract that extraction receives.**
   - **What:** The model proposal promises TBox and ABox but does not require the retrospective provenance annotations Johannes said cannot be separated from modelling.
   - **Evidence:** `sweep-docs.md:259–266`, anchor `v2/docs/sources/johannes-intent-2026-10-26.md:214`: “annotations were retrospective the tying to the soruce material through the Ontology” and “can't go without the actual modelling” (source spelling in the sweep is “can' go”). WI-6.2, `v2/docs/workflow-intent.md:194–197`, retains this. Design `:116` specifies patches and ABox; `:147` requires statement evidence anchors only for extraction.
   - **Severity:** gap.
   - **Options:** **Recommend:** require source anchors for the modelling ABox and test their preservation through merge; this carries WI-6.2 explicitly.
     Alternative: point to an existing shared evidence contract and make it binding for both roots.

2. **D-C2 — The check contract loses user-configured reasoning and the deductive-closure requirement.**
   - **What:** Naming today's OWL 2 RL engine and ordering the checks does not specify that SHACL and CQs consume its closure or how users select the supported profile.
   - **Evidence:** `sweep2.md:122`, T8-01, anchor `2026-10-27T23:42:42.848Z · 166a51a6`: “running the reasoning first before shacl and CQs so its done on the OWL-DL 2 deductive hull (or what ever OWL dialect and complexity set was correctly configured for those toolings, where the user can configure it)”. WI-8.2 `:263–265` keeps closure but weakens the explicit user configuration. Design `:120–125` fixes today's profile and lists order without the closure input contract.
   - **Severity:** gap.
   - **Options:** **Recommend:** state the selected profile and closure as explicit inputs to the shared checks; show unavailable profiles honestly.
     Alternative: explicitly defer user configuration while preserving closure for today's supported profile.

3. **D-C3 — Required feedback loops depend on an optional delivery.**
   - **What:** Canonical reviews require Talk with the agent, while the delivery list makes its supporting E2 feature conditional.
   - **Evidence:** `sweep-docs.md:581–586`, anchor `v2/docs/sources/johannes-intent-2026-10-27-frontend.md:1558`: “feeds back: - changes fro mthe manual review - and a prompt To the same agent thread” and “on any review step”. WI-10.4 `:320–322` retains it. Design `:91`, `:98`, `:126`, `:140` requires the loops, but `:191` says E2 “Lands if it fits”; L-A `:204` requires a working round.
   - **Severity:** gap.
   - **Options:** **Recommend:** make the minimum same-agent feedback loop a must-land dependency of the roots that require it.
     Alternative: document an existing equivalent implementation and reserve E2 for extra features.

4. **D-C4 — Empty pools are incorrectly justified as an instruction never to create starter examples.**
   - **What:** Deleting seeded history is settled, but “never a made-up gold set” does not cancel his request for newly created, auditable starter examples.
   - **Evidence:** `sweep1.md:137–138`, anchor `2026-10-20T10:08:20.531Z · 722bb3bd`: “we cannot know the gold standard from the start. So we need to let OPUS have some stater examples set up i can then audit with the historians”. WI-5.4 `:185–187` retains the request. Design `:169–173` starts empty and says “No examples are invented”, citing WI-5.4 as its justification. The accepted seed deletion is not disputed.
   - **Severity:** gap.
   - **Options:** **Recommend:** start empty, then create clearly unapproved starter proposals through fresh Runs for historian audit.
     Alternative: explicitly defer starter examples and explain that WI-5.4 remains outstanding.

5. **D-C5 — The canonical review steps omit the requested visual evidence needed to decide.**
   - **What:** Section 0 lists review actions without carrying the required snippet, merged-preview, Turtle and regest review surfaces into its acceptance checks.
   - **Evidence:** `sweep-docs.md:575–579`, anchor `v2/docs/sources/johannes-intent-2026-10-27-frontend.md:1486`: “browse both through the small selfcontained snipped or the full ontology in the split / Tab view” and “view and edit the turtle”. Also `sweep-docs.md:560`, anchor `...frontend.md:1435`: “ABox review ... based on ... Daniels Regest viewer before merging anything”. WI-10.6 `:328–330`, WI-9.5 `:296–301`, WI-6.7 `:215–216` preserve these. Design `:98`, `:126`, `:140–143` and acceptance loops `:204–206` do not bind those views or the side-by-side guideline.
   - **Severity:** gap.
   - **Options:** **Recommend:** bind these reviews to the existing view contracts and add one visual review check per affected output type.
     Alternative: explicitly defer missing surfaces and identify which reviews remain unsuitable for owner acceptance.

6. **D-C6 — The accepted example cut-off policy is missing from both contracts.**
   - **What:** Generic deprecation and incompatible-version filtering lose the accepted project setting and its exact renewal semantics.
   - **Evidence:** `sweep2.md:51–52`, T4-02, anchor `2026-10-27T18:17:45.584Z · 722bb3bd`: “yes”, accepting “renewed means last changed at a model version”, a version-label cut-off, project setting “default none”, and automatic exclusion for retired terms. WI-5.3 `:178–183` omits these details; Design `:45` and `:71` only give generic eligibility.
   - **Severity:** gap.
   - **Options:** **Recommend:** preserve all four accepted policy details in WI-5.3 and the shared eligibility contract.
     Alternative: point both documents to an existing authoritative policy containing them.

7. **D-C7 — Future inputs lose their visible producer and recursive input requirements.**
   - **What:** WI covers prefilled inputs but drops the instruction to show which earlier step will supply an absent value and recursively expose that producer's missing inputs.
   - **Evidence:** `sweep2.md:42–44`, T3-01, anchor `2026-10-27T08:42:57.176Z · 722bb3bd`: “it will be filled by a specific step” and “In case the step its depending on needs inputs we need to proxy that recursively”. WI-11.1 `:350–354` and WI-2.2 `:84–87` do not carry this. Design `:30` relies on input completeness without defining its presentation.
   - **Severity:** gap.
   - **Options:** **Recommend:** add the producer/dependency presentation to the generic input contract.
     Alternative: explicitly reference an existing engine/view specification that already requires it.

8. **D-C8 — Release and library publishing Workflows disappear from the combined intent.**
   - **What:** Following ODK standards does not carry the accepted requirement that publication itself be a reusable Workflow reachable from the relevant pages.
   - **Evidence:** `sweep-docs.md:860–864`, anchor `v2/docs/sources/johannes-intent-2026-10-26.md:596`: “we will make release a thread step” and “reachable from the datamodel page, the projects page ... workflows or thread pages”. `sweep2.md:282–283`, T12-20, anchor `2026-10-28T23:15:30.498Z · 722bb3bd`: “Agree let's do it”, accepting a library release Workflow with checks, draft PR, and one generalised publish step; software releases remain the installation delivery route. WI-8.5 `:278–279` and WI-13 `:422–446` omit these contracts. Design `:19` names gate/export but not this Workflow or access paths.
   - **Severity:** gap.
   - **Options:** **Recommend:** restore the accepted release contracts in WI and explicitly reference the publishing Workflow in Design.
     Alternative: declare publication outside tonight's roots while retaining its accepted requirement and owner.

9. **D-C9 — Skill creation and its on-request reflection policy are omitted.**
   - **What:** The combined spec describes creating steps, prompts and tools but drops skill authoring, optional distillation and LLM-specific skills.
   - **Evidence:** `sweep1.md:456–463`, anchors `2026-10-19T18:03:38.073Z` and `2026-10-19T18:37:15.149Z · 722bb3bd`: “not onyl create workflows though but also skills”, “Only on request”, “as easy to omit skills”, and “skills for certain models”. `sweep-docs.md:846–848`, anchor `v2/docs/sources/johannes-intent-2026-10-21.md:19`, asks for shipped skill-making and verification-creation skills. WI-13.4 `:436–439` omits these; Design `:37` only names a process assistant.
   - **Severity:** gap.
   - **Options:** **Recommend:** record a separate skill-authoring requirement, with optional reflection and explicit user control.
     Alternative: defer the feature explicitly; do not represent the process assistant as satisfying it.

10. **D-C10 — Memory Workflows and the later personal-only restriction are missing.**
   - **What:** Merely mentioning memories as context loses the requested creation/edit/cleanup processes and their revised privacy scope.
   - **Evidence:** `sweep1.md:508–510`, anchor `2026-10-27T00:50:52.093Z · 166a51a6`: “one type of process workflow that adds a memory ... attached to any step, any thread anywhere” and “reviewed in a memory edit process”. `sweep1.md:480–481`, anchor `2026-10-21T06:04:15.513Z · 722bb3bd`, asks for cataloguing and cleanup. `sweep2.md:305–307`, T13-03, anchor `2026-10-28T02:49:54.583Z · 722bb3bd`: “sharing memories is jsut off the table now” and “personal work only”, revising the earlier sharing decision. WI-11.6 `:373–376` omits lifecycle and scope; WI-13 has no memory process item.
   - **Severity:** gap.
   - **Options:** **Recommend:** add the personal-only lifecycle requirement and mark earlier sharing proposals superseded.
     Alternative: scope memory Workflows into a separate intent document and link it explicitly.

11. **D-C11 — Direct page editing with automatic provenance is weakened into editing through a Run.**
   - **What:** The spec loses the later distinction between direct edit/save and a separate Edit in Run action.
   - **Evidence:** `sweep3.md:95`, anchor `2026-10-29T03:28:01.808Z · 166a51a6`: “this bearbeiten should be two buttons”, direct save “creating ... the bearbeiten workflow step itself in the backgroudn for provenence”, versus “Bearbeiten im Thread”. `sweep1.md:512–514`, anchor `2026-10-27T01:17:15.304Z · 166a51a6`, also requires provenance for edits without a Thread. WI-13.4 `:436–439` only says creation/edit opens a Run; Design `:24` gives in-place versioning, not the two authoring paths.
   - **Severity:** gap.
   - **Options:** **Recommend:** carry both editing paths and their common provenance contract into WI-13.4.
     Alternative: explicitly state that the current release supplies only one path and retain the other as outstanding.

12. **D-C12 — Run lifecycle controls are omitted.**
   - **What:** WI's running section drops rename, settle/archive, timed snooze and configurable automatic settling.
   - **Evidence:** `sweep2.md:233–239`, T11-08 to T11-11: “settle (archive) threads” and snooze with wake badge (`2026-10-27T09:59:46.495Z · 166a51a6`); “rename my threads” (`23:25:01.699Z`); “configurable auto settle time” (`23:42:42.848Z`); “Working threads are not snoozeable” (`15:10:04.229Z · 722bb3bd`). WI-12 `:378–420` carries none of these.
   - **Severity:** gap.
   - **Options:** **Recommend:** add the lifecycle controls and active-Run restriction as one generic Run requirement.
     Alternative: point to a separate authoritative Run lifecycle spec, retaining these exact decisions there.

13. **D-C13 — The source graph and corpus-level reference choice are omitted.**
   - **What:** Source anchors alone do not carry the requested full-text/hierarchy source graph or the corpus-level external link.
   - **Evidence:** `sweep1.md:206–210`, anchors `2026-10-21T06:04:15.513Z` and `2026-10-21T17:27:05.946Z · 722bb3bd`: “source graph will jsut carry the full text for each Petentenvita with their hierarchical subproperties” or a published-source link; “whole corpus in one not each document linked individually”. WI-4.1 `:149–151` only covers version/ID and segmentation; WI-9.4 `:293–294` only covers entity IRIs. Design `:147` specifies evidence anchors without this source representation.
   - **Severity:** gap.
   - **Options:** **Recommend:** restore the source representation requirement and bind evidence anchors to it.
     Alternative: explicitly defer source-graph text storage while preserving the published corpus-level source link.

14. **D-C14 — Library inheritance, protection and upgrade choices are missing.**
   - **What:** Organising Workflows by origin does not preserve the accepted base-library inheritance and project extension contract.
   - **Evidence:** `sweep2.md:243`, T12-01: “DMW library a minimum shipped thing”. `:257–259`, T12-08/09, anchors `2026-10-27T23:25:01.699Z` and `23:42:42.848Z · 166a51a6`: protected base vocabulary “only for admins accessible”; inheritance “set up by default on the first setup”, marked in project overview and upgradable “by swapping that out or adding another basis”. WI-13.6 `:444–446` only distinguishes origins/use; WI-2.3 does not carry the inheritance lifecycle. Design `:24–25` supplies item derivation but not these project/base rules.
   - **Severity:** gap.
   - **Options:** **Recommend:** restore a distinct library/base inheritance requirement and reference its owner from the roots.
     Alternative: link the authoritative project/library lifecycle contract rather than duplicating it.

15. **D-C15 — Annotation validation's single owner is omitted.**
   - **What:** The spec requests robust annotation but drops the explicit requirement that frontend and correction tooling share one validation source of truth.
   - **Evidence:** `sweep-docs.md:268–274`, anchor `v2/docs/sources/johannes-intent-2026-10-26.md:243`: “one source of truth ... both by the tooling for the annotation pipelines review thing for reprompting ... and the frontend code”, owned in “python tooling code”. WI-6.4 `:204–205` only requires correction/source existence. Design `:97` says existing validators, without binding the frontend to that owner.
   - **Severity:** gap.
   - **Options:** **Recommend:** state a shared validation contract at the existing validator owner and require both consumers to use it.
     Alternative: document an existing shared implementation and make its contract the reference.

16. **D-C16 — Embedding evaluation and distribution conditions disappear.**
   - **What:** Reusing a pinned embedding package omits his request to evaluate actual retrieval results and check whether its encoder can be shipped.
   - **Evidence:** `sweep1.md:102–103`, anchor `2026-10-20T06:34:47.524Z · 722bb3bd`: “example searches running, check scoring and actual output, then audit if the results warrant expected behaviour”. `sweep4.md:55–59`, anchor `2026-10-31T11:26:25.962Z · 722bb3bd`: “As long as ... the publishers are fine with me shipping their model” and “check the eval on the embedding model test”. WI-4.3 `:160–163` omits both. Design `:65`, `:75` pins a package and leaves delivery open; `:192–196` lists later measurements without this evaluation/permission condition.
   - **Severity:** gap.
   - **Options:** **Recommend:** restore encoder evaluation and licence/distribution verification as separate owned requirements.
     Alternative: reference existing recorded evidence satisfying them; its existence was not confirmed here.

17. **D-C17 — LLM selection and cache continuity have no canonical delivery or acceptance contract.**
   - **What:** Section 0 specifies agents' data inputs but omits the user-selected LLM route and same-Run cache/context handoff.
   - **Evidence:** `sweep3.md:72–73`, anchor `2026-10-29T03:42:37.990Z · 722bb3bd`: “Per thread and then propagated through agent steps, andcontext handoff ... if thats not possible, then per step ... make sure to hit cache!” WI-11.4 `:364–368` retains it; Design `:96`, `:116`, `:138`, `:181–206` does not bind it. `sweep2.md:209`, T10-12, additionally asks for favouritable LLM choices; WI-11.4 omits favourites.
   - **Severity:** gap.
   - **Options:** **Recommend:** reference WI-11.4 in the common agent contract and check route propagation and feedback-session continuity.
     Alternative: explicitly defer cache optimisation while retaining user route selection and session identity.

18. **D-C18 — Concurrent Runs lose the accepted retirement/withdrawal distinction.**
   - **What:** WI does not preserve the rule that another merge or housekeeping must not automatically invalidate still-useful work.
   - **Evidence:** `sweep1.md:399–405`, anchors `2026-10-20T12:57:53.114Z` and `13:04:38.967Z · 722bb3bd`: “merge a result while one other job is still running ... The resutls coudl still be valid?”, “only sort for bad apples”, then “Yes pleae do that!” accepting “retire for housekeeping and withdraw for bad apples”. WI-12.9 `:417–420` covers failures, not this distinction; WI-5.3 covers examples, not in-flight Runs.
   - **Severity:** gap.
   - **Options:** **Recommend:** add separate housekeeping retirement and invalidation semantics to the generic Run/result lifecycle.
     Alternative: link an existing lifecycle contract that preserves this decision.

19. **D-C19 — Stored agent text loses its accepted language rule.**
   - **What:** The spec retains per-step instructions but omits their accepted delivery form and the language of generated stored text.
   - **Evidence:** `sweep4.md:140–143` and `:177–179`, anchor `2026-10-31T11:26:59.042Z · 722bb3bd`: “Yes do that”, accepting “a separate block in that step's turn” and “the language of whoever starts the run”. WI-11.4 `:368` records only configurable instructions; Design's agent output contracts `:88`, `:96`, `:116`, `:138` do not specify language.
   - **Severity:** minor.
   - **Options:** **Recommend:** add both accepted details to the common agent contract.
     Alternative: reference an existing localisation/agent-turn contract containing them.

20. **D-C20 — Semantic versioning and initial-version policy are absent.**
   - **What:** “Versioned” in WI drops his concrete initial 1.0.0 and incremental semantic-version decisions.
   - **Evidence:** `sweep1.md:516–517`, anchor `2026-10-27T02:02:37.931Z · 166a51a6`: “assign initial version on first project start at 1.0.0 for all things”. `sweep2.md:293–294`, T12-24, anchor `2026-10-28T01:22:49.817Z · 166a51a6`: “updates don't go major version right away ... small incremental upgrades”. WI-13.1 `:424–425` says versioned/saved only; Design `:24` promises new versions without that policy.
   - **Severity:** minor.
   - **Options:** **Recommend:** retain the semantic-version policy by reference to its versioning owner.
     Alternative: record an explicit exception if some item kinds use a different identity scheme.

21. **D-C21 — Notebook controls and input inspection lack an explicit reconciliation with automatic starts.**
   - **What:** The latest automatic-start decision is recorded, but section 0 never explains how users still inspect/edit filled inputs before execution or choose a stopping step.
   - **Evidence:** `sweep4.md:135–138`, anchor `2026-11-02T17:19:29.153Z · 166a51a6`: “reviwing them beofre the step goes so that it can be also changed”. `sweep2.md:230–231`, T11-07, anchor `2026-10-28T15:45:50.138Z · 166a51a6`: “decide where to run the workflow to” and “one step at the time like in a jupyter notebook”. WI-11.2 `:356–359` and WI-12.1 `:380–383` retain both; Design `:30` and `:208` require automatic starts without reconciling them. Decision 5A is accepted; this does not dispute it.
   - **Severity:** minor.
   - **Options:** **Recommend:** explicitly describe a user pause/inspection mode alongside automatic defaults, preserving the settled default.
     Alternative: record that 5A intentionally supersedes the older controls, if that is what Johannes meant; that supersession is not confirmed by the supplied words.

## Verification and boundary

Read-only numbered PowerShell reads and focused searches were used; source-read command chunks include `20e7b5`, `24461e`, `620243`, `759645`, `f9fb34`, `9475ab`, `3ca003` (exit 0). Large reads were sometimes output-truncated; focused reads supplied the cited passages. No external research, runtime tests or v1 code re-audit was performed. The supplied v1 trace was consulted as context; findings here concern his words and their document coverage. Missing text is confirmed only within the named WI item or section 0; absence throughout the application is not confirmed. Existing implementation may already satisfy a gap and should then be referenced rather than rebuilt. No claim that an omission alone is a deployment blocker.

Counts: **0 blockers; 18 gaps; 3 minor; 21 findings total.**
