# `just sandbox`: walks on disposable DMW stacks, as fleet jobs

A walk drives the web app headless as the fictional people of a seeded DMW and returns its
screenshots, logs and verdict. It runs as a fleet job on a host the fleet picks, never on the PC
that asks; the job brings up its own stack, restores a prepared seed, walks, and removes the
stack on every exit.

## Use

A screenshot action may add `"clip": "<CSS selector>"`, for example
`{"wait":0,"shot":"statements","clip":".statements-panel"}`. It must match exactly
one visible element wholly inside the current viewport. Missing, ambiguous or partial
panels fail the walk. `clip` requires `shot` and cannot accompany `full`.
`shots/statements.png.json` records the selector, bounds and viewport beside the PNG.

```sh
just sandbox walk scripts/sandbox_runner/walks/smoke.json   # one walk
just sandbox walk a.json b.json --commit 4010b984b           # the app at any commit (default HEAD)
just sandbox walk a.json --results DIR                       # results there instead of a new run folder
just sandbox walk a.json --dry-run                           # print the jobs, submit nothing
just sandbox walk a.json --decides "deploy batch 8 (ec645b9f5): F133 taste round"
```

`--decides TEXT` is for a walk that a pushed batch's deploy waits on, that batch's taste-round
walks included; TEXT names the deploy, as `just gate --purpose merge --decides` names a merge.
Its job is a deploy check: it ranks with merge gates under the fleet's grant (class
`deploy-check`), one per host (kind `dmw.sandbox-deploy`), so it can't crowd out other work. A
builder's own walks before hand-over, critique rounds on an unpushed branch and exploratory walks
run without it, as `dmw.sandbox` at DMW's own priority.

The walks that share a seed run as one job: one stack, one seed restore, the walks one after
another in the order given, each seeing what the ones before it did. Walks of several seeds make
several jobs, submitted and waited for as one set (`gate_runner.fleet.JobSet`): once one fails,
the set cancels the others. The job runs this tool from
the commit you run it at (committed) and tests the app at `--commit`. The command waits
(`--deadline MINUTES`, default 120), copies each job's results into
`.local/sandbox.results/<run>/<job id>/` and prints one verdict per job; exit 0 only if every walk
ran to its end. Ctrl-C cancels its jobs; `fleet why <id>` says what a job waits for. Its jobs
are owned as a gate's are: `FLEET_OWNER`, else your T3 thread. A seed with RG_data reads the justfile's `rg_data`
(`RG_DATA_DIRECTORY` names another clone).

