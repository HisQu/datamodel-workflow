# Save and use a CQ decision

For a repeatable question-only generation/revision trial with no API charges, use
the [main local walkthrough](../archive/RefactorLocalAcceptance-2026-09-30.md#question-only-workflow).

Use the local app at `http://127.0.0.1:3012/app`. Start in one of your own modelling
threads. Choose its saved initial request to author the first questions, or a saved,
valid question or plan stage to consolidate existing ones. The overall model may
still need work. Manual authoring does not require a provider call or selected
records; question generation uses the selected source material.

1. Open **Consolidate questions**, choose **Initial saved request** to author questions,
   or choose the exact draft stage or earlier decision,
   then select the questions. Reword one question, merge several, split one into
   several, or record keep/defer/retire. Supply the resulting wording where needed
   and a short reason. Saving records your decision without starting generation.
2. Reload the thread. Expand the decision in its conversation history: compare
   the original questions and resulting collection, source-to-result links, your
   identity, time and reason. Unselected questions remain; deferred/retired wording
   stays in the source evidence even when no active questions remain. The old
   modelling draft and any previous review remain unchanged.
3. To use the result, edit the workflow's CQ or planning step so its **Proposed questions**
   input comes from **Selected CQ decision**, retaining `{input.cqs}` in its prompt.
   Validate and save the recipe through the existing workflow controls. The plan
   used by the final model must have that binding. For a question-only workflow,
   choose **Propose questions** from the starters and bind its CQ input instead.
   Other exploratory steps can stay.
4. Open the modelling run controls and explicitly choose the saved decision.
   Preview the inputs: check the question wording and inspect the decision identity
   and result hash. The decision is never selected automatically. An incompatible
   recipe or an empty active question set is rejected before a model call.
5. Run only when ready to use the selected provider. The attempt freezes those
   questions and its other inputs. A changed plan question must fail validation;
   an explicit CQ generation step may propose revisions, which remain unassessed.
   saving a later decision cannot change that attempt. An older attempt exposes
   its original selected decision in the history.

A decision saved after the current draft counts as a new instruction; no duplicate
chat message is required. A closed thread still uses **Continue** before a new run.
During a run, another decision can be saved for later selection; the current run
finishes with its original inputs. A conflicting save must ask for a refreshed
thread instead of overwriting another decision. Retrying the identical operation
must not add a second decision.

## Evidence and remaining acceptance

The regression suites cover [decision semantics and HTTP persistence](../../tests/threads/cq/test_decisions.py),
[selection, frozen history and compaction](../../tests/threads/cq/test_selection.py),
[typed generation and old input hashes](../../tests/generation/test_modelling_engine.py),
and [worker completion during concurrent notes](../../tests/threads/test_thread_worker.py).
Frontend checks cover the editor and the existing preview/run controls. These
tests use supplied responses; they do not supply historian approval.

On 2026-09-28 the running local browser saved a rewording in the existing
`thread_saved_draft_trial_20260925` engineering trial, reloaded its history and
confirmed the old draft was unchanged. It saved the personal recipe
`cq_consolidation_review_20260928` at Git commit
`cf7668385f62191cfa174f8cd84e350c98c40138`, explicitly selected the decision and
previewed its exact questions. The connected overview displayed all three nodes
and both edges. There were no browser errors or generation requests.

The saved decision is `cq_c42b60215003401cb86c6fbb3699c8af`; its result hash is
`3b0ce35f74bb2042ccf43bf58d374e782baf1fbbafed41cbdefc415f019c59e3`.
The prepared input hash is
`320a4e0aa8199ba670d2a8937e216ca25769781c948ab80aa1d7e3f940970fac`.
These local records establish software behaviour, not research findings.
The ignored `.local/cq-decision-browser-receipt.json` and corresponding screenshots
record the trial without committing local account data.

Combined verification passed **1,026 offline backend tests, 206 Mongo integration
tests and 262 frontend tests**, plus strict type checks, lint and the production
build. Two integration tests skipped because their Fuseki endpoints were not
configured; this slice does not claim a new RDF-store integration test.

## Same-thread multi-source merge

The maintained browser selected `q1` from two exact stages of one saved CQ
draft, merged them with a reason, retained the unselected base question and
reopened both `source_selection_index` links after reload. Decision
`cq_1a0be21c621e4c069c5057b215b02f84` has result hash
`524e9b52eb479868fff6df2b07ac64cd1786e612c01a9ac8c8e565bc8b68e374`.
The later plan/model attempt explicitly froze that result; the earlier CQ
attempt and draft hashes did not change. The new draft was reviewed, and a
second account could not read the private thread. The completed local receipt
`.local/research-trial/browser-cq-merge-receipt.json` records 4/4 scripted
replies and no browser errors or paid calls. Focused checks passed 51 affected
nonintegration and 45 affected integration tests. The full frontend run passed 339 tests
across 66 files and a production build before the final display-only history
refinement; afterward, 11 focused UI/locale checks and TypeScript passed. These are
software checks, not historian agreement or publication approval.

All results in this slice are proposed and unassessed. Query expectations still
require their existing explicit review and publication path. No ontology term or
annotation label is added by a CQ decision. The full [WP31](../Workpackage31.md)
still includes cross-thread/released catalogue sources,
the historian's HYP-001 exercise, deliberate shared decisions and optional
CQ-Manager capture with its provenance and access checks.
