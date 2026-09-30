# WP11 implementation and remaining gates

2026-09-24; part of the existing `refactor/datamodel-workflow` branch and draft
PR183. The modelling engine is now connected to the existing thread API, worker
and review interface. **Full WP11 acceptance remains open.** The selected Core
closure is active for local exploratory modelling. The [real-source review](RealCoreReview.md)
records the first provider run and correction, including failed checks and limits.
The [package](../Workpackage11.md) and
[methodological acceptance](../refactor_plan.md#methodological-purpose-and-acceptance)
remain authoritative.

## What runs now

`prepare_modelling` freezes the research request, up to 20 exact source revisions
and their segments, base manifest, configuration, output policy and prompt bytes.
It checks the destination module against that manifest and requires every pinned
shape artifact. A modified prepared input fails before a provider call.

`run_modelling` uses the same executor as annotation. The installed configuration
supports plan -> model, plan -> model -> refinement and optional annotation -> plan
-> model. Annotation runs separately for each selected source through the
existing annotation parser and validator. Each stage
starts a fresh provider context with explicit earlier artifacts. The plan proposes
plain-language CQs from ordinary intent; the model proposes Turtle, shapes, example
data, queries and source-span evidence. Existing reviewed CQ expectations and
regression examples remain unchanged. New expectations are absent, not generated
and silently approved.

The new `rg_modelling_v1` YAML is an explicit prompt revision of the policy in
pinned OPA `2e3e8625593ad25896806247d88a08692cb0040e`. It changes the old Markdown
plan and TBox/ABox marker format into typed JSON. It preserves historian direction,
explicit uncertainty and the interpretation toggle. With interpretation disabled,
the prompt forbids abbreviation expansion, guessed coreference/identity and
omitted entities, events or relations. It is not claimed to reproduce the old
prompt byte-for-byte or to have passed a historical quality comparison.

## One implementation per concern

| Concern | Reused authority / change |
|---|---|
| Calls, feedback and budgets | [execution.py](../../src/datamodel_workflow/generation/execution.py); annotation's former loop is removed. GTA retains transport retries, native fragments and tool emulation. |
| Proposal contracts | [modelling.py](../../src/datamodel_workflow/generation/stages/modelling.py) reuses WP2 source spans and WP10 RDF terms/parsing. |
| Owned changes | [candidate.py](../../src/datamodel_workflow/generation/candidate.py) uses `ontology_merging.PatchPlan.apply_to_copy`. The earlier namespace-only guard was removed. |
| SHACL/CQ checks | [modelling_checks.py](../../src/datamodel_workflow/generation/modelling_checks.py) composes exact candidate inputs for the existing [WP10 checker](../../src/datamodel_workflow/validation/checker.py). |
| Request tools | [request_tools.py](../../src/datamodel_workflow/generation/request_tools.py) reads the existing knowledge index and already authorized sources/examples; it creates no new store or provider adapter. |
| Conversation | [WP9a](../Workpackage9a.md) renders existing ordered thread items and preserves the source viewer and annotation editor. |

Changed files are deterministic derived artifacts; unchanged module bytes stay
identical. Only an explicitly chosen ontology file and shape file can change.
Imported subjects remain read-only even when modules share a namespace. Snippet
omission never deletes a statement; removals must be explicit. Changes to imports,
ontology declarations or version identity require the separate snapshot/release
path. A candidate report identifies the base closure plus exact candidate bytes;
it does not pretend those bytes match the unmodified released manifest.

Tool inputs cannot choose project/branch scope or fetch arbitrary references.
Results, calls, rounds and provider calls are bounded; repeated information gets
one finish instruction. A shared run budget caps total provider calls and estimated
tokens across stages. These estimates include output reservation but are not a
billing guarantee. Every response's provider-reported usage is retained, including
tool-only responses; native assistant state and tool IDs survive replay. GTA's
transport retries remain separate from these completion-call counts.

## Saved conversation and review

[Preparation](../../src/datamodel_workflow/runtime/modelling.py) freezes exact source
revisions, the verified import closure, module ownership, prompt and knowledge
configuration. Retries rebuild tools from these bytes, without fetching a newer
configuration. Stable source aliases bind to exact document revisions, so changing
the source selection order cannot attach old evidence to another record.

When a configured stage enables similar examples, an explicit
`workflow.modelling.example_task: annotation` selects already reviewed annotations
through the same accepted-only retrieval service used by annotation. One request
loads the index and eligible records once, deduplicates across selected sources,
and caps the final example set. These are annotation examples, not automatically
approved models. Frozen examples, task/reason and exact references survive retry.
No configured index or no eligible examples produces an explicit absence reason.
Source lookup supports exact prepared source IDs and the selected record IDs;
it cannot fetch arbitrary unlinked or external references. The shared [worker](../../src/datamodel_workflow/threads/worker.py)
uses the same GTA limiter and connection factory for annotation and modelling.

[Modelling commands](../../src/datamodel_workflow/threads/modelling.py) add no queue
or conversation store. Each draft audit item contains one transcript per stage,
provider usage, proposal summaries, exact checked RDF, patches and reports.
The interface displays the model's actual summary, with raw responses retained
in the audit; it does not invent an assistant acknowledgement.

A new run explicitly selects linked documents and a saved user message. A revision
selects the current draft and a later saved correction. The original request remains
identified; prior proposals are comparison material, not active instructions.
CQ additions, revisions and removals are visible. Thread search includes saved
user messages and actual model summaries, excluding internal prompts. Closed modelling threads need
an explicit Continue command before a new message. Continue itself makes no call.
Failed attempts without a draft, and drafts without a parsed plan, support a newly
saved correction. Retry retains the exact earlier prepared inputs.

Mark reviewed creates an immutable owner review receipt tied to the draft/attempt
and prepared input/prompt hashes. It does **not** publish a release, create an
annotation training example or approve generated CQ expected answers. Stale drafts,
invalid technical checks, duplicate draft reviews and cross-owner references fail.
Generation and retry recheck branch access. Existing receipts survive
continuation; an older accepted interpretation is never edited in place.

Prepared work has a shared 7 MiB preflight budget; output has an 8 MB budget. The
repository also checks the actual BSON reservation, including work and pending
items, before reaching Mongo's document limit. Limits fail explicitly instead of
cutting source context silently.

## Remaining work before full WP11 acceptance

1. Finish semantic release review of the [selected Core import/artifact contract](../workpackage4/CoreActivationDraft.md).
   Daniel's six-module baseline and `coreApplied` correction already run locally;
   no repeat ontology-selection approval is requested. A configured, pinned DOAP
   document source now clears the remaining inherited vocabulary failure in the
   local [WP4 replay](../workpackage4/README.md#linked-data-correction-and-core-review-candidate).
   The exact saved correction remains technically invalid: five evidence quotes
   omit the source's final period, and its model proposes twelve undeclared terms
   (four `fco` and eight `rgo`). These are model-content corrections for a new
   draft, not reasons to rewrite or approve the historical audit item. Provisional
   identities and the proposed owned shape destination remain explicit.
2. Run the held-out model/quality comparison with frozen model, prompt and snapshot
   revisions. The [offline comparison command](Evaluation.md) now verifies saved
   run identities, checker results and explicitly supplied paired grades; the
   reviewed held-out corpus and real grading are still pending. Contract tests
   and synthetic browser examples do not establish historical quality.
3. Review the real two-source correction scenario with Johannes as operator and
   historian. Confirm the intended CQ meaning, evidence interpretation and data
   requirements before publication or extraction.

Evidence-span checks verify exact quotes and assertion identity, not the truth of
an interpretation. Without a configured assertion coverage policy, coverage stays
**unassessed** with an explicit warning. Generated CQ expectations and shape
requirements remain unreviewed. A technically conforming result is still a proposal.

Anonymous SHACL restrictions cannot be deleted by guessing blank-node identity.
New editable shape/property nodes should use stable owned IRIs; changes to existing
anonymous constraints need an explicit mapped review path. RDF candidate building
and canonical patch serialization share a 30-second, network-disabled process
boundary. SHACL and CQ work reuse WP10's individual subprocess time limits.
Cancellation stops pending provider awaits and rejects late completion. Already
started offline checks may finish within their individual limits after cancellation;
this is not a claim of instantaneous termination of every CPU operation.

Rate limits after a response preserve available partial output, transcript and
usage. Completed modelling stages are not automatically replayed. Retrying is an
explicit user action and may consume additional provider tokens.

## Reuse and removal inventory

- One GTA connection/limiter and one stage executor serve both installed tasks.
- One preparation envelope and attempt projection supply shared queue metadata.
- The model picker is shared by annotation and modelling. Plan/model summaries
  appear once in the conversation; the review card concentrates on questions,
  changes, source evidence and expandable technical detail.
- Knowledge loading reuses the same verified parsing/index path. Storage reads
  pinned references from the attempt audit and does not import provider runtime.
- Legacy `routes/ner.py`, `routes/ontology.py` and `routes/e2e.py` still call
  `background_workers.py`. Their consumers must migrate before WP15 deletes the
  old retry/progress/placeholder paths. No action invokes both engines.

## Verification

The new offline tests cover two exact source inputs, fresh stage contexts, an
empty initial CQ catalogue contract, new owned schema proposals, imported edits,
preserved reviewed checks, source mismatch, invalid output retention, deterministic
patches, native/emulated tools, scope errors and total budgets. All use mocks and
local RDF checks. Those original tests made no provider calls. Subsequent real Core
activation and two bounded KISSKI attempts are recorded in [RealCoreReview](RealCoreReview.md);
they do not establish historical quality or replace the held-out evaluation.

Run the repository suites and strict checks as described in
[ImplementationReview](../archive/ImplementationReview-2026-09-22.md#shared-completion-gate).
The current test evidence and browser review are recorded in
[ParallelImplementation](../ParallelImplementation.md#current-slice-verification).