A job's results: `summary.json` (commits, host, the seed restored or built and its seconds, and
per walk its outcome, seconds, the host's load as it started, and each segment's actions done and
the first that failed); `<walk>/shots/<shot>.png` and `failed-<segment>.png`; `<walk>/after/`
(what a walk's `after` module wrote, "After a walk"); `logs/`
(`drive-<walk>.log` with CONTROLS, URL, PAGE ERROR and CONSOLE ERROR lines, and ACTION FAILED
with Playwright's call log, `server.log`,
`web.log`, `seed.log`); `gate.log`, ending with the host's memory peak.

## A walk file

A staged fixture may declare one global provenance mapping in an adjacent app file:
`server/tests/e2e/rg_d7_world.sandbox.toml` for `staged:tests.e2e.rg_d7_world`:

```toml
provenance_mapping_file = "server/seed/rg/provenance-mapping.toml"
```

This is the only accepted key. The mapping must be an ordinary repository-relative
file under `server/seed` or `server/tests`, with no links or traversal. The app's
provenance parser validates the retained bytes before any cache lookup. One generated
configuration supplies those bytes to stage and server, including cache restores;
the declaration and SHA-256 join the cache identity and seed result evidence.
Absent descriptors retain the neutral default. The same declaration works with
`staged-over-api:`; no additional walk option is needed.

```json
{"seed": "rg-texts",
 "segments": [
   {"as": "administrator", "actions": [{"goto": "/workflows", "shot": "workflows", "dump": true}]},
   {"as": "historian", "locale": "en-GB", "width": 900,
    "actions": [{"goto": "/threads", "full": true, "shot": "threads-900"}]},
   {"actions": [{"goto": "/sign-in"}, {"fill": "…", "label": "E-mail"}, {"click": "Sign in", "wait": 1500}]}]}
```

- **`seed`:** `rg-texts` (Ada Curator, administrator; Konrad Quellenfeld, historian and
  contributor in RG and texts; RG's sample and the texts project, by the repo's own seed
  recipes), or a world of the app's own: `staged:<module>` or `staged-over-api:<module>` (below).
- **A segment** runs as its person (`as`, a name in the seed's accounts) or signed out without
  one. Its person, `locale` (default `de-DE`) and window (`width` 1280, `height` 1000) pick its
  browser context; later segments with the same go on where it left off.
- **Signing in through the form:** a segment with `as` and `"start": "signed out"` opens its
  context without signing its person in, so it can sign in on the page itself. Its context is
  never one an API sign-in touched, and the other way round. In its fills, and in any segment
  with `as`, `"@email"` types the person's email and `"@password"` the person's password. The
  password goes only into an `<input type="password">`; for any other field, the action fails,
  naming the field, and types nothing. No line, dump, verdict or error of a walk carries a
  password of the seed's accounts.

  ```json
  {"as": "member", "start": "signed out", "actions": [
    {"goto": "/login"},
    {"fill": "@email", "selector": "input[autocomplete=username]"},
    {"fill": "@password", "selector": "input[type=password]"},
    {"click": true, "selector": "button[type=submit]", "wait": 1500, "shot": "signed-in"}]}
  ```

  What this protects is a fictional account's random password, for the life of a disposable stack.
  The harm it guards against is that the password ends up in what a walk writes and people keep or
  pass on: its logs, walk.json and pictures. It is no defence against a page that attacks its own
  walk, or a seed written to defeat it. The check that the driver writes nowhere else
  (walkOutput.test.mjs) covers the files in `frontend/scripts/sandbox`; of the two modules beside them
  it imports, disposableTarget.mjs writes one line to stderr, an origin's refusal, before any account
  is read.
- **Actions:** `goto` (a path from `/`, or `@name` from the seed's pages; it stays on the
  stack's origin, and the driver takes no origin but one on this PC: F144), `click` and `hover` (a text, or
  `true` with a `selector`), `fill`, `select` (an option of a `<select>`, by its text), `press`,
  `wait`, `place` (aimed as `click`; a `PLACE` line says where it stands in the window, in px, and asserts
  nothing), and `until` (a text shows, or with `gone` no longer shows, within `within` ms; with
  `clicking`, each such button that shows meanwhile is clicked, as a tool's **Approve**), and
  `attach` (files beside the walk file, set on a file input by `selector`; read from the walk's
  own folder only, at most 64 KiB in all, and carried in the walk's text), and `drop` (the next
  matching request reaches the server and its answer is lost, for a retry; with `first`, a call
  the seed names runs just before it, as what someone else did meanwhile), and `respond`
  (from then on, every matching request is answered with a JSON file beside the walk, `with`,
  without the server: the log says STAGED and `walk.json` and `summary.json` list it under
  `staged`, so a staged shot shows the web app and is never read as the server's), and `whole`
  (a row's items are each wholly in view or out of it and `next` starts right after the last in view, inside the
  window: a tab strip's tabs and buttons, measured, not only shot). One per
  object; `wait` beside one pauses
  after it; any may add `shot` (the file is `<shot>.png`), `full` (the window grows to the
  tallest scrolling pane first) and `dump` (the page's controls). The options are in the header
  of [`frontend/scripts/sandbox/drive.ts`](../../frontend/scripts/sandbox/drive.ts), the format's
  owner. A walk stops at its first failed action.

## A walk with a real agent

```json
{"seed": "staged:tests.e2e.acceptance_world", "connectors": ["administrator"], "minutes": 40,
 "segments": [...]}
```

- **`connectors`:** the people whose PC runs DMW's connector, on the fleet account's own Codex
  sign-in. The fleet keeps no record of where that lives, so the asker names the host:
  `just sandbox walk <walk.json> --on <host>` pins the job there, and its first step
  ([codex_sign_in.sh](codex_sign_in.sh)) checks the sign-in by stat, `codex login status` and one
  tiny real call on the newest Astra the account lists (`codex debug models`; none before
  gpt-6.3-astra, never a Sol), never printing the credential or a successful answer; without it
  the job fails at once and says why, with the CLI's own error text, keys and tokens cut out. The job holds its host between the two steps. It then builds the connector
  from the app's commit, with the tool wheels a release carries built from that commit
  (`just tool-wheels --release`: the reviewed digests only) as its `find_links`, pairs it for each
  person through the app's own approval, runs it during the walks, then makes it forget the
  stack. The host's Codex home is linked in, never copied, and checked to be still there at the
  end. The connector keeps its pairing key in a keychain of the job's own
  ([keychain.sh](keychain.sh)): a private D-Bus session and a GNOME Keyring downloaded and
  unpacked into the job's folder, never installed, never on the account's own session. Codex is
  given a bus that leads nowhere, so its sign-in stays in its home's `auth.json`. The person's
  paired PC makes Codex the start form's LLM, and the walks pick and check its own default
  ("Default (…)"), never an LLM by name.
- **`scripted_agent`:** `true` adds an agent `scripted` beside Codex on each connector: the
  connector's own scripted ACP agent (`connector/test/fakes/fakeAcpAgent.mjs`), which never
  reaches a provider. DMW carries no adapter for it, so its only permission choice is Auto, and
  a walk shows how Ask first and Full access look when withheld.
- **`minutes`:** how long the walk may take, for its agent's turns (default 10). The job's
  deadline grows by it, up to a held stack's two hours.

## A world of the app's own

`python -m <module> --sandbox-stage` runs in the server's environment at the app's commit:
`staged:` after MongoDB is up and before the server starts, reading the server's configuration as
the server does (`DMW_LOCAL_CONFIGURATION_FILE`); `staged-over-api:` against the started app,
given `SANDBOX_ORIGIN` (the API is at `<origin>/api`) and `SANDBOX_SETUP_TOKEN`. It writes into
`SANDBOX_SEED_OUT` `accounts.json` (`{"<person>": {"email", "name", "password"}}`) and
`pages.json` (`{"<name>": "<path>"}`). A new world needs no change to this tool: it gives only its
stage to [`server/tests/e2e/sandbox_seed.py`](../../server/tests/e2e/sandbox_seed.py)
(`staged_in_process` or `staged_over_api`), which makes its people (`first_administrator`,
`approved_member`) and writes both files.

## After a walk

A walk may name `"after": "<module>"`. Once the walk ends, passed or not, the job runs
`python -m <module> --sandbox-after` against the still running app, with `SANDBOX_ORIGIN`,
`SANDBOX_SEED_OUT` (the seed's files) and `SANDBOX_AFTER_OUT`, which is `<walk>/after/` in the
job's results; its log is `logs/after-<walk>.log`. The module gives its step to
`after_walk` in [`sandbox_seed.py`](../../server/tests/e2e/sandbox_seed.py). That signs one of
the seed's people in by a bearer session and removes any file the step wrote that holds the
session's token or the person's password, failing the walk if it had to. A failed `after`
fails its walk (`summary.json` names it under `after`). The tool knows nothing of what a
module reads: the statement audit's is
[`statement_audit_walk.py`](../../server/tests/e2e/statement_audit_walk.py).

## A held stack, for walks driven from this PC

```sh
just sandbox up --run vf1 --commit b1de1c211 --for 90   # a background task: it stays until down
just sandbox down --run vf1
```

For walks an agent drives step by step with live agent turns. The stack runs as a fleet job of
one step, which seeds it and then serves it, reached from this PC through `fleet forward`; the
connectors and their dedicated agent logins stay here (decision D1).
`up` pairs the published connector (from `.local/connector-releases`, never installed) for Ada
and Konrad when the seed made them, prints `READY <origin>`, and keeps them running. With
`--connector-build <checkout>` it builds that checkout's connector and runs it with Node instead,
as a walk job does, so a candidate's agent programs and LLMs are what the walk meets. Its run
folder, `.local/sandbox.runs/<run>/`, has the layout the walk helpers read: `state.json`
(`origin`, `worktree` for their browser packages, `connector_exe`, `phase`, `job`),
`accounts.json`, `connectors/<role>/`, `logs/`. Its people are the one cast of
`server/tests/e2e/sandbox_cast.py`, all with that file's held password on every held stack;
walks, tests and rehearsals make new ones.

**How long.** The step has 30 minutes to get up; then it is held for `--for` minutes, at most 90
(the default), counted from when it serves. Together that is the 120 minutes the fleet lets a step
run without a pause, so `up` refuses more; split a longer round.

**Taking over.** The job does not depend on the command that asked for it. If `up` is killed, say
by its caller's own two-hour limit or a restart, the job goes on. The same `up --run <run>`, with
the same `--seed` and `--commit`, then takes it over, queued or serving, and the hold keeps the
minutes it was asked for. It refuses, and leaves the job as it is, when it asks for another seed or
commit, when another owner asked for the job (`FLEET_OWNER`, else the T3 thread: the fleet lets
only that one reach it), or when a port of the job is still in use on this PC. `down` works for
anyone. A serving stack that nobody takes over ends when its minutes are over. `up` cancels the job
itself on Ctrl-C, and when its `--deadline` passes with the job still queued: then its asker has
stopped waiting.

One gap is known: the moment in which `up` is killed while its submission is still on its way. An
`up` asked again then starts a second job, and the first ends by its own limits only. A `down`
asked then finds no job and says so; asked again, it looks again.

**The end.** `down`, the job's end or the forward's makes the connectors forget the stack and asks
the step to end itself on its control port. The fleet then fetches the step's outputs, so
`job/<id>/` holds `held.json` and the server log through the hold's end. A step that can't be
asked, or doesn't end within three minutes, is cancelled, and a cancelled step's outputs are
released unfetched; so are those of a stack whose `up` was killed and that `down` ends without a
take-over. When the fleet does not confirm the job's end, `down` fails and says so, and the run
keeps the job: ask again.

## How it works

- **The job** ([job.py](job.py)): kind `dmw.sandbox`, its cores and memory, and its one git input:
  the tool's commit, carrying the app's and RG_data's when it needs them
  ([checkout_commit.py](../gate_runner/checkout_commit.py)); only a walk with
  a real agent names a host. Its step starts containers itself, so the fleet places it only where
  it sweeps Docker, and the job declares them (the fleet's F61): MongoDB and mongot with the caps
  `stack.STACK_PROFILE` starts them with, their memory added to its ask.
- **On the host** ([job_body.py](job_body.py), [held.py](held.py)): the app's files go into one of
  the gate's snapshot slots (`gate_runner.snapshot`), so installed packages carry over; the job
  stops itself at its deadline and on `fleet cancel`. A held step listens on its host's loopback
  once it serves: a line that names the job gets the seed's accounts, or ends the hold, so no stray
  connection does either. It is no defence against someone on that host who means to end a stack.
- **The browser** ([browser_namespace.py](../browser_namespace.py), shared with the visible-ids
  check): in a network namespace of its own (`unshare`, no
  privileges), so other jobs' Docker networks and containers coming and going on the host can't
  abort its loads (Chromium flushes every connection on any address or link change). Its origin
  reaches the host's 127.0.0.1 over a Unix socket. A host that can't make the namespace runs the
  browser on its own network, says so in `summary.json` (`browser_network`), and a page whose
  loads a network change aborted fails its walk as NETWORK CHANGED.
- **The stack** ([stack.py](stack.py)): MongoDB and mongot from `scripts/mongo_search.py` (1 GiB
  each, labelled with the job, `--rm`), the server from `scripts/templates/server.toml` and the
  web dev server, on loopback ports.
- **The seed** ([seeds.py](seeds.py)): built once per host and stored as a snapshot (`mongodump
  --archive`, the data folder, the seed files) in `~/fleet/cache/dmw-sandbox/seeds/`; later jobs
  restore it in seconds. Its key covers the code that writes it, RG_data's commit and the MongoDB
  image; it lasts a day (worlds hold what times out); a host keeps the three most recently used.
- **This PC** ([cli.py](cli.py), [session.py](session.py), [held_fleet.py](held_fleet.py),
  [run_folder.py](run_folder.py), [connectors.py](connectors.py)): submits, waits, collects; for a held stack, the forwards, the
  run's state and the connectors.

## Extend

- **An action:** add it to `ACTION_KEYS`, `Step` and `step()` in walkFormat.ts, to `run()` in
  walkActions.ts, and to drive.ts's header, when a walk needs it.
- **A seed recipe here:** an `ApiSeed` in `RECIPES` ([seeds.py](seeds.py)); a world the app owns
  needs none (`staged:`).

## The walks in this folder

`walks/acceptance/` holds the three acceptance runs; the gate runs their API half, and its
README says what each walk shows. Every other walk is on demand: **no gate runs them**. Each
shows one behaviour in the browser, on the world its `seed` names (`tests.e2e.<world>` is
`server/tests/e2e/<world>.py`). A walk that proves only one package's change belongs in that
package's scratch, not here.

| Walk | What it shows | World |
|---|---|---|
| `smoke.json` | The sandbox itself: an administrator and a historian open the main pages of a seeded stack | `rg-texts` |
| `sign-in-form.json` | The sign-in form itself (#339): a wrong password, then signing in, `/login` while signed in, signing out and in again; English and German, 1280 and 360 wide | `acceptance_world` |
| `statement-audit-real-llm.json`, `statement-audit-rg.json` | The statement audit over a real-LLM Run ([docs/evaluation/statement-audit](../../docs/evaluation/statement-audit/README.md)) | `acceptance_world`, `rg-demo` |
| `seeded-extraction.json` | The seeded extraction's review and acceptance ([acceptance/README.md](walks/acceptance/README.md)) | `acceptance_world` |
| `run-box-agent.json` | The Run's message box with a real agent | `acceptance_world` |
| `affected-work.json`, `model-update-impact.json` | A data-model update's review: what the conflict check tells and which accepted results it affects | `model_update_world` |
| `question-review.json` | A new, a changed and two imported competency questions as their review, their Run and their page show them; 1280 English, 360 German | `review_findings_world` |
| `item-edited-twice.json` | A second edit of one item into the same open change set, opened on the project's version: refused, led to the change set's version, both edits in the review; 1280 English, 360 German | `question_answers_world` |
| `exact-result-edit.json` | A competency question's exact result edited row by row: a cell changed, a row added, one removed, a variable left unnamed, and the review showing the change; 1280 English, 360 German | `question_answers_world` |
| `question-edit.json` | A competency question corrected by hand: its page, its form, its words and expected answer in the review; 1280 English, 360 German | `question_answers_world` |
| `label-list-edit.json` | A translated label list on its page and edited by hand: both languages side by side, a renamed key and a removed label saved with their German texts, a changed German text in the review, a language left incomplete; 1280 English, 360 German | `question_answers_world` |
| `check-findings.json` | A review's check findings: what each concerns and whether the change brought it | `check_findings_world` |
| `unchecked-head.json` | A change no check ran on is refused until "Check again", then merges | `unchecked_head_world` |
| `release-export.json` | A release page without ResearchSpace says why nothing is published; a Run's failed recording is recorded again from its problem card (PRV-181); German at 360 wide | `release_export_world` |
| `review-path.json`, `review-decisions.json` | Possible duplicate classes in a review: cleared, merged, reopened; each decision shown | `review_path_world` |
| `review-lead.json` | A review opens on what was written and where to look | `review_lead_world` |
| `review-send-back.json` | The owner sends a change back in "Improve the ontology" | `review_send_back_world` |
| `review-unread-run.json` | A curator who may not read the Run that asks for their review reaches and answers it, from `/reviews/<change set>` and from the sidebar's row, while the Run's host is led to its step; 1280 English, 360 German | `unread_run_review_world` |
| `unread-run-ways.json` | Someone who may not read a Run opens its result and the result's revision, and saves an edit into the review it holds; the Run's host is led to it; 1280 English, 360 German | `unread_run_ways_world` |
| `blocked-review-steps.json` | A blocked review's next steps: Send back, Check this version and Talk with the agent in a Run's review step, the review page of a change no Run owns, and Talk under an acceptance its checks refuse | `blocked_review_step_world` |
| `typing-in-source-editor.json` | Every letter that is a review shortcut, typed into "Edit Turtle": it stands in the editor, and no focus, form, section or mark changes, also after reading again (#356) | `blocked_review_step_world` |
| `bulk-review-model.json`, `bulk-review-results.json` | Uncertain changes decided one by one, the certain rest in bulk | `bulk_review_model_world`, `bulk_review_results_world` |
| `bulk-decision.json` | A batch's results decided together | `bulk_decision_world` |
| `batches-shelf.json` | A project's batches in the Runs sidebar and on the Documents page: a colleague sees whose they are, someone without "See others' Runs" only their own; what needs its starter stands under the total, an answer given in one window reaches another nobody touches, and a lost read says so and is tried again; 1280 and 1400 English, 360 German | `batches_shelf_world` |
| `batch-problems.json` | A batch whose item failed at a usage limit, its problem whole and redacted | `batch_problem_world` |
| `chat-correction.json`, `chat-ask.json` | A correction or a question in a Run's chat while its review waits | `chat_correction_world` |
| `composer-collapse.json`, `composer-on-selection.json`, `review-console.json` | The review's message box: collapsed, kept over a reload, brought back by a marked passage | `chat_correction_world` |
| `issue-board.json` | The work board: an issue added from a statement, one resolved with evidence | `issue_board_world` |
| `annotation-input.json` | A Run input filled by picking a reviewed annotation set | `annotation_input_world` |
| `save-tool-steps.json` | A finished Run whose tool step weighed a person's remark, and one typed in, saved as a process schema: the tool steps' rows, the line as the remark's step is unticked and ticked, and the wire in the review and in the stored file; 1280 English, 360 German | `save_offer_world` |
| `save-keep-defaults.json` | A finished Run of a brief, two weighings and a reply, saved as a process schema with some of its values kept as defaults: the boxes clear and mixed, what can't be kept, who will read it, and the values in the stored file; 1280 English, 360 German | `save_offer_world` |
| `save-open-inputs.json` | A finished Run with an input typed in, saved as a process schema: which inputs its Start will ask for, as steps are ticked, and what its stored file asks for; 1280 English, 360 German | `save_offer_world` |
| `run-inputs.json` | Run inputs: a Start from a unit segment, a fresh pick after failed attempts | `regest_start_world` |
| `start-surface.json` | The one start surface: a unit segment of an assembled document, three assembled documents as a batch | `start_surface_world` |
| `regest-search.json` | Finding one unit segment among 24 by Boolean, phrase and bracket search | `regest_search_world` |
| `search-labels.json` | A search filtered by a label: units, whole documents and a cited part keep it only on the part or its head, and the label's place is named as the corpus names it; German and English | `search_labels_world` |
| `regest-vita.json` | A unit segment in the review steps, an assembled document, the Documents page | `vita_world` |
| `known-figure.json` | The annual-report starter's known figure, and each fault refused | `known_figure_world` |
| `run-recovery.json` | Runs that must not get stuck | `run_recovery_world` |
| `turn-endings.json` | Failed and short agent turns say what happened and offer the fix | `turn_endings_world` |
| `skip-states.json` | Where Skip is offered and where a review is deferred | `skip_states_world` |
| `hosting-event.json` | A Run goes live with its host's settings: one log entry | `hosting_event_world` |
| `runs-list-order.json` | The Runs list sorted by start | `runs_list_ages_world` |
| `project-in-address.json` | Two projects side by side; addresses saved before the project was in them | `two_projects_world` |
| `hand-authoring.json`, `workflow-copy-names.json`, `run-box-editor.json` | A contributor makes and changes items by hand; a copy or a held name; the Run's box editor | `hand_authoring_world` |
| `authoring-ask.json` | Asking the agent from an item's form with an unsaved edit | `hand_authoring_world` |
| `tool-page.json` | A tool reads as the script it is | `tool_page_world` |
| `trusted-members.json` | Trusted members merge their own changes alone | `trusted_members_world` |
| `join-request.json` | A person in no project opens a project's address, is refused and asks to join; its lead is told on another page (the top bar's count, the Runs sidebar's card) and lets them in from there; nothing on the refused page names the project | `join_request_world` |
| `lost-project.json` | A project's people lose it while its pages are open: an Undo refused, or one more thing opened, and every tab, title and menu of that window lets go of the project | `lost_project_world` |
| `lost-inbox.json` | Requests wait in two projects, and their lead loses one while the other's Runs are open: once the window learns it, the sidebar's card and the top bar's count let go of the lost project's request and keep the other's; 1280 English, 360 German | `lost_inbox_world` |
| `lost-feed.json` | One person follows the Runs of two projects live and loses one: its tab says so with nobody touching the window, and a Run started in the other still appears by itself; the review inbox and the batches are staged empty, so only the live connection can tell of the loss; 1280 English, 360 German | `lost_feed_world` |
| `access-page.json` | A project's lead, no installation administrator, sees the invitations still open into the project and no other, and revokes one; makes someone the curator of one item and takes it back | `access_page_world` |
| `my-memories.json` | My memories with no project chosen shows two projects' memories; Delete asks, there and in a Run's own memory: cancelled it stays, confirmed it is gone; English at 1280, German at 360 | `my_memories_world` |
| `missing-passages.json` | A memory whose passages are not all available, in its review step and in My memories: a Confirm is refused, the comment stays, Discard works; the second of two like host offers without a title, reached by its copied address and declined in its row; English at 1280, German at 360 | `missing_passages_world` |
| `accounts-add-to-project.json` | An administrator puts an account in no project into a project's group from Administration › Accounts, undoes it and does it again; the person then stands in the project's Access list; DMW's own project says why nobody is added to it | `join_request_world` |
| `picked-set.json` | Run preparation over several ticked search hits: ticks and their cards, a tick that narrows or replaces another, the batch notice, Start's place after the first tick; and a second query in the Documents sidebar | `picked_set_world` |
| `own-password.json` | A person changes their own password: the current one asked, a wrong one refused; then their other sessions end, their PC is revoked, and only the new password signs in through the form; an administrator disables and enables them, which ends their session, and they sign in again | `own_password_world` |
| `item-take-over.json` | An item page offers to take over a newer version | `take_over_world` |
| `step-tools-and-versions.json` | An agent step's card names its tools and opens a skill; an item's page lists its versions and opens an earlier one; 1280 English, 360 German | `take_over_world` |
| `workflow-lifecycle.json`, `item-home.json` | Workflows found, starred, derived, retired; the item page's home line | `workflow_lifecycle_world` |
| `import-self-service.json`, `import-access.json`, `import-runs-merge.json`, `live-import-failures.json` | A contributor's own imports: first upload, re-import, refusals, a merge in a Run, failures in their own words | `import_self_service_world` |
| `improve-segmentation.json` | A flat upload's segmentation improved with a real agent | `import_self_service_world` |
| `import-major-release.json` | Reviewing a major upstream release a stored example contradicts | `import_major_release_world` |
| `import-view-update.json` | An upstream release that removes a class the document view names | `import_view_update_world` |
| `import-widening.json` | Upstream imports that widen a class an accepted result uses | `import_widening_world` |
| `missing-imports.json` | An imported ontology the project does not hold: the warning's way to add it as a module, a project that follows no repository, and the page after the merge | `missing_imports_world` |
| `error-ways-out.json` | A page that throws on every render (a part that cannot load, staged): the ways out of a work tab and of a window page, Sign out from both; a mistyped pairing code without a report offer; a refused import option by keyboard and by tap (P18) | `import_self_service_world` |
| `error-texts.json` | What an error says in the reader's language, the server's English behind Technical details: a blank name saved on one's profile, a release whose publication to ResearchSpace failed (staged), a review that opens on a failed check; German 360, English 1280 | `import_major_release_world` |
| `error-texts-round.json` | The two refusals of a reading round, staged as the server builds them: a reader the project does not allow, an error type of another kind of statement; German 360, English 1280 | `reading_round_world` |
| `reference-vocabularies.json` | The Data model page lists the reference vocabularies the project binds, opens one and says which cannot be read; its check chip tells failing process checks from failing data model checks; 1280 English, 360 German | `reference_vocabularies_world` |
| `version-overview.json`, `upstream-check-now.json` | The version overview of a pinned, released module; checking upstream now | `version_overview_world` |
| `upstream-files.json` | One import proposes the guide and worked example beside a module | `upstream_files_world` |
| `upstream-follow.json` | The background proposal when a pinned module's upstream moved on | `upstream_follow_world` |
| `upstream-proposal.json` | "Data modelling, proposed upstream" | `upstream_proposal_world` |
| `reading-round.json`, `reading-round-people.json` | A reading round with three readers; its leads, readers and a narrowed reader | `reading_round_world` |
| `reading-round-documents.json` | A lead takes a document out while a reader types on it, puts it back and adds another; a reader of the first and the third goes from one to the other; what the reader, a named lead and a curator who leads nothing see; 1280 English, 360 German | `reading_round_leads_world` |
| `reading-round-guideline.json` | A reader opens the guide the extraction was given, in that version, beside the document, and finds a rule in it; the guide's own page; 1280 and 360 wide, English and German | `round_guideline_world` |
| `reading-round-opening.json` | Opening a reading round from Documents and from Runs | `reading_round_opening_world` |
| `reading-round-rerun.json` | A reader's entries rerun by the lead on a real agent | `rerun_round_world` |
| `reading-round-leads.json` | A curator who leads no round, a named lead and a reader; the closed rounds folded away | `reading_round_leads_world` |
| `dmw-ontology-self-improve.json` | DMW's process ontology improves itself with a real LLM | `dmw_process_ontology_rehearsal_world` |
