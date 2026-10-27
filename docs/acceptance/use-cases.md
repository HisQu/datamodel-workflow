# Acceptance: use cases UC-1 to UC-10

**Status:** first walk, 2026-10-21, lane h4. To be repeated after Johannes's own use of DMW
and the fixes that follow.

Each use case of [requirements §5](../requirements.md#5-use-cases) with its FR rows, how it
is verified, and what the walk found. The walk used the app, not the API, wherever a page
exists, and followed the [help](../../frontend/src/features/help/content/en/start.md). Every
broken behaviour is listed under [Findings](#findings) with steps to reproduce. Nothing
in the app was changed for this report.

## How it was walked

- **Stack:** a disposable stack on one Windows PC: own MongoDB container, server and web
  app from a snapshot of `v2` HEAD (after `a5896f2a` split view and `5814bbb4` tool
  consent message), the connector from the working tree. Fictional data only: the MVP 1
  seed (project `demo`, the Valdoria register), the text-corpus starter (project
  `texts`) with three invented letters, the fictional curator Ada Curator and an invited
  contributor Ben Contributor.
- **Agent:** Codex through the connector with the PC user's own login, permission profile
  `dmw_tools_only`. About ten agent turns.
- **Not walkable here, by design or environment:**
  - Tool steps (for example *Prepare the entry*, which expands abbreviations) need the PC
    owner's consent; the walker does not give it. *Modelling mode* and *Extraction mode*
    start with such a step, so model changes from the modelling Workflow were not walked
    live; UC-7 built an extraction Workflow without it instead.
  - Claude Code: the adapter answered `Authentication required` with the login available
    to the walker's shell. Not an app fault, but see [F-2](#f-2).
  - Email: DMW sends no mail in the MVP, so the invited contributor could not confirm
    their address and sign in; the two-person live Thread was not walked.

## Matrix

Status: **works**, **partly** (works with a gap or a fault on the way), **broken**, **not
built** (designed in, after the MVP).

| UC | FR rows | Verified by | Status | Notes |
|---|---|---|---|---|
| UC-1 Start a project: import a corpus, choose segmenting, link modules | FR-CORPUS-1 to 4, FR-MODEL-8 | Walk + guide 1.2 to 1.4: **Sources → Import documents → New corpus…** with a user-written rule (address, paragraphs), 3 letters, one new corpus version; documents open at their exact version. Tests: `server/tests/content/corpus/test_segmentation.py::test_flat_corpus_is_one_segment_per_document`, `::test_register_entry_splits_into_head_and_numbered_subentries`; `test_corpus_import.py::test_reimport_rehashes_only_the_changed_document`, `::test_old_references_open_their_exact_text_after_later_changes` | partly | Import and segmenting work. Importing into the starter's input-segmented corpus fails with an unhelpful message ([F-6](#f-6)). Linking existing modules (OM-P-2/3, *Import pinned ontology modules*) was not walked: it starts with a tool step. |
| UC-2 Work bottom-up with the agent in a Thread | FR-THREAD-1, 7, 9, FR-MODEL-7, FR-WF-1, 4, FR-CONN-1, 5, 6 | Walk + guide 1.5 to 1.10: pairing, **Start a Thread with this document**, **Go live…**, the agent annotated 4 persons through `submit_annotations`, the human step **Confirm**, the change set merged. The context-size assertion was needed first and went through review. Tests: `threads/test_runner_decisions.py::test_talk_between_humans_causes_no_model_call`, `::test_an_addressed_message_gives_a_reply_turn_covering_it`; `api/test_content_annotation_routes.py::test_an_annotation_change_set_names_the_document_by_its_key` | partly | The loop works. The review step cannot correct marks ([F-7](#f-7)); results show raw IDs ([F-8](#f-8)); the Thread does not link the annotation change set ([F-10](#f-10)); an agent failure loses its reason ([F-2](#f-2)); the connector can crash on start ([F-1](#f-1)). |
| UC-3 Competency questions, checked as SPARQL | FR-MODEL-3, 4, FR-DATA-7 | Walk + guide 3.2: *Draft competency questions*: the agent proposed two questions with SPARQL and flagged one it could not express; **Keep them for review**; the check step reported 2 failed, 7 passed. Tests: `data/test_check_engine.py::test_competency_question_passes_or_fails_against_its_expected_result`; `content/test_question_imports.py::test_maps_native_csv_and_versions_provenance` | works | Check rows do not name their question ([F-9](#f-9)). The CQ Manager import was not walked (no page; a command, see the [demo walkthrough](../demo/2026-10-21/README.md#import-competency-questions-from-the-cq-manager)). |
| UC-4 Collaborate in a shared Thread; hand off or fork | FR-THREAD-3 to 6, FR-ACCESS-1 | Walk + guide 3.9: **More → Hand off…** offers *Pass the host role* and *Offer a fork* to the invited member. Invitation accepted on `/invitation`. Tests: `threads/test_thread_log.py::test_many_concurrent_writers_produce_one_gap_free_order`, `::test_fork_continues_numbering_and_refers_to_its_parent`; `threads/test_host_offers_and_route_options.py::test_an_offer_is_listed_for_its_recipient_until_decided_or_expired` | partly | No page to invite people or add project members ([F-11](#f-11)); the invitation had to be made through the API. The two-person live conversation and accepting an offer were not walked (no mail, see above). |
| UC-5 Review a change set: conflicts, discuss, merge, send back, scrap | FR-VERSION-1 to 7, FR-MODEL-1, 2, 5, §6.10 | Walk + guide lesson 2: inbox, decision bar, outline, checks and conflict levels, a possible duplicate with *Keep new / Merge into / Drop new* and field choices, marks, **Approve** and **Merge this version** (six change sets merged), the **Request changes** panel. Tests: `content/test_reviews.py::test_merge_needs_every_touched_items_curator_on_the_reviewed_head`, `::test_a_new_commit_makes_earlier_approvals_outdated`; `content/test_conflict_check.py::test_renaming_a_class_used_by_an_example_and_a_question_is_a_conflict`; `content/test_term_candidates.py::test_merge_into_rewrites_every_use_in_the_change_set_in_one_commit` | works | *Apply* on a duplicate, sending back and scrapping were opened, not completed. The duplicate's change set was made through the REST route an agent's tool uses, as the modelling Workflow needs tool consent. |
| UC-6 Fork at an output, continue on other versions; save as Workflow | FR-THREAD-2, FR-WF-2, 3 | Walk + guide 3.4, 3.5: after a new label list version, **Fork** with *newest versions*, **Run** on annotate: the fork marked persons and places, the original stayed. **More → Save as Workflow** proposed "Annotate persons and places" for review. Tests: `threads/test_runner_decisions.py::test_nothing_runs_at_a_fork`; `content/test_workflow_saving.py::test_a_thread_path_becomes_pinned_definitions_linked_to_its_entries` | works | In the fork, the review step does not start after a rerun; this follows FR-THREAD-2 ("nothing reruns by itself"), and the guide says to press **Run**. |
| UC-7 Bring in a research workflow, fit it, automate it | FR-WF-1, 2, 4, 5 | Walk + guide 3.1, 3.3: Workflow graph; *Improve this process* built "Extraction from the entry text" from existing steps (15 tool calls, validated), merged, then used on V12/0001 and in a batch. Tests: `api/test_process_authoring_routes.py`; `threads/test_process_mcp_tools.py` | works | |
| UC-8 Vet on a few documents, then run on many | FR-WF-5, 6, FR-DATA-1, 2 | Walk + guide 3.6: the vetted Thread's **Run on many documents** on two documents, two at once: both items ran and recorded tokens. Tests: `threads/test_batch_runs.py::test_an_offline_connector_pauses_the_batch_and_its_return_resumes_it`, `::test_a_server_restart_mid_batch_repeats_no_turn` | partly | *Skip them: review at the end* is not honoured ([F-3](#f-3)); the batch header mislabels the corpus version ([F-4](#f-4)). The orchestrator that plans a large run (FR-DATA-2) is designed in, after the MVP: **not built**. |
| UC-9 Export and exchange data | FR-DATA-3, 4, 5 (forward), 7 | Walk + guide 3.7, 3.8: extraction result with provenance per statement, **Accept into the knowledge data**, **New dataset**, version 1, **Export** as N-Quads or TriG (293 quads), **Open in ResearchSpace** (with a configured link pattern). Tests: `data/knowledge/test_datasets_and_exports.py::test_only_accepted_results_enter_a_version_and_a_version_never_changes`, `::test_an_export_pushes_every_graph_and_a_failure_is_recorded` | partly | Creating a version shows an error although it succeeded ([F-5](#f-5)). Pushing to a target was not walked (none configured; see the [exchange guide](../demo/2026-10-21/exchange.md)). Data coming back and FactGrid: **not built** (after the MVP). |
| UC-10 Find past Threads and reference them | FR-THREAD-8 | Walk + guide 1.11: **Search Threads…** in the Threads list; **Copy reference** on an entry. Tests: `threads/test_thread_search_pages.py::test_pages_cover_every_hit_once_and_end_without_a_next_offset` | partly | An agent finding and quoting an earlier Thread (the FR's acceptance criterion) was not walked. |

## Findings

Each finding: what happens, steps to reproduce, what was expected. Severity: **high**
blocks a use case, **medium** misleads or loses information, **low** cosmetic or wording.

### F-1

**The connector exits when it cannot delete a probe folder (high).** On Windows,
`refreshAgentModels` removes its probe folder in a `finally` block
(`connector/src/capabilities/agentProbe.ts:113`, the same at `:81`). When the folder is
still locked, `rmSync` throws `EPERM`, nothing catches it, and Node ends the process.

1. Windows, a `connector.toml` with `[agents.codex]` (profile `user`, restrictive mode
   `read-only`), paired with a server whose project has unknown models for that agent.
2. `node connector/dist/cli/main.js run --config <file>`.
3. Within about 20 seconds the process exits: `Error: EPERM, Permission denied:
   …\connector-data\probe-folders\probe-XXXX` at `refreshAgentModels`. Seen on four of five
   starts, also with `maxRetries: 3` (after rebuilding `dist`).

Expected: the connector logs the leftover folder and keeps running. Starting Node with
`--unhandled-rejections=warn` kept it alive for the rest of the walk.

**Status: fixed** (h24, 2026-10-21). Cause: Node 24's `rmSync` throws `EPERM` at once on
Windows and ignores `maxRetries`; Codex's children (`node_repl.exe`, `grep.exe`) hold the
folder as their working folder for up to about a second after `taskkill`; and the throw
came out of a background promise, which ends Node. Now the tree is killed before the
adapter's input closes, folders are removed with the retrying `fs.promises.rm`, a folder
still held is logged (`probe_folder_left`) and removed at the next probe or start, and a
probe that throws reports the agent as failed. Proof on this PC with Codex: the old build
threw in 2 of 15 rounds, the new one in 0 of 20 (two probes per round); and
`dmw-connector run` with Codex, paired with a disposable stack, stayed up in 8 of 8 starts
of 35 seconds, leaving no probe folder. Tests:
`connector/test/storage/folderRemoval.test.ts`, `capabilityReporter.test.ts::leave the
connector running when a probe throws`.

### F-2

**An agent's failure reason is dropped (medium, NFR-5).** `acpTurnRoute.ts:179` catches
the prompt error without looking at it and reports "The agent returned an error or
exited", with empty `details`; the connector log only says `outcome: failed`. The probe
path maps an authentication error to `not_logged_in`; the turn path does not.

1. Connector with `[agents.claude-code]`, profile `user`, on a PC where the adapter cannot
   use the login (the ACP prompt answers `-32000 Authentication required`).
2. Put a Thread live on Claude Code and run any agent step.
3. The Thread shows "The agent failed … The agent returned an error or exited."

Expected: "The agent is not logged in" with the step to fix it, as the probe already
knows.

**Status: fixed** (h24, 2026-10-21). The connector names the reason of a failed prompt
(`not_logged_in`, `usage_limit`, `model_unavailable`, `context_too_long`, `network`,
`exited`, `error`) in words with the step to take, adds the agent's own message with keys,
tokens and local paths removed, and logs `acp_prompt_failed` with the reason and the
agent's error code. A login request marks the agent not logged in, as the probe does, and
the Thread now shows the connector's reason for *Agent not available* too. Tests:
`connector/test/routes/agentFailure.test.ts`, `acpTurnRoute.test.ts::keeps a login request
during the prompt…`, `::names the provider's refusal…`.

### F-3

**Batch: "Skip them: review at the end" leaves items waiting (high for UC-8).**

1. Project `demo`, a Thread on V12/0001 with *Extraction from the entry text*, run and
   confirmed (vetted).
2. **More → Run on many documents**: *Chosen documents* `V12/0002`, `V12/0003`, **Show
   what it runs on**, *At once* 2, *Steps that need a person*: **Skip them: review at the
   end**, *Proposals*: change sets of N. **Start the batch**.
3. Both agent turns complete. The batch shows "Waiting for a person: 2 of 2" and stays so
   (checked for more than 90 seconds). `GET /api/batches/{id}` has
   `settings.human_steps = "skip"` and `counts.waiting_for_human = 2`.

Expected ([workflows.md](../components/workflows.md), batch runs, "Human steps"): the
batch skips each waiting human step and the items finish. The unit test
`threads/test_batch_runs.py::test_human_steps_wait_in_the_queue_or_are_skipped_for_review_at_the_end`
covers the rule with fakes; the live path differs.

**Status: fixed** (h24, 2026-10-21). The walked Workflow ends, like the library's
extraction Workflow, in an optional `on_request` step (`assistant`). Once the review was
skipped, that step was due and waited to be started; the batch counted it as waiting for
a person but skipped only human steps waiting for an answer. `skip` now skips a due
`on_request` step too (provisional; [workflows.md](../components/workflows.md), batch
runs, "Human steps"). Test:
`threads/test_batch_runs.py::test_skipping_for_review_at_the_end_also_skips_an_optional_step_that_waits_to_be_started`.

### F-4

**Batch header names the corpus version "Workflow" (low).** On the batch page of F-3
the header reads `Workflow · 01a15d1f-ca06-…@1e017184…`, which is the batch's
`corpus_version`; its `workflow` is `01a15d78-24fd-…@4fee7df4…`. Expected: the Workflow's
name, linked, and the corpus version labelled as such.

**Status: fixed** (h24, 2026-10-21). The header reads "Workflow: <name> @<version>"
(linked) and "Corpus version: @<version>" with a button that copies the full reference.
Not walked live (no batch on the fix's stack); eslint and the type check pass.

### F-5

**Creating a dataset version reports an error although it worked (medium).**

1. **Data → New dataset**, fill in title, licence, keywords, **Create dataset**.
2. On the dataset page, **Create version 1 with 1 result**.
3. The page shows "The server's answer could not be read … (HTTP 201)". The console says
   `JsonContractError: Expected core ontology to be a JSON object`
   (`frontend/src/api/data/knowledgeDataDecoders.ts:338`).
4. Reload: version 1 is there and exports.

Expected: the new version appears without an error. The decoder and the 201 response
disagree on `core_ontology`.

**Status: fixed** (h24, 2026-10-21). The shipped provenance mapping names no core
ontology, so `release.mapping.core_ontology` is `null`; the web app's decoder now reads it
as optional. Test: `frontend/src/api/data/knowledgeDataDecoders.test.ts`.

### F-6

**Import into an input-segmented corpus: the form does not say segments are needed, and
the error does not say where (medium, NFR-1).**

1. Project from the text-corpus starter (`just seed-text-corpus`), **Sources → Import
   documents**, corpus *Text documents*.
2. Choose a JSON Lines file of `{"key","text","metadata"}` lines, as the hint describes.
3. **Import** is refused: "Each line must be one JSON object with a key and a text … The
   explanation below names the line. Server explanation: 3 document(s) have segments that
   do not fit their text." No line or key is named.

Expected: the hint says this corpus takes its segments from the file and shows the
`segments` field; the error names the documents. **New corpus…** with a rule works.

**Status: partly fixed** (h24, 2026-10-21). The error now names the first document and
what is wrong ("… The first is letter-001: this corpus takes its segments from the input
…"), and the details list up to the reported maximum. Still open: the form's hint does
not say that this corpus takes its segments from the file. Test:
`content/test_input_segments.py::test_a_corpus_cut_by_rules_refuses_given_segments_and_vice_versa`.

### F-7

**The annotation review step asks for corrections it cannot take (medium, FR-MODEL-7).**
The human step *Review the annotations* says "Correct wrong labels and spans, add what is
missing, remove what the text does not state. Then confirm." The step offers only
**Confirm** with an optional comment ("Confirm the result of annotations as it is").
Reproduce with any *Annotate a document* Thread (guide 1.9). Expected: an editor for the
marks, or step text that matches what the step can do.

### F-8

**Results show raw IDs instead of names (low, NFR-1).** The annotate step's result and
the human step list "4 annotations of letter-001 with labels
01a157fb-…@09422928…", and each mark with its full segment reference
(`01a15d28-…@6a1b723f…#paragraph.1`). Expected: the label list's name and the segment's
name (`paragraph.1`), with the IDs one click away.

### F-9

**Check rows do not name their competency question (low).** In the review and in the
Thread's check step, a failing question reads "Question: Expected at least one result, got
none." twice, with no question text or ID (guide 2.6). Expected: the question's text,
linked to it.

### F-10

**The annotation Thread does not link its change set (low).** After **Confirm** in
*Annotate a document*, the Thread ends with "Workflow completed."; the change set
"Annotations of letter-001, from step annotate" exists under Reviews but is not linked.
The *Draft competency questions* and *Improve this process* Threads do show "Proposed a
change set · Open the review". Expected: the same link here.

### F-11

**No page to invite people or add project members (high for UC-4).** The API has
`POST /api/accounts/invitations` (with project membership) and
`/projects/{id}/members`; the web app only accepts invitations (`/invitation`) and lists
members. The Projects page shows projects but no members. Reproduce: sign in as the first
administrator and look for any way to invite a colleague. Expected: an invitation form
for administrators, and member management per project. After accepting, the invitee is
told to confirm their email; the MVP sends no mail (not further verified).

**Status: partly fixed** (h24, 2026-10-21; built provisionally, awaiting acceptance: it
decides who may invite, as the server's `manage_accounts` and `manage_members` allow).
**Projects** now shows the chosen project's members to those who manage them, with *Add
someone who has an account* and *Invite someone new to this project*; administrators also
get *Invite someone to DMW* with the account role. DMW sends no mail, so the form shows
the acceptance link once to copy (`/invitation#token=…`, which fills in the token).
Walked on a disposable stack. Still open: an invitee who accepts stays
`pending_verification` where no mail is delivered (the server requires the invitee's own
email verification, `test_invitation_requires_own_signup_verification_and_installation_approval`);
a question for Johannes. Tests: `frontend/src/api/invitationsApi.test.ts`.

### F-12

**Dialogs are not marked as dialogs (low, accessibility).** `ui/overlays/ModalShell.tsx`
renders plain `div`s without `role="dialog"`, `aria-modal` or a label, so screen readers
and keyboard users do not know a dialog opened (Start a Thread, Go live, Fork, Hand off,
batch). Expected: a dialog role with its title as the label, and focus moved into it.

**Status: fixed** (h24, 2026-10-21). `ModalShell` renders `role="dialog"`,
`aria-modal="true"`, `aria-labelledby` its title, moves focus into the dialog when it opens,
and closes on Escape unless closing is disabled. Checked in the app on *Start a Thread*. No
unit test: the web app's tests run without a DOM.

### Build: live validators reported stale

**Status: fixed** (h24, 2026-10-21). The production build (`npm run build`, part of
`just check`) refused a snapshot of HEAD: "validators.mjs is stale". The committed file
was current; the snapshot linked its `node_modules`, and esbuild named each bundled module
by the link's real path. The generator now keeps linked paths as written
(`preserveSymlinks`), and a stale file is reported with its first differing line and the
command that fixes it (`npm --prefix frontend run live:validators`).

### Observations, not faults

- The Ontology page's *Versions* list shows every project content version, including
  capability overrides and Workflows, since all items share one repository. A reader may
  expect only model changes.
- The first administrator curates every kind in a new project (the provisional
  `creator_curates` default, AUD-49); the guide says so in plain words.

## The guide's steps and their use cases

| Lesson step | Use cases |
|---|---|
| 1.1 Sign in | (FR-ACCESS-1) |
| 1.2 to 1.4 Project, import, read a document | UC-1 |
| 1.5 to 1.9 Connector, Thread, go live, annotate, check | UC-2 (1.7 also UC-4) |
| 1.10 Talk in the Thread | UC-2, UC-4 |
| 1.11 Find it again | UC-10 |
| 2.1 to 2.11 Propose, review, duplicates, merge, send back | UC-5 (2.3 also UC-2, 2.6 also UC-3) |
| 3.1, 3.3 Read a Workflow, change the process | UC-7 |
| 3.2 Competency questions | UC-3 |
| 3.4, 3.5 Fork, save as Workflow | UC-6 |
| 3.6 Run on many documents | UC-8 |
| 3.7, 3.8 Accept data, dataset, export, ResearchSpace | UC-9 |
| 3.9 Hand off | UC-4 |
