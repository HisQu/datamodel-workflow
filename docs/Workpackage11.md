# Workpackage11: Modelling stages, scoped request tools and quality evaluation

## Purpose

Translate research intent and exact source evidence into reviewable modelling artifacts through reusable configured steps, scoped tools and bounded correction. Preserve the original discussion, unresolved questions and earlier attempts.

## Dependencies

[WP7](Workpackage7.md), [WP8](Workpackage8.md), [WP9](Workpackage9.md), [WP10](Workpackage10.md)

[Methodological purpose and acceptance](refactor_plan.md#methodological-purpose-and-acceptance); [6.2 Stages](refactor_plan.md#62-stages); [6.4 Output: self-contained datamodel snippets](refactor_plan.md#64-output-self-contained-datamodel-snippets); [7.5 Request tools (skill-style)](refactor_plan.md#75-request-tools-skill-style); [7.6 Evaluation](refactor_plan.md#76-evaluation); [14.2 Open](refactor_plan.md#142-open).

Code owners and verification: [generation/execution.py](../src/datamodel_workflow/generation/execution.py), [datamodel/design/proposals.py](../src/datamodel_workflow/datamodel/design/proposals.py), [datamodel/design/candidate.py](../src/datamodel_workflow/datamodel/design/candidate.py), [datamodel/design/verification.py](../src/datamodel_workflow/datamodel/design/verification.py), [steps/registry.py](../src/datamodel_workflow/steps/registry.py).

## Acceptance criteria

- **W11-AC1:** A later stage receives intended artifacts without the prior full prompt. Stored rendering is replayable and budget/tool termination is deterministic under a mock.
- **W11-AC2:** Repeated/no-new-information tools terminate; forbidden project documents cannot be fetched through references or fuzzy search.
- **W11-AC3:** A Mode A own-namespace schema addition is a proposal; changing imported schema fails; a valid new individual is not mistaken for an unknown schema term.
- **W11-AC4:** All outputs carry SHACL/CQ reports. A tool/validator failure cannot silently become acceptance.
- **W11-AC5:** On the held-out set, apply D6: no extra invented/unknown schema terms or failing expected CQs, and no worse paired review grades against the full compact baseline. Record failures and retain the safe baseline until resolved.
- **W11-AC6:** A plain-language request with no saved CQs produces traceable question/design
  proposals. A query may use a new proposed owned term. Missing expectations remain
  unassessed, while existing reviewed regressions cannot be altered silently to obtain a pass.
- **W11-AC7:** User corrections produce a new draft with visible added/revised/dropped
  questions and rationale; the original request, prior drafts and accepted contracts remain
  identifiable. Technical checks do not falsely mark the generated bundle as human-approved.
- **W11-AC8:** Two configured supported
  stage compositions run through the same executor; an invalid dependency fails
  before a provider call. Editing configuration affects a new attempt without
  changing replay of the previous run. Both installed and user-composed supported compositions must meet this rule.
- **W11-AC9:** From two source records, a plain request and a correction survive
  reload with actual replies and ordered history. A candidate assertion resolves
  to its cited passage; ambiguity remains visible, and a correction revises the
  questions/model/example bundle without overwriting the earlier interpretation.
  A missing or mismatched evidence span cannot be presented as verified provenance.

Preserve exact source quotations and distinguish ambiguity from inferred historical requirements; ask a focused clarification when materially necessary. Scoped tools cannot escape project/corpus grants or edit imported schema. Each applicable annotation must be accounted for as used or omitted with a reason in the plan (the WorkOrder Phase 2 OPA gate). Routine stages do not require separate confirmations. A follow-up creates a new immutable attempt/draft with added, revised or dropped questions and reasons; the original intent, prior artifacts and held-out evaluation set remain unchanged.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
