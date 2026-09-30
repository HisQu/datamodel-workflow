# Workpackage9a: Inbox interface and linked-record discussions

Delivery order and completion tracking: [Refactor completion plan](RefactorCompletionPlan.md).

Current execution status and delivery order: [Refactor completion plan](RefactorCompletionPlan.md).
Historical implementation note (not current status): authorized intermediate prototype on `refactor/datamodel-workflow`,
2026-09-23. This package follows WP9 and prepares WP11 without renumbering the
existing workpackages. Automated and local browser checks passed; historian
approval and real Core generation remain separate rollout evidence.

**Methodology review (2026-09-24):** this is durable request capture, a readable
conversation and an annotation review slice, not completed Mode A design. The
conversation-first correction below is implemented and locally checked; those
checks do not establish historian approval or the
[overall methodological goal](refactor_plan.md#methodological-purpose-and-acceptance).

Johannes requested a working interface baseline for Patrick. This supersedes the
earlier decision to leave all inbox implementation to Patrick; Patrick can refine
the delivered baseline and still owns coordinated consumer migration in WP13.
The original Regest, Ontology and Split views remain available.

## Intent and navigation

**Threads** sits beside Regest, Ontology and Split, using the existing shell,
theme, branch selector, authentication and language settings. Linked records
appear at left, existing work or discussion in the center, and the thread list
at right. A record's **Threads for this record** action
opens the same inbox filtered to that record; the filter is visible and removable.
Opening a linked record returns to the existing Regest viewer.

Starting from a record preselects it in the new-thread form. An **Annotation**
thread starts with 1–20 records; a **Datamodel discussion** starts with 0–20.
The user can add records, describe the request, and save without a provider call.
The saved request is real persisted work while Core activation is pending.
Notes are persisted user messages, not AI responses. Annotation generation is
a separate explicit action for one selected linked record. Loading, empty,
unavailable, running, review, conflict and terminal outcomes each need a clear
next action.

One thread can discuss **many records**, and one record can belong to **many
threads**. This was explicitly confirmed by Johannes during this package. Here a
Petentenvita means the existing record in the Regest viewer; no separate person
identity or automatic cross-record identity merge is introduced.

## Data contract and ownership

- WP5's thread remains the single authority for its owner, project, branch,
  linked document references, user intent, attempts and review state. A link is
  identified by project/corpus/document ID, so connected-thread discovery includes
  earlier source revisions of the same record without merging different corpora.
- The linked-record set is many-to-many and updated with expected revisions.
  Source references are loaded and checked by the server. The browser cannot
  claim a source hash or another owner's records. There is no parallel inbox store.
- A discussion's linked records and an execution's inputs are distinct: attempts
  retain exact immutable document revisions, ontology closure and prepared prompt.
  Updating discussion links cannot rewrite old attempts or accepted provenance.
- The current annotation stage acts on one explicitly selected linked record.
  The interface must not imply it has analysed all linked records. Multi-record
  ontology discussion and intent-to-CQ generation remain WP11's execution work;
  this interface's record relationship already supports them.
- One owner reviews their own work. No assignment system, team approval chain,
  fake assistant responses or second event/progress mechanism is added.
- Before WP11 modelling executes, pin the selected source revisions, starting
  closure, owned module boundaries and configured task. Saving links or appending
  notes does not itself establish interpreted intent, source evidence or a CQ.
  Prototype choices `annotation|datamodel` and RG ID inputs are a bounded first
  consumer; WP11/16 extend the existing task/config contract rather than hardening
  those choices into the platform's permanent workflow.

## Conversation-first correction (implemented baseline)

The existing source viewer and annotation editor remain intact. Threads now renders
the full saved initial request and later user messages from ordered `thread_items`,
with author and time. Draft/check references appear compactly; technical activity
can expand within the same chronology. There is no second message store. The one
message composer sits below the timeline and says plainly that saving a message
does not produce an automated reply. WP11 supplies real modelling replies and
same-thread corrections; WP14 adds compaction and session optimizations.

Linked-record navigation and editing sit at left. A run names one selected record;
other links remain discussion context, not claimed analysis inputs. The right list
shows a concise title, latest saved user-message preview, record context, recency
and actionable status. Its bounded `q` search runs on the server across saved
messages, thread IDs and linked record IDs within owner/project/branch scope; it
can find matches beyond the loaded page. Visible threads refresh at bounded
intervals and on focus/reconnect; failed reads offer Retry. Unsent message text
and timeline scroll position stay in bounded memory per owner, branch and thread
when switching threads or views. Logout/account change clears that memory. Unsent
text does not survive a full browser reload.

### Line-by-line review of the earlier screenshot

| Earlier line/control | Purpose | Delivered disposition |
|---|---|---|
| Existing view, branch, language, theme and profile controls | Global navigation/context | Kept in the shell; their labels are not repeated in the conversation. |
| Linked records and record IDs | Return to the source material | Kept at left with link editing and an action back to the existing source viewer. A separate preview fetch was not added. |
| Threads inbox | Announces the already-selected view | Removed the duplicate center heading. |
| Petitioner or witness? | Identifies the discussion; derived from the first request | Kept as a concise title; the full original message also appears in the timeline. |
| Needs input | Exposes the stored state | Hidden for a saved idle discussion; attention status appears when an action is needed. |
| Datamodel discussion | Describes the task | Kept in task selection; repeated center metadata was removed. |
| Branch: main | Identifies the working branch | Removed here because the topbar already supplies it. |
| Updated: date and exact time | Shows recency | Replaced by quiet message times and list recency. |
| Manage linked records | Changes source context | Moved next to the linked records with accessible add/remove controls. |
| Discussion saved. | Confirms persistence | Removed the permanent banner; the saved request or message appears in the timeline. |
| Datamodel generation is not available yet. | Honest capability boundary | Kept a concise explanation by the message composer; no permanent banner above the conversation. |
| Refresh, in center and list | Fetches current server state | Replaced normal refresh controls with bounded visible/focus/reconnect refresh and Retry on read failure. |
| Notes | Groups later user messages | Removed the artificial split from the initial request. |
| Compare how the roles are expressed… | Actual user contribution | Kept as a dated, attributed message in the timeline. |
| Add a note / Save note | Labels message composition twice | Replaced with one accessible message composer and a truthful Save message action. |
| History (2 items) | Reveals event timestamps and types | Message content is visible directly; technical activity is compact and expandable where useful. |
| Threads / New | Navigates and starts work | Kept a compact list heading and new-thread action. |
| Find in loaded threads | Describes a limited client-side filter | Replaced with bounded, scoped server-backed search over saved messages, thread IDs and source IDs. |
| List title / IDs / task · status · date | Identifies a thread but repeats metadata | Uses title, latest message excerpt and quiet recency, with source IDs and actionable status where useful. |

Thread discovery must work beyond the loaded page without fetching every transcript.
Use bounded, owner/project/branch-scoped queries and one derived list summary from
stored items. Search results must not leak messages across scopes. T3's useful
patterns are its [readable message timeline](https://github.com/pingdotgg/t3code/blob/main/apps/web/src/components/chat/MessagesTimeline.tsx)
and [message search with expandable work details](https://github.com/pingdotgg/t3code/blob/main/docs/user/thread-sidebar.md),
not a mandate to copy its entire interface or implementation.

Acceptance for this correction: reload preserves the original request and two
later messages in order; selecting another thread preserves unsent work; a match
outside the first loaded page is discoverable within the authorized scope; work
details can expand without obscuring the discussion. The existing record view,
many-to-many navigation and concurrency/conflict tests must still pass. Automated
tests and local browser checks cover the delivered correction; historian approval,
real assistant replies and Mode A execution remain separate WP11 rollout work.

The local browser check exercised saved-history reload, returning to the source
viewer, unsent draft preservation and message search at 1440, 986 and 375px with
no horizontal overflow. The frontend suite passed 72 tests and the production
build passed. This is implementation evidence, not historian acceptance.

## Implemented HTTP contract

All routes below use `/api/threads` and the authenticated owner. Project and
corpus come from server settings; linked source IDs are loaded on the server.

| Action | Contract |
|---|---|
| Save | `POST /intents` accepts `thread_id`, `task` (`annotation` or `datamodel`), `branch`, `intent` and `document_ids`. An identical create retry returns the existing thread even after link or source changes. |
| Find | `GET /?branch=&document_id=&status=&q=&after=&limit=` returns bounded pages ordered by newest activity (`updated_at`, then thread ID). `q` searches persisted user messages, thread IDs and linked source IDs within owner/project/branch scope. `after` is the last server row's thread ID. Document matching uses exact project/corpus/document ID across revisions. Each row includes `intent_preview` and the latest saved `message_preview`. |
| Link | `PUT /{id}/documents` accepts `expected_revision` and the full `document_ids` set. It keeps unchanged exact references and audits each change. A pending draft target cannot be unlinked. |
| Discuss | `POST /{id}/messages` accepts `expected_revision`, `message_id` and `text`. It appends a user note in `needs_input`, `needs_review` or `failed`; the same ID/text is idempotent and a changed text conflicts. |
| Run | `POST /{id}/run` accepts `expected_revision`, `target_document_id`, `selection` and optional `personal_prompt`. It prepares one linked annotation target from saved intent and notes, then queues the existing worker. Datamodel generation is unavailable. |
| Read/review | `GET /{id}/events` replays durable items and status. Existing edit, accept, retry, copy, cancel and reject routes keep WP9's review contract. Accept returns an operation receipt, then the client refreshes the thread. |
| Preflight | `GET /capabilities` reads configuration only. `annotation_ready` means required settings are present; exact Core source closure is still checked during preparation. `datamodel_generation_ready` is false. |

Save, link, note, list and preflight make no model call. The current links live in
the thread document; attempts and prepared inputs retain immutable target refs.
Retry uses the frozen preparation and original intent item IDs, so later notes
cannot silently alter an attempt. A 409 returns current state for comparison.

## Interface and design references

The prototype preserves the existing application shell, branch selector, theme,
language settings, Regest viewer and annotation review controls. The
[ThreadsInbox](../frontend/src/components/threads/ThreadsInbox.tsx) uses a
[typed API boundary](../frontend/src/threads/api.ts), with separate list,
events, composer and detail components. URL parameters `thread` and
`thread_document` carry selection and filter. Desktop keeps the three regions;
on small screens the thread list replaces the visible discussion when opened,
while the record drawer overlays rather than compresses the work area.

[Anthropic's frontend design guidance](https://raw.githubusercontent.com/anthropics/skills/main/skills/frontend-design/SKILL.md)
supports subject-specific content, deliberate hierarchy and useful error copy.
[Linear's Inbox documentation](https://linear.app/docs/inbox) informed compact
list-to-detail navigation; its notification, read/unread and snooze model is not
the model for durable research threads. [Nielsen Norman Group's progressive
disclosure guidance](https://www.nngroup.com/articles/progressive-disclosure/)
supports showing save and discussion first, then target/model and review controls
when relevant. The [W3C complementary landmark example](https://www.w3.org/WAI/ARIA/apg/patterns/landmarks/examples/complementary.html)
supports distinct labels for side regions. Keyboard selection, visible focus,
hidden drawer controls and narrow layouts were checked locally; this is not a
full accessibility certification.

## Local acceptance to perform

Use the disposable local environment in
[RefactorLocalAcceptance](archive/RefactorLocalAcceptance-2026-09-30.md). Restart with
`.\.venv\Scripts\python.exe scripts\local_wp2.py stop` followed by
`.\.venv\Scripts\python.exe scripts\local_wp2.py start`, then sign in locally.
The checks below are the human acceptance path. Automated local browser checks
have also exercised these mechanics using the isolated reviewer account.

1. From a Regest, open Threads and verify the visible record filter. Save one
   annotation thread linked to that record and a second real record; reload and
   find it from either record. Save another thread for one record and verify both
   appear. Selecting a linked record returns to the existing viewer.
2. Add a note and a third link; reload. Use two tabs to check that a stale link
   edit conflicts without silently replacing newer work. The HTTP tests cover
   reuse of a message ID with changed text.
3. Save a datamodel discussion with no links, add a note, then add and remove
   links. Datamodel generation must remain unavailable.
4. Confirm the Core gate is explained while save, notes and links still persist
   without a provider call. When a verified Core setup exists, run one selected
   annotation target and inspect queued, draft, review and acceptance states;
   the other links must not appear as analysed targets.
5. Switch branches and reload a deep link. Inspect desktop and narrow viewports
   for readable status and labels, keyboard focus and no horizontal page
   overflow. Check that Regest, Ontology and Split still work.

[HTTP integration tests](../tests/threads/test_thread_routes.py) cover linked records,
owner scope, exact revisions, idempotency, notes, frozen attempts and conflicts.
Local browser verification covered persistence, both entry points, two threads
sharing a record, zero-record discussion, stale revisions, invalid links, lost
responses without duplicate notes, and late mutation responses after navigation.
Dark/light layouts and 375/768/986/1440px widths were inspected. The existing
source viewer and annotation editor are reused. Full Core generation, a two-branch
historian walkthrough and replacement of an already accepted result remain rollout
checks; the prototype conflicts safely on an existing accepted result rather than
silently replacing it. No paid completion or ontology publication was performed.

## Source and plan references

- [Original plan §9.1](refactor_plan.md#91-threads-documents-and-conversations),
  [§9.2](refactor_plan.md#92-data-model-in-mongodb-d8),
  [§9.4](refactor_plan.md#94-api-and-frontend-contract).
- [WP5 storage](workpackage5/StorageAndRecovery.md), [WP8 engine](workpackage8/EngineBoundary.md),
  [WP9 API/worker](workpackage9/Implementation.md), [intent/CQ workflow](IntentCQWorkflow.md).
- [App](../frontend/src/App.tsx), [Drawer](../frontend/src/components/Drawer.tsx),
  [topbar](../frontend/src/components/drawer/DrawerTopBar.tsx),
  [record content](../frontend/src/components/MainContent.tsx),
  [shared API](../frontend/src/api/client.ts), [authentication](../frontend/src/auth/AuthContext.tsx),
  [theme](../frontend/src/theme/theme.css), [annotation editor](../frontend/src/components/ner/AnnotationTextEditor.tsx).
- [Thread routes](../src/datamodel_workflow/routes/threads.py),
  [service](../src/datamodel_workflow/threads/service.py),
  [repository](../src/datamodel_workflow/threads/repository.py),
  [models](../src/datamodel_workflow/threads/models.py),
  [runtime](../src/datamodel_workflow/runtime/generation.py),
  [HTTP integration tests](../tests/threads/test_thread_routes.py).

## Design requirements

DRY: one rule, one owner; share types, API handling, validation and rendering.
Use established React/TypeScript and HTTP concurrency patterns. Prefer a functional
core with small explicit I/O boundaries, configurable limits and named operations.
Keep modules focused, normally below 500 lines; avoid speculative frameworks and
deep control flow. Separation of concerns takes priority over shaving individual
lines. Reuse and adapt existing frontend routines, preserve unsaved work, and record
the replacement boundary before removing legacy consumers. Technical checks are
not historical approval; Johannes represents both operator and historian review.
