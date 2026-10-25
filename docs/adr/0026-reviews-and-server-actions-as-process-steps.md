# ADR-0026: Reviews and server actions are process steps

- Status: Proposed
- Date: 2026-10-25; for Johannes's review on 2026-10-26
- Decider: Johannes
- Requirements: FR-VERSION-3 to FR-VERSION-6, FR-WF-1 to FR-WF-6,
  NFR-5, NFR-16, NFR-17 ([requirements](../requirements.md)).
- Source: [Johannes's evening statements, 2026-10-25][Intent].
- Would replace: [Q-136][Questions], including its preference for A over B.
- Builds on: [ADR-0007], [ADR-0008], [ADR-0021], [ADR-0022], [ADR-0025].
  This document proposes work. It neither accepts nor implements it.

## 1. Context and evidence

Johannes says: “Review is simply a process step in my eyes”. He also asks for
stored progress across the whole pipeline. Input arriving during an action waits
its turn, unless that action supports interruption ([evening intent][Intent]).

Today the pieces stop at different boundaries:

- The library's [Update the source][SourceWorkflow] has one converter step. It
  exports a proposal and findings, then ends. [SourceUpdates] starts a Thread per
  connection and source commit. It marks a request `proposed` when a corpus change
  set appears. The curator continues on the separate import proposal page.
- [Modelling mode: annotate and model][ModelWorkflow] has annotation review,
  proposal, checks and optional assessment. It has no change-set review or merge
  step. Reviewing annotations is not approving the resulting model change.
- The [Reviews page][ReviewPage] calls separate decision and merge APIs.
  [CorpusImpactReview] handles impact, merge and carry-forward. Its synchronous
  requests have a ten-minute browser deadline. Reload recovery reads the outcome;
  it does not recover server work after a restart ([reviews, As built][Reviews]).
- `builtin:run_checks@1` is a server tool step in the [step catalogue][Catalogue]
  and [BuiltinToolRunner]. `propose_change_set` is a built-in DMW **MCP tool** in
  that catalogue, called by agent steps through [MCP calls][McpCalls]. It is not
  currently a `builtin:propose_change_set@1` tool step. Both are useful precedents,
  but their execution paths differ.
- Tool turns already freeze inputs, store requests, emit outputs and record a
  terminal result ([tool entries][ToolEntries], [tool results][ToolResults]). The
  built-in runner claims queued turns, then runs them in-process. That claim and
  terminal-result deduplication alone do not establish restart-safe side effects
  or durable intermediate progress for the proposed long actions.

[Q-136][Questions] offered A, a separate durable operation; B, Thread events; C,
in-memory background work; and D, synchronous guarded requests. Johannes's newer
intent chooses the process abstraction. Durability remains necessary within it.
This is more than adding a progress bar.

## 2. Proposed decision and ownership

**ADR-0026-D1. Make change-set review a person step.** Its typed subject is the
change-set ID and exact candidate head. Show the existing diff, checks, impact,
comments, requested reviewers and coverage inside that step. A human answer links
to the real module B decision, with actor, reviewed head, scope and reason.

The step may need several curators. One answer must not complete it while required
coverage is missing. Send-back leaves the proposal awaiting revision. A changed
head requires renewed checks and review; it cannot inherit old-head approval.
Scrapping closes the pending review. Preserve each earlier decision. Person-step
completion and permission to merge are separate facts.
Derive readiness with module B's existing merger coverage: merging already counts
as that curator's approval. Do not require a new separate approval from the merger.

**ADR-0026-D2. Run server actions as built-in tool steps.** Proposed names are
`builtin:impact_report@1`, `builtin:merge_change_set@1` and
`builtin:carry_forward@1`. They are proposed interfaces, not current tool names.
Use typed inputs and outputs, pinned step definitions and the existing tool-turn
path. The merge input includes the authorized human request and exact head.
Carry-forward includes the impact report, selection and explicit decisions.
Return durable domain result references, not large reports embedded in every event.

Apply this boundary to similar domain actions as they are added: import proposals,
model changes, checks, review decisions and publication must be expressible as
process steps. An agent may still call a permitted MCP tool within its step; record
the call and result there. This does not require an extra visible Workflow node
for every read or low-level database write. [ADR-0025] still distinguishes module
D data curation from module B change-set review.

**ADR-0026-D3. Keep governance in its current owners.** Module C owns process
progress, frozen input and the Thread log. Module A owns permissions and curator
coverage. Module B owns change-set state, decisions, checks at a head and merges.
Module D keeps its result/impact responsibilities. The API currently supplies A's
authorization answers to [ReviewService], which explicitly does not check
permissions itself. Server steps need an equivalent authorized application path;
calling that service directly with assumed coverage would bypass the boundary.

Recheck authority and head when admitting an action and before its effect. Record
the curator who requested merge, not the Thread host or a generic server user.
Keep exact-head approval, item coverage, four-eyes rules, consistency blocks and
explicit acknowledgements ([reviews R-1 to R-4][Reviews], [review rules][Rules]).
A person step grants no new approval or merge permission. The rehearsal consent
at the end of [the intent file][Intent] covers rehearsal tool creation and cleanup;
it does not accept this ADR or change governance.

```mermaid
flowchart LR
  P[Proposal step] --> I[Impact report: server tool]
  I --> R[Review change set: person step]
  R --> M[Merge: server tool]
  M --> C[Carry forward: server tool]
  R -->|send back| P
  A[Accounts: current authority] --> R
  A --> M
  B[Content: decisions and effects] <--> R
  B <--> M
  B <--> C
  R -.-> V[Reviews: view over open steps]
  I -.-> T[Thread log and durable progress]
  M -.-> T
  C -.-> T
```

## 3. Durable execution and waiting input

**ADR-0026-D4. Extend tool turns rather than create a competing job system.** Add
stored attempt/progress records under module C's tool-turn identity. Record queued,
running, waiting, completed and failed outcomes with a last confirmed phase and
result reference. The exact new event schema needs component design. Reuse
`tool_turn_requested`, `step_output` and `tool_turn_finished`; add bounded progress
events between them. These are tool-call events in the Thread, without an LLM call
or connector requirement for the server action.

Use a database-backed claim with fencing against stale workers. Recovery must
reconcile the module B effect before retrying. A crash after Git merge but before
the final Thread event must report that same merge. It must not merge twice.
[ReviewService] already preserves a merge decision as durable intent and retries
the idempotent merge. Build on it; do not claim a transaction across MongoDB and
Git. For carry-forward, retain the existing per-result retry identities and add a
cross-process guard for the corpus update. Current guards are process-local, and
author-scoped few-shot proposal keys allow a cross-author race ([As built][Reviews]).

Persist progress at meaningful phases or completed units. A report with unknown
total work shows its phase and counts, not an invented percentage. Recover expired
claims on startup. If an effect cannot be determined, stop in an explicit recovery
wait and ask an authorized person to resolve it. No blind resubmission.

Messages may append while an action runs. They do not change its frozen input or
start another action on that Thread path. On completion, failure or a supported
interrupt boundary, the runner considers queued input ([Threads T-4, T-7][Threads]).
Cancel before dispatch; interrupt long work only at a declared safe boundary.
A completed merge cannot be cancelled. Undo is a new reviewed change. A person
step may wait durably without an online host. Picking it up still checks authority.

## 4. Workflows, outside proposals and existing data

**ADR-0026-D5. Publish new Workflow versions; preserve existing histories.**

| Workflow or entry point | Proposed change |
|---|---|
| Library “Update the source” | Converter/proposal → impact → person review → authorized merge → carry-forward decisions/application. An unchanged conversion completes without review. Do not equate “proposal exists” with “pipeline finished”. |
| Modelling Workflows | Keep annotation review and assessment. Add change-set person review and merge after proposal/checks. Use impact/carry-forward only where that model change has a defined impact contract; do not reuse corpus-anchor carry-forward blindly. |
| Other proposal-producing Workflows | Add or compose the common review/merge tail. Inventory library and project-owned definitions, including process-authoring and corpus-record imports, before repinning. |
| Manual/API/imported change sets | On submission for review, ensure a small review Workflow Thread, keyed uniquely by change set. Link existing origin evidence. Never fabricate a historical proposal turn. |
| Reviews and import proposal pages | Become views and action surfaces for those steps. Retain the useful diff/impact UI and history. Page actions invoke the same step commands. No independent mutation path bypasses step recording. |

There is one authoritative review process per change set, even if several Threads
cite it. Forking a Thread cannot duplicate merge authority or side effects. Bind
each attempt to its reviewed head. Revisions reopen review within the process.
If one proposal-producing Thread emits several change sets, link separate review
subjects; do not silently choose only the last output.

No migration of existing domain data should be needed. Keep change-set IDs, Git
objects, review decisions, approvals and Thread entries as they are. Add optional
links, execution records and indexes. Open legacy proposals get an ensured review
Thread when first reviewed, or by an idempotent reconciliation sweep. Existing
decisions remain visible and count only under existing rules. Merged/scrapped
history stays historical; it does not acquire invented person-step answers.

Pinned running Workflows keep their definitions ([ADR-0008]). Offer their proposal
the common review tail without rewriting past entries. Upgrade library pins and
source connections explicitly for future runs. Update [SourceUpdates] so a waiting
review is not mistaken for a no-change completion. Its existing connection/commit
creation key remains useful. No old step or saved recording needs rewriting.

## 5. Alternatives, consequences and size

On acceptance, Q-136 A's durable state, progress and recovery requirements move
inside B's Thread/process option. Do not build A as a second user-visible operation
model. Reject C for lost work on restart. Replace D for these actions; keep its
truthful read-after-uncertain-response behavior during rollout. Q-137's publication
query correction is separate and is not reopened here.

The main work is safe execution and multi-person review semantics. Existing review
UI and domain services can be reused. New versioned definitions and an execution
protocol are still required. Acceptance would require amendments to the Threads,
processes, workflows and reviews specs and affected MVP scenarios. It does not
supersede their governance rules or ADR-0015's connector execution of item tools.

Planning estimate: focused implementation days for one experienced contributor,
including component tests. These are design estimates, not measured throughput or
a promise for the morning demo. Some work can overlap; totals are effort.

| Component | Days | Main uncertainty |
|---|---:|---|
| Person-step subject, multi-review completion, authorized application commands | 3–5 | Multiple curators, head changes and send-back |
| Durable server tool progress, fenced claims and restart reconciliation | 4–7 | MongoDB/Git crash boundaries and stale workers |
| Impact, merge and carry-forward adapters; domain idempotency gaps | 3–5 | Cross-author/cross-process carry-forward |
| Reviews/Thread UI, links and queued-input behavior | 2–4 | Reusing two current review surfaces |
| Library versions, outside proposals, pin rollout and spec updates | 2–3 | Inventory of project-owned Workflows |
| End-to-end restart, concurrent curator and legacy-proposal verification | 2–4 | Crash injection at actual effect boundaries |
| **Total** | **16–28** | Medium confidence in boundaries; low confidence in recovery cost |

## 6. Decisions Johannes must make

1. **ADR-0026-Q1:** Should review be a person step and these server actions be tool
   steps? **Recommend yes**, replacing Q-136's separate-operation preference.
2. **ADR-0026-Q2:** Should Reviews be a view over the same steps, including proposals
   made outside Threads? **Recommend yes**, with an ensured review Thread per change set.
3. **ADR-0026-Q3:** May merge run after a curator's explicit request without their PC
   online? **Recommend yes**, with current authority checked at execution and no new
   governance default.
4. **ADR-0026-Q4:** Should new input wait while an action runs, with interruption only
   at safe boundaries? **Recommend yes**, keeping frozen inputs and durable progress.
5. **ADR-0026-Q5:** Should rollout preserve old data and pinned Workflow versions?
   **Recommend yes**, adding review links and publishing new definitions incrementally.

[Intent]: ../sources/johannes-intent-2026-10-25.md#evening-rehearsal-open-questions-q-136-to-q-139-videos
[Questions]: ../open-questions.md#q-136--long-corpus-review-actions-as-durable-operations
[ADR-0007]: 0007-thread-log-and-agent-sessions.md
[ADR-0008]: 0008-steps-and-workflows-as-pinned-definitions.md
[ADR-0021]: 0021-the-process-library-is-a-governed-data-model.md
[ADR-0022]: 0022-hosted-workspaces-and-a-source-control-port.md
[ADR-0025]: 0025-write-back-from-companion-apps.md
[Threads]: ../components/threads.md
[Reviews]: ../components/reviews.md
[Rules]: ../../server/src/dmw/content/reviews/rules.py
[ReviewService]: ../../server/src/dmw/content/services/reviews/reviews.py
[SourceWorkflow]: ../../server/seed/library/items/workflows/update-the-source.json
[ModelWorkflow]: ../../server/seed/library/items/workflows/modelling-mode-annotate-and-model.json
[SourceUpdates]: ../../server/src/dmw/threads/services/thread_actions/source_updates.py
[ReviewPage]: ../../frontend/src/features/reviews/page/ReviewPage.tsx
[CorpusImpactReview]: ../../frontend/src/features/importProposals/CorpusImpactReview.tsx
[Catalogue]: ../../server/src/dmw/threads/preparation/step_catalogue/catalogue.py
[BuiltinToolRunner]: ../../server/src/dmw/threads/services/tool_turns/builtin_tools.py
[McpCalls]: ../../server/src/dmw/threads/services/mcp_calls/mcp_tool_calls.py
[ToolEntries]: ../../server/src/dmw/threads/domain/tool_turn_entries.py
[ToolResults]: ../../server/src/dmw/threads/services/tool_turns/tool_turn_results.py
