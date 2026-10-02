# Manual test guide: real models (Phase 5)

**For Johannes.** This is the first test with real models. Software tests use a scripted
provider only, so they say nothing about quality. Fill in the results template at the end
and send it back; fixes start from it.

## 1. Before you start

1. **Push the branch** `refactor/datamodel-workflow`. The recipes must be readable at an
   exact Git commit.
2. **Point the local configuration at the new recipes.** In `.local/wp2/project.yaml`, the
   three `prompt_source` entries still name the old prompt sets (`rg_annotation_v1.yaml`,
   `rg_modelling_v1.yaml`, `extraction_v1.yaml`), which the new pipeline rejects. Set
   `ref_name` to the pushed commit and `path` to:

   | Entry | Path |
   |---|---|
   | `workflow.prompt_source` | `src/datamodel_workflow/generation/prompt_sets/annotation_recipe.yaml` |
   | `workflow.modelling.prompt_source` | `src/datamodel_workflow/generation/prompt_sets/ner_opa_recipe.yaml` |
   | `workflow.extraction.prompt_source` | `src/datamodel_workflow/generation/prompt_sets/extraction_recipe.yaml` |

   A run uses the configured recipe whose `id` matches its thread, so all three can stay
   configured at once. Use `cq_shacl_recipe.yaml` in place of `ner_opa_recipe.yaml` to test
   CQ & SHACL.
3. **Choose a connection.** Add your own API key under Profile → Connections, or pair
   DMW Connect for a local CLI model. Runs record which connection they used, never the
   key.
4. **Optional: examples.** Accepted examples need an example index
   (`scripts/build_example_index.py`). Without one, runs report `missing_index` and still
   work.
5. **Start the stack:** `python scripts/local_wp2.py start` starts the backend (port 8012),
   the worker and the frontend (port 3012). Use `status` to check and `stop` to finish.

## 2. The test set

Select 10 current RG records for this test and record the exact source revision for each. The proposed 10/10 split in `tests/fixtures/evaluation/manifest.json` does not select the records for this evaluation. Held-out selection and domain-quality expectations remain pending; keep the held-out set untouched until Johannes defines it for WP11.

## 3. Runs

Use the same connection and model for all runs and note them in the template.

| # | What | How |
|---|---|---|
| A | Annotation only | Threads → new thread → one record → generate. Review the draft, then accept or request changes. |
| B | NER & OPA, full context | Threads → Data model cohort with the 10 records, knowledge mode **full** → preview → start. Each record becomes its own run and pauses at `review`. |
| C | NER & OPA, ranked context | As B, knowledge mode **ranked**. |
| D | Correction | On one record from B, request changes with a reason and run again. The new draft must keep the earlier one visible. |

For each run in B and C, check:
- labels come from the guidelines and values are exact quotes from the source
- the plan accounts for every annotation, used or omitted with a reason
- the model's checks (syntax, vocabulary, SHACL, CQs) are shown, and nothing is accepted
  automatically
- accepting writes one accepted result. Accepting again with the same operation does not
  create a second one.

**Tokens and cost:** open the batch usage (`GET /api/thread-batches/{batch_id}/usage`) or
a thread's usage (`GET /api/threads/{thread_id}/usage`). Unknown cost must show as unknown,
never as 0.

## 4. Results template

Copy this table once per run set (B, C) and fill one row per record.

| Record | Source revision | Thread/run ID | Model | Context | Calls | Input tokens | Output tokens | Cost (or unknown) | Valid checks? | Grade | Notes |
|---|---|---|---|---|---|---|---|---|---|---|---|
| | | | | full / ranked | | | | | yes / no | accept as is / minor edits / major edits / unacceptable | |

**Overall:**
- Full vs ranked: which gave better models for the same records? Was ranked worth the
  saved tokens?
- Annotation (A): labels and spans correct? Anything missing compared with the old NER?
- Correction (D): did the change request lead to a better draft?
- Anything that blocked you, with the thread ID.
