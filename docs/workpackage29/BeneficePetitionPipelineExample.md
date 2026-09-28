# Example pipeline: a benefice petition exposes a model gap

This is a **hypothetical design exercise**, not a historical claim, executed run, or approved ontology change. Reuse [HYP-001 and its fictional passages](../workpackage4/RegestWalkthrough.md) rather than inventing another regest. The starting Core is the six-module `Ontology-Development` commit `0147610afa1aa88aba2f2d1293f38295a796650a`; the five explicitly [selected Core annotation classes](CoreAnnotationLabelsCandidate.md) are a local proof of concept, not a rule to turn every ontology class into a text label.

For a manual trial, after importing HYP-001 as a clearly fictional source and consolidating the questions, a reviewer can adapt this **illustrative selected intent message**; its wording grants no approval:

> Using the linked HYP-001 passages, ask who petitions for which benefice, what vacancy reason the source explicitly reports, and whether it establishes a grant or actual possession. Keep every proposed answer tied to its exact passage and distinguish reported claims from historical fact. Reuse the pinned FCO/Core terms first. If a question cannot be answered, distinguish a missing concept from a missing mention, mapping or rule; list candidate new terms separately from the explicitly authored annotation-label list. Do not infer a grant, possession or a new NER label. Show unresolved choices for review.

| Order | Work and evidence to retain | Current boundary |
| --- | --- | --- |
| 1. Consolidate questions with the domain team | Before generation, compare the source catalogue questions 3.08, 3.01, S04 and S06 and the proposed no-possession question in HYP-001. Put the resulting keep/reword/defer decisions, meaning, scope, origin IDs/UUIDs where known, reviewer, unresolved disagreements and optional discussion references in the **selected saved intent message**; preserve earlier discussion separately. Do not treat similar wording as identical or a Zoom discussion as a decision record. | **Manual checkpoint now.** The owner-scoped thread retains its own messages and revisions, not a team approval record. There is no executable CQ-consolidation stage or dedicated approval node. Daniel Motz's CQ-Manager may help a collaboration round after its export/API and identity behavior are checked; do not rebuild its board in DMW. |
| 2. Pin source and annotation policy | Link an authorized exact document revision for an actual trial. HYP-001 passages A/B only illustrate how petition, benefice, reported vacancy and previous holder need source links; they are not live corpus evidence. If annotation is used, the selected label list is the sole label policy. `Person`, `Place` and `Benefice` may describe explicit spans; the fictional church name needs a separate institution-versus-building judgment. `Marriage` is unused. | **Supported source binding/annotation execution, subject to configured inputs.** The Core label PoC permits local technical testing; historians have not approved its semantics. A new ontology concept never automatically becomes an annotation label. |
| 3. Assess the gap before proposing a class | Compare each consolidated CQ with the pinned FCO/Core closure and the exact passages. `Person`, `Benefice`, source/claim patterns and `ProvisionEvent` already exist. A petition is a request, not a grant or possession. Decide whether the requested answer needs an existing concept, an explicit mention/evidence mapping, a shape/query rule, or a genuinely missing concept/property. Record alternatives and the reason; absence of a positive answer in HYP-001 is not proof of an event's historical absence. | **Human analysis assisted by the current plan/model proposal.** No automatic missing-class detector or approved petition ontology term exists in this example. |
| 4. Propose and review the design | Select the installed **CQ & SHACL** starter (`rg_cq_shacl_v1`) and edit its saved `PromptSet` v2 messages as needed. Preview the exact prepared sources, Core, prompt and context hash; then run its plan → TBox → ABox → SHACL → model-completion stages. Inspect proposed CQs, terms, assertions, shapes and source evidence separately. The shared checker reports technical findings; a reviewer corrects or reviews the draft, and a recipe may pause for explicit human stage review. Candidate ontology publication remains its separate reviewed gate. | **Executable decomposed starter and draft review now.** CQ-only generation, independent artifact starters, deterministic verification and a durable human pause have bounded software proof, but this fictional petition has not been run or approved. No automatic gap-classifier or historian-approved petition term follows. |
| 5. Review labels and test consequences | Separately decide whether any text span needs a change to the explicitly authored label list or guidelines. A petition modelling term may need no new NER label at all. Review a candidate source/shape/CQ bundle, then test held-out cases: petition without grant or possession, explicitly recorded grant, missing source link, and unsupported possession. Keep expected empty answers distinct from missing expectations. | **Manual label and historical review; existing deterministic checker for supported artifacts.** Promotion of CQs, guideline changes, release and held-out evaluation require their own reviewed revisions. Do not tune against the held-out cases or silently weaken a CQ or rule to make a check pass. |

