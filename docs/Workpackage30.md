# Workpackage30: Versioned CQ workspace and research flow view

## Purpose

Show and revise CQs at their real owner and project the same versioned recipe and run history in a Pipelines workspace. The current interface is a test harness; further interface work follows Johannes and Patrick’s design.

## Dependencies

[WP7](Workpackage7.md), [WP12](Workpackage12.md), [WP20](Workpackage20.md), [WP21](Workpackage21.md), [WP26](Workpackage26.md), [WP27](Workpackage27.md), [WP29](Workpackage29.md), [WP31](Workpackage31.md)

[overall plan](refactor_plan.md).

Code owners and verification: [frontend/src/components/CQ.tsx](../frontend/src/components/CQ.tsx), [frontend/src/components/threads/RecipeControl.tsx](../frontend/src/components/threads/RecipeControl.tsx), [routes/prompts.py](../src/datamodel_workflow/routes/prompts.py).

## Acceptance criteria

- **W30-AC1:** Automatically show selected draft/catalogue questions with exact origin, revision and observed/reviewed status; editing creates a new authorized revision, and concurrent stale edits conflict.
- **W30-AC2:** Save/load exact recipes and distinguish layout-only changes from semantic revisions. Two supported compositions retain the same executable order and typed ports; invalid bindings fail before a provider call.
- **W30-AC3:** Freeze the same effective contract for one record and a batch; source, recipe, example or grant changes cannot rewrite old attempts. Cancellation, retries and child outcome links use the shared worker rules.
- **W30-AC4:** A browser walkthrough opens Pipelines, finds a saved recipe and old run, shows input/output relationships and progress, then follows results to exact sources, rendered prompts, examples, attempts, conversation and review. Reload, history and migrated Batch links preserve selection.
- **W30-AC5:** Owner/project scope and current capability revocation hold across recipe inspection, preview, dispatch and history. Secrets are absent from saved recipes and portable exports.
- **W30-AC6:** Versioned catalogue edits retain query/expectation history and require explicit human review; no unversioned browser mutation or generated auto-approval.
- **W30-AC7:** Verify keyboard alternatives, focus, labels and narrow-screen interaction against Johannes and Patrick’s approved design. Human workflow and domain quality remain separate from software tests.

Catalogue edits create reviewed Git/source revisions with expected head, scope, author/time/reason and unchanged historical query/expectation bytes; the legacy regest CQ display is not the catalogue authority. Project the server’s typed recipe into the controlled XYFlow view; layout, zoom and collapsed groups stay outside semantic hashes. Reject invalid ports, cycles, unsupported kinds and grants before dispatch. The searchable palette derives starters, tools and materials from their existing owners, never a browser execution catalogue.

Preview exposes exact source membership/revisions, ontology/contracts, prompt/recipe, examples, connection, tools, parameters, limits and available software versions; unavailable required facts block preparation, and portable recipes contain no secrets or transferable grants. A single-document run and batch use the same recipe/executor and link to exact ordered conversation, child attempts, output and review. Preserve selection through reload/history and display old frozen recipes after edits. Do not restore automatic approval or infer document meaning from names. Delete old batch controls only after active consumers migrate. Keyboard/focus/narrow-screen behavior and full graph authoring need Johannes/Patrick’s interface design and human review.

The shared [Contracts](Contracts.md) and [WorkOrder](WorkOrder.md) apply: one implementation per concept, typed immutable revisions, explicit bounded I/O, thin transports and reused validation/execution/storage owners. Software evidence does not replace human research or release approval.
