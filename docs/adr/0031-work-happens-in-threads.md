# ADR-0031: Work happens in Threads: direct edits, reviews, memories and new items run as Workflows

- Status: Accepted by Johannes, 2026-10-27, morning ("accepted"); [his words](../sources/johannes-intent-2026-10-26.md#accepting-the-adrs-the-safety-questions-memories-and-libgit2-27-oct-morning). Memories (D5) refined: each memory is kept in its own small Thread, permissions are set in user settings, and memories are edited from the Thread or Workflow view that uses them.
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-WF-4, FR-WF-5, FR-THREAD-1, FR-VERSION-3, FR-UI-2 ([requirements](../requirements.md)).
- Decisions: [F19](../decisions-frontend.md#f19--four-pages-documents-threads-workflows-ontology-or-datamodel),
  [F23](../decisions-frontend.md#f23--memories-are-made-and-reviewed-by-workflows-that-ship-with-dmw),
  [F36](../decisions-frontend.md#f36--the-library-steps-fewer-categories-and-one-way-to-open-a-step),
  [F37](../decisions-frontend.md#f37--making-a-prompt-or-another-item-is-a-thread-by-agent-or-by-hand),
  [F34](../decisions-frontend.md#f34--one-top-bar-sidebars-beneath-it-and-no-private-navigation).
- Amends: [ADR-0026](0026-reviews-and-server-actions-as-process-steps.md) D1 (scope) and D6
  (pages as views). Works with [ADR-0032](0032-typed-inputs-and-outputs.md) (matching Workflows by
  input and output) and [ADR-0028](0028-who-may-merge-their-own-change.md).

## Context

ADR-0026 (accepted) already makes every action that changes the data model a step. Its D3 gives
every change set one review step, and ensures a small review Thread for manual and API
proposals. Three things in it no longer match Johannes's words of 27 Oct:

- **D6 keeps pages beside the Threads:** the Reviews page, and Accept and Reject on the Data page.
  He: "Reviews sit in threads … I am not sure why they are a separate page"; "threads are the
  inbox of what's waiting for you, and they get a 'sub inbox' of reviews"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)).
- **A direct edit is still made in a form, outside any step.** Only its review is a step. He wants
  the edit itself "done with a process step that is set up automatically"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)).
- **Memories are out of ADR-0026's scope.** They have their own modal and page (MEM-2, MEM-7). He:
  "one type of process workflow that adds a memory, and can be attached to any step, any thread
  anywhere and be triggered by a memories skill … reviewed in a memory edit process"
  ([same source](../sources/johannes-intent-2026-10-27-frontend.md#profile-menu-a-the-split-view-reviews-and-memories-as-workflows-search-tool-parameters-f14-f19-to-f23)).

The split-brain audit found the same thing from the code side. Edits, reviews, memories, item
authoring and imports each own a lifecycle outside the Thread (SB-10 to SB-18,
`.local/ux-review/split-brain/report.md`).

## Options

1. **A · Every piece of work is a Workflow run in a Thread (recommended).** Edits, reviews,
   memories and new items are steps of Workflows that ship with DMW. Pages become entry points
   that open a Thread. This gives one design and one provenance path. The cost is many small
   Threads, so the Threads list must group them.
2. **B · Keep ADR-0026-D6 as it is.** Reviews stay a page as a view over steps, and forms stay
   direct with an ensured review Thread. Smaller, but it keeps two ways to do one job, and it is
   what he rejected.
3. **C · Threads only for agent work.** Manual edits and memories stay as forms. This is cheapest,
   but it contradicts F19 and F23.

## Decision

Option A.

- **D1 · Scope.** Any action that changes versioned content, knowledge data or a project memory is
  a step of a Workflow run in a Thread. This widens ADR-0026-D1 by two things: the authoring
  itself (not just its review), and memories. Comments, settings and account administration stay
  out of scope, as in ADR-0026.
- **D2 · Direct edits.** "Edit" on a term, step, prompt, artifact, skill, label list or Workflow
  opens a Thread of the library Workflow "Edit an item". Its first step is a person step, and
  today's form or editor is that step's view. Then comes ADR-0026's review tail. Saving the form
  answers the step. The change set's review subject is that Thread, so D3's ensured review Thread
  is needed only for changes made outside the web app (API, companion apps, imports).
  Being built by CP-06 (package `wt/edit-item-step`, 28 Oct, night): the in-place editor
  becomes the view of the "Edit an item" step. The decision is unchanged
  ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1340`).
- **D3 · New items (F36, F37).** "New …" opens a Thread view in preparation (WA-11). It offers
  every Workflow whose output is that item kind, by agent or by hand, matched by ADR-0032's
  declared inputs and outputs. Until ADR-0032 is built, the library marks these Workflows
  explicitly by output kind.
- **D4 · Reviews.** The Threads list is the inbox. Its "Waiting for you" group holds the review and
  acceptance steps the person can answer, from module B's and D's coverage (CU-10's sections).
  A Thread shows its own waiting review steps as its sub-inbox. The review detail (diff, checks,
  impact, discussion, answer form) renders in the Thread's current-step area, reusing the review
  components. The Reviews page goes. `/reviews/<change set>` redirects to the owning Thread and
  step.
- **D5 · Memories (F23).** Two library Workflows ship with DMW: "Keep a memory" and "Review
  memories". "Keep a memory" can be attached to any step or Thread. A shipped memories skill
  triggers it, and a person can start it from a selected passage. It proposes a memory, and the
  project's memory policy (MEM-2) decides whether a review step follows. An agent's
  `save_memory` under policy `confirm` becomes a waiting step in that Workflow, not an entry in a
  separate catalogue. Memory storage stays with `dmw.threads.memories`. The Memories section goes.
  A person's own memories stay listed in the profile (WA-8).
- **D6 · Vocabulary.** These shipped Workflows, and their step kinds, are items of the DMW library
  (ADR-0021, ADR-0029). They are described in the process vocabulary like any other item, with no
  special code path ("DMW methodology at its core", his words above).

## Consequences

- One write path: every edit gets provenance from its Thread (T-14). ADR-0026's thin route
  adapters still serve API clients.
- Pages removed: Reviews, Memories (F19), the Library overview (F36), and Data, which is folded into
  the Data model page (F11). The top bar keeps Documents, Threads, Workflows and Data model.
- The Threads list needs grouping and a filter by kind (Workflow runs, edits, reviews, memories),
  so small edit Threads don't bury the runs. An edit Thread is also listed under its item.
- A direct edit costs one Thread record and one change set. Opening the view calls no model and
  creates nothing until the person saves (WA-11).
- Follow-ups: library items "Edit an item", "Keep a memory" and "Review memories"; MEM-2 and MEM-7
  rewritten; CU-10 moves to the Threads list; ADR-0026's slice 2d becomes "review step view in the
  Thread" instead of "Reviews page as a view".
- D2, D4 and D5 were first built provisionally, on top of ADR-0026 slice 2, which is accepted.
  Johannes accepted this ADR on 27 October. Separately proposed permission defaults and
  implementation conformance are not accepted merely by this status.
