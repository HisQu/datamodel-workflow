# NER and OPA starter: source provenance and capability boundary

This records the source of the selectable **NER & OPA** starter. It is an adapted workflow on DMW's shared, reviewed thread engine, not an executable copy of the old NER or OPA engines. **CQ & SHACL** is the modern modelling starter: it begins with the user's intent, proposes questions, then proposes a model, shapes and queries for the same checker and human review. Starter availability and end-to-end acceptance must be verified against the implementation; this note alone does not mark either complete.

## Exact legacy source and last-change dates

DMW's dependency pins in `pyproject.toml` are NER `ea049def872c2566c45dff5d214d29ee60fe04b0` and OPA `2e3e8625593ad25896806247d88a08692cb0040e`. The sibling `NER-refactor` and `OPA-refactor` checkouts resolve to those commits; the separate `NER` and `OPA` checkout heads differ. Git `log -1 --format=%cI -- <path>` at the pinned trees gives these **source-file last changes**, not a claimed release date or the time the new starter was created:

| Pinned file | Last Git change | Commit |
| --- | --- | --- |
| `NER-refactor/src/ner/scripts/prompt_creation.py` | 2026-06-29 11:01:24 +02:00 | `ce26aa4` |
| `NER-refactor/src/ner/scripts/ner_pipeline.py` | 2026-09-23 12:47:26 +02:00 | `a07b79d` |
| `OPA-refactor/src/opa/create_prompt.py` | 2026-09-23 12:47:26 +02:00 | `c2b0268` |
| `OPA-refactor/src/opa/nlp_ont_pipeline.py` | 2026-09-23 12:47:26 +02:00 | `c2b0268` |

The OPA prompt file changed in the provider-propagation commit. A UI date should state which pinned source or assembled starter revision it describes, rather than showing today's date as a supposed legacy last change.

## Behavior to carry forward

NER's `process_single_regest` selects annotation examples from a FAISS search over annotated candidates, filters the annotation guidelines for the document, and prompts over the exact header and subentries. `create_prompt_with_context_and_guidelines` requires `#### Label:` names verbatim, source-exact values, left-to-right ordering and complete section output. `llm_and_validation.py` parses and validates the response and allows one feedback retry; that retry accepts a full response or numbered corrections. NER then writes a generated annotation version. The new thread path uses pinned current sources and **accepted-only** examples, validates spans and labels, and requires review before accepted-result storage. This stronger provenance intentionally changes the old example pool and persistence contract.

OPA's `ontology_pipeline_1` makes a German Markdown designer plan from historian instructions, raw regest text, optional annotations, up to three ontologized examples, and either LightRAG ontology retrieval or full ontology context. Its prompt assembly budgets context and exposes `use_only_existing_ontology_terms` (STRICT versus SUGGEST) and an interpretation allowance. `ontology_pipeline_2` gives that plan to a Turtle coder in the same Assistant conversation. `regenerate_ontology_pipeline` uses historian corrections and prior explanation/TBox/ABox for another proposal. See the pinned `nlp_ont_pipeline.py` and `create_prompt.py`; `generation_methods.py` connects these calls to saved discussion and regeneration.

The shared engine can compose an annotation stage into a plan stage and a model stage using typed outputs. The NER & OPA starter should bind the plan's `annotations` port to the annotation stage and the model's `plan` port to the plan stage; selected context, source revisions, examples, guidelines, permissions and provider budgets remain frozen request inputs. DMW's plan is a JSON `PlanProposal` of summary, proposed questions and unresolved points, and its model is a JSON `ModelProposal` with TBox, ABox, SHACL, SPARQL queries and exact evidence references. Shared checking and draft review replace the old free-form Markdown/TTL response, implicit Assistant-thread context and direct legacy Mongo writes. User corrections create reviewable later attempts. The new CQ & SHACL starter can use the same plan/model contracts without an annotation stage.

## Remaining parity and acceptance

- A selectable existing-schema policy now narrows a prepared modelling run to classes, properties and datatypes declared in its pinned base closure. The candidate builder rejects new declarations, while the shared checker still rejects undeclared schema references and permits source-grounded new ABox individuals. The default remains owned-term extension. This is an adapted enforceable policy, not a claim that every old OPA STRICT prompt convention or output format was copied.
- OPA explicitly asks for a coverage checklist for every supplied annotation. The common plan prompt currently asks for intent-derived questions but does not require an annotation-by-annotation account. A small shared prompt instruction can require explanation of used and omitted validated annotations when an annotation artifact is supplied, without adding a second engine or weakening source-evidence checks. This instruction needs a matching test of rendered prompts and output review; it is not yet an enforced coverage contract.
- The exact older NER numbered-delta feedback format and OPA conversational context need not be recreated as user-facing contracts. Verify the shared validator's bounded feedback, exact prepared-message replay, chosen context/examples, source permissions, CQ/SHACL reports, and human review with actual starter runs. Legacy prompt text, semantic policy and modern output differences should remain visible in rendered preview.
- Neither a prompt recipe nor synthetic tests establish historical annotation/modelling quality. The WP1 gold set, WP7 cutoff review and WP11 held-out comparison remain the evidence for that claim.
