# v1 retrospective: the DMW refactor thread

Analysis of the T3 thread **"DMW"** (main window, id `152d55bf…`), which orchestrated the v1
refactor from 2026-09-22 to 2026-10-08, plus the parallel Opus review thread "Review
Datamodel Workflow Refactor" (2026-09-29 to 2026-10-03).

## Facts

| | |
|---|---|
| Duration | 2026-09-22 → 2026-10-08 (17 days) |
| Turns | 126: 115 completed, 6 errored, 5 interrupted |
| Messages | 253 from Johannes, 1,362 from the agent |
| Models | started on `gpt-6-astra`; switched with `gpt-6.1-sol` five times (09-29, 09-30 ×2, 10-01 ×2), mostly after token budgets ran out; Sol/Luna subagents did most implementation |
| Output | PR #183, still a draft: +189,743 / −32,328 lines, 1,142 files; 31+ work packages |
| End state | Last turn completed cleanly on 10-08 15:09. Nothing crashed. |

## Where it stopped

The thread is **idle, waiting for Johannes**. On 10-08 he rejected the Pipeline view
and asked for a user-story catalogue first. The agent wrote 16 stories (W1–W4, P1–P12) and
recorded three layout/execution decisions (ordered execution with all data edges; Thread
selectable in either pane; pinned panes preserved). It then waited for the stories to be
reviewed. That catalogue was never committed:
`legacy/dmw/datamodel-workflow-refactor/docs/design/Pipeline-User-Stories.md`.

So the immediate stop is a pending review. The real question is why the project needed a
redesign of its own UI concept after 17 days of building.

## Timeline

| Dates | What happened |
|---|---|
| 09-22 | Start from plan v5 (G1–G11, WP0–WP17). WP docs written; refactor worktree created; WP2 built. ODK added as an optional check/release layer. |
| 09-23 | Local setup, provider keys (KISSKI, OpenAI, Gemini, Anthropic), core-ontology baseline. WP3–WP10 parallelised over Sol subagents. Inbox UX prototype started. |
| 09-24 | **Scope grows:** source correction (OCR), external corpora, user-owned corpora, data cleaning. WPs extended. Core-ontology linking problems led to the `coreApplied` branch. First quality alarms: 60k lines added vs 2.7k deleted, comments labelled by WP, hard-coded limits, flat folders, a `docker-compose-wp2.yml`. |
| 09-25 | **Scope grows again:** pipelines as a node-flow editor (replacing the batch processor), prompt editing with `@` references and example placeholders, NER & OPA as recipes, label lists, CQ consolidation, collaboration capture. |
| 09-27 – 09-29 | Mostly "please continue". PR at +114k / −12k. Token budget exhausted; handoff considered. |
| 09-30 | Opus review: 925 `ValueError`s mapped to HTTP 422, untyped stored data, compatibility code for formats that never shipped, prompt text hard-coded in Python. Cleanup work order. GitHub Actions quota exhausted. |
| 10-01 | New binding `Contracts.md` + `WorkOrder.md`: **one creator, one runner.** Diagnosis by Johannes: ~100 worktrees (20 GB), 55 parked half-finished candidates, retries up to "final-v9", receipts and hash proofs, 144 changed files uncommitted. Errors and interruptions cluster here; one turn ran ~18 h and failed. |
| 10-02 | GTA ownership re-drawn (timeouts), store-check contract for NRESE, demo backend, provenance merges, maintainability audit (Part C). |
| 10-03 | Re-check of 208 WP acceptance criteria; project settings and roles. Opus produced the design brief after eight rejected mockups. "Something is lagging": paused. |
| 10-07 | Fictional demo UI judged "a bad regression" from Patrick's frontend. Rebuilt on Patrick's app; −49.6k lines. |
| 10-08 | Pipeline view rejected; user stories requested; thread idle since. |

## Why it stalled

1. **No frozen requirements.** Plan v5 was the only baseline, and it changed mid-build:
   six or more documents each declared that they replaced everything before them (review
   summary, Contracts, WorkOrder, steering prompt, Part C direction, design brief). "Done"
   kept moving, and much effort went into re-auditing against the newest contract.
2. **Architecture derived from existing code, not from requirements.** The plan said to
   reuse v1's lifecycles and stages. So annotation, modelling and extraction got three
   preparation/run paths, and the unifying rule (one recipe, one runner) only arrived
   on day 10, after most of the code existed.
3. **Additive refactor.** New code was built beside the old one, with adapters, aliases
   and compatibility readers, and deletion was deferred. Tests bound the deprecated
   contracts, which blocked removing them. Result: +190k / −32k.
4. **Orchestration overhead outgrew the work.** Parallel subagents in ~100 worktrees,
   parked candidates, self-made receipts and hash proofs, large uncommitted trees, and
   several agents (Astra, Sol, Luna, Opus, a GTA agent, a review agent) on one branch.
   Model switches after budget exhaustion lost context.
5. **UI built before user stories.** The frontend went from "non-goal" to prototype, to a
   separate `frontend-next`, to deletion, to "rework from scratch", without an agreed
   story catalogue until the last day.
6. **Dependency boundaries discovered late.** GTA timeouts/retries, the triplestore, and
   CQ-Manager were each settled only after DMW code had grown around the gap.
7. **Environment friction.** CI minutes exhausted, failing T3 browser automation, GitHub
   App credentials, a stray `%SystemDrive%` folder, provider timeouts.

## What worked (candidates to carry over)

These held up under review and were confirmed by Johannes. They are candidates for the
v2 requirements, not decisions:

- **One recipe, one runner, automation levels;** human actions as steps; batch = same
  recipe × N documents (V1-K1…K3).
- **Step registry** as the only place that knows step kinds (V1-K4).
- **Prepared run** frozen before execution; preview = run; resume never repeats paid
  calls (V1-K5, K15).
- **Exact references:** document/segment refs with text hashes, immutable source
  revisions, snapshot closure hash (V1-K7, K8).
- **Provenance from recorded facts only,** deterministic PROV-O (V1-K10).
- **TBox, shapes and CQs versioned together** with consistency rules that block
  publishing (V1-D22…D24).
- **Usage reserved before and settled after every call;** unknown stays unknown (V1-K13).
- **External owners behind contracts:** GTA for providers, a capability-based store
  contract for SHACL/SPARQL/reasoning (V1-K17).
- **Import-layer rules enforced in CI** (import-linter contracts).
- **UX decisions:** mono/split panes with per-pane categories, T3-style thread bar,
  link rules, pinned panes, ordered execution with all data edges (V1-S13…S15).
- **Visual identity:** Patrick's frontend, theme set (light, dark, retro, neon), viewers
  for ontology, annotation and merge review.

## Lessons for v2 (proposed working rules)

1. Agree requirements before architecture, and architecture before code. Changes go
   through a change log, not a new document that replaces everything.
2. Design top-down from use cases. v1 code enters only through the carry-over matrix.
3. Delete first. No compatibility paths for formats that never shipped. No aliases
   without a named caller.
4. One checkout, small PRs into `v2`, each green on its own. No receipts or parked
   candidates; CI is the proof.
5. User stories and journeys come before any UI.
6. Settle every external owner's contract before building against it.
7. Keep agent orchestration proportionate. One coordinating thread, short-lived helpers
   with precise briefs, and commits at every milestone.
