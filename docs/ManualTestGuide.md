# Manual test guide: real models (Phase 5)

**For Johannes.** This guide covers real-model quality evaluation. One authorized GTA KISSKI
live check has already run; broader evaluation and the results template below remain yours.

## 1. Before you start

1. **Use the pushed branch** `refactor/datamodel-workflow`; check with `git branch --show-current`.
   The branch is already pushed. Recipes must be readable at an exact Git commit.
2. **Verify the local configuration uses the new recipes.** In `.local/wp2/project.yaml`,
   check that each `prompt_source` is pinned to the pushed commit and uses these paths:

   | Entry | Path |
   |---|---|
   | `workflow.prompt_source` | `src/datamodel_workflow/generation/prompt_sets/annotation_recipe.yaml` |
   | `workflow.modelling.prompt_source` | `src/datamodel_workflow/generation/prompt_sets/ner_opa_recipe.yaml` |
   | `workflow.extraction.prompt_source` | `src/datamodel_workflow/generation/prompt_sets/extraction_recipe.yaml` |

   A run uses the configured recipe whose `id` matches its thread, so all three can stay
   configured at once. The current file already has these paths; do not redo valid settings.
   Use `cq_shacl_recipe.yaml` in place of `ner_opa_recipe.yaml` to test CQ & SHACL.
3. **Choose a connection.** Add your own API key under Profile → Connections, or pair
   DMW Connect for a local CLI model. Runs record which connection they used, never the
   key.
4. **Optional: examples.** Accepted examples need an example index
   (`scripts/build_example_index.py`). Without one, runs report `missing_index` and still
   work.
5. **Optional fictional UI smoke check:** `.venv_test/Scripts/python.exe scripts/local_demo.py start`
   starts scripted fictional states at `http://127.0.0.1:3013`; log in as `demo` /
   `fictional-demo-password` and inspect the paused, accepted, rejected and mixed-batch states.
   This makes no model calls and does not test quality. For real-model evaluation, use the
   separate WP2 stack below; the demo is not the evaluation environment.
6. **Start WP2 for the real-model evaluation:** `python scripts/local_wp2.py start` starts the backend (port 8012),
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

## 4. Compare saved runs offline

After B and C, download each recording from the logged-in local frontend. In the
browser's developer console, replace the two IDs and run:

```javascript
const response = await fetch('/api/runs/<thread_id>/recording?run_id=<run_id>', {
  headers: { Accept: 'application/json' }, credentials: 'include'
});
if (!response.ok) throw new Error(`Recording unavailable: ${response.status}`);
const link = document.createElement('a');
link.href = URL.createObjectURL(await response.blob());
link.download = 'recording.json'; link.click(); URL.revokeObjectURL(link.href);
```

Put B recordings in a `baseline` folder and C recordings in a `variant` folder,
one attempt per exact document revision. From the repository, run:

```powershell
.venv_test/Scripts/python.exe scripts/compare_recorded_runs.py baseline variant
```

The report pairs exact document identities and lists recorded calls, tokens,
checks and decisions. Changed source revisions remain unpaired. Missing usage
stays unknown; figures cover saved checkpoints, not billing or a provider quota.
The script makes no model calls. Fill in the quality grades yourself below.

## 5. Results template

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