For an actionable trial today, the historian places the manually consolidated CQ decisions in the selected saved intent message, selects an authorized imported document, and uses the real `rg_cq_shacl_v1` starter. Earlier discussion and optional external references remain traceable but are not implicitly supplied to the model. The thread's preview, attempt, stage checkpoint, draft, correction and review identities preserve what the model actually saw and what its owner decided; they do not prove team consensus or external discussion content. A configured `review_after` pause records an owner decision on a completed stage; terminal `model_review` remains a separate draft decision. A future shared decision reference should tie rationale, reviewer, result, supersession and optional CQ-Manager/issue discussion snapshot to the exact artifact revision. Do not automatically post private thread material to an issue. Before any CQ-Manager sync, inspect its API/export and manually map external UUIDs and an export hash as **unreviewed origins**; only explicit review can promote them into the pinned Git CQ catalogue, the executable release source.

## CQ-Manager reuse: inspected source and integration boundary

Source review on 2026-09-25 inspected backend `main` at
[`046b1c7`](https://github.com/HisQu/CQ-Manager-Backend/tree/046b1c73dc7bfd819481d88fb23bbdbf9d96a662)
and frontend `main` at
[`c5a3732`](https://github.com/HisQu/CQ-Manager-Frontend/tree/c5a37324e44747e91e12e1a0b5c2c8827300ca20).
This is a code review, not a deployed-service test or confirmation that these are
the versions Daniel intends to supply. Neither upstream repository was changed.

Reuse the existing consolidation workspace. It already links several source
questions to a resulting question and records the engineer. Question detail
includes UUID, version number, author/editor, comments, ratings, references,
example answer and optional SPARQL. The Vue frontend should remain independently
owned; copying it into DMW's React frontend would create a second implementation.
Relevant owners are the backend
[consolidation API](https://github.com/HisQu/CQ-Manager-Backend/blob/046b1c73dc7bfd819481d88fb23bbdbf9d96a662/src/app/domain/consolidations/controllers.py),
[question DTOs](https://github.com/HisQu/CQ-Manager-Backend/blob/046b1c73dc7bfd819481d88fb23bbdbf9d96a662/src/app/domain/questions/dtos.py)
and frontend
[consolidation view](https://github.com/HisQu/CQ-Manager-Frontend/blob/c5a37324e44747e91e12e1a0b5c2c8827300ca20/src/views/ConsolidationDetailView.vue).

The [current export dialog](https://github.com/HisQu/CQ-Manager-Frontend/blob/c5a37324e44747e91e12e1a0b5c2c8827300ca20/src/components/ExportCqModal.vue)
writes selectable Markdown/CSV fields. IDs are optional; revision, SPARQL,
discussion history and consolidation links are not export fields. This is a
reading exchange, not a complete provenance bundle. Prefer a deliberately
captured JSON/API snapshot of selected question details and their consolidation
over trying to reconstruct that information from Markdown.

The first adapter should preserve the source instance, project/group, question
and consolidation UUIDs, current question version, source-to-result links,
selected discussion evidence and attribution, plus exact captured bytes/hash.
An explicit DMW review selects the wording, scope and mapping to an owned module;
existing `validation/catalogue.py` remains the executable catalogue codec.
Natural-language example answers stay proposals until translated into reviewed
expected outcomes. Missing queries or expectations remain unassessed. Re-imports
create explicit new revisions; no silent synchronization or second CQ registry.

Two source-level gaps must be resolved for the integration:

- [Question history](https://github.com/HisQu/CQ-Manager-Backend/blob/046b1c73dc7bfd819481d88fb23bbdbf9d96a662/src/app/domain/versions/models.py)
  retains old wording, version number and editor, but not the old query,
  references or example answer. Consolidations refer to mutable question rows,
  not frozen source versions; comments are attached to the question rather than
  an exact question revision. The adapter must capture current content and state
  this limit, not invent missing historical provenance. A rating or consolidation
  record is not a version-bound team approval.
- The inspected question/consolidation controllers have no project-membership
  guards, while their permission middleware only adds response headers.
  Consolidation creation also selects source questions by ID without constraining
  them to the target project. Before shared live integration, verify and fix these
  boundaries upstream with cross-project tests. DMW must independently authorize
  its import destination and must not forward private threads or provider credentials.

Acceptance for the adapter: a captured consolidation retains every selected source
ID and its result; later remote edits do not change a prepared run; missing lineage
is visible; replaying an identical capture does not duplicate questions; a foreign
project cannot read or contribute questions; an imported rating/example never
becomes approval or a passing regression automatically. Until that adapter exists,
the manual selected-intent checkpoint above remains the working path.
