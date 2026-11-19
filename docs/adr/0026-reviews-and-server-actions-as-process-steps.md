# ADR-0026: Every action that changes the data model is a process step

- Status: Accepted (revision 2), Johannes, 2026-10-26 (D23), with Q6–Q9 as recommended. On Q8 he asked
  for a proper migration with no deprecated routes left beside the steps, rather than thin adapters. The
  exact reading is being confirmed with him ([his words](../sources/johannes-intent-2026-10-26.md#answers-to-d23d37-evening)).
- Date: 2026-10-25; revised 2026-10-26 after decisions D1 to D3
- Decider: Johannes
- Requirements: FR-VERSION-3 to FR-VERSION-6, FR-WF-1 to FR-WF-6, FR-DATA-3, FR-DATA-4,
  FR-ACCESS-3, NFR-5, NFR-16, NFR-17 ([requirements](../requirements.md)).
- Sources: [evening statements, 2026-10-25][Intent25]; [answers D1 to D3, 2026-10-26][Intent26].
- Would replace: [Q-136][Questions], including its preference for A over B.
- Builds on: [ADR-0007], [ADR-0008], [ADR-0021], [ADR-0022], [ADR-0025].
  Works with: [ADR-0028] (who may merge their own change), [ADR-0029] (the process data
  model as its own project). This document proposes work. It neither accepts nor
  implements it.

## 1. Context and evidence

Johannes, 25 Oct: “Review is simply a process step … we need to treat any actions that
interact with the datamodel as process steps” ([Intent25]). On 26 Oct he chose to widen
this ADR to every such action, built in slices (D1), and said of annotations: “the person
step is the review! (after all, we need to hold to the same standards as for v1)” (D2,
[Intent26]). v1's refactor had `annotate → plan → turtle → review → accept`; its accept
step refused an unreviewed result (process audit OP-1,
`.local/ux-review/opus-audit-process/report.md`).

Today only proposing and checking are steps. Everything else that decides what becomes
part of the data model is a page button or a hidden handler:

| Action that changes the data model | Today |
|---|---|
| Agent or tool proposes a change set | step |
| Run checks | step (`builtin:run_checks@1`) |
| Annotations become a content proposal | handler at the agent's turn end; being moved behind the review (slice 1) |
| Approve, request changes, scrap, merge a change set | Reviews page ([ReviewPage]) |
| Resolve term candidates, rename terms | Reviews page |
| Corpus update: impact, merge, carry forward | import proposal page ([CorpusImpactReview]) |
| Accept, reject, withdraw knowledge data | Data page |
| Release a dataset version | Data page |
| Export a release | Data page |

Consequences (process audit OP-1, OP-2; engine step audit E-01, E-05;
both in `.local/ux-review/`):

- A Thread never learns that its proposal was merged, sent back or scrapped. The log has
  no entry for it.
- A Workflow is “completed” when its steps are done, which says nothing about merge,
  acceptance or release.
- Page actions bypass the step record: inputs are not frozen, and the action has no
  durable progress. Corpus merges run as synchronous requests with a ten-minute browser
  deadline and do not recover server work after a restart ([reviews, As built][Reviews]).
- Nothing stops a curator accepting an extraction result before the Workflow's own
  review step has run.

## 2. Decision

### ADR-0026-D1 · Scope: every action that changes the data model is a step

An action changes the data model when it writes versioned content (module B: change sets,
their decisions and merges, corpora), the state of knowledge data (module D: accept,
reject, withdraw, carry forward, release), or an external target (export).

Each such action becomes a step. The table names the step kind, the proposed library step
and the owner of the effect. Names marked *new* are proposed interfaces, not current code.

| Action | Step kind | Proposed step | Effect owner | Slice |
|---|---|---|---|---|
| Review generated annotations; the proposal is made from the answer | person, `review_output` | “Review the annotations” (exists) | C → B | 1 |
| Propose a model or process change | agent or tool (exists) | “Propose the model change” and others | B | — |
| Check a change set at its exact head | built-in tool | `builtin:run_checks@1` (exists; fix E-08) | B | 2 |
| Curators review a change set: approve, request changes, scrap, ask to merge | person, *new* response kind `review_change_set` | “Review the change set” | B | 2 |
| Resolve term candidates, rename terms during review | commands inside the review step; each commit is a new head | as above | B | 2 |
| Merge a change set | built-in tool | *new* `builtin:merge_change_set@1` | B | 2 |
| Library bump (bindings change) | an ordinary change set | as above | B | 2 |
| Accept, reject or withdraw knowledge data | person, *new* response kind `decide_results` | “Accept the knowledge data” | D | 3 |
| Check a release as a whole (D4) | built-in tool | *new* `builtin:check_release@1` | D | 3 |
| Release a dataset version | built-in tool | *new* `builtin:release_dataset@1` | D | 3 |
| Export a release to a target | built-in tool | *new* `builtin:export_release@1` | D | 3 |
| Corpus update: impact report | built-in tool | *new* `builtin:impact_report@1` | B, D | 3 |
| Corpus update: per-result decisions | person, *new* response kind `decide_affected_results` | “Decide on the affected results” | D | 3 |
| Corpus update: merge, carry forward | built-in tools | `merge_change_set@1`, *new* `builtin:carry_forward@1` | B, D | 3 |

Out of scope, because they do not change the data model: comments and issues, curator
assignments and memberships, project settings (including [ADR-0028]'s policy), account
administration and reads. Memory cleanup is already a Workflow (MEM-6).

An agent may still call a permitted MCP tool inside its step; the call and result are
recorded there. Not every low-level write needs its own visible node.

### ADR-0026-D2 · Decisions are person steps; effects are built-in tool steps

One rule decides the step kind:

- **A human judgement is a person-step answer.** Approve, request changes, scrap, ask to
  merge, accept, reject and withdraw are answers. Where the decision record is the whole
  effect (one conditional write in B or D, as today), the answer command writes it.
- **A write to Git, the data store or an external target is a built-in tool step** that
  runs after the answer. Its frozen input names the authorizing answer and the exact
  head, result or release. It records the curator who asked as `requested_by`, never the
  Thread host or a server user.

Two review levels stay distinct, as in v1:

| Level | Who | Where | What it decides |
|---|---|---|---|
| Participant review | any writer in the Thread | the work Thread's `review_output` step | what is proposed (D2: the person step is the review) |
| Curator review | curators who cover the touched items (R-2) | the “Review the change set” or “Accept the knowledge data” step | whether it is merged or accepted |

For instance data, K-9a already says this: the participant's confirmed result is their
working state; accepting it into shared knowledge data needs the `knowledge_data` scope
([knowledge-data K-9a][Knowledge]).

**Several curators.** A curator review step takes one answer per curator. It completes
only when B's derived summary (R-4) says the change can merge and a curator asked to
merge, or on send-back or scrap. Whose own coverage counts is [ADR-0028]'s project
setting. A new head makes earlier answers outdated (R-1); the step asks again. Each
earlier answer stays in the log. Person-step completion and permission to merge are
separate facts.

**Send-back.** The review step may declare `send_back_to: <step key>`. A send-back makes
that proposal step due again, with the review comment as an input. It starts on request,
so no paid call runs without a click (T-7).

```mermaid
flowchart LR
  A[Annotate: agent] --> PR[Review the annotations:<br/>participant]
  PR -->|answer is proposed| P[Propose the model change:<br/>agent]
  P --> K[Run the checks:<br/>built-in]
  K --> R[Review the change set:<br/>curators]
  R -->|send back| P
  R -->|ask to merge, coverage complete| M[Merge:<br/>built-in]
  X[Extract: agent] --> XR[Review the instance data:<br/>participant]
  XR --> AC[Accept the knowledge data:<br/>curators]
  AC -.->|accepted results| CR[Check the release:<br/>built-in]
  CR --> RL[Release: built-in] --> EX[Export: built-in]
```

### ADR-0026-D3 · One review subject per change set or result

There is exactly one authoritative review step per change set, and one acceptance step
per proposed result.

- If the producing Workflow carries the review tail, the review step is in that Thread.
- Otherwise DMW ensures a small review Thread from the library Workflow “Review a change
  set” (or “Accept the knowledge data”), keyed uniquely by the change set or result. This
  covers manual, API, companion and imported proposals, and Threads pinned to an older
  Workflow version. It links the origin evidence and never invents a historical turn.
- B records the change set's review subject (Thread and step key); D does the same for a
  result. The step's commands refuse any other Thread, so a fork of the Thread cannot
  duplicate merge authority or effects. A fork shows the step read-only.
- If one Thread emits several change sets, each gets its own subject. DMW never silently
  picks the last one.

### ADR-0026-D4 · How a Thread learns outcomes

B and D publish kernel events when an outcome is recorded: decision, send-back, scrap,
merge, acceptance, rejection, withdrawal, release, export. Module C subscribes
(architecture §4.3: C may call B and D; B and D only publish).

- The review subject's step progresses from its own answers and tool turns.
- Every other Thread named as origin of the change set or result gets a new
  `outcome_notice` entry: what happened, by whom, at which head or release, with the
  reason. It is keyed by subject and outcome, so it is appended once.
- Events are the fast path; B and D stay the truth. On startup, ~~and when a Thread with an
  open review step is opened,~~ C reconciles the step against B's or D's current state and
  appends any missing entries. A crash between B's write and C's entry loses nothing.
  *(Corrected 2026-10-27: no code reconciled on opening a Thread, and none is needed now.
  B's outbox carries each notice until C confirms it, see
  [Option A](#6-option-a-accepted-by-johannes-2026-10-27).)*
- “Completed” keeps its execution meaning (T-7). The Thread header shows the latest
  outcome separately: proposed, sent back, merged, accepted, released.

### ADR-0026-D5 · Durable execution and restart

Extend tool turns; do not build a second job system.

- **Claims.** A built-in turn is claimed in MongoDB with a lease and a fencing token. A
  stale worker's write is refused. Expired leases are reclaimed on startup.
- **Reconcile before retry.** Every effect has an idempotency key, and recovery first asks
  the owner whether the effect happened:

  | Effect | Key | Recovery check |
  |---|---|---|
  | Merge | change set and head | B's recorded merge decision is durable intent; `main` contains the head ([ReviewService]) |
  | Carry forward | result and corpus change set | D's existing revision identity (K-11) |
  | Release | dataset, expected latest version and member digests | a version with that digest exists |
  | Export | release and target | the receipt and the read-back guard (K-10) |

  A crash after a Git merge but before the Thread entry reports that same merge. It never
  merges twice. No transaction across MongoDB and Git is claimed.
- **Progress.** Long effects (corpus merge, carry-forward, release build, export push)
  record bounded progress events between `tool_turn_requested` and `tool_turn_finished`:
  phase and counts, no invented percentage. Model change sets merge in seconds and need
  no progress events.
- **Unknown effect.** If recovery cannot decide, the step stops in a recovery wait and asks
  an authorized person. No blind resubmission.
- **Input while running.** New messages append but do not change the frozen input or
  start another action on that path. Queued input is considered on completion, failure or
  a declared safe boundary. Cancel works before dispatch. A completed merge cannot be
  cancelled; undo is a new reviewed change.
- **No host needed.** Person steps wait durably. Built-in steps run on the server with no
  connector. A merge runs after the curator's explicit request without their PC online;
  authority is checked again when the effect starts (decided with D1).

**As built: claims (27 Oct, after Johannes accepted the safety fixes).** Slice 2b first
claimed a built-in turn with a conditional move to `dispatched` and recovered it only at
startup. A built-in turn now has a real claim:
- **Claim.** Claiming a queued built-in turn sets a fencing token, taken from one counter
  in MongoDB and so larger than any before it, and a lease
  (`threads.tools.builtin_lease_seconds`, 30). Nothing waits for it.
- **Lease.** The holder renews the lease a third of the lease apart while the tool runs,
  and confirms it before it records the result. A holder whose claim was taken over
  records nothing, and its run is cancelled.
- **Takeover.** An expired lease is taken over by one process at its next sweep, every
  few seconds and at startup, with a newer token. Recovery is unchanged: finish from the
  recorded result or outputs, run again where the owner reconciles, otherwise
  `turn_interrupted`. Each takeover runs in the background, so a long recovery holds up
  no sweep. After a crash a step resumes within about the lease time.
- **Merge fence.** Module B keeps the newest admitted token on the change set
  (`effect_fence`). The merge step has B admit its token before A's authority is asked.
  `ReviewService.merge` refuses an older token before it writes the decision and before
  the Git merge, and the record's write, conditional on its revision, refuses it after.
- **Cancel.** A cancel moves the turn to `cancelling` but leaves the claim with its
  holder, which finishes and records the turn.
- **What stays open.** A token check and the write it guards are atomic only on the same
  document. Three writes sit in other stores, each a few milliseconds after its check:
  - the Git merge;
  - B's merge-decision insert;
  - C's result entry in the Thread log.

  A holder that stalls inside one of these gaps for longer than the whole lease can
  still write once after a takeover:
  - a merge of the head the curator asked for, which B's record catches up at the next
    merge call;
  - a merge decision that is durable intent;
  - the turn's result, if it lands first (a result is recorded once).

  ~~Closing the gaps needs MongoDB transactions.~~ *(Corrected 2026-10-27: transactions
  could close only the two MongoDB gaps. No MongoDB transaction includes the Git merge,
  which keeps its exact-head merge and after-the-fact reconciliation.)* The installed
  replica set has transactions, but light mode and the persistence port do not. Johannes
  chose single-document writes instead
  ([Option A](#6-option-a-accepted-by-johannes-2026-10-27)).
- **Other built-in tools** (batch, memory cleanup) are not reconciled by an owner. After
  a takeover they are recorded interrupted, and a holder that is still alive is cancelled
  when its renewal fails.

### ADR-0026-D6 · Pages become views over steps

- **Reviews page:** lists the open curator review and acceptance requests the user can
  answer (from B's and D's coverage), plus “My proposals”. Its detail page renders the
  step: diff, checks, impact, conflicts, discussion, coverage and the answer form. The
  existing 39 review components are reused.
- **Data page:** “Accept” and “Reject” answer the result's acceptance step. “Release”
  starts a Thread from the library Workflow “Release the knowledge data” (choose members
  → check → release → optional export), because a release spans many Threads.
- **Import proposals page:** becomes the corpus review step's view.
- **HTTP routes stay as thin adapters.** Each existing write route finds or ensures the
  review subject and answers through the same step command. API clients and companion
  apps keep working. No route writes beside the step.
- **Ratchet checks** (`rule:ratchet-baselines`): every write route under content and data
  acts through a step command or is listed with a reason; event handlers may not create
  change sets or knowledge-data records. Today's baselines are the table in §1 and the two
  handlers `ContentAnnotationProposals` and `KnowledgeHandoff`.

**As built: problem reports (19 Nov).** Problem reports (`api/routes/content/reviews/problem_reports.py`) write outside any Run: any signed-in person, on the installation's DMW project, with no subject step, so D6 does not reach them.
The one-owner write-route rule names that file as the owner of its writes; each write there refuses an issue that is not a problem report (orchestrator, 19 Nov, provisional).

### ADR-0026-D7 · Ownership and authority (unchanged)

Module C owns process progress, frozen input and the Thread log. Module A owns
permissions, curator coverage and [ADR-0028]'s policy. Module B owns change-set state,
decisions, checks at a head and merges. Module D owns results, releases and exports. The
API currently supplies A's answers to [ReviewService], which does not check permissions
itself; step commands use the same authorized application path. Calling the service with
assumed coverage would bypass the boundary.

Authority and head are checked when an action is admitted and again before its effect.
Exact-head approval, item coverage, four eyes, consistency blocks and explicit
acknowledgements stay as they are ([reviews R-1 to R-4][Reviews], [rules][Rules]). A
person step grants no approval or merge permission of its own.

### ADR-0026-D8 · Migration: none for data

- Change-set IDs, Git objects, review decisions, results, releases and Thread entries
  stay as they are. New: optional review-subject links, `outcome_notice` entries,
  execution records and indexes.
- Open legacy proposals get an ensured review subject when first opened, or by an
  idempotent reconciliation sweep. Merged, scrapped, accepted and released history stays
  historical; it gets no invented answers.
- Pinned running Workflows keep their definitions ([ADR-0008]). The library publishes new
  versions with the review tails; projects take them through a library bump (decision
  D5). Source connections are repinned explicitly. [SourceUpdates] must not read a
  waiting review as a no-change completion (E-05).

## 3. Build slices

Planning estimates in focused days for one experienced contributor, including component
tests. Design estimates, not measured throughput.

| Slice | Contents | State | Days |
|---|---|---|---:|
| **1 · Annotation review** | The participant's `review_output` answer is what is proposed; skip and batch rules; stable proposal keys (E-01, E-04). Remaining: the v1 span editor in the step with the UTF-16 to code-point offset conversion (D20); Johannes's acceptance of D2 removes “provisional”. | built provisionally on `wt/review-proposal` (`a0300d47`, `367a9114`, `98198cae`); editor on `wt/annotation-view` | 1–2 left |
| **2 · Model and process change sets** | 2a `review_change_set` response kind, several curators, send-back loop (2–3). 2b `merge_change_set@1` on the tool-turn path with claims, reusing B's merge intent (1–2). 2c review subjects, ensured review Threads, `outcome_notice`, reconciliation (2–3). 2d Reviews page as a view; routes as adapters; ratchet checks (2–3). 2e [ADR-0028]'s self-merge policy (2–3). 2f library Workflow versions with the review tail (modelling, questions, shapes, improve this process, review a change set); E-03 origin and E-08 exact head; spec updates (1–2). | designed | 10–16 |
| **3 · Data** | 3a `decide_results` acceptance step at the end of extraction and “Correct knowledge data”; ensured acceptance subjects (2–3). 3b `check_release@1` and `release_dataset@1` and the “Release the knowledge data” Workflow, on D4's checks (2–3). 3c `export_release@1` with the existing guard (1–2). 3d corpus updates: impact, per-result decisions, corpus merge and carry-forward with durable progress (6–10). | 3b built 2026-10-27 on `wt/release-workflow`: the Workflow "Release the knowledge data" with `release_dataset@1` and `export_release@1` (3c's export step with it); `check_release` runs inside the release, not yet as its own step; Q7 answered by Johannes ("release a thread step", 27 Oct). 3a built provisionally 2026-10-28 on `wt/documents-and-lenses`: `decide_results`, "Accept the knowledge data" as the extraction Workflows' tail and as a Workflow (`accept_results`) for results no Workflow decides, acceptance subjects in D, the free decisions route removed (Q8); [knowledge-data, As built](../components/knowledge-data.md#as-built-the-two-lenses-and-acceptance-as-a-step-documents-and-lenses-2026-10-28) | 11–18 |

Slice 2 comes before 3 because 3 reuses its step-command pattern, review subjects and
outcome notices; one owner should build both. Inside slice 3, the per-result decision
step of 3d can go first if MVP 3's bar (D10: per-result impact decisions in the UI) needs
it soonest. Total: 22–36 days of effort; some work overlaps.

## 4. Alternatives and consequences

- **ADR-0026 as first drafted** (change-set review and merge only): rejected by D1; data
  acceptance, release and export would stay outside the process.
- **Keep pages:** rejected by D1.
- **Q-136 A, a separate durable operation model:** its durable state, progress and recovery
  move inside tool turns (D5). Not built as a second user-visible model.
- **Q-136 C, in-memory background work:** rejected; work is lost on restart.
- **Q-136 D, synchronous guarded requests:** replaced for these actions. Its
  read-after-uncertain-response behaviour stays during rollout.

Consequences: Threads become the record of the whole pipeline, from proposal to release.
The Reviews and Data pages lose their own write paths. Acceptance needs amendments to the
Threads, processes, workflows, reviews and knowledge-data specs, and to the MVP
acceptance scenarios that end with “a curator merges it on the review page”. ADR-0015's
connector execution of item tools is unchanged; Q-137 is separate.

## 5. Decisions

**Answered on 2026-10-26** ([Intent26]): D1 chose this widened scope with its
sub-questions. The former ADR-0026-Q1 (review and merge as steps), Q2 (Reviews as a view,
including outside proposals), Q3 (merge without the curator's PC online), Q4 (input waits;
interrupt only at safe boundaries) and Q5 (keep old data and pinned versions) are
therefore answered “yes”. D2 decided that the participant's person step is the
annotation review. D3 went to [ADR-0028].

**Still open for Johannes:**

1. **ADR-0026-Q6 · Send-back loop.** Should a review step's send-back make the proposal
   step due again on request, with the comment as input? **Recommend yes.**
2. **ADR-0026-Q7 · Where a release lives.** Its own Workflow “Release the knowledge data”,
   or a tail on each extraction Workflow? **Recommend its own Workflow**: members come from
   many Threads.
3. **ADR-0026-Q8 · Old write routes.** Keep them as thin adapters that act through the
   step, or remove them? **Recommend adapters**, guarded by the write-route ratchet.
4. **ADR-0026-Q9 · Outside the process.** Comments, issues, curator assignments and
   project settings stay page actions. **Recommend yes**: they do not change the data
   model.
5. **Accept this revision**, so slices 2 and 3 stop being provisional.

## 6. Option A, accepted by Johannes 2026-10-27

Johannes, 27 Oct, late afternoon: "Yes agree with recommended (A)" ([his words][Intent27]).
The options and their analysis are in `.local/ux-review/adr-0026-gaps/report.md`. This
section adds to D4 and D5 and changes no earlier decision.

**Decision.** Each window is closed by one conditional write to the document that owns the
guarded state. Nothing else is written until that write has succeeded. What other stores
need is written after it, under stable keys, so writing it again changes nothing. No
MongoDB transactions and no transaction port: the same code runs on a standalone MongoDB
(light mode) and on a replica set.

| Window | Owner | The one conditional write | Written after it, idempotently |
|---|---|---|---|
| **S1** · B's merge decision after the fence check | B (reviews) | The merge decision, B's durable merge intent, goes into the change set's record, conditional on the record's revision. Admitting a newer fencing token changes the revision, so a holder whose claim was taken over cannot write it. One merge intent per head. | The decision's copy in `content_review_decisions`, under the decision's own ID |
| **S2** · C's result after the claim check | C (tool turns) | The checked result goes into the turn's record (`recorded_run`), conditional on the claim's token, on no result kept yet, and on no result entry yet. A connector's turn writes it on no claim. | The `step_output` entries, the proposal (keyed by turn and output, so it is opened once), the `tool_turn_finished` entry, the turn's final state. `recorded_run` is cleared then. |
| **Human review** · B's decision before C's answer | B, then C | B writes the decision in the same record write as its transition (send-back, scrap) or alone (approve), with the Thread answer's key and the request it answers. | The answer entry under the same key, for that request only. Repeating the answer decides once. |
| **D4** · B's outcome before C's notice | B, then C | B saves each outcome's notice, and each decision a Thread answer carried, in the change set's outbox, in the write that records it. | C writes the notices and answers, then confirms them to B, which drops them. |

**The outbox.** `undelivered_outcomes` and `undelivered_answers` on the change set's record
are its outbox. The event `ChangeSetOutcomeRecorded` stays the fast path. Each process sweeps
the outbox at startup and every maintenance round: it copies decisions a stop left in a
record, then delivers what is undelivered. A notice or answer is keyed, so delivering it
again is harmless, and a caller whose answer another process delivered first gets that
entry. Any process can deliver another's, so this already works across processes. An
answer whose request no longer waits (a skip or close came first) is dropped from
the outbox; B's decision stands, and its outcome reaches the Thread as a notice.

```mermaid
flowchart LR
  A[B: decision or intent<br/>in the fenced record] --> B[B: copy to the decision log]
  B --> G[Git: exact-head merge]
  G --> R[B: merge in the record<br/>plus outcome in the outbox]
  R --> N[C: notice, then confirm]
  T[C: result in the token-guarded turn] --> E[C: entries, then the record]
  G -. a stop: reconcile .-> R
```

Each arrow is a separate write and can fail. Each box after the first conditional write
is repeated safely.

**What stays open.**
- **Git.** A holder can pass B's fence, stall past its lease and still complete the Git
  merge. The exact-head merge, the atomic ref update and the next merge call's
  reconciliation are unchanged. No MongoDB pattern includes Git.
- **Human review, skip or close first.** A skip or close that reaches the log between B's
  decision and the answer ends the step. B's approval or send-back stands, and the
  request reports a failure. Making the two one decision needs a transaction across B's
  and C's documents, or a reservation of the step before B decides. Neither is built.
- **Other built-in tools** (batch, memory cleanup) are still recorded interrupted after a
  takeover when they kept no result. Their owners do not reconcile effects (D5).
- **Live delivery** stays in one process (T-15). The outbox makes notices durable, not live.
- **Visibility.** A decision left in a record by a stop is invisible to review lists until
  the next call on that change set or the next sweep copies it.

**Migration.** No data migration. Old documents read as before: every new field has a
default (`pending_decisions`, `undelivered_outcomes`, `undelivered_answers` on change sets,
`answer_key` and `answered_request` on decisions, `recorded_run` on turns). Tool proposals
now carry the change set's `client_key`, which old change sets lack. Outcomes recorded before the outbox are
still covered by the startup reconciliation of open Threads. A server older than this one
cannot read a record that holds the new fields, because stored documents refuse unknown
fields, so a rollback needs those fields removed. New indexes are created at startup: three
on the outbox fields, and a unique partial index on (change set, answer key) for decisions.

**Document size.** `pending_decisions` holds a decision only until it is copied, normally a
few milliseconds; a merge decision lists the covered items, about 60 bytes each. The
outbox lists are integers and short keys, dropped once delivered. `recorded_run` is bounded
by `threads.tools.maximum_inline_output_bytes` (256 KiB by default): a result whose outputs
break the declaration is kept without them. It is cleared once the result entry is recorded.

Built on `wt/transactions-a` (2026-10-27).

[Intent27]: ../sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon
[Intent25]: ../sources/johannes-intent-2026-10-25.md#evening-rehearsal-open-questions-q-136-to-q-139-videos
[Intent26]: ../sources/johannes-intent-2026-10-26.md#answers-to-the-decisions-d1d16-docsdecisions-pending-2026-10-26md
[Questions]: ../open-questions.md#q-136--long-corpus-review-actions-as-durable-operations
[ADR-0007]: 0007-thread-log-and-agent-sessions.md
[ADR-0008]: 0008-steps-and-workflows-as-pinned-definitions.md
[ADR-0021]: 0021-the-process-library-is-a-governed-data-model.md
[ADR-0022]: 0022-hosted-workspaces-and-a-source-control-port.md
[ADR-0025]: 0025-write-back-from-companion-apps.md
[ADR-0028]: 0028-who-may-merge-their-own-change.md
[ADR-0029]: 0029-the-process-data-model-is-its-own-project.md
[Knowledge]: ../components/knowledge-data.md#k-9--instance-data-a-second-kind-of-extraction-result-m3-4-q-113-q-118
[Reviews]: ../components/reviews.md
[Rules]: ../../server/src/dmw/content/reviews/rules.py
[ReviewService]: ../../server/src/dmw/content/services/reviews/reviews.py
[SourceUpdates]: ../../server/src/dmw/threads/services/thread_actions/source_updates.py
[ReviewPage]: ../../frontend/src/features/reviews/page/ReviewPage.tsx
[CorpusImpactReview]: ../../frontend/src/features/importProposals/CorpusImpactReview.tsx
