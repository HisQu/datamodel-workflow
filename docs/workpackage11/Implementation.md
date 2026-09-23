# WP11 implementation and remaining gates

2026-09-24; part of the existing `refactor/datamodel-workflow` branch and draft
PR183. This is a tested engine slice, **not completed WP11 or activated Core**.
The [package](../Workpackage11.md) and
[methodological acceptance](../refactor_plan.md#methodological-purpose-and-acceptance)
remain authoritative.

## What runs now

`prepare_modelling` freezes the research request, up to 20 exact source revisions
and their segments, base manifest, configuration, output policy and prompt bytes.
It checks the destination module against that manifest and requires every pinned
shape artifact. A modified prepared input fails before a provider call.

`run_modelling` uses the same executor as annotation. The installed configuration
is plan → model; an additional model refinement stage is also tested. Each stage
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

## Remaining work before activating Mode A

1. Resolve the [selected Core import/artifact contract](../workpackage4/CoreActivationDraft.md).
   Daniel's six-module baseline is already selected; no repeat ontology-selection
   approval is requested. The local runtime still reports modelling unavailable.
2. Extend the existing server preparation/worker with a durable modelling draft
   representation: explicit patch triples/artifact references, reports and real
   assistant messages. Raw `PatchPlan` objects are not a Mongo payload. Authorize
   and persist the prepared run before spending tokens. Do not add another queue.
3. Connect the existing review workspace and implement explicit continuation after
   a completed thread. A correction creates a new attempt and retains earlier
   decisions, drafts and acceptance receipts. Posting a note alone never starts work.
4. Add and test the optional annotation → plan → model composition. Current tests
   prove plan → model and plan → model → refine, not the full AC8 composition.
5. Evaluate the held-out set and the two-source correction scenario with Johannes
   as operator and historian. Mock replies establish contracts, not historical quality.

Evidence-span checks verify exact quotes and assertion identity, not the truth of
an interpretation. Without a configured assertion coverage policy, coverage stays
**unassessed** with an explicit warning. Generated CQ expectations and shape
requirements remain unreviewed. A technically conforming result is still a proposal.

Anonymous SHACL restrictions cannot be deleted by guessing blank-node identity.
New editable shape/property nodes should use stable owned IRIs; changes to existing
anonymous constraints need an explicit mapped review path. Canonicalizing unusually
dense blank-node graphs may be costly within the triple bound. The optional shared
deadline bounds provider waits, not the full parser/validator/canonicalization work;
complete cancellation and run-deadline handling remain part of worker activation.

## Verification

The new offline tests cover two exact source inputs, fresh stage contexts, an
empty initial CQ catalogue contract, new owned schema proposals, imported edits,
preserved reviewed checks, source mismatch, invalid output retention, deterministic
patches, native/emulated tools, scope errors and total budgets. All use mocks and
local RDF checks; no paid provider call or real Core activation was performed.

Run the repository suites and strict checks as described in
[ImplementationReview](../ImplementationReview.md#shared-completion-gate).
The current test evidence and browser review are recorded in
[ParallelImplementation](../ParallelImplementation.md#current-slice-verification).
