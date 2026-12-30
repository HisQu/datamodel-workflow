# C-C · Threads

Status: draft for M3 and M4 · Owner: module C (`dmw.threads`) · Container: DMW server ·
Language: Python 3.13

## Responsibility

Keep each Thread's one ordered log, decide when the agent acts, and hand each agent turn
to the host's connector exactly once.

## Satisfies

FR-THREAD-1 to 9; FR-WF-4 to 6 (the runner); FR-CONN-3 (the server never calls a
provider), FR-CONN-6 (capability matching), FR-CONN-7 (usage); FR-DATA-3 (the recorded
facts provenance is built from); NFR-3 to 6, NFR-13, NFR-14, NFR-16 for its part.

## Owns

| Record | Collection | Notes |
|---|---|---|
| Thread | `threads_threads` | project, title, host, attached connector, state, bindings, settings, Workflow, origin (started or fork), revision, projection of the log (T-1) |
| Entry | `threads_entries` | the log: unique (thread, number); partial unique (thread, idempotency key) |
| Turn | `threads_turns` | delivery state of one agent turn (T-4, state machine below) |
| Agent session | `threads_agent_sessions` | the server's view of each agent session on a connector (T-5) |
| Host offer | `threads_host_offers` | pending hand-offs (T-9) |
| Connector report | `threads_connector_reports` | the latest capability report per connector ([connector.md CN-4](connector.md#cn-4--capability-discovery-and-reporting)) |

Decisions only C makes: when the agent answers, what a turn's input is, which connector
runs it, and the rules for forks and hand-offs. Not owned: connector device credentials
and scoped tokens (module A, [connector-protocol.md](connector-protocol.md#pairing-http)
and [mcp-endpoint.md](mcp-endpoint.md#tokens)), item formats (module B,
[workflows.md](workflows.md)), extracted data and PROV-O (module D).

## Concepts

| Term | Meaning |
|---|---|
| **Entry** | One numbered fact in a Thread's log: a message, a turn request, a tool call, a result, a host change. Immutable. |
| **Path** | The entries a Thread consists of: its ancestors' entries up to each fork point, then its own. |
| **Thread version** | A `ThreadEntryRef` `<thread id>#<number>`: the path up to that entry. Because the log only grows, it never changes (FR-THREAD-1, NFR-16). |
| **Bindings** | The exact data versions a Thread works on: a project content version, optionally a corpus version and a subject (one document or segment), or a selection of entries whose first is the subject (W-15 S-1: "`ThreadBindings.selection`: 0 to 200 references"; Q-49). |
| **Turn** | One unit of agent work: a `reply` to messages or a `step`. One turn is open at a time per Thread. |
| **Agent session** | A conversation inside an agent on the host's PC. A cache that saves context and cost; never the source of truth (T-5). |
| **Host** | The user who controls execution of a live Thread: its attached connector runs the host's own turns and the Thread's steps. Participants' own turns run on their own connectors (Q-101): on the host's PC a participant's message waits until they hold the Thread; a server host runs anyone's, charged to them (T-6, which follows FR-THREAD-4 as accepted on 29 Oct). |
| **Attached connector** | The one paired connector of the host that runs this Thread. |

## Decisions

### T-1 · One append-only, gap-free log per Thread

- An append reads the highest entry number `n` of the Thread (from the primary) and
  inserts entry `n + 1`. The unique index on (thread, number) is the sequencer: of two
  writers, one inserts, the other gets a duplicate key.
- **Unconditional appends** (messages) re-read and retry, up to `append_retry_limit`
  times. A message's place is wherever it lands, and that place is the same for everyone
  (FR-THREAD-5).
- **Conditional appends** carry `expected_last_entry_number`. If the log has moved on,
  nothing is written and the caller gets `thread_log_conflict` (409, with
  `details.last_entry_number`). Runner decisions, settings changes and host changes are
  conditional, because their meaning depends on what came before (ADR-0004). A host change
  names no revision: it is decided on the log as it is, and decided again on the new log if
  another writer appends between its read and its write, up to `append_retry_limit` times
  (T-8). An attach that first writes the host's settings, conditional on the revision the
  host names for them, is one decision with them: anything appended after them voids it.
- No counter document. A number exists only once its entry does, so the log has no gaps,
  and a reader who has seen `n` knows the next entry is `n + 1` (T-15).
- The insert is the commit point. Thread fields derived from the log (last number, status
  summary, Workflow progress) are a projection written afterwards and tagged with the
  entry number they reflect. A crash leaves the projection behind, never ahead; a read
  that finds it behind folds the missing entries.
- **Idempotency:** every write from outside carries a key: `client_message_id` from the
  browser, `turn-finished:<turn id>` from the connector hub, and so on. The same key with
  the same payload digest (`sha256-jcs:` of the author and payload, content D-4) returns
  the existing entry; with another payload it is
  `idempotency_key_conflict` (409). T3 Code's rule is the same: "duplicate command ids
  must return the same receipt-backed result without re-running provider side effects"
  (`pingdotgg/t3code`, `docs/orchestration-v2`).
- Entries are append-only. Q-47 permits redaction that hides content and retains
  fingerprint, actor and reason.

### T-2 · Entry kinds

Every entry has `thread_id`, `number`, `kind`, `at` (server time), `author`
(`{user: id}`, `{agent: turn id}` or `{system: true}`), an optional idempotency key and
a derived `search_text`.

| Kind | Payload (main fields) | Appended by |
|---|---|---|
| `thread_started` | title, host, bindings, Workflow `VersionRef` or none, settings | start (always entry 1) |
| `fork_origin` | parent entry ref, by, bindings and Workflow (overrides recorded), Workflow position, offer entry if any | fork (always the first own entry) |
| `message` | text (Markdown), mentions (users, the agent, Thread entries), `addresses_agent` | a participant |
| `turn_requested` | the frozen turn (T-4) | the runner, or a participant's explicit run |
| `tool_call` | turn, tool, recorded arguments, outcome or problem, references read, duration | the MCP endpoint ([mcp-endpoint.md](mcp-endpoint.md#what-is-recorded)) |
| `step_output` | turn, part `result`, kind, validated payload | `submit_annotations` or `propose_change_set` |
| `turn_finished` | turn, request entry, outcome `completed`/`failed`/`cancelled`, stop reason (the server's own `time_limit` after a draft hand-in, T-3b), agent messages, local tool calls, output entry, usage, agent and LLM actually used, session `continued`/`fresh`/`isolated`, problem, `provider_contact` | the connector hub |
| `human_step_requested` | step key, step `VersionRef`, frozen instructions and inputs | the runner |
| `human_input` | answers entry, comment, choice, edited `result` | a participant |
| `settings_changed` | the complete new settings or bindings, previous revision | the host |
| `workflow_event` | `started`, `skipped`, `left`, `resumed`, `completed`, with step key or Workflow | runner or participant |
| `host_changed` | from user, to user, connector, offer; format 2 also the new host's settings and bindings | hand-off (T-9) |
| `hosting_changed` | `went_live` or `saved`, connector, reason; a host's go-live in format 2 also their settings and bindings | the connector hub (T-8), or the host |

A host change and the settings it goes with are one stored entry (Johannes, 26 Nov 2026,
"One stored event"), so a crash can't leave a Run on its new host with stale settings. Format
1, the host change alone, is every entry stored before; it reads as written, with no migration.
| `fork_offered` | to user, at entry | the host (T-9) |
| `problem` | an error in problem-details shape, with what it concerns | the server, whenever something fails outside a turn (NFR-5) |

Streaming text is not an entry: progress is pushed live and dropped (T-15). Each
entry kind names the versions it used where it used any; a message uses none.

### T-3 · Versions, paths and bindings

- **Fork numbering continues.** A fork at entry `n` starts its own entries at `n + 1`.
  Along any path every number is unique, so "the entry a result answers" is one integer
  in every view, and sibling forks each have their own `n + 1`.
- **Bindings** name exact versions only: the project content version is a
  `CollectionVersionRef`, which may also be a change-set head, so a proposed change can be
  tried on the data at once (overview §1); the corpus version and subject are
  `CollectionVersionRef` and `VersionRef`/`SegmentRef`. Nothing floats at Thread level.
- **Frozen at the start** (FR-WF-6): the Workflow version (and through it every step and
  prompt version, [workflows.md W-5](workflows.md#w-5--definitions-pin-definitions-data-is-bound-at-run-time))
  and the bindings. **Frozen at each request:** the rendered input (T-4). Any later change
  is an explicit `settings_changed` entry, by the host.
- **Settings** (host only): route, as a default plus optional
  routes per step key (FR-CONN-2); permission profile; the DMW tools and item kinds
  allowed in `reply` turns; agent instructions (a `prompt` version or none); history
  preamble method (T-5).

### T-3a · What a Run reaches

Johannes, 30 Nov 13:59: "users report the agents are too restricted to actually be useful,
they often don'T have access to tools or documents by default and they would have to
manually pick that for every single step which is frustrating, can we fix it? it should be
workign more like t3 code here" (intent map IM-THREAD, "Agents useful by default").

The reference is T3 Code's runtime mode (`providerPolicy.ts`): one mode per thread, chosen
when it starts and kept by every turn. None of its four modes limits what the agent
reads. They differ only in what it may do without asking. DMW copies that split as
follows. Built provisionally, awaiting acceptance.

- **Reading is not a choice.** Every agent turn of a Run, whether step, reply or talk, may
  call every DMW tool that only reads: `READ_REACH`, derived from the step catalogue
  (`DMW_TOOLS`, every tool that does not write). Each call is still checked against what
  the Run's host may do in the project (`Action.READ_PROJECT`, security review M-3). So an
  agent reads everything its person may read, and no step has to name a read. The only
  exclusions are reads that belong to another setting: a turn's own skills (P-10) and
  personal memories (MEM-3).
- **Writing goes through change sets.** What a turn may propose or submit stays with the
  step's contract: its named tools, output part and item kinds. Every write is a change set
  or a step output that a review takes up. That review is DMW's own approval, the job T3's
  `approval-required` does.
- **The one choice per Run is what the agent may do on the host's PC:** the permission
  profile (CN-8). It is set when the Run is hosted, and every turn keeps it. It changes
  only by a `settings_changed` entry. Q-46 decided its default: DMW's tools only, in an
  empty folder, until the PC owner allows more. One name holds that default:
  `DEFAULT_PERMISSION_PROFILE` in the connector protocol (`dmw.threads.protocol.turns`). The
  exported schema carries it as the default of `turn.start`'s `permission_profile`. The
  connector's generator writes that name into its configuration layer, where the built-in
  profile is defined (`config/generated/defaultPermissionProfile.ts`).
- **A personal default** (planned, not built in this cut): the profile a person's Runs
  start with, kept in their preferences beside the reasoning levels. Until it is built,
  hosting suggests the Run's own profile, or the first one that opens the workspace to a
  step that needs it (Q-81).
- **Only where the LLM can call tools.** A route reported to lack tool calls gets no reads
  added. Its replies run as before, and its steps keep their own requirements (D17).
- **Prerequisites are checked once, at start.** A part a step reads through a project role
  (PG-5), such as `label_list`, is missing when the project binds nothing to that role and
  the Workflow gives no fixed default (`item_read_default`). The start form names the
  missing input and asks for a value for this Run. A step whose stored inputs leave that
  part out is named too, though no value can stand in for it. A start that gives values
  is refused while such a role is unbound (`start_values`). A start with no values, which
  may run a Workflow of an open change set that the preparation can't list, is not
  checked again on the server. There the step's own plan holds the step. The step is
  never requested only to fail with `resource_not_found` on every run.
- **A document key is a key.** `read_source_text` takes an exact version or segment
  reference only when the text parses as one. Any other text, a file name with "@" in it
  included, is looked up as a document key at the Run's corpus version. A Run that binds
  no corpus, such as an authoring Run, looks the key up in each of the project's corpora at
  its latest version. Several matches are refused, each named by its exact reference.
- **`run_checks` is a write:** it stores a check report on the change set, so only a step
  that names it may call it.

### T-3b · An agent step's large output is a draft file

Johannes, 1 Dec 07:29: "I would rather have the agent work on the file that it has, having
also the tooling for checkign output in the step where the agent works, so it can save its
output directly in file and correct the file and submit the file to the human review when
it was checked and is ready by its own standards. Without wasting too many tokens". Big
picture M3, V1 and V5. Built provisionally, awaiting acceptance.

Live on 1 Dec, a step's instance data came as one tool call. The call grew past the agent's
output limit and arrived empty (`{}`), or never came before the turn's time limit. One way
replaces it: the agent writes the output into a file, checks it and submits it. Instance
data is the first output that works this way. An annotation step can follow when its
outputs grow; its tool is unchanged for now.

```mermaid
sequenceDiagram
  participant A as Agent (own file tools)
  participant C as Host's connector
  participant S as Server (MCP endpoint)
  S->>C: turn.start {draft: {output: instance_data, continues}}
  C->>C: the step's draft file: kept, or emptied
  C->>A: prompt + "Your draft: <path>"
  A->>A: write lines, edit lines
  A->>S: check_instance_data {}
  S->>C: draft.read {turn}
  C->>S: draft.read.answer {text, sha256, size_bytes}
  S->>A: problems by line, coverage counts (nothing recorded)
  A->>A: fix the lines named
  A->>S: submit_instance_data {}
  S->>C: draft.read {turn}
  C->>S: draft.read.answer
  S->>S: the same validation; record the output (all or nothing)
```

- **The draft.** One file per Run and step key: `output/<step>/instance-data.jsonl` in the
  Run's box (T-3c), a folder the connector owns under its data folder. Nothing is written
  into the PC owner's own folders. Each line is one JSON
  object. A statement line has the fields the submission takes: `turtle`, `evidence`
  (`segment_path`, `quote`, `occurrence`, optional `document`), `note`, `claim`. One
  optional `{"prefixes": "…"}` line gives the prefixes the statements share. Blank lines
  are skipped. The tool descriptions state the format (the server's). The connector adds
  one prompt block that names the file's path, since paths stay on the PC.
- **The agent's own tools write it.** It writes the draft in parts and corrects single
  lines with its own edit tool. So no single answer has to hold the whole output, and a
  correction costs one line, not a new submission. Every permission profile allows it,
  since it lies in the box (T-3c).
- **The check.** `check_instance_data` takes no arguments but an optional `document`. The
  server asks the host's connector for the turn's draft (`draft.read`). The connector reads
  it with Q-81's staging rules (a regular file, links resolved, inside its folder, under
  the size limit) and answers with the text, its SHA-256 and size. The server parses each
  line, then runs **the submission's own validation**: one function for both. It returns
  the problems by line, and coverage counts: statements, triples, individuals, and
  individuals per class (an RG project sees its attestations and mentions there; no
  project's classes are named in code). It records no output; its `tool_call` entry
  records the draft's digest.
- **The submission.** `submit_instance_data` reads the draft the same way, runs the same
  validation, and records the output only when every line passes, as today. The inline
  `statements` and `prefixes` arguments are removed. No second path stays beside the file.
  The recorded call names the draft's SHA-256, size and line count.
- **A turn that reaches its time limit hands in its last checked draft.** Live on 1 Dec
  (Run `01a2323d`), a turn checked its draft 11 times, the last 5 clean, then hit its
  900 s limit, and nothing reached the review. The connector stops the turn as before
  (CN-11) and has closed the box by the time its `turn_timed_out` arrives. So the server,
  which ran the checks, is the owner. Each check or submission of a running turn keeps the
  draft it read when it finds no problem, and drops it when it finds one or the connector
  refuses to read the draft (a closed box at the limit is no verdict). When the
  connector's result is `turn_timed_out` for a step with a draft, and the turn's last check
  passed, the server submits that kept draft through `submit_instance_data`'s own path
  (the same check, recorded all or nothing) before it writes the result. The turn then
  records `completed` with the server's stop reason `time_limit`, its output entry names
  the handed-in draft, and the step goes on as after a submission. The Run says the time
  limit ended the turn and the last checked draft was handed in. Without a clean last
  check, or when the handed-in draft no longer passes, the turn fails with
  `turn_timed_out` as before; its problem adds `draft_handed_in: false`, and the Run says
  nothing was handed in and to raise the step's time limit or give it a smaller part of
  the document. The kept draft lives in the server's memory until the turn's result is
  written (one server process, as the MCP rate windows); a server restart within the turn
  loses it, and the turn then fails as before; the file stays in the box, and the step's
  next turn continues it. The hand-in is keyed by the draft's digest, so a result
  delivered again finds its entry. No protocol change: `time_limit` is a value
  only the server writes into the log, never on the connector's socket.
- **A turn that ends keeps its draft.** A timeout, failure or cancel leaves the file. The
  server decides whether the next turn of the step continues it: `continues` is true when
  the step's last turn on this path ended without recording the step's output. Otherwise
  the connector empties the file before the turn. The connector's prompt block says which
  ("an earlier turn's draft is in the file: check it first, then continue"). A turn that
  starts fresh empties it; the box's retention removes it (T-3c). A Run handed to another
  host starts an empty draft there.
- **A talk writes in the step's draft** (#272; the orchestrator, 2 Dec; built provisionally,
  awaiting acceptance). Live on 2 Dec, a person's "Korrektur anfordern" started a talk
  with the step's agent (F105), its note listed both tools, and both were refused: the
  talk had no draft. A talk on a step whose output is instance data now names the step's
  draft, with `continues` true, and `text`: the result the talk is about, as draft lines.
  That result is the reviewer's edited one, else the one the review showed. Each span is
  named as the agent names it: segment path, quote and the quote's occurrence. A connector
  that knows `text` (0.1.16 on) writes it over the file before the turn, and its prompt
  block says the file holds the result under review. An older one (0.1.15 and
  before) ignores the field, since `StepDraft` leaves other fields open, and keeps the
  step's last draft. The agent corrects, checks and submits there, and a time-out hands in
  its last clean draft, as for a step turn. A talk is sent no `text` only where the step's
  last turn ended without its output on the connector that runs the talk (a talk tried
  again after its time limit): that PC's file holds the turn's unfinished corrections.
  Elsewhere, or after a turn that never reached a PC, it gets the result to correct. The
  text counts toward the turn's input size, and it must fit what `draft.read` reads (under
  half the frame limit), on any route, or the talk is refused before it starts
  (`context_limit_exceeded`). A draft line takes whatever a recorded statement holds: no
  line caps its Turtle or its spans, since the file's size bounds them, and a line ends at
  a line feed only (a quote may hold U+2028). A check lists the first 20 problems by line
  and counts the rest, so its result always fits a tool result.
- **Only a turn with a draft is offered the draft tools.** A turn without one (a reply, a
  talk on any other output) is offered neither `check_instance_data` nor
  `submit_instance_data`, in its tool list or its note, whatever its step or the Thread's
  reply tools name. The turn builder decides both from the one tool list.
- **Older connectors.** The feature is `run_boxes/1`. A connector that has not agreed it
  cannot run a step whose output is instance data: the turn gets a `problem`
  (`capability_mismatch`, naming the connector release), never a turn that can't submit.
- **API-key routes.** There the connector is the agent's harness, so it offers the LLM
  file tools of its own, limited to the box (T-3c).

A later step gets a large output **from the log, not through the frame**.
`maximum_inline_input_bytes` is the connector's frame budget (`turn.start`). A built-in
tool runs on the server: its input never crosses a frame, so the limit applies only to a
turn sent to a connector. The value stays in the turn's entry, with its digest, as today. Live on 1 Dec, `builtin:run_checks@1` refused 284,882 bytes of instance data
for the frame it never uses. A connector tool's input above the limit still needs blob
fetch (W2-2).

### T-3c · A Run's box on its host

Johannes, 1 Dec 08:37: "make sure someone as an actual user would be ableto do that too.
One of the main problems so far was that agents had too limited access to documetns and
tools and skills and being ableto creatively navitgate to solve a task in their box on the
users PC. there must be a good wayto do this". Built provisionally, awaiting acceptance.
T-3b's draft folder becomes the Run's box. The box is no exception for one file.

```mermaid
flowchart LR
  subgraph Box["&lt;connector data&gt;/runs/&lt;Run&gt;/ (the agent's working folder)"]
    I["inputs/&lt;step&gt;/ · the turn's input values, read-only"]
    K["&lt;skills_directory&gt;/&lt;skill&gt;/ · pinned skills, read-only"]
    O["output/&lt;step&gt;/instance-data.jsonl · the draft"]
    W["work/ · scratch"]
  end
  P["Named folders: the profile's workspace, opt-in"] -.-> Box
```

- **The box.** There is one folder per Run on its host: `runs/<Run>/` under the
  connector's data folder. The connector owns it, and it lies outside the user's folders.
  Every agent session of the Run works in it, across its turns, steps and agents. It
  replaces the empty session folder per Thread and agent (as built, 25 Oct). The rule of one
  live session per Thread and agent stays. Each session's memory folder stays outside the
  box. The box is removed once it has gone untouched for `[limits] run_box_retention_days`
  (7), swept at the connector's start and hourly as turns open. This replaces T-3b's `step_draft_retention_days`. A Run handed to another host starts
  a new box there, since its outputs are on the server.
- **What is in it.**
  - `output/<step>/instance-data.jsonl` is T-3b's draft. It is unchanged in format, check,
    submission and `continues`.
  - `work/` is scratch, for notes, partial results and the agent's own files.
  - `inputs/<step>/` holds the turn's frozen input as files, one per purpose
    (`step-prompt.md`, `turn-note.md`, …), replaced each turn. The document text and
    earlier outputs a prompt carries are in them, to search and reread. It needs no new
    transfer. The prompt still carries the values. Naming large ones only by reference is a
    follow-up (below).
  - The step's pinned skills go into the harness's own skill folder inside the box
    (P-10's synced folder): the agent's `skills_directory`, by default `.claude/skills/`
    for Claude Code, `.agents/skills/` for Codex, `skills/` on an API-key route. Both
    harnesses load skills from the working folder natively, so a skill's `references/`
    are read only when the agent needs them. Each turn the connector fetches them with its
    session's MCP token (`GET <mcp path>/skills`, every file of each skill as `read_skill`
    renders it, at most `maximum_skill_folder_bytes`; the connector reads at most
    `[limits] maximum_skill_folder_megabytes`) and replaces the folder, so a continued
    session has its own step's skills. A refused fetch fails the turn
    (`agent_session_unavailable`). A new session's `agent_setup` records them by name,
    version and folder digest (`sha256-jcs:`), offered by `folder`.
  - One way to a skill. The session's MCP token says whether its connector agreed
    `run_boxes/1` when the session opened. For such a session the MCP skill reads
    (`list_skills`, `read_skill`, `read_skill_file`) are neither listed nor callable, and
    only it may fetch skills; a dropped connection changes neither. A session without the
    mark (an older connector, the server host until it has a box) keeps the MCP reads. The
    fetch also needs the host's right to read the project, as the MCP reads do.
  - Nothing outside the box is written or removed. A link or file the agent left where the
    box makes a folder is removed first, never what it leads to, and a `skills_directory`
    outside the box is refused. A new session starts without what an earlier one wrote into
    the agents' configuration in the box (`.claude/`, `.agents/`, `.codex/`, `.gemini/`,
    `.mcp.json`); the skills are put back after.
- **Default access, under every permission profile.** The agent's native tools may read,
  search and edit inside the box, and nothing outside it. `inputs/` and the skill folder
  are read-only. Agent configuration folders stay unwritable (M-8). Fetch stays denied. A
  later step reads nothing from a box. It reads the recorded output from the log (T-3b).
  The connector's answers to `session/request_permission` (CN-8) enforce this for the
  harness's own file tools. Claude Code reads inside its working folder without asking,
  which is exactly the box. The connector also sets its
  `blockReadsOutsideWorkingDirectories` (2.1.257 or newer; DMW pins 2.1.300). CN-8's honest
  limit stays. A command the harness runs without asking can read outside the box. Pinned
  Codex was seen doing so in `read-only` mode.
- **Executing programs** is the profile's `execute` setting, with a new value `sandboxed`
  beside `allow` and `deny`. It allows commands only where the harness's own OS sandbox
  confines their writes to the box and denies their network. Elsewhere it acts as `deny`.
  The built-in profile's default is `sandboxed`. Facts checked on 1 Dec, for the pinned
  Claude Code 2.1.300 and Codex 0.160.1:

  Re-checked on 14 Dec for Codex 0.177.4 (connector 0.1.16), unchanged. Its source at
  `rust-v0.177.4` picks Seatbelt on macOS and Bubblewrap with seccomp on Linux
  (`sandboxing/src/manager.rs`, `get_platform_sandbox`; Bubblewrap from `PATH` or Codex's
  own copy, `linux-sandbox/README.md`). On Windows it picks none unless `[windows] sandbox`
  or a Windows sandbox feature is set (`core/src/windows_sandbox.rs`). The bundled
  `codex.exe` lists both Windows sandbox features as removed and off (`codex features list`).
  codex-acp 2.14.1 keeps 2.12.0's modes: Auto review is `workspace-write` with network off.

  | Harness | Windows 11 | Linux | macOS |
  |---|---|---|---|
  | Claude Code | no command sandbox (WSL2 only): `deny` | opt-in Bubblewrap: the connector turns it on (writes to the box, empty network allow-list) | opt-in Seatbelt: as on Linux |
  | Codex | a sandbox only with a configured backend (`elevated` or MXC). Without one: `deny` | Bubblewrap and seccomp by default in `workspace-write`, with the box as working folder and network off | Seatbelt by default: as on Linux |

  So on this Windows PC an agent works in the box with its file tools and runs no programs.
  On Linux and macOS it may also run programs, confined to the box. Commands still read
  broadly in both sandboxes; denying reads outside the box for commands is a follow-up.
  Which harness has an engaged sandbox is an agent setting in `connector.toml`
  (`command_sandbox`), shipped per platform from the facts above, never a constant in code.
- **API-key routes.** T-3b's three draft tools become box tools with a path inside the box:
  `box_list`, `box_read` (by lines), `box_search` (a text, ignoring case), `box_write`
  (append or replace all) and `box_replace` (one exact text). They reach nothing outside
  the box and write nothing into `inputs/` or the skills.
- **One permission choice per Run, at Start.** It is the hosting form's existing profile
  choice ("Runs on: ‹PC›", Change). The choice is recorded on the Thread's settings and on
  every turn, and shown in both. The choices:
  - **Box only.** This is the default, the built-in `dmw_tools_only`, and the form names it
    so.
  - **Box plus named folders.** A profile with a `workspace` opens that folder in addition,
    under its own `read`, `write` and `execute` settings. The working folder stays the box.
    The folder goes to the session as ACP `additionalDirectories` (both pinned adapters
    take it): for Claude Code when the profile allows reading or writing, since it asks
    before each edit; for Codex only when it allows writing and its programs don't run
    confined, since Codex makes every added folder writable for its commands. Claude's
    confined commands are denied writes to that folder, to `inputs/`, the skills and the
    agents' configuration (`sandbox.filesystem.denyWrite`). `item_tools_workspace` keeps
    Q-81's opt-in for item tools.
  - **One of the PC owner's own profiles.** These are as configured, plus the box.

  No new setting is needed. Profiles are already per Thread.
- **Building the step in the web app with no seed files.** A user derives the Workflow from
  the library, then edits the agent step: prompts, instructions, skills, tools and session
  mode. The user starts a Run, watches its tool calls, and the agent checks and submits.
  Gaps (source audit, `d302ff184`):
  - The step's `limits`, including the turn's time limit, have no field. S, 60–120 lines,
    `AgentStepBehaviour.tsx`.
  - An existing skill's body and files can't be edited by hand. S, 90–140 lines,
    `SkillForm.tsx` and `ItemEditForm.tsx`.
  - A project-owned step can't be copied as a separate step. S, 40–100 lines,
    `WorkflowEditor.tsx`.
  - A new skill or artifact must be merged before a step can pick it, so one change set
    can't hold all three. M, 180–350 lines, `authoringOptions.ts` and the shared
    definition check.

  Watching tool calls has no gap. Acceptance includes one walk on a disposable server with
  a fictional account and fictional content, and nothing from RG.
- **This package builds** the box (layout, retention, working folder, per-profile access,
  added folders), `inputs/` from the turn's input, the step's skills in the box,
  `execute = "sandboxed"` with Claude's sandbox settings on Linux and macOS, box tools for
  API-key routes, the "Box only" label, the three S editor gaps, and T-3b's draft, check
  and submission. The feature is `run_boxes/1` (it replaces T-3b's `step_drafts/1`, never
  released). **Follow-ups:**
  - Commands denied reads outside the box: Claude's `sandbox.filesystem.denyRead`, and
    Codex's named permission profiles (codex-acp 2.6.0, newer than the pinned 2.2.2), which
    also keep Codex's confined commands out of `inputs/`, the skills and the agents'
    configuration within a turn (a new session already starts without the latter). S to M,
    after a live test on each platform.
  - API-key turns record no `agent_setup` (AP-3), so their box skills show only in the
    turn's prompt. S, with AP-3's record for API-key routes.
  - Large inputs by reference. The prompt names `inputs/<step>/<name>`, and the connector
    fetches the value by digest (W2-2's blob fetch). M to L, 300–600 lines.
  - One change set holding a step's new skill and artifact. M, 180–350 lines.
  - The box's files in the web app, read-only. M, 200–300 lines.
  - A box for server-hosted Runs (`server_keys`). Today they keep the MCP skill reads, and
    their instance-data steps are refused with `capability_mismatch`, whose remedy names a
    PC with connector 0.1.13 or newer. Live server hosts hold no keys (1 Dec), so no Run
    loses a route. M, 350–450 lines.

### T-4 · Turns and frozen input

Preparation is pure functions over values read from module B. For a `step` turn:

1. Resolve every selector against the bindings; floating `ItemSelector`s become
   `VersionRef`s.
2. Resolve every input slot: `from_step k, part p` is the latest output of step key `k`
   on the path before this request. Ad-hoc runs bind slots to entries the user picked.
3. Render the placeholders (selector kind and version decide the text), apply the step's
   compaction method, assemble the blocks, and hash them.

A `reply` turn's input is the pending messages (T-6). A `fresh` session adds the Thread's
agent instructions and a history preamble (T-5). The `turn_requested` entry holds:

| Field | Meaning |
|---|---|
| `turn_id`, `kind`, `step_key`, `step` | what runs |
| `covers` | message entries this turn hands over |
| `based_on_entry` | the last entry the input reflects |
| `input` | blocks `{purpose, text}`; purposes `agent_instructions` (the run's, opening every conversation a turn starts, fresh or isolated: F-4), `history_preamble`, `pending_messages`, `step_instructions` (a step's own agent instructions, in its turn only: WD-1+3 D-2), `step_prompt`, `turn_note` |
| `input_digest` | `sha256-jcs:` of `input` (content D-4) |
| `versions_used` | Workflow, step, prompt; the run's agent instructions that opened the conversation the turn started, and the step's own this turn sent (left out when none); content, corpus and subject versions; per placeholder the selector kind, version and the `VersionRef`s it read; input entries; compaction method, version and report; DMW server version |
| `route` | `{agent: agent id, model id}` or `{api_key: route id, model id}`, chosen by the host (per Thread, or per step key: FR-CONN-2) |
| `permission_profile` | the profile name on the host's PC ([connector.md CN-8](connector.md#cn-8--permissions-and-isolation-on-the-pc)) |
| `tools` | DMW tools allowed in this turn; skill servers; agent skills |
| `session` | `{mode: continue, key}`, `{mode: fresh, key}` or `{mode: isolated, key}` |
| `limits` | timeout, maximum tool rounds |

- Input over `maximum_turn_input_bytes`, a selector that cannot resolve, or an LLM
  without a required capability: no turn is requested. A `problem` entry
  (`context_limit_exceeded`, `resource_not_found`, `capability_mismatch` with the missing
  capabilities) says why; the step stays due. Nothing fails silently (NFR-5).
- The connector receives exactly this input. A user's rerun is a new turn with a new
  preparation, never a replay of an old entry.

### T-5 · Agent sessions are caches; the log is the truth

- The server assigns every session key (`AgentSessionKey`, UUIDv7). The connector maps
  it to the agent's own session ID, the provider reference at the edge (T3 Code: commands
  target app IDs, adapters translate at the edge).
- A request uses `continue` when the attached connector has an active session for this
  Thread with the same route, permission profile and skill servers; otherwise `fresh`. Isolated steps
  ([workflows.md W-3](workflows.md#w-3--one-generic-step-agent-and-human-are-its-two-kinds))
  use `isolated`: a new session with no preamble, closed after the turn. A talk with the
  agent of an isolated step uses `resume`: a new key that continues the agent's own
  conversation of the earlier key (`resumes`), closed after the turn (F105,
  [workflows.md, As built: talk with the agent](workflows.md#as-built-talk-with-the-agent-f105-2026-10-28)).
- A `fresh` input starts with the Thread's agent instructions (a `prompt` item named in
  the settings, or none) and a history preamble rendered from the path by the Thread's
  preamble method (`full_history@1` or `recent_entries@1`). This is how forks, hand-offs
  and connector restarts continue with any provider (Q-6); there is no provider-native
  fork and no context hand-off machinery.
- Every turn that may call `read_thread_entries` names its Thread in the turn note, in
  every session mode: `#N` is entry N on its path, which the tool reads as `#N`. On a fork
  the note names the Thread the first entries come from (SA-07, 29 Oct).
- If the connector no longer has a `continue` session, it rejects the turn
  (`agent_session_unavailable`) before contacting any provider. The turn finishes
  `failed` with `provider_contact: none`, and the runner requests it once more as
  `fresh`. That repeat is safe because nothing was paid. The server first closes the
  Thread's sessions on that PC, on the PC too: the connector keeps one live session per
  Thread and agent and refuses a new one beside it.
- Sessions close when the Thread is saved, closed or handed off, when the route or
  profile changes, when the host resets the session, and before the session's MCP token
  expires ([mcp-endpoint.md](mcp-endpoint.md#tokens)). The host's connector also closes an
  idle session when a new one needs its agent process slot, the least recently used first,
  and reports it `evicted`; the Thread's next turn is `fresh`
  ([connector.md CN-14](connector.md#cn-14--agent-process-slots-an-idle-session-gives-way-x-2-29-oct);
  accepted by Johannes, 30 Oct, with the limit as the PC owner's setting).
- A turn the host's connector refuses as busy (`connector_busy`, retriable) stays queued and
  is offered again. Its record keeps since when it has waited for a free slot
  (`waiting_for_slot_since`), next to the approval wait (`awaiting_approval`, TR-B1-01): one
  reason at a time, written where the refusal is handled and cleared once the connector
  accepts the turn. The Thread shows it as waiting for a free slot on the host's PC, with the
  time waited and Cancel, never as the agent working (X-2). For an agent turn it also names
  how many agents run there at once, as the connector reports it, and links to that PC's own
  page, where the setting is changed (CN-14).

### T-6 · Whose messages the agent answers

Follows FR-THREAD-3, 4 and 7 as accepted on 29 Oct ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`;
R2, K-01; F70). See [As built: the chat is for the agent](#as-built-the-chat-is-for-the-agent-f70-r2-k-01-2026-10-28).

- **Every message is a request to the agent** (F70). People are not mentioned in chat; they
  take part through the Workflow's person steps. A message's mentions are entry references
  only (T-13).
- **One sender per turn** (Q-101, R2). A reply turn hands over the uncovered messages of one
  sender, in log order, and is that sender's request (`requested_by`). The next reply goes to
  the first sender whose turn may run now.
- **Where a sender's turn may run.** The attached connector runs the host's own turns. It runs
  another participant's only when it serves participants: a server host on administrator-held
  keys, which runs a turn as its causer's use, and only for a causer the Thread's project
  names in its server-key groups (ADR-0023, MA-C4). On the host's PC a
  participant's messages wait, shown as waiting, until they hold the Thread (hand-off or Take
  over, T-9) and run them on their own connector. They hold up no one else. A participant's
  explicit agent run is refused there (`permission_denied`, rule `own_route`).
- **Step turns** carry the host's own uncovered messages only, so no one's request is
  answered, or paid for, as another person's.
- **Covered messages** come back only if their turn failed with `provider_contact: none`.
  The runner asks them once more by itself; coming back a second time, they stay pending
  but wait for their sender's next message or Try again (`held_messages`).
- **A Stop decides the request, not one attempt.** A turn being cancelled that then fails
  without provider contact ends `cancelled`, and a Stop of a turn that ended meanwhile
  stops the turn the runner asked again for the same step or messages.
- While a turn is open, nothing new starts. Messages wait and are handed over together in
  the sender's next turn's `pending_messages` block, each with its entry number and author's
  display name. There is no steering into a running turn (ACP v1 has none; Q-19 answer).
- Answering a person step never starts an LLM call.

### T-7 · The runner is a pure decision over the log

- `decide(view) → Decision`. `view` is the fold of the path: Workflow progress per step
  key, the open turn, pending messages, policy, host state. A decision is one of
  `request_agent_turn(kind, step key, covers)`, `request_human_step(step key)`, `nothing`,
  or `blocked(problem)`.
- It runs after every append and at startup, and its result is written as a conditional
  append on the view's last number. Two tasks that decide at once cannot both write, so a
  step is never requested twice.
- Order: an open turn means `nothing`. Otherwise, if the Thread follows a Workflow: a due
  human step that is not yet requested is requested; a due `automatic` agent step is
  requested, carrying the pending messages. Otherwise pending messages give a `reply`
  turn; a waiting human step or `on_request` step does not hold the conversation up.
  Otherwise `nothing`.
- **`automatic` fires only on progress in this Thread:** a completed previous step, or the
  start of a Thread from a Workflow for its first step. Never on fork, attach, reopen or a
  binding change. So nothing reruns by itself (FR-THREAD-2).
- Participants can always leave the path (FR-WF-4): run an `on_request` step, rerun a
  step, run any step version ad hoc with explicit input entries, skip a step, leave or
  resume the Workflow, or attach a Workflow to a free Thread. Each is an entry.
- **Skip only what nothing later needs** (Johannes, 13 Nov 20:12: "this is probably best
  designed only with optional steps / How can we guarantee inputs that previous steps
  deliver otherwise"; the draft record "A step can be skipped only when no later step needs
  what it delivers", built provisionally, awaiting acceptance). Module B's plan says which
  later inputs only a step's output fills (`step_needs.needed_steps`): required inputs that
  no run value, output at hand or default covers. A step that feeds one is not skipped:
  `workflow_action` refuses it (`step_output_needed`) and the Run view does not offer Skip;
  the person runs it, or leaves the path another way. A run to a step runs such a step on
  the way instead of skipping it. A step that failed is the exception until "Give its result
  yourself" ([ADR-0047](../adr/0047-skip-only-what-nothing-needs.md) D2) is built: Skip is
  then the only way past a step that cannot succeed, and the later step asks a person for
  what it lacks (the orchestrator, 19 Nov). A batch's review at the end is a deferral, not a
  skip ([As built: skipping a waiting human step](#as-built-skipping-a-waiting-human-step-2026-10-20)).
  A review passed over that a later step accepting knowledge data takes up shows as
  `deferred`, not `skipped` (`WorkflowOutline.takes_up_review`, by the output the acceptance
  step decides, `OutlineStep.decides`); the log still records a
  `skipped` event, so nothing stored changes.
  A step that is done and whose current attempt recorded a check report with status `fail`
  shows as `checks_failed` (`FoldedStep.checks_failed`), read by the one reader the declared
  outcome uses (`check_report_status`). Its progress stays `done`, so the next step is due as
  ever; a report that could not run or was not checked is no failure. A settled group with such
  a step shows it too.
  Runs that skipped such a step before keep their history: the skip reads as recorded, and
  the later step still asks a person for what it lacks. The process graph states the same
  fact per placement (`dmwp:skippable`).
- Workflow progress uses the kernel `StateMachine` per step key (below). A log whose
  entries do not fit it is a defect (`thread_log_invalid`), never ignored.
- A later `graph` structure gets its own decision function, chosen by structure kind.

### T-8 · Host, live and saved

- The host attaches one of their paired connectors to the Thread. The Thread is `live`
  while that connector is online and `saved` otherwise (FR-THREAD-4). Attaching another of
  their online connectors moves a live Thread there in one `went_live` entry, when no turn
  is open; the agent sessions on the PC it leaves close (TR-B1b-02).
- A connector is offline when its socket closes or it stays silent for
  `missed_heartbeats_before_offline` heartbeat intervals
  ([connector-protocol.md](connector-protocol.md#heartbeat)). After
  `host_offline_grace_seconds` without its return, each of its live Threads becomes
  `saved` (`hosting_changed`), its sessions close and its MCP tokens are revoked. A
  connector back within the grace changes nothing, and its running turns go on.
- A connector that returns after the grace re-attaches to Threads still saved with the
  same host and connector, unless the host detached them (`reattach_on_reconnect`).
- In `saved`, only the host may append; others read, fork, or ask for the host role and,
  once it is handed over, continue the same Thread (T-9; [FR-THREAD-4 and 6](../requirements.md#65-threads-thread)).
  Requested turns wait until the Thread is live again.
- `closed`: read-only; forking still works. The host or a project administrator closes;
  the host reopens to `saved`. Closing and hand-off need no open turn (`thread_busy`).

### T-9 · Hand-off, both ways (FR-THREAD-6, Q-26)

- **Pass the host role:** the host offers it to a participant. The recipient accepts
  with one of their connectors; the acceptance is conditional on the Thread's revision,
  the same host and no open turn. It appends `host_changed`, closes the old host's
  sessions and makes the Thread live on the new connector, whose first turn is `fresh`.
  Acceptance is required because the agent will run on the recipient's PC, subscription
  and workspace. Offers can be declined, withdrawn or expire.
- **Ask for the host role** (F55, "Take over"; Johannes, 27 Oct): a participant asks while
  the Thread is open, naming the online connector of theirs it would run on and the settings
  it would run with. The request waits in the host's inbox; the host approves with one
  click, the same hand-off runs on that connector (it must still be online), and the asker's
  settings follow as the new host's change, before the runner advances, so no turn runs on
  the old host's route. The asker sees the confirmation before asking.
  The host may decline and the asker withdraw. Unanswered, it expires after
  `host_request_lifetime_minutes`, and the asker is offered a fork instead; on a saved
  Thread, whose host may be away, the fork is offered at once beside asking: a saved Thread
  continues after an accepted hand-off, or as a fork ([FR-THREAD-4](../requirements.md#65-threads-thread)). Asking again while a request is open returns that request. A hand-off whose
  `host_changed` cannot be appended (the log moved on) undoes its decision, so the offer or
  request can be decided again; any other failure leaves it decided.
- **Offer a fork:** the host appends `fork_offered`. The recipient forks at that entry in
  one action; their `fork_origin` names the offer.
- Every turn records its connector and permission profile name (never local paths), so
  it stays visible which host ran what. Steps that used the old host's workspace may not
  be repeatable for the new one (Q-26 input).

### T-10 · Forks

- `fork(thread, at entry n, title, optional bindings and Workflow override)`: a new
  Thread whose host is the forker, in state `saved` until they attach. The parent is the
  Thread that owns entry `n` on the path.
- A fork hands its parent's path to the forker, so the fork and its preview first ask whether
  they read the parent in the project (`ForkPlanning`, `RunVisibility`). If not, both answer as
  for a Run that does not exist. A companion app's correction, which forks, is then kept as a
  failed delivery. Importing a recording again returns its Run only to a person who reads
  it, and only they may complete a stopped import. To anyone else, until the import has written
  its Run's record, and where that Run is found removed before writing, it is 409
  `resource_already_exists`, reason `recording_imported`, and nothing is written.
- **Versions on a path.** The content version a path's Workflow is read at is its project's own
  (`OutlineReader.path_planned`). A step a save pins is one the project may name. A person
  step's translations are read only from the step its Workflow has there (T-1b). An import
  checks every version, in either form of a Git object ID. In each of these, a version the
  project may not name is answered as one that never was.
- A fork point may not lie inside an open turn on the path (`invalid_fork_point`):
  people fork at an output or a message.
- With another Workflow version, `fork_origin` records the step key to continue with;
  the default is the first key with no done output on the path. Built differently since
  2026-10-26: the fork keeps the unchanged steps before the first changed one
  ([As built: fork continuation and reruns](#as-built-fork-continuation-and-reruns-2026-10-26)).
- Nothing runs at a fork. Its first agent turn is `fresh`, with the path as preamble.
- Forks never write into their parent; a parent lists its forks by query. So siblings
  cannot affect each other.

### T-11 · Resume never repeats paid calls (FR-WF-6)

The server re-sends a turn only if it has no `turn.accepted` for it. The connector
accepts a turn ID at most once and writes it to its journal before contacting a
provider ([connector.md CN-12](connector.md#cn-12--crash-reconnect-and-the-journal)).

| Failure | What happens |
|---|---|
| Server stops after `turn_requested`, before dispatch | The turn is `queued`; it is dispatched when the host's connector is online. |
| A turn can't be sent | It ends failed with its problem. After a failure that may pass, or one DMW doesn't know, it stays `queued` and a later sweep sends it again. A sent turn is offered again once its connector's hello came without naming it, or once the connection had no hello for `turn_dispatch_timeout_seconds`; a turn the hello names waits for its answer. Other Runs and the rest of the background work go on. |
| Server stops after dispatch, before storing `turn.accepted` | It re-sends `turn.start` with the same turn ID; the connector answers with the turn's state instead of starting it again. |
| The agent calls a tool before the hub has stored `turn.accepted` | The call, from the turn's own agent session, is the turn's acceptance ([mcp-endpoint.md, step 2](mcp-endpoint.md#handling-one-tool-call)); any other session is refused. |
| A server process stops or stalls while it runs a built-in turn | The turn's claim has a lease (`threads.tools.builtin_lease_seconds`, 30) that its holder renews while it runs. Once it runs out, the next sweep of any process (every few seconds, and at startup) takes the turn over with a newer fencing token and recovers it: finished from its recorded result or outputs, run again where the effect's owner reconciles it (the checks, the merge), otherwise `turn_interrupted`. The effect's owner refuses the stalled holder's older token; module B does for a merge ([ADR-0026-D5](../adr/0026-reviews-and-server-actions-as-process-steps.md#adr-0026-d5--durable-execution-and-restart)). A tool turn's result is first kept on the turn's record, in one write conditional on the claim's token, and its entries are written from it; so the stalled holder cannot record its result either ([option A](../adr/0026-reviews-and-server-actions-as-process-steps.md#6-option-a-accepted-by-johannes-2026-10-27)). |
| Connection lost during a turn | The connector goes on, keeps the result, and delivers it on reconnect; delivery is idempotent. |
| Connector stops during a turn | On restart its journal reports the turn `failed`, `turn_interrupted`, `provider_contact: possible`. |
| Connector never returns | After `turn_orphan_timeout_seconds`: `failed`, `connector_lost`, `provider_contact: possible`. |
| Server restarts during a draft step's turn (T-3b) | The kept clean draft lives in server memory and is lost. If the turn then reaches its time limit, it fails with `turn_timed_out` as before; the draft file stays in the box, and the step's next turn continues it. Built provisionally, awaiting acceptance (the orchestrator, 1 Dec). |
| The server sends a turn, or its connector reads one of its frozen source inputs, after the host may no longer read the project | Each send (a first one, a retry's or a reconnect's) and each source read first asks module A (`ProjectReaders`); a deleted project holds the turn instead (F121). Refused: `failed`, `permission_denied`, reason `project_access_ended`; nothing is sent and the source-read token is revoked. A turn sent before may run already: `provider_contact: possible`, and its connector gets `turn.cancel`, again on its next `connector.hello`. The Run goes on. |
| Server stops after `turn_finished`, before the next automatic step | Startup runs `decide` for every open Thread; the step is requested once, for the first time. |

A turn whose provider may have been reached is never repeated automatically (v1 V1-K15;
v1 Connect: "a cancelled or disconnected call may still have reached the provider; it is
never automatically replayed", `legacy/dmw/datamodel-workflow-refactor/connect/README.md`).
A participant can always rerun explicitly.

### T-12 · Usage (FR-CONN-7)

`turn_finished.usage` holds one `UsageRecord` per provider exchange where the route
reports them, and a total: route kind, agent name and version, provider if known, LLM
ID, input, output, cached-input and reasoning tokens, cost with currency, and `source`
(`provider_reported` or `agent_reported`). Unknown values are `null`, never `0` (v1
V1-K13). Sums per Thread, user and project are queries. Q-50 decides token/call limits and that
unknown usage is never zero; numeric budgets remain separately configurable.

### T-13 · Search and references (FR-THREAD-8)

- Port `ThreadSearch`. MVP adapter: a MongoDB text index over `search_text` (messages,
  agent answers, human comments, output summaries) and Thread titles (architecture §7).
  Results are entry refs with snippets, limited to projects the caller may read.
- A message can mention a Thread entry; the reference is checked when it is written, and an
  entry of a Run the writer may not read answers as a missing one (`RunVisibility`). The web
  app cites an entry by the open Run, one a fork inherited too (`entryReferenceIn`).
  Agents find and quote Threads with `search_threads` and `read_thread_entries`; the
  latter takes `#N` for an entry on the session's own path (T-5).
- Each entry is stored once, in the Thread that owns it, so a fork's shared history is
  found once.

### T-14 · Facts for provenance (FR-DATA-3)

`turn_provenance(turn) → TurnProvenance` folds the log into the recorded facts: request
and result entries, Workflow, step and prompt versions, bindings, every `VersionRef` and
`SegmentRef` read by selectors and tools, route, agent, LLM, host and connector, the
authors of the covered messages, times, the output entry, and the review decisions once
M5 adds them. Module D builds PROV-O from this in M6, never from LLM text.
Built in M6: `dmw.threads.knowledge_recording` folds the log into module D's
`ExtractionFacts` for every completed annotation output and reviewed annotation set
([knowledge-data.md K-2](knowledge-data.md#k-2--how-a-thread-output-reaches-module-d)).

### T-15 · Live updates for browsers

- WebSocket `GET /api/threads/live` (every route is under `/api`, Q-35), authenticated by
  the session cookie; the `Origin` header
  must be an allowed origin (a browser cannot send the CSRF header on a WebSocket).
- The client sends `subscribe {thread_id, after_entry}` and `unsubscribe`. The server
  answers with `entries` (contiguous, in order, after that number), then pushes every new
  entry. A backlog over `maximum_backfill_entries` gets `resync_required`; the client
  pages over HTTP and subscribes again. Reconnecting is the same `subscribe` with the last
  number seen.
- A page of another origin gets HTTP 403 in place of the socket. From an open socket, 4403 means that something it
  follows can no longer be read, or that the check failed. The browser connects again by itself after 5 seconds
  at the earliest and follows what it still may. It connects sooner when the person or the network asks for it, and
  when nothing is followed any more and a page then opens that follows something. Each refused subscription and
  each 4403 makes the window ask for its projects
  ([WA-15](web-app.md#wa-15--what-the-window-believes-about-each-project)).
- The server logs each refused connection as `Live connection refused` with its `kind`: `origin_refused`,
  `session_ended`, `another_session`, `session_tag_required` (a tab of a build from before session tags), or the error
  code when its storage can't be reached. The line names no person. A browser tries again by itself, so it counts tries.
  A connection stopped on its way to the server leaves no line.
- A Run page that holds entries and has had no open connection for 10 seconds says that it is not live and that its
  entries may be out of date, with a way to try again, until a connection opens (PRV-195).
- Also pushed: `thread_state` (state, host, connector online, open turn, Workflow
  progress) and the ephemeral `turn_progress` and `turn_snapshot` (text so far, tool call
  states) for running turns. Progress is kept in memory only; the result is the entry.
- Writes never go over this socket; all writes are HTTP with idempotency keys and problem
  details (architecture §3 row 7). Message schema: `schema/thread-live/` (T-17).
- No browser holds up the server, as a websocket hub keeps a slow client from holding up
  the rest: each socket has one writer and a queue of at most
  `maximum_queued_messages_per_connection` messages. A browser further behind is closed
  with 1013 and connects again, which is the same `subscribe`.
- The hub listens to the kernel event `ThreadEntryAppended`. In one process that is
  in-process; several processes later need MongoDB change streams behind the same port.
  Built-in turns do not rely on one process: each is claimed with a lease and a fencing
  token ([T-11](#t-11--resume-never-repeats-paid-calls-fr-wf-6)).

### T-16 · Secrets never enter the log (NFR-6)

What a person sends to a Run's routes is checked against RE2 patterns in `[threads]
secret_patterns` (API key forms, DMW token prefixes `dmws_`, `dmwi_`, `dmwm_`, `dmwd_`,
private-key blocks) before anything is stored: every text in the request's body, at any depth,
names included (`screened_body`, one dependency of the routers; also a review's decision, a
merge and a scrap, whose reason a Run records). A match is rejected with `secret_detected`
(422); the error names the pattern and the field, never the text. Only these known forms are
found, not a password in plain words. `UNSCREENED_FIELDS` names each field with a rule of its
own and what decides it: a draft value a screen asks about while a person types stores nothing,
and the write that follows is checked. Words the server passes on later (a planned batch's
values, a rerun's title) are not checked again, so work already begun keeps running. The same
patterns run over agent results; a match there is replaced by `[redacted: <pattern>]` and noted
in the entry.

A built-in tool's own reader (`BUILTIN_START_READERS`) also reads the values a person gives its
step at a start, a switch, a run to a step or the step's own run, and refuses an address with a
credential. It reads the steps of the Workflow's outline; a step version run ad hoc is outside
it.

### T-17 · Schemas

The browser live messages (T-15) are Pydantic models exported to
`schema/thread-live/*.schema.json` by `dmw-export-schemas`, next to the connector protocol
([connector-protocol.md](connector-protocol.md#schema-and-generated-types)). HTTP routes stay in
`schema/openapi.json`.

## States and lifecycle

```mermaid
stateDiagram-v2
  state "Thread" as T {
    [*] --> saved: start, fork
    saved --> live: attach, connector returned
    live --> live: attach another of the host's PCs
    live --> saved: detach, connector offline after grace
    live --> live: hand_off_accepted
    saved --> live: hand_off_accepted
    live --> closed: close
    saved --> closed: close
    closed --> saved: reopen
  }
```

```mermaid
stateDiagram-v2
  state "Turn" as U {
    [*] --> queued: request
    queued --> dispatched: dispatch
    dispatched --> queued: rejected_retriable
    dispatched --> running: accepted
    queued --> failed: server_failed
    dispatched --> failed: server_failed
    queued --> cancelled: cancel
    dispatched --> cancelling: cancel
    running --> cancelling: cancel
    running --> completed: finished_completed
    running --> failed: finished_failed, orphan_timeout
    cancelling --> cancelled: finished_cancelled
    cancelling --> completed: finished_completed
    cancelling --> failed: finished_failed, orphan_timeout
  }
```

- A turn record moves only by these events, and only its own repository writes it, by one
  rule set ([As built: the turn record](#as-built-the-turn-record-is-the-only-writer-of-a-turns-status-2026-11-01)).
  A turn's result is first kept on its record; the first one kept counts, and it blocks every
  start. The final state and the `turn_finished` entry's number are one write after that
  entry, which is the commit point; only the end of the path is stored. Startup completes a
  record whose entry exists or whose result is kept.
- `rejected_retriable`: the connector is busy; nothing was contacted, and the same turn
  is sent again as its next attempt. `server_failed`: the server ends a turn no connector
  started, among them a final rejection (agent, LLM, profile or session unavailable); its
  `provider_contact` is `none` while the turn is queued, otherwise `possible`, a final
  rejection's `none`.
- Beside the states, not edges: a built-in turn's claim (a fencing token and its lease, both
  set or both absent), a resend of a `dispatched` turn to the same connector before it
  answered, and a queued turn's wait (for its tool's approval or a free slot).

```mermaid
stateDiagram-v2
  state "Step progress (per step key, folded from the log)" as S {
    [*] --> not_due
    not_due --> due: became_due
    due --> in_progress: turn_requested, human_step_requested
    in_progress --> done: output_recorded
    in_progress --> failed: turn_failed, turn_cancelled, output_missing
    failed --> in_progress: rerun
    done --> in_progress: rerun
    due --> skipped: skip
    failed --> skipped: skip
    skipped --> in_progress: rerun
    due --> not_due: reopened
    done --> not_due: reopened
    failed --> not_due: reopened
    skipped --> not_due: reopened
    not_due --> done: retained_done
    not_due --> skipped: retained_skipped
    in_progress --> not_due: superseded
  }
```

`reopened`, `superseded` and the two `retained_*` events were added on 2026-10-26: a rerun
reopens the later steps and withdraws a waiting human request after it (the rerun's
request entry names it in `supersedes`), and a fork keeps steps as they were
([As built: fork continuation and reruns](#as-built-fork-continuation-and-reruns-2026-10-26)).

Host offer, both ways (T-9): `pending → accepted | declined | withdrawn | expired` for an
offer, which its recipient accepts or declines and the host withdraws; `requested → accepted |
declined | withdrawn | expired` for a request, which the host approves or declines and the
asker withdraws. `from_user` gives the role, `to_user` takes it. Expiry is observed, as in
module A.

## Provided interface

Python: `dmw.threads` exports `ThreadsModule` (built by `build_threads_module`) and the
types in its signatures. Errors are `DmwError`; "not found" is `resource_not_found` with
`resource_kind` `thread`, `entry`, `turn`, `host_offer` or `connector`.

| Service · operation | Input → output | Errors | Idempotent |
|---|---|---|---|
| `threads.start_thread` | project, title, Workflow or none, bindings, settings, actor → `ThreadView` | `definition_invalid`, not found | by client key |
| `threads.append_message` | thread, text, mentions, client key, actor → entry | `thread_not_live`, `secret_detected`, `content_limit_exceeded` | yes |
| `threads.record_human_input` | thread, human step entry, response, client key, actor → entry | `illegal_state_transition`, `output_invalid` | yes |
| `threads.request_turn` | thread, kind, step key or step version, input entries, client key, actor → entry | `thread_busy`, `capability_mismatch`, `context_limit_exceeded` | yes |
| `threads.cancel_turn` | turn, actor → turn | `illegal_state_transition` | yes |
| `threads.change_settings` | thread, expected revision, new settings or bindings, actor → entry | `thread_log_conflict` | no |
| `threads.workflow_action` | thread, action, step key, expected last entry → entry | `thread_log_conflict`, `illegal_state_transition` | no |
| `threads.switches.options` · `switch` | thread, Workflow or none, carried choices, values (, expected last entry, actor) → options · entry (F126, ADR-0040) | `thread_busy`, `invalid_value` (`batch_item`, a carried output that doesn't fit), `thread_log_conflict` | no |
| `threads.attach` · `detach` · `close` · `reopen` | thread, connector, actor → `ThreadView` | `connector_offline`, `thread_busy`, `illegal_state_transition` | yes |
| `threads.fork` | thread, entry, title, overrides, actor → `ThreadView` | `invalid_fork_point` | by client key |
| `hosting.offer_host` · `accept_offer` · `request_host` · `approve_request` · `decline_offer` · `withdraw_offer` · `offer_fork` | offer or thread, connector, actor | `thread_busy`, `illegal_state_transition`, `connector_offline` | no; `request_host` returns the open request |
| `threads.read_path` · `read_entries` · `list_threads` · `thread_view` · `recent_workflows` | thread, after, limit, filters; `recent_workflows`: project, reader, limit → the Workflow items the Runs they read started from most recently, each once (F123) | not found | yes |
| `search.search_threads` | projects readable by actor, query, limit → hits | `invalid_value` | yes |
| `provenance.turn_provenance` | turn → `TurnProvenance` | not found | yes |
| `connector_hub.*` | for the connector transport: connected, authenticated report, accepted, rejected, progress, finished, session closed, heartbeat | protocol errors ([connector-protocol.md](connector-protocol.md#errors)) | per message |
| `tool_support.*` | for the MCP endpoint: active turn of an agent session, allowed tools, `record_tool_call`, `record_step_output` | `no_active_turn`, `tool_not_allowed`, `output_invalid` | `record_*` by tool call ID |

HTTP (`dmw.api.routes.threads`), behind module A's session. Which A action each needs is
partly open (Q-42); the proposal:

| Route | Needs |
|---|---|
| `POST /projects/{p}/threads` · `POST /threads/{t}/fork` · attach, detach, accept offer, `POST /threads/{t}/host-requests` | `propose_change` (hosting runs an agent that may propose changes) |
| `GET /projects/{p}/threads` · `GET /projects/{p}/threads/count` · `GET /projects/{p}/thread-placements` · `POST /projects/{p}/threads/recent-workflows` · `GET /threads/{t}` · `…/entries?after=` · `GET /search/threads` | `read_project`; another's Run also `read_others_runs`, unless the reader started, hosts or wrote in it (`RunVisibility`; built provisionally, awaiting acceptance) |
| `POST /threads/{t}/messages` · `…/human-inputs` · `…/turns` · `…/turns/{u}/cancel` | `comment`, plus T-8's rule (only the host while saved) |
| `PATCH /threads/{t}/settings` · `…/workflow-actions` · `…/host-offers` · `…/fork-offers` · `…/close` · `…/reopen` · `POST /host-offers/{o}/approve` | the host (close also project administrators) |
| `GET /threads/live` (WebSocket) | as the reads above, per subscribed Thread and listed line, rechecked while it stays open |

New error codes (kernel registry): `thread_log_conflict` (409), `idempotency_key_conflict`
(409), `thread_not_live` (409), `thread_busy` (409), `invalid_fork_point` (409),
`capability_mismatch` (422), `context_limit_exceeded` (422), `secret_detected` (422),
`output_invalid` (422), `thread_log_invalid` (500). The connector protocol's and the MCP
endpoint's codes are listed in their documents; `definition_invalid` in
[workflows.md](workflows.md#w-12--validation-the-step-catalogue-port-and-the-library).

## Required interfaces (ports)

| Port | Provider | Smallest interface |
|---|---|---|
| Process items and selector reads | module B | open step, prompt, label list, Workflow; resolve an `ItemSelector`; ontology terms and slices, competency questions, documents and segments at a version ([workflows.md](workflows.md#provided-interface)) |
| `ScopedTokens`, `ConnectorDevices` | module A | issue and revoke Thread-session tokens; verify a connector's signature ([mcp-endpoint.md](mcp-endpoint.md#tokens)) |
| Permission | module A, through the API | the API checks; C receives the acting user |
| `DocumentCollection` | kernel | the six collections above |
| `EventBus` | kernel (new) | publish and subscribe `ThreadEntryAppended`, `ThreadStateChanged`, `TurnProgress`; in-process for the MVP |
| `ThreadSearch` | here | index an entry, query; MongoDB text index for the MVP |
| `ModelCapabilityManifest` | here, a configuration file | capabilities for (route kind, agent, LLM ID pattern) ([connector.md CN-4](connector.md#cn-4--capability-discovery-and-reporting)) |
| `Clock` | kernel | |

## Invariants

1. Entry numbers of a Thread are 1, 2, 3, … with no gaps; a fork's own numbers continue
   from its fork point. A Run has one start, its path's entry 1: the Run's project, host,
   title, settings and data are that start's (`path_view.with_one_start`). A recording with a
   later `thread_started` entry is not imported (`more_than_one_start`). A stored log with one
   stays readable: the entry only begins again, on the Workflow and content version it names,
   which are asked of the Run's project where they are opened. Until such a Run gets its next
   entry, its list record keeps the later start's host, who can read the Run
   (`RunVisibility.sees`) if they read the Run's own project.
2. An entry, once written, never changes.
3. A turn ID is accepted by a connector at most once; a turn whose provider may have
   been reached is never repeated without a participant asking.
4. At most one turn per Thread is open.
5. Every `turn_finished` answers exactly one `turn_requested` and names it.
6. Every turn names the exact versions of every item and entry it used.
7. Only the host's attached connector runs a Thread's turns; a saved Thread runs none.
8. No entry contains an API key or a DMW token.

## Configuration

Section `[threads]`; the connector hub's, live updates' and MCP endpoint's settings are
in [connector-protocol.md](connector-protocol.md#configuration) and
[mcp-endpoint.md](mcp-endpoint.md#configuration).

| Setting | Default | Range |
|---|---|---|
| `default_history_preamble` | `full_history@1` | a known preamble method |
| `host_offline_grace_seconds` | 60 | ≥ 0 |
| `reattach_on_reconnect` | true | |
| `turn_orphan_timeout_seconds` | 600 | ≥ 60 |
| `default_turn_timeout_seconds` | 1800 | ≥ 30 |
| `default_maximum_tool_rounds` | 50 | ≥ 1 |
| `append_retry_limit` | 20 | ≥ 1 |
| `maximum_message_characters` | 20000 | ≥ 1 |
| `maximum_turn_input_bytes` | 2097152 (2 MiB) | ≥ 1, below the protocol frame limit |
| `maximum_entries_per_page`, `maximum_backfill_entries` | 200, 1000 | ≥ 1 |
| `host_offer_lifetime_hours` | 24 | ≥ 1 |
| `host_request_lifetime_minutes` | 10 | ≥ 1; then the asker is offered a fork (F55) |
| `secret_patterns` | API key, DMW token and private-key patterns (RE2) | list |
| `capability_overrides_file` | empty (none) | an operator's TOML file of `[[overrides]]` in the shape of `capability_overrides` entries (capabilities.md) |
| `[threads.preparation] estimated_characters_per_token` | 4 | ≥ 1 |

## Quality

- **NFR-5:** every failure outside a turn becomes a `problem` entry or an HTTP problem;
  every failure inside a turn becomes a `turn_finished` with a problem. Unknown connector
  states stay unknown (`provider_contact: possible`).
- **NFR-6:** T-16; turn inputs never hold keys; MCP tokens live only on the connector and
  in A's digest store; logs carry IDs, kinds, sizes and durations, never message text,
  turn input or agent output.
- **NFR-10:** pages and backfills are bounded; turn inputs are bounded below the frame
  limit; preparation reads only what selectors name.
- **Concurrency:** conditional appends and the unique index replace transactions, as
  module A does on a standalone MongoDB.

## Testing

Offline: entry numbering under concurrent appenders (many tasks, one Thread: no gap, no
duplicate); idempotent appends; conditional appends losing a race; the four state
machines; `decide` over table-driven logs (automatic and on-request steps, pending
messages, policy, fork, saved); preparation as pure functions (selector rendering,
compaction, digest stability); the T-11 matrix with a fake connector. With MongoDB
(`DMW_TEST_MONGO_URL`, databases `test_threads_*`): the repositories, startup
reconciliation, search. API: problem shapes, permissions, the live socket's backfill and
reconnect.

## Open points

Q-42 (who may write and host; whose rights the agent uses), Q-43 (where accepted
annotations live), Q-47 (redaction), Q-50 (cost limits).
Proposed 2026-10-20: tool turns, Workflow flattening and `seen_through_entry`
([processes.md](processes.md)); capability facts instead of the manifest
([capabilities.md](capabilities.md)).

## Carry-over

None. v1's thread queue and runner (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/threads/`)
were read for the lessons in V1-K5, K13, K14 and K15 only.

## Implementation plan for M3

The contract between the two implementers is the shared protocol schema
(`schema/connector-protocol/`, [connector-protocol.md](connector-protocol.md)) and its
example messages (`schema/connector-protocol/examples/`). Both sides test against the
examples; neither waits for the other.

```mermaid
flowchart LR
  P[0 Protocol models,<br/>schema export, examples] --> S1 & K1
  subgraph Server
    S1[1 Kernel: IDs, refs,<br/>error codes, event bus] --> S2[2 B: four item kinds,<br/>selector reads, search, patches]
    S1 --> S3[3 A: device authorization,<br/>scoped tokens]
    S2 --> S4[4 C core: log, records,<br/>state machines, runner, preparation]
    S3 & S4 --> S5[5 Connector hub]
    S4 --> S6[6 MCP endpoint and tools]
    S4 --> S7[7 HTTP routes, live hub]
  end
  subgraph Connector
    K1[1 Skeleton, generated types,<br/>config, secret store] --> K2[2 Pairing, hub client,<br/>journal]
    K2 --> K3[3 Capability discovery]
    K3 --> K4[4 ACP route]
    K3 --> K5[5 API-key route,<br/>MCP client]
    K4 & K5 --> K6[6 Logging, status, packaging]
  end
  S5 & S6 & K4 & K5 --> E[End-to-end: an annotation step<br/>through Claude Code and an API key]
```

**0 · Contract (first, together, one pull request).** Pydantic models of every connector
message, `dmw-export-schemas`, the exported JSON Schema, one example file per message
type, the CI check that schema and examples are current. The connector's
`npm run protocol:generate` produces its types from it.

**(a) Server, in this order:**

1. Kernel: `TurnId`, `AgentSessionKey`, `ConnectorId`, `HostOfferId`, `ThreadEntryRef`;
   the new error codes (each document's Errors section); the in-process `EventBus` port.
2. Module B ([workflows.md](workflows.md)): the four item kinds with validation and the
   `StepCatalogue` port; reads for ontology terms and slices, competency questions and
   label lists; `CorpusSearch` (SQLite FTS5 per corpus commit); `ReplaceItem` with an
   expected version and `PatchRdfItem` ([mcp-endpoint.md](mcp-endpoint.md#what-each-tool-needs-from-the-modules)).
3. Module A: device authorization and connector devices (signature check), scoped tokens.
4. Module C core: entry types and the log repository (T-1, T-2), Thread, turn, session and
   offer records with their state machines, the runner fold and `decide` (T-7),
   preparation (T-4), secret screening (T-16), provenance fold (T-14).
5. Connector hub: the WebSocket transport, authentication, presence and grace (T-8),
   capability merge with the manifest, dispatch, acknowledgements and reconciliation (T-11).
6. MCP endpoint and the M3 tools ([mcp-endpoint.md](mcp-endpoint.md)).
7. HTTP routes and the browser live hub (T-15); `npm run api:generate` for the web app.

**(b) Connector, in this order** ([connector.md](connector.md)):

1. `connector/` skeleton (Node 24, TypeScript strict, ESLint, Vitest), generated protocol
   types with runtime validation, the configuration file and its schema, the
   `SecretStore` port over the OS keychain.
2. Pairing (device authorization, device key), the hub client (authentication,
   heartbeat, reconnect, acknowledgements, outbox) and the journal.
3. Capability discovery for configured agents and API routes; the report.
4. The ACP route: agent processes, sessions, permission answers, progress mapping,
   cancellation; tested against a scripted fake agent built with the ACP SDK.
5. The API-key route: OpenAI-compatible client, the tool loop, the MCP client.
6. Local logging with redaction, `status`, packaging.

**M3 is done** (architecture §9) when one user runs the W-8 annotation step on a
fictional document through Claude Code, and once through an API key, and sees the
annotations, usage and versions in the Thread.

**(c) Web app** (outside this split, after server step 7): a Thread view (entries,
live progress, human-step answers, run and cancel), the connector pairing page and the
connector list, on the generated API types and `schema/thread-live/`.

**M4 then adds:** several users in one live Thread (permissions per Q-42), host offers and
fork offers (T-9), forks (T-10), search in the web app (T-13). The account keychain is after
the MVP ([connector.md CN-10](connector.md#cn-10--the-optional-account-keychain-end-to-end-encrypted)).
"Save as Workflow" is M5 ([workflows.md W-12](workflows.md#w-12--validation-the-step-catalogue-port-and-the-library)).

## As built in M3 (server)

Code: `server/src/dmw/threads/` (`domain/` pure values, the fold and `decide`;
`persistence/`; `preparation/`; `service/`; `connector_hub/`; `live/`) and
`server/src/dmw/api/routes/threads/`. Where the build settles a detail this document left
open, or differs, it is listed here.

- **Entry storage.** Each entry's MongoDB `_id` is `<thread id>#<number>`, so the primary
  key is the sequencer; the (thread, number) index stays for reads. The idempotency key is
  checked after the last number is read, so a retry never meets its own first write as a
  conflict.
- **Authors** are `{kind: "user", user_id}`, `{kind: "agent", turn_id}` or
  `{kind: "system"}`: one discriminator, like every other union.
- **Close and reopen** are `hosting_changed` entries with `change: closed` or `reopened`;
  there is no separate entry kind.
- **The revision** a conditional change names is the last entry number the actor saw
  (`expected_last_entry_number`); there is no separate revision counter.
- **Pending messages** are the Thread's own uncovered messages. A fork's inherited
  messages are history, never pending, so nothing answers at a fork (T-10).
- **No connector, no agent turn.** A Thread without an attached connector requests no agent
  turn; due steps and addressed messages wait until the host attaches one. Human steps do
  not wait.
- **Blocked candidates.** A preparation failure is a `problem` entry naming the runner's
  candidate (`step:<key>` or `reply:<last message>`). The same candidate is not tried
  again until a new message, a settings change, a Workflow action, a hand-off or the
  Thread going live.
- **Workflow completion.** When every step is done or skipped, the runner appends
  `workflow_event completed`, also in a fork whose path already has every step done.
- **Human steps** are requested when they become due through progress in this Thread,
  whatever their `start`.
- **A lost agent session.** When the connector no longer has a `continue` session, the
  turn fails with `provider_contact: none`, the server closes the Thread's sessions on that
  PC, covered messages are pending again, and a step is requested once more as `fresh`
  (T-5), once only.
- **A failed reply.** A reply turn that failed is never sent again on its own (T-11). Until
  another turn is requested, a reply that the person who asked requests (Try again) hands over
  the messages it covered once more, with their text; the viewer's `request_reply` names the
  failed reply's request entry as its target (A3-3).
- **Agent session records** are written when a turn is first sent, because only then is
  the connector known. A `continue` needs the session's MCP token to outlive the turn's
  timeout by five minutes. Every `turn.start` of a `fresh` or `isolated` session carries a
  newly issued token; a re-sent `turn.start` gets a new one for the same session.
- **A queued turn cancelled** before it was sent is finished by the server
  (`reported_by: server`, `outcome: cancelled`, `provider_contact: none`). An orphaned turn
  ends `failed` along the finishing path of the turn machine.
- **Defaults of a new Thread** without settings: no route (the host must pick one), the
  profile `dmw_tools_only`, no DMW tools in reply turns, the configured preamble method.
- **Capabilities** are resolved from the connector's reported facts and reviewed overrides,
  with their sources ([capabilities.md, As built](capabilities.md#as-built)); the shipped
  manifest of M3 is removed. Each `turn_requested` records in `capabilities` what its route
  was matched on.
- **Search** uses MongoDB text indexes with `default_language: none` (no stemming, any
  language) over entry text and Thread titles.
- **Events.** The kernel's in-process `EventBus` carries `ConnectorRevoked` from module A
  and module C's own `ThreadEntryAppended`, `ThreadStateChanged` and `TurnProgressed`. The
  live hub delivers entries by reading the log after the last number it sent, so entries
  reach a browser contiguous and once, whatever order events arrive in.
- **Background work.** The server recovers (finishes turn records whose result exists,
  runs `decide` for every open Thread) and then sweeps every two seconds: grace, orphans,
  re-sends and queued turns.

## As built for the web app's gaps (Q-57, Q-60 to Q-65)

- **Thread list (Q-61).** `GET /projects/{p}/threads` and `…/forks` return `ThreadListing`,
  the same shape the live socket sends: title, parent, state, host, last entry number and
  time, the open turn with its record's state, the open human step, whether the last
  finished turn failed and whether a Workflow step failed. It comes from the projection in
  `threads_threads` and one read of the open turns' records, never from folding a log.
  Every append moves `last_entry_number` and `last_entry_at` forward (`$max`); the status
  fields change only through entries after which the runner writes the projection.
- **Project feed (Q-62).** On `GET /threads/live`, `subscribe_project {project_id, limit}`
  (needs `read_project`) answers with `thread_list`, then sends `thread_listed` with one
  line whenever an entry is appended, the projection moves (event `ThreadListingChanged`)
  or the open turn's delivery state changes. Sends per project are serialised and read
  inside that order, so lines never go back; an unchanged line is not sent again. A
  reconnect subscribes again and gets the list again. Project subscriptions count towards
  `maximum_subscriptions_per_connection`. An error names the `project_id`.
- **Host offers (Q-60).** `GET /host-offers` lists what waits for the caller to decide,
  unexpired: offers made to them (`pending`) and requests for their role (`requested`, F55),
  with the Thread's title, project and both display names, leaving out projects the caller
  cannot read. In a Run the caller may not read (`RunVisibility`), the title and a request's
  `taker_refusal` are null; the offer stays, to decline. The web app polls it, so it is the host's notification of a request.
  `GET /threads/{t}/host-offers` lists the caller's own open offers and requests in that
  Thread, to withdraw one after a reload. `POST /threads/{t}/host-requests` asks;
  `POST /host-offers/{o}/approve` approves; decline and withdraw serve both ways. No entry is appended for an
  offer: T-2 has no host-offer kind, so that part of Q-60 waits for Johannes.
- **Route options (Q-63).** `GET /threads/{t}/route-options?connector_id=` takes each
  route the caller's connector reported (each agent with its default LLM and each listed
  LLM; each API route's LLMs), resolves it from the connector's facts and the project's overrides (each capability with
  its source), and names
  per turn of the default route (replies, and each agent step without its own route) the
  capabilities it lacks (`no`) or may lack (`unknown`). It is the same rule as T-4's
  check, [capabilities.md CAP-3](capabilities.md#cap-3--resolution-and-matching-happen-in-one-place-on-the-server)'s: a lack blocks, an unknown warns.
- **Agent mention (Q-64).** `GET /threads/{t}` names `agent_mention`.
- **Connectors (Q-57, Q-65).** See [connector-protocol.md](connector-protocol.md#as-built-in-m3-server).

## As built: settling and snoozing Threads (F44, 2026-10-27)

As in T3 Code, a person can settle (archive) a Thread, snooze it until a chosen time, and pin
it; a snoozed Thread wakes with a "Woke" badge. The placement is the person's own: the
Thread, its log and the other participants' lists don't change.

- **State machine.** `thread_placement` (`threads/domain/placements.py`): `active` →
  `settle` → `settled` → `unsettle` → `active`; `hide` goes where `settle` goes, for someone
  else's Run; `active`, `snoozed` or `woke` → `snooze` (a time
  after now) → `snoozed`; `snoozed` or `woke` → `wake` → `active`; `snoozed` or `woke` → `settle`
  → `settled`; `snoozed` → `thread_woke` → `woke`; `pin` from any state → `active`, `unpin`
  keeps the state (a settled Thread has no pin). Other moves are `illegal_state_transition`; a
  missing or past time is `invalid_value`. People send all but `thread_woke`, which only comes
  from the log; the route refuses it.
- **Pins** (Johannes, 27 Oct: "pinnable in the sidebar like in t3 code"), as T3 Code: pinning
  un-settles a Thread and ends its snooze, settling unpins it, snoozing keeps the pin, and
  pinning again keeps the first pin time. Pinning is open at any time; a woken Thread stays
  Woke when pinned (Sol S2). Each return to the
  active list (un-settle, wake, pin from Settled or Snoozed) sets `returned_at`, which the
  active order counts.
- **What can be settled or snoozed** (Johannes, 27 Oct: "Working threads are not
  snoozeable"; T3 Code's server refuses to snooze with a pending approval or user-input
  request, and to settle a running Thread or one with a pending question). A Thread with an
  open turn (queued, sent, running or being cancelled) can't be settled or snoozed, and one
  whose person step waits for an answer can't be snoozed: `thread_busy`, with
  `details.reason` `working` or `input` and `details.event` (`require_placeable`). Unlike T3
  Code, a waiting Thread may be settled (Johannes, 1 Dec 13:15: "I at least want to be able to
  settle them, not being able to settle them clutters the left sidebar"): it leaves only the
  person's list, nothing is decided, and its step waits on; it stays settled when the step is
  answered, and a person step asked after the settle brings it back (`thread_asked`, Sol,
  1 Dec). Only a Run's host settles it (`require_fitting_host`, `permission_denied` with
  `details.reason` `not_host`): other people's Runs are hidden, not settled (Johannes, 30 Nov
  13:40), by the event `hide`, which its host may not send. Hiding is open whatever the Run does,
  a working one too, and never ends it. It leads to the state `settled` and nothing new is
  stored, so a hidden Run follows that state's rules: a review waiting in it is set aside, a new
  request to the person brings it back, and `unsettle` unhides it (PRV-191, provisional). The top bar's count leaves out what a settled Run decides (the orchestrator, 1 Dec;
  module C's `set_aside`, below). The service decides
  under the Thread's lock, the one turns are requested under, from the folded log, so no turn
  starts between the check and the write (Sol S4). Un-settling and waking stay open. Each list
  line carries `can_settle` (`can_settle`) and `can_snooze` (`is_idle`); the line is the same
  for everyone, so the web app offers Settle only on the person's own Runs, and Settle and
  Snooze only when the line allows them. Settling ends a snooze, as in T3 Code. A tool step
  waiting for the PC owner's approval holds its turn queued (TR-B1-01): the connector rejects
  a tool version not yet approved there as retriable (`tool_consent_required`), the turn
  record keeps `awaiting_approval`, and the request the connector reports (`pending_approval`,
  a copy for display that the host may answer in the Thread, connector.md TA-6), and the hub
  sends it again until it is accepted. Waiting
  for an approval is not work, so such a Thread can still be settled or snoozed (T3 Code
  would refuse a pending approval). Its acceptance wakes the snoozes begun before it
  (`ApprovedTurnStarted`), as a requested turn's entry does. A placement is written only
  over its row as the writer read it (`PlacementRepository.save`), so no write read before a
  wake (an unpin) puts the snooze back; the writer reads again and decides anew, once.
- **What waits for the person, and the one Settle** (WEB-1, 20 Dec). Module C decides what a
  person's waiting work means for their Runs, and the web app words it
  (`threads/domain/viewer_waits.py`). The waiting work is what the person's review inbox holds
  (modules B and D). Each item waits in one Run, which answers its row, Settle all, set-aside
  and the count (`waiting_run`; the orchestrator, 20 Dec): the Run whose step decides it, where
  a send-back also makes the rework due; until a step has claimed it, the one Run it was made
  in; with no origin or several (a batch's change set), none, and it is a row of its own. A
  knowledge data result waits in the Run that made it. A closed Run asks no one for anything,
  so closing the Run whose step decides an item takes the item out of the inbox until Reopen;
  closing a Run a proposal was only made in does not, because a curator still has to decide
  the change set (the orchestrator, 20 Dec). Those Runs wait for the person; the
  inbox serves them as `runs_waiting_for_you`. Each list line carries `waited_on_status`, what the
  Run shows a person it waits on: Input where it is ready (the orchestrator, 5 Nov 08:49, on
  Johannes's 08:45 words), else its `display_status`. Live list lines stay the same for
  everyone; the web app joins the two in one place (`api/threads/statusForViewer.ts`). An inbox
  item whose Run the person settled is `set_aside`: it leaves the count and needs no
  row of its own until that Run asks them again, also while they don't read the Run
  (`settled_runs`). Settle is one command for every caller
  (`RunSettling`; `POST /projects/{id}/threads/settle` for many Runs, and the `settle` event
  of the placement route, whose answer carries `settle_outcome` and `end_problem`). It
  settles, then ends the Run (Close, which Reopen undoes) when the Run is the person's own,
  may be settled, shows them Input, and their `settle_waiting` preference says end (Johannes,
  15 Dec), and only where the person was told so (`may_end`: the row's or the Settle all
  dialog's wording); Close is refused once the log moved past the entry that decision read.
  Each inbox entry also names the Run it waits in (`run`). Each Run's
  outcome says what it did: `settled`, `ended`, `end_refused` (settled and waiting on, with
  the problem) or `refused` (nothing done). Reopen undoes both in one act
  (`RunSettling.reopen`): it reopens the Run, then undoes the settle the Run was under when the
  host pressed it. A refused Reopen moves nothing, and whatever the host did meanwhile (settled
  it again, pinned or snoozed it) stands.
- **Early wake** (Johannes, 27 Oct: "Yes to all 3"). On each appended entry, module C wakes
  snoozes of that Thread begun before it (`snooze_wake_of`): a turn requested (work starting,
  by a message to the agent, an automatic step, or the host's connector coming back to a due
  step) wakes everyone's; a person step requested wakes only the people who may answer it,
  by the rules its answer is checked by (Sol S1): nobody in a closed Thread; for a change set
  review, its curators; for a memory review, whoever may confirm or discard it (the memories
  module's `reviewers_among`), also while saved; otherwise the Thread's writers (only its
  host while saved, `may_write`) who may comment. Module A answers the two facts it owns
  (`PeoplePermissions`: who may comment, who curates the items). A turn's end wakes nothing: its
  start already did. A conditional update per snooze, so a settle or wake written meanwhile
  stays. Recorded, not read from the list's status, so answering the Thread doesn't undo the
  badge; it stays until the person opens the Thread, by any path (the Thread page ends it,
  Sol S5), or settles or snoozes it again, as in T3 Code.
- **Live notice.** Every placement write, a person's or an early wake, publishes
  `ThreadPlacementChanged` after it is stored. The live hub's project feed sends those people's
  sockets that follow the project `thread_placements_changed` (no payload beyond the project),
  in the project's order with the list lines, and the browser reads its placements again. It
  does so after each `thread_list` too, as a reconnect may have missed a notice. No reader
  depends on the order of the bus's handlers (Sol round 3, S5).
- **Storage.** `threads_placements` holds one record per person and Thread once they placed it,
  with `pinned_at`, `settled_at`, `snoozed_at`, `snoozed_until`, `woke_at` and
  `returned_at`; a
  record that ends active, unpinned and never returned is deleted again.
- **Routes.** `GET /projects/{p}/thread-placements` lists the caller's placed Threads that they
  read now (a place in a Run they stopped reading stays stored, unlisted);
  `POST /threads/{t}/placement` takes `event` and, for `snooze`, `snoozed_until`;
  `PUT /projects/{p}/thread-placements/pin-order` takes the caller's pinned Threads in their
  new order (`thread_ids`). All three need
  `read_project`. Each Thread list line also carries `created_at` and the times of the newest
  turn requested, turn finished and thing a person wrote (a message or an answer), which
  module C notes as entries are appended (`activity_field`) and the list's order counts.
- **Woke** in the web app (`features/threads/list/inboxPlacement.ts`): a `woke` placement, or a
  snooze whose time has come (that can't be undone). The list reads the placements again on
  the live notice. Opening a woke Thread from the list wakes it, which ends the badge. Snooze
  asks until when in a dialog, and a relative choice counts from the click.
- **Sections and order** (`features/threads/list/threadSections.ts`, the one owner; read from
  T3 Code's `Sidebar.logic` and `threadSort`). The sidebar has T3 Code's sections: Pinned (with
  a divider), Active, then the shelves Working, Snoozed and Settled, each collapsed until opened
  and remembered in the browser; a collapsed shelf still shows the Thread that is open. A
  Thread is in the first that fits: snoozed, settled (one's own) or hidden (someone else's, a
  shelf of its own, Hidden), pinned, shared, working, else active (Woke among
  them). Orders (Sol S3): Active by the latest of its start, its return, its newest turn
  requested or finished, and its wake; Working by the later of its start and what a person
  last wrote; other entries move nothing. Pinned by the person's pin order, then pins nobody
  dragged, newest Thread first (T3 Code's order); Snoozed by wake time, soonest first;
  Settled by settle time, newest first. Done, Ready and Closed are statuses, not sections: they
  show as the row's badge; whether a Thread is connected shows as the row's small sign, never
  its status (Johannes, 4 Nov 09:28, accepted 09:41 and 09:43). The Threads page's "needs you" groups (Input, Failed, Working) read
  the same sections and order, so snoozed and settled Threads stay out of them too.
- **Dragging** (orchestrator, 27 Oct: "mirror it fully"; T3 Code's drop planner in
  `Sidebar.logic`), in `features/threads/list/threadDrops.ts`, pure, and the sidebar makes the
  changes it names. Dropped on Pinned (or the "Drop here to pin" zone while nothing is pinned),
  a Thread is pinned at that place, or the pins are reordered. Dropped on Active, a pinned,
  settled or snoozed Thread comes back: unpinned, un-settled, or woken (and unpinned). Dropped on
  Settled, it is settled, where it may be. A working Thread doesn't move. Active keeps its
  activity order, as T3 Code's does while its Working shelf is on (its default); T3 Code's manual
  Active order only applies with that shelf off, which DMW doesn't offer. Dropping a pin on
  itself changes nothing, and a drop on a pin's lower half goes just after it among all the
  pins, so a pin the filter hides keeps its place. A reorder is the person's whole new pin
  order, all their pins, not only those the list's filter shows, in one request after any pin
  the drop needs (Sol, 27 Oct). Module C keeps it apart from the placements, as one record per
  person and project written whole (`threads_pin_orders`), so of two orders sent at once one
  wins entirely, and no pin, settle or snooze writes it. Each entry names the pin it orders,
  by when that pin began (`pinned_at`, kept through snoozes and pinning again, gone on unpin or
  settle), as read when the order is written (`pin_order_entries`); a Thread not pinned then
  gets none. A pin takes its place when the list is read, only from an entry for its current
  pin (`listed_placements`), so neither a stale order nor one from before an unpin brings an old
  place back, and a Thread pinned again starts without a place, as in T3 Code. Entries for
  removed pins are ignored until the next order drops them; nothing cleans up after an unpin
  (Sol, 27 Oct). Known limit, accepted at the end of the drag-ordering budget (Sol's final
  check of `5f76924b`): MongoDB keeps times to the millisecond, so a person who unpins and pins
  the same Thread again within one millisecond, with an order written for the first pin, gets
  its old place back. Only two requests inside that millisecond can do it; a unique pin ID would
  close it if it ever matters.
  The browser makes no order keys (T3 Code's `threadSort` makes them in the client; here the
  places are module C's own). The browser's own drag events carry it (the app has no drag
  library). Keyboard: Alt+↑ and Alt+↓ on a pin move it past the pin shown above or below.
- **Snooze choices** follow T3 Code: in 1 hour, in 3 hours, this evening at 18:00 while that is
  over an hour away, tomorrow at 9:00, next Monday at 9:00 unless that is tomorrow, or a time of
  one's own.

## As built: segment subjects (2026-10-20)

A Thread may bind a document `VersionRef` or a `SegmentRef`. Starting, forking and
changing bindings validate the segment against the pinned document and corpus version.
`subject_text@1` renders only that subtree and keeps its document paths; plain rendering
also identifies the subject path. A segment-type scope includes the subject itself when
its type matches. Whole-document subjects keep their existing rendering.

**A unit with its context (#104, 1 Dec).** The analysis unit of a register is a head with one
subentry. Where the subject segment is a unit, its context is the segment that leads its
siblings, as content-search.md SG-9 defines it (`Segment.units`, module B; `context_of` gives
it for one path). No corpus or segment type is named: a corpus's split rule makes the
leading segment. `subject_text@2` renders the context's whole text on one line under its own path, before
the unit (`[head] …` then `[subentry.5] …`), so no part of it falls between its children. A
selection (W-15) shows each context once, and not where it selects the context as an entry
itself. Version 1 stays as it was (W-4, invariant 3); a step moves to version 2 by its own
change.

The frozen turn records the full segment reference in `versions_used.subject` and in
the selector's `references_read`, with each context `@2` rendered. Annotation submissions use full document paths and quotes within those
segments. A segment-bound turn admits the subject and, for a unit, its context, for
annotations and instance-data evidence alike (`span_anchoring`, one rule for every Run, the
selector version aside); it rejects sibling units, other paths and another document. The server anchors quotes to absolute, half-open Unicode code-point offsets
in the original document; exports and annotation review keep that same coordinate system.

Sources links parent segment paths as well as leaves. A segment's detail view offers
**Start a Workflow on this segment**, using the document's existing start dialog
(*superseded by [web-app.md WA-11](web-app.md#wa-11--starting-work-the-thread-view-in-preparation),
proposed, F27: the header's one start action binds the focused segment*). The
suggested Thread title includes the document title and segment path. The list projection
also carries the exact subject independently of the editable title. Both Thread lists
and the header show the document title and segment path at the pinned version.


## As built: skipping a waiting human step (2026-10-20)

Step progress allows `in_progress → skipped` for a human step that waits for an answer:
the skip withdraws its request, and a later answer to it is refused. A step with an open
turn is still not skipped (`thread_busy`). Batch runs use it for "review at the end"
([workflows.md, As built: batch runs](workflows.md#as-built-batch-runs-fr-wf-5-aud-59-2026-10-20)),
since 15 Nov as a deferral through their own command (`Hosting.defer_step`), by the
same rules, what later steps require included, and never of an acceptance step; the
deferred review is taken up where the result is accepted.

Security follow-up L-4 (2026-10-20): the browser live socket authenticates the session
and checks `READ_PROJECT` again for every active Thread and project subscription on a
fixed `session_recheck_seconds` deadline. Incoming traffic cannot postpone that deadline.
Every client message is revalidated before it changes subscriptions. Revocation closes
the socket: 4401 for an ended session, 4403 for lost access to a project or a Run
(what the browser does then: [T-15](#t-15--live-updates-for-browsers)).

## As built: source updates (M3-1, 2026-10-21)

Built provisionally, awaiting acceptance of Q-124's host rule. `threads.source_updates.sweep()`
runs in the background loop with the other sweeps:

1. Module B reads each connected source's new `ref_updated` events into update requests
   (one per connection and new commit, `content.source_connections`).
2. Each pending request starts one Thread of the connection's Workflow, hosted by the person
   who connected the source (Q-124 (a)), bound to the project content's and the corpus's
   latest versions and to `source_version = <source>@<new commit>`. Its creation key is the
   connection and the commit, so a repeated sweep or a restart starts nothing twice.
3. A started request's Thread goes live on the host's online connector; while none is online
   the request says "Waiting for the host's connector to come online." A corpus change set
   proposed from the Thread marks the request `proposed`; a Workflow that ended without one
   found nothing to change, and the commit counts as imported.
4. Work that can never go on by itself settles once, by the `resource_kind` that is missing
   (`settled_by`, 16 Nov): a started request whose Thread was removed is withdrawn (built
   provisionally, awaiting acceptance); a Workflow version that is gone, no longer allowed by
   the project's pins, retired or withdrawn, a gone corpus or source commit fails it with that
   reason. Everything else waits for the next sweep: a start still going on, a
   host offline, a removed project's request (F121), a step that failed in the Run. The log
   names the missing kind once per change, not once per sweep. A request asked again after
   a failure starts a new Thread: its creation key also names the Thread before. A start
   cut off before its request said so goes on with the Run it made (`ThreadStarts.resume`).

The import's provenance names the source and the old and new commits (old: the corpus's
last merged import from this source), and merging it marks the new commit imported.
Not built: server-side preparation without any host's PC (Q-124's decision points there;
ADR-0022 proposes bounded server jobs and leaves the runtime seam to a spec change).

## As built: checks on human structured answers (2026-10-25)

Module C checks a human answer before appending it (T-8). A review keeps the input
slot's output kind, document versions, label-list version and instance-data model
version; a review without that structured input is refused. Those versions are
compared before anything the result names is opened, for an answer and for the edited
result of a talk (F105): any other version gets that one refusal. The project's present
library pins are not asked, so an older Run is still answered. A text or choice step
takes no result. A review of a change set keeps that change set; only its head may
differ, as a saved edit moves it. Instance data runs through B's existing instance-data
checker: data model terms, triples and the pinned version's SHACL shapes. Evidence must
match the quoted text and half-open code-point offsets in its frozen document and segment. Annotation
edits use the existing annotation checker and the same exact-span check.

A refusal is `output_invalid`, with indexed `problems`; no answer is appended and
the human step remains waiting. A B check stopped for a transient reason
(`time_limit_exceeded`, `engine_failed`; `CannotRunReason.is_transient`) is no verdict on
the answer: it is `dependency_unavailable`, nothing is appended, and the same answer can
be sent again. Any other reason a check could not run repeats on every run, so it is one
of the `output_invalid` problems, with B's reason. An answer holds 1 to
`maximum_annotations_per_submission` statements, or at most that many annotations, as
an agent's submission does. A human step records no turn's `versions_used`, so the
segment-level selection anchors of an agent turn are not applied; the allowed sources
are the reviewed result's frozen document versions. Successful instance statements retain B's canonical
triples. An unchanged confirmation passes the same checks. A carried correction
uses the document and data model of the explicit frozen review input, not historical
Thread bindings or the project's latest versions.

B returns a check report, but agent submissions currently retain only the checked
output, not that report. Human answers follow the same storage contract. Durable
report retention for both paths remains after-demo work; no new storage is added.

## As built: content annotations after review (2026-10-26)

Built provisionally, awaiting acceptance: this changes when, and from which entry, a
content annotation proposal is made (Q-43, W-11, reviews.md R-8). Johannes's decision on
the direction ("the person step is the review, and what they save is what gets
proposed") is decided (`decision.dmw.review-makes-the-proposal`, D2). The engine step
audit's E-01 and E-04 name the defects this fixes.
One rule decides it,
in `threads/domain/content_annotations.py`. It reads the Workflow version's definition:
a `review_output` human step whose reviewed input slot is bound to an agent step's
`result` reviews that step's annotations; if several are, the first in the Workflow does.
Reviews can form a chain, each later one bound to the earlier one's `result`; the last
review of the chain makes the proposal (D22 (3), since 2026-10-26). Step names play no part.

| The Workflow | Proposed set | When | Origin entry |
| --- | --- | --- | --- |
| No `review_output` step reviews the agent step | the agent's | its turn completes | the agent's `step_output` (unchanged) |
| A `review_output` step reviews it | the participant's confirmed or edited set | they answer that step | the `human_input` |
| That review step is skipped | the agent's set the skipped request showed; without a request, the step's latest | the skip is recorded | the agent's `step_output` |

- The answer's set has already passed the checks of [checks on human structured
  answers](#as-built-checks-on-human-structured-answers-2026-10-25): the agent's annotation
  checker, the exact-span check, and the reviewed result's document and label-list
  versions. The artifact's `derived_from` is the agent turn's content version, document,
  label list and subject. The answer leads back to the agent's output entry: its
  `answers_entry` is the review request, whose reviewed input names that entry.
- An answer proposes the output its request showed. If the agent step runs again while
  the review waits, the rerun's request withdraws that request (`supersedes`); an answer to
  it proposes nothing, and the review asked again for the new output proposes (RF-03, since
  2026-10-26). Older logs without it keep the earlier behaviour: the waiting request stays,
  and its answer proposes the output it showed.
- Each answer and each skip makes at most one proposal. A retried answer (same client
  key) appends nothing, so it proposes nothing again. A skip proposes nothing for an output
  an answer or an earlier skip already settled. If the review step is asked again and
  answered again, that second answer is a new proposal, just as a rerun of the agent step
  is.
- The proposal's client key is its kind, the entry that owns it and its target
  (`annotation-set:<thread>#<entry>->project-content`; a batch chunk's is
  `annotation-chunk:<batch>#<chunk>->project-content`). B reserves the key before the
  change set's branch exists (`propose_change_set` with `client_key`). So when the log
  publishes an entry's event again after an interrupted append, or a chunk is proposed
  again, the same change set is returned and finished. The origin stays evidence, not
  the uniqueness rule. A chunk still searches by origin, but only for finished
  proposals made before keys existed. A keyed one that a stop cut off after B reserved
  it is finished through its key on the next round.
- A failure to read the path or propose is a `problem` entry naming the entry (NFR-5).
- Batches use the same rule (`all_due`). With `chunked` change sets, the children propose
  nothing of their own, and a chunk's origin is each item's answer or, where the review
  was skipped ("review at the end"), each item's output entry. A rerun completed while the
  review waited is not grouped until a review settles it.
- Module D still receives no human-reviewed content annotations (K-1): they reach curated
  content through this proposal only. The exclusion follows the review chain
  (`reviews_annotations_kept_from_data`): a review of an earlier answer is excluded when
  the agent output at the start of the chain goes to content or stays in the Thread log.
  Only the input a review confirms or edits counts, never one it shows as context.
- Annotations whose destination is `thread_log` stay in the Thread (G2, 3 Nov; built
  provisionally, awaiting acceptance): nothing here proposes them, they and their reviews
  are no knowledge data (`kept_from_knowledge_data`), and a later step such as
  `builtin:save_annotations@1` saves them into a change set.
- A rerun of the agent step after its review is settled reopens the review, so the
  runner asks for it again by itself (D22 (1), since 2026-10-26; [As built: fork
  continuation and reruns](#as-built-fork-continuation-and-reruns-2026-10-26)). Its answer,
  or its skip, proposes the rerun's output.
- A Thread that leaves its Workflow while the review waits proposes nothing for that
  output (D22 (2), kept): leaving is neither accepting nor skipping.
- In a chain of reviews the earlier answers propose nothing; the last review's answer
  does, with that answer as the origin. Skipping the last review proposes what its request
  showed (the earlier review's answer); without a request, the chain's latest set. No seed
  Workflow chains two reviews.

## As built: editing a review in the web app (2026-10-26)

The person step is the review (`decision.dmw.review-makes-the-proposal`, D2): a
`review_output` step on annotations is answered in v1's span editor in edit mode, as v1's
annotation review worked (`legacy/dmw/datamodel-workflow/frontend/src/components/ner/AnnotationReviewDialog.tsx`).
While the step waits for a participant who may write, the reviewed set shows once, in the
editor, instead of the read-only input view.

- Select text in a segment and choose a label to add a span; choose a span to change its
  label or remove it. A span is moved by removing it and selecting the right text, as in
  v1; there are no drag handles. A changed label keeps the agent's note; an added span has
  none. Every document the set anchors shows, so spans can be added to one without any.
- The button reads Confirm while the set is unchanged and Submit changes once it differs.
  Both send the set through the existing human-input route as `result`, so the server's
  checks above admit it and its set is what the Workflow proposes.
- The answer entry shows the set it sent, read-only in the span view, as v1 showed the
  reviewed result. It says "confirmed" or "edited" against the set its request reviewed
  (the request keeps its frozen input), and only "sent" while that request is not in the
  loaded log. An edited set shows open; a confirmed one is folded, since the request above
  shows the same set.
- The editor works in UTF-16 offsets of one segment's text; `documentOffsetsOf`
  (`features/annotation/annotationPlacement.ts`) turns an added span into the server's
  code points of the whole document, at the same boundary that places the spans.
- An `output_invalid` refusal's `problems` name annotations by their index in the sent
  set, which is the span's `id` in the editor. Each reason shows on its span (outlined
  label tag, under the text, in the tooltip); reasons with `index: null` show above the
  text. They show only while the sent set is the one on screen.
- Checked in the browser on a disposable instance with fictional data (2026-10-26): on a
  live "annotate and model" Thread, a span was added (overlapping two others), one
  relabelled and one removed; the answer was sent with Submit changes, and the change set
  "Annotations of V12/0001" was saved from that `human_input` entry with exactly the
  edited set. Keeping an agent's note and showing a refusal on its span are covered by
  unit tests only: that agent wrote no notes, and the editor makes no span the server
  refuses.
- A review of instance data still confirms the result as it is, with a comment: no
  statement editor is built. The seeded "Review the instance data" step's instructions
  still ask to correct, add or remove statements; that is open.

## As built: fork continuation and reruns (2026-10-26)

Built provisionally, awaiting Johannes's review in action (D6 and D22 in
[decisions-pending-2026-10-26.md](../decisions-pending-2026-10-26.md); his answers at the
end of [johannes-intent-2026-10-26.md](../sources/johannes-intent-2026-10-26.md)). It fixes
the engine step audit's E-02: a fork onto a new Workflow version reset all progress, an
explicit suffix run could finish without the Workflow ever completing, and a rerun left
the Workflow completed while batch observation counted it as done.

**v1 first, as Johannes asked.** v1 has no Thread forks. Three pieces come closest:

- `legacy/dmw/datamodel-workflow/src/datamodel_workflow/branch_storage.py`
  (`import_latest_branch_examples`) carries each regest's latest annotation and ontology
  onto another data model branch's latest version. It skips what is already there and reports
  what it imported, skipped, missed or failed. It re-stamps the carried result with the
  new version, so the result no longer says which version made it.
- `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/runtime/pipeline_release.py`
  compares a run's frozen recipe, policy and tool versions with the current ones and
  refuses with "changed; rerun and review it".
- `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/routes/threads.py`
  (`continuation_preview`) shows what a continuation would carry before it is made.

Taken: "unchanged" means the same frozen definition, and what changed runs and is
reviewed again. Not taken: re-stamping. A kept step keeps its own entries and versions.
The preview is not built (open point 4).

**Two shapes.**

- (A) *Decided at the fork, recorded in the log.* The fork service has the fork point's
  folded progress and both Workflow outlines. A pure function (`threads/domain/fork_continuation.py`)
  decides the continuation, and `fork_origin` records it. The fold applies what is recorded.
- (B) *Derived in the fold.* The fold keeps, per step key, the step version that settled it,
  loads the outline of every Workflow on the path, and compares them at the fork.

(A) is built. It freezes the decision at the fork, like the fork's Workflow version and
bindings (T-3). The fold keeps one outline and does no I/O, and a later change of the rule
cannot move an existing fork's progress. (B) would read every ancestor's outline on each
load. Skips and input-binding changes also leave no step version in the log, so (B) could
not see them.

**The continuation.** `fork_origin.retained_steps` lists the steps the fork keeps, each
with its state at the fork point (`done` or `skipped`), and `continue_with_step` names the
step that becomes due. The fold starts the fork's progress from these (`retained_done`,
`retained_skipped`); the other steps are not due. Nothing starts by itself, as at any
fork. By default a step is kept, in order from the first step, while:

1. it was done or skipped at the fork point, whether an agent, a person or a tool did it;
2. its step version and input bindings are the same in both Workflow versions;
3. it does not read `@fork_point`, which is the fork's own;
4. the fork works on the same material: the same corpus version, subject, selection,
   source version and context outputs. Only the content version may differ.

The first step that fails one of these is where the fork goes on; the steps after it start
not due, even if unchanged. When every step is kept, the runner records the fork's
Workflow as completed without running anything. A step the caller names
(`continue_with_step`) must be a step of the fork's Workflow, and every step before it must
have been done or skipped at the fork point; otherwise `invalid_value`. Those steps are
kept even where their definition changed: the participant chose so (FR-WF-4). A fork with
the same Workflow, the same material and no step named keeps its progress as before,
a waiting human request included. The ancestors' entries, `completed` events included,
stay as they are; a fork with a continuation starts not completed. A fork recorded before
this change, without `retained_steps`, folds as before.

**Forking onto another corpus version (D6).** `POST /threads/{t}/fork` takes
`corpus_version`, a version of the Thread's corpus. The subject and the selection follow
their documents into it, and a segment keeps its path. A document that version lacks is
`invalid_value` on `bindings.subject`. Since the material changed, no step is kept by
default, and the earlier entries stay the parent's. The web app's fork dialog offers the
corpus's versions beside the newest data model and Workflow version. The document version is
not chosen on its own: a Thread's subject must be the document's version in its corpus
version (T-3), so choosing the corpus version chooses it.

**A rerun reopens the steps after it (D22 (1)).** Running a done, skipped or failed step
again sets every later step that is due, done, skipped or failed back to not due
(`reopened`), and clears the Workflow's completion. When the rerun finishes, the next step
becomes due through progress in this Thread. So a review step asks again by itself, and an
`automatic` agent step after it runs again when it is reached. The runner records
`completed` again once every step is done or skipped.

**A rerun supersedes a waiting human step after it (RF-03 and R2-01, after the Sol
reviews).** When a participant runs an agent or tool step again while a later human step
waits, the rerun's own request entry (`turn_requested` or `tool_turn_requested`) names the
waiting request in `supersedes`. A run under the Workflow key does so whatever step
version it pins, since it moves that step's progress. One entry carries both, so the
withdrawal never takes effect without the rerun: the server prepares the rerun first and
writes nothing if it is refused, and it appends the entry on the head it prepared from,
so an answer appended in between makes the rerun conflict (`thread_log_conflict`) and the
answer settles the review. An answer that comes after the rerun is a late answer to a
superseded request. A human step is still not asked while another one waits
(`thread_busy`). The fold withdraws the request (`in_progress -> not_due`), so the step is
asked again by itself once the rerun finishes, against the new output. The old request
stays in the history; it may still get one answer, which is kept and settles nothing: no
progress, no output for later steps, no content proposal and no knowledge data
(`path_rules.superseded_requests`). The web app shows "Superseded by a newer output" on
the old request. Logs written before this change, where the agent step reran while a
review waited, fold as they did. An earlier form wrote the withdrawal as a separate
`superseded` workflow event; it existed only on the unreleased branch `wt/runner-forks`
(4b2ba7b7 to f592cb30), was never merged or pushed, and no stored log holds it, so there is
no reader for it.

**A fork of a fork (RF-01, after the Sol review).** Progress is tracked for the path's
current Workflow only. A continuation an ancestor's fork recorded for another Workflow
adds history and outputs but no progress; the path's own fork records its own. No
ancestor's outline is read. A fork can therefore move to another Workflow version again,
and again.

Closed: which kept results need equal inputs (the Sol review's RF-02) is decided by
Johannes: a fork keeps what the person keeps, with the versions it was made with, and a
kept step that read an item with a newer version gets a quiet note. The fork dialog's
preview (D37) is built.

**The fork dialog reads the fork point (RF-04, after the Sol review).**
`GET /threads/{t}/fork-point?at_entry=` returns the bindings and Workflow at that entry,
from the same `ThreadStarts.fork_point` the fork uses. The dialog takes its defaults,
the bindings it sends for "newest versions" and the check whether a corpus version
differs from them, and labels the entry's own corpus version "As at this entry". The
server's inheritance is unchanged: a fork that names no other versions gets those at the
entry.

**Batch observation.** The fold owns completion (`path_progress.WorkflowProgress`): a
rerun, a fork's continuation or another Workflow clears it, so the flag means "completed
and nothing ran since". Batch observation still looks at an open turn, a failed step and,
as defence in depth for older logs, a waiting human step first, so running, failed or
waiting work is never reported done.

**Two reviews in a row (D22 (3)).** See [content annotations after
review](#as-built-content-annotations-after-review-2026-10-26): the last review of a chain
proposes. D22 (2) and (4) are kept as they were built.

**Review branches are refused (built provisionally, awaiting acceptance; the Sol review's
design limit 2).** A chain starts at the first `review_output` step bound to an agent
step's `result` and follows each review bound to the one before's `result`; steps between
them do not break it. Two reviews of the same result would branch it, and no rule says
which branch proposes. So module B's Workflow check (`content/process/workflow_rules.py`)
refuses, for an agent step whose annotations go to a content change set, a second review
of any result in its chain (`definition_invalid` at that review's binding). Results for
knowledge data are not proposed this way and are not restricted. No seed or library
Workflow branches its reviews (checked on 2026-10-26). A review bound later in the
Workflow postpones the proposal until it is answered or skipped: work between the two
reviews runs before anything is proposed.

**A fork keeps what the person keeps (RF-02, decided by Johannes on 26 Oct, evening).** A
fork is a split at a point: what is kept stays, with the versions it was made with, and
from the split point on steps run again. DMW never makes a kept step run again, so the
retention rule above stays as it is. When an item a kept step read (a project artifact, a
label list, an ontology module) has another version at the fork's content version, the fork
records a quiet note instead (`fork_origin.kept_input_changes`,
`threads/domain/fork_notes.py`). A newer content version alone is no note: only what the
step read counts, so a fork onto a newer data model notes only the steps whose reads changed. The
fork finds them once: from the kept step's last completed agent or tool turn
(`versions_used`), each item resolved at the fork's content version through module B
(`process_items.find_item`). A read it cannot compare, such as a document segment or an item
the data model does not hold, and a step whose reads are not recorded, get no note. Human steps
read nothing to note. The notes apply also when the fork keeps the progress as it is. The
web app names the item, never its version IDs: "Made with an older version of *RG core
labels*" (`ItemReferenceName` without its version; items have no version labels), with the
exact versions in the tooltip only. The Thread shows the same line on the kept step in its
step list (`ThreadBody.kept_input_changes`, folded from the Thread's own fork entry, never
resolved again), until that step runs again.

**The fork dialog previews the fork (D37).** `POST /threads/{t}/fork-preview` takes the
fork's own request (`ForkRequestBody`, which the fork's body extends) and returns the steps
of the fork's Workflow with the progress each starts with, whether it keeps its result, the
step that runs from the fork point, and the notes. It writes nothing. The fork and the
preview share one planner (`threads/services/thread_actions/fork_planning.py`):
`ForkPlan.origin` is the `fork_origin` entry the fork appends, and the preview folds that
same entry onto the path, so the two cannot differ. The dialog builds one request for both.
Each previewed step carries the step version the fork's Workflow runs under its key, and
the dialog names it from that Workflow's definitions (its step's name, else its key's name
there), never from the Thread's current Workflow and never by its key.

Code: `threads/domain/fork_continuation.py` (the rule), `threads/domain/path_progress.py`
(step progress per key, split out of the fold), `threads/domain/path_fold.py`,
`threads/services/thread_actions/thread_starts.py` (the fork service and the fork point),
`threads/services/thread_actions/conversation.py` (supersession),
`threads/batches/domain/observation.py`, `threads/domain/content_annotations.py`,
`content/process/workflow_rules.py` (review branches), `api/routes/threads/`
(`corpus_version`, `fork-point`), and in the web app `features/threads/hosting/ForkDialog.tsx`,
`forkVersions.ts` and `features/threads/status/threadStatus.ts`.

**Open, for Johannes in action:**

1. A rerun that reaches `automatic` agent steps runs them again: new paid calls, which
   follow from "a rerun reopens the steps after it".
2. **Segments keep their position, not their identity (the Sol review's design limit 1;
   the orchestrator is asking Johannes).** A fork onto another corpus version keeps a
   segment subject's path, such as `subentry.2`. Segment paths count position, so after a
   new petition is inserted the same path may name another petition, and the fork runs on
   it without saying so. A missing path is refused; a moved one is not detected. The
   review's minimum for "the same segment in the newer version" is a visible old and new
   subject and a required reselection when continuity is unclear. Johannes answered D35 on
   26 Oct, evening (use the newest, with a note that older versions exist); building that
   is outside this package, so the behaviour here is unchanged.
3. **Review branches (the Sol review's design limit 2).** Refused for now (above); a rule
   for which branch proposes, or how branches converge, is Johannes's.

## As built: change-set reviews in Threads (ADR-0026 slice 2, P3, 2026-10-27)

Built on `wt/p3-work-in-threads`. ADR-0026 is accepted; the parts from ADR-0031 are built
provisionally, awaiting acceptance.

- **Curators answer a review step.** A human step with the response `review_change_set`
  reviews the change set its input names. Each curator answers on the head they saw:
  approve, request changes, scrap or merge (`human-inputs` with `review`). Module A's
  coverage comes through the port `ChangeSetCuration`, whose adapter uses the review
  routes' own rule. Module B records the decision first; the answer entry follows, on a
  freshly read head where the request still waits. An approval leaves the step waiting for
  the other curators. A merge is admitted by B's `merge_admission`, the same rules as the
  merge, and settles the step. A send-back makes the step that produced the change set due
  again, on request, and hands its comment to that step's next turn. A scrap settles the
  step; nothing after it becomes due. Curators answer while the Thread is saved.
- **The merge is a step.** `builtin:merge_change_set@1` merges, through
  `ReviewService.merge`, the change set its input names, as the curator whose merge answer
  that input was read from, after A answers their coverage again. Its output is the head B
  merged. A built-in turn is claimed with a lease and a fencing token (safety locks,
  2026-10-27). Once a lease runs out, after a stop or a stall, any process takes the turn
  over and finishes it from the outputs it recorded, runs it again when its effect's
  owner reconciles it (the checks, the merge), or records `turn_interrupted` (T-11). The
  merge step has B admit its token before A is asked, so B refuses a stalled holder's
  merge even when the new holder was refused. B writes the merge decision into the change
  set's record, conditional on its revision, which admitting a newer token changes; a
  stalled holder therefore records no merge intent (option A, 2026-10-27).
- **One review subject.** Module B records which Thread step decides each change set; the
  first review step requested for it claims it. Answers and merges from any other Thread,
  a fork included, are refused with the review Thread named. Reviews and inbox rows name
  it (ADR-0031 D4).
- **Outcomes.** B publishes `ChangeSetOutcomeRecorded` for a send-back, a scrap or a merge.
  Each origin Thread and the review Thread gets one `outcome_notice` entry per outcome,
  read from B's history. B also saves each outcome, and each decision a curator's answer
  carried, in the change set's outbox, in the same write; C confirms them once they are in
  its Threads. Every process sweeps the outbox at startup and each maintenance round, so a
  stop between B's write and C's entry loses nothing. Startup still reconciles open
  Threads, for outcomes recorded before the outbox (ADR-0026, option A). The Thread shows
  its `latest_outcome`; "completed" keeps its execution meaning.
- **Routes as adapters.** Where a review subject exists, the decide and merge routes answer
  through that step. Change sets made outside any Workflow are still decided directly until
  ensured review Threads exist.
- **Edit steps** (ADR-0031 D2). A human step with the response `propose_change` takes the
  change set the person saved in today's form: the Thread's project content, open, at its
  head, written by them and reviewed in no other Thread. The review tail decides it.

Not yet: ensured review Threads (ADR-0032 D3's start inputs), the write-route ratchet (D6)
and the self-merge policy (2e).

## As built: edits and memories as Workflows (ADR-0031 D2, D5, 2026-10-27)

Built provisionally, awaiting acceptance.

- **Human steps take values** (ADR-0032 D7, extended). A run of a human step may pass
  values for its declared inputs, fitted by `fitted_values` like an agent step's: this
  run's value, else the Workflow's default, else the step's. The `human_step_requested`
  entry freezes each as an input with `from_entry: null` and a `value`
  (`turn_inputs.human_step_inputs`, `Runner.human_step_draft(loaded, plan)`). A value for
  no declared input, or a required input with nothing to fill it, is refused as a field
  problem of `input_values`. A declared Workflow input whose destination is a required slot
  now counts as filling it, as a binding does (W-7 invariant 4 widened; module B,
  `workflow_rules.py`). No connector is needed: a human step is never dispatched.
- **Library Workflows** ([memory.md MEM-2](memory.md#mem-2--who-creates-a-memory-people-and-agents-in-workflows-adr-0031-d5)):
  "Edit an item" (`edit` on request: a `propose_change` person step with the required
  input `item`, an exact `VersionRef` as text; then the review tail, `review_change_set` on
  `edit.result` and `builtin:merge_change_set@1`); "Keep a memory"; "Review memories". A
  Workflow's `purpose` marks each for the web app (ADR-0031 D3).
- **Memory steps.** A `keep_memory` answer carries the memory (`memory` in the human input
  body) and is written through the memories service; a `review_memory` answer is `choice`
  `confirm` or `discard`. A `human_input` entry with `ends_workflow` settles its step and
  skips every later one, so the Workflow completes (a memory kept at once needs no
  review).
- **Each memory's own Thread.** A memory kept in a keep run names that Thread (`kept_in`)
  and the origin its `origin` input names (`attached_to`). A memory kept by an agent's
  `save_memory` or the HTTP keep route gets a "Review memories" run of its own, started by
  its owner: a proposal waits in its review step, an active one has it skipped.

## As built: the Thread view, round 3 (F67 to F69, OW-01, OW-03, OW-04, OW-06, OW-08, OW-09, 2026-10-28)

- **Going live without an agent.** Attach is the one place every go-live passes through. A
  Thread with no route takes the automatic choice on that connector (`AutomaticHosting`, next
  bullet) as the host's own logged settings change, before `went_live` (F55). With several or
  none, the host chooses; the composer and a Problem entry about the missing route show the
  Thread's "Runs with" row with **Choose** (W-07). A source update's Thread, started without
  settings, so gets the route a message needs (F67).
- **"Runs on" says where; "Runs with" says with what (W-07, DR-C-02).** The header says
  "Runs on: ‹PC›", and its Change picks the PC and the profile: the hosting form shows how the
  Thread's LLM fits that PC, carries it there only where it is offered, and never chooses one.
  "Runs with: ‹agent · LLM›" is the one name and component for the agent and LLM: the Thread's
  default once, under the header and wherever the composer or a problem asks for an LLM; on an
  agent step only where it has its own, which its host may give it. Whether a route can run
  now is module C's one answer with its reason (`RouteUnavailability`, CP-11), which route
  options, dispatch, the connector listing, setup and the provider cards all read.
- **One owner of the automatic host (BA12-02, H-03).** `AutomaticHosting` decides where a
  Thread runs without asking, for attach and for the web app (`GET
  /threads/{t}/automatic-host`): the person's last host if its route runs every turn, else the
  only ready route that does (an agent with its own default model, or an API route that lists
  one model), across their online connectors. Whether a route fits, the default memory tools
  included, and whether a route is needed at all are the route options' answers alone
  (`drops_default_reply_tools`, `needs_route`); hosting, the hosting form, the start form and
  batches take them as they are. With no agent step left to run, none is needed: the Thread
  runs on the person's last PC, else their only one, whatever LLMs it has, keeping a route
  there that serves replies, else none. The choice is whole: the route, the permission
  profile the Thread's steps need (Q-81, `suggested_profile`, which route options also give
  the hosting form), fallbacks without the route, and the default memory tools off a route
  without tools. The last host is kept per person in two records, written from the log when a
  person's step leaves a Thread live (going live, a hand-off, a settings change): the last PC
  (`threads_last_pcs`) every time, and the last LLM (`threads_last_hosts`: connector, route,
  profile) only with a route, so a run without an LLM erases none. The browser keeps neither.
- **Auto-settle decided when it writes (BA12-01, BA12-05).** `auto_settle` is module C's own
  placement event, allowed only from an active, unpinned placement; a person's Settle still
  unpins. Under the Thread's lock, the folded log and the placement as they are then decide
  it. A round reads one page of 100 quiet, idle Threads per project (index `project_quiet`),
  never a start or import cut off before its first entry,
  shared by everyone listing it, and the next round goes on after it. It asks whose Runs a
  person reads only to settle some, and at most once a minute for a person and project where
  they don't read others' Runs (`PlacementScopes`); the placement list asks each time.
- **Who runs the open turn.** The overview's and the live state's open turn state `executor`
  (`agent` or `tool`) and `requested_at`, so a tool step never reads "Agent working" and its
  elapsed time counts from its request (F67).
- **A tool's count of its work.** A tool turn's progress may carry `work_progress` (`done`,
  `total`), relayed like any progress and kept in the live snapshot; the open turn's line shows
  the bar and the elapsed time ([connector-protocol.md](connector-protocol.md)). Before it, a
  `model_download` (`received_bytes`, `finished`) says the PC fetches the embedding model the
  tool names, and the line shows that and the megabytes received until it is `finished` (V-4).
- **Renaming.** The host renames the Thread for everyone in it: a `title_changed` entry
  (`title`, `previous_entry`), conditional on the entry seen, closed Threads refused. The fold
  and the list's projection take the title (F68; who may rename, built provisionally, awaiting
  acceptance).
- **Settling instead of closing.** The web app no longer offers Go offline, "Agent answers
  every message" or Close (F69). Detach, close and reopen stay in this module (T-8); a Thread
  closed before can still be reopened by its host.
- **Auto-settle.** A person's preference `auto_settle_after` (off, one day, three days, one
  week, one month; off by default, provisional) settles, in their own list, those Threads
  of their projects that they read (`RunVisibility`) and that are idle, unpinned and in the
  active list, with no entry and no return by them since the cutoff. Module C's background round does it with the person's own settle,
  decided under the Thread's lock; module A answers whose and which projects
  (`AutoSettlePolicies`), as T3 Code's "Auto-settle inactive threads".
- **Every message is to the agent** (OW-01): the composer sends each with the agent's mention;
  the answering policy stays until F70 settles it.

## As built: tool runs without a step (W2-6, 2026-10-28)

Built provisionally, awaiting acceptance ([processes.md, As built: `run_tool`](processes.md#as-built-run_tool-and-a-participants-run-of-a-tool-w2-6-2026-10-28)).

- `tool_turn_requested` may name no step (`step_key`, `step` `null`), and then proposes
  nothing. With `called_in` it is the agent's `run_tool` run inside that agent turn: the
  fold keeps it beside the open turn (`PathView.open_called_runs`), its result closes no
  turn and moves no step, the runner appends it unconditionally while the agent turn
  writes on, and makes sure it has its turn record as it does for the open turn (T-11). A
  fork does not carry an unfinished one; it finishes on its parent's path.
- Without `called_in` it is a participant's run (`request_turn` with `tool`): the open turn,
  refused while another is open (`thread_busy`), covering no messages.
- A message may mention a tool version (`{"kind": "tool", "tool": <VersionRef>}`), the
  project's own or a pinned library's; the turn that answers it may run it.
- `TurnRequestedPayload.item_tools` freezes the versions the agent may run; absent when
  empty, so earlier turns keep their bytes.
- The web app: a tool inserted with Add… or `@` is sent as a `tool` mention, and "Run ‹tool›
  yourself…" under the composer opens the tool's parameters and inputs (text as typed,
  other kinds as JSON) and requests the run. Its block names the tool.

## As built: the chat is for the agent (F70, R2, K-01, 2026-10-28)

Follows FR-THREAD-3, 4, 6 and 7 as accepted on 29 Oct ([his words](../sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening),
`:1424`; R2; K-01's wording adjusted by R2 to Q-101). It supersedes OW-01's "the composer sends each with the
agent's mention" and the M3 answering policy (T-6, Q-19, Q-64).

- **The answering policy and the agent mention are gone.** `ThreadSettings.answering_policy`,
  `[threads] default_answering_policy` and `[threads] agent_mention` are removed, and so is
  the overview's `agent_mention`. A message's `mentions` are `EntryMention`s and `ToolMention`s
  (W2-6) only; the HTTP body refuses people and the agent.
- **Old logs mean what they meant.** Settings recorded before F70 have their
  `answering_policy` read away. A message recorded before F70 keeps its `addresses_agent`;
  `false` marks talk between people, which no turn answers, so going live on an old Thread
  (the seeded saved runs end with such notes) starts no turn nobody asked for. Its mentions of
  people and the agent are read away; the text still shows the name.
- **Dispatch (R2).** `domain/answering.py` owns whose turn may run where (`runs_for`,
  `replies`, `own_messages`, `waiting_for_sender`); `decide(view, outline,
  serves_participants=…)` uses it, and the guard `require_own_route` refuses a participant's
  explicit agent run on the host's PC. `services/turns/route_sharing.py` answers whether the
  attached connector serves participants, asking server keys (`ParticipantRoutes`, connected
  by `build_server_keys`): a connector is a server host when the server holds a server-host
  record for it (`server_keys/service.py`, `serves_participants`; one per person a project's
  `server_key_groups` admits, ADR-0023; after its 1 Nov amendment, one per person a group of
  theirs lets use the keys there), never the connector's own report. Without server
  keys, none does.
- **Overview.** `GET /threads/{t}` names `serves_participants` and `waiting_for_sender` (entry
  numbers). The web app marks a waiting message ("Waits until you take over…") and says so in
  the composer for a participant who doesn't hold the Thread.
- **What a Run needs** (16 Nov, package run-needs-honest). The facts carry `needs`
  (`domain/run_needs.py`): `connector` when a step of the process schema followed now runs on a
  DMW Connector (an agent or talk step, or a tool step whose tool isn't built in), `llm` when
  an LLM carries out part of a step (`KIND_AXES`). A built-in tool that runs units as sub-Runs
  (`batch_catalogue.SUB_RUN_TOOLS`, today `run_plan_units`) needs both: the server runs the
  step, but its units run on the Run's connector with its LLM. A Run that follows no process schema, or
  left it, needs both. The answer is the process schema's, not the remaining steps': a later
  step can be run to (F100) and a finished one run again. The Run view shows where it runs
  only with `connector`, and the LLM choice and the message field for an agent only with
  `llm`; without it, the open turn a tool runs keeps its progress and Cancel there, and
  someone else who may fork it gets a line on what a fork starts with. The server runs a
  built-in tool, so a saved Run's open turn of one works rather than waiting offline: the
  status rule reads the turn record's `runs_on_server`, and the open turn says so
  (`ProjectedTurn.runs_on_server`); only a turn on the host's PC waits for it.
- **Who answered** (F70). A reply's `turn_requested` names its sender (`requested_by`), so
  the agent's answer shows the agent's avatar, badged and named ("Ada's agent") when it
  answered another person.
- **The composer.** `@` inserts documents, artifacts, tools and the writer's own memories
  (personal scope only, Johannes, 28 Oct); `/` inserts skills and prompts. Artifacts, tools,
  skills and prompts come from the library's one search (F38), so pinned libraries' items are
  offered and a tool is inserted by the same reference Add… inserts.
- **Not built here.** A host dismissing a participant's waiting message (R2's open choice,
  recommended), lease timings (question 7 of 26 Oct, open), and person steps assigned to a
  group (F18: groups don't exist in module A yet; curator review steps already go to their
  curators).

## As built: a keyed start is complete, or completed as meant (BA15D-01, 2026-10-28)

Built provisionally, awaiting acceptance of the slice. A start writes the Thread record, then
entry 1 (`thread_started`): two writes, so a stop between them leaves a record without a
first entry, which no one can load. The record now also keeps its start intent: the
`thread_started` payload the start is to write (`StoredThread.start_intent`). `ThreadStarts`
alone answers whether a keyed start is complete. `ThreadStarts.resume(actor, key)` gives the
run a start with that key made, loadable: a complete one as it was made, whatever its source
or model did since; one cut off before its first entry completed from its intent, as it was
meant; `None` when no start used the key. A start whose key was used before for another
intent is refused (`idempotency_key_conflict`), whether or not that start's first entry is
in. What the intent holds comes from the start's request: its title, Workflow, bindings and
settings as given (or the policy's default settings), and its input values as module B
resolves them at the pinned model version; nothing generated per call. So a start retried with
the same request, after the model moved on, returns its Thread (`test_thread_start_retries.py`).
Callers ask the start owner, never the record: a curator's acceptance review (BA16-06), a
document's presentation started on request, and a batch item's child Thread; only an absent
start reads today's model and Workflow. A record from
before starts kept their intent, or a fork's, is completed by a start with the key, as
before. The other form, making the record and entry 1 durable together, needs a multi-document
transaction, which DMW's persistence does not use.

## As built: switching Workflow at any step (F126, 2026-10-29)

Built provisionally, awaiting acceptance ([ADR-0040](../adr/0040-switching-workflow-within-a-thread.md),
proposed). It extends T-7's "attach a Workflow to a free Thread" to a Thread that follows one,
in the same Thread, as F105's "the same agent thread" asks.

- **One entry.** `workflow_event: started` with `from_workflow`, `after_step`, `carried`,
  `input_values` and `supersedes`, each left out when empty. The host appends it through
  `WorkflowSwitches.switch` (`threads/services/thread_actions/workflow_switches.py`), which
  owns starting a Workflow on a Thread that exists; `Hosting.workflow_action` no longer does.
  Refused while a turn is open (`thread_busy`) and in a batch item's Thread
  (`invalid_value`, rule `batch_item`). It withdraws a waiting human request (RF-03).
- **The fold** (`domain/path_outputs.py`, split out of the fold as `path_progress.py` was; the
  rule in `domain/workflow_switch.py`). The left Workflow's latest outputs move to
  `PathView.earlier_outputs`, `carried` holds the outputs the switch named by destination, and
  `departures` each Workflow left with the step it was left after, which the view's log line and
  step names read (`ThreadBody.departures`). Each output records the step version that made it
  (`PartOutput.step`). The new first step is due and starts nothing by itself. A branch onto
  another version of the Workflow drops the carried outputs, as it drops the start values.
- **Plans and runs** read a carried output where the slot has no wired one
  (`turn_inputs.wired_or_carried`), as `carried_output` (`ValueSource.CARRIED_OUTPUT`).
- **Options** (`POST /threads/{t}/workflow-switch`, writes nothing): the outputs made so far,
  each with its step's name, and the compatible Workflows without the one followed, each
  prepared by module B with what it carries; or the one named, with the person's choices.
  The switch itself is `POST /threads/{t}/workflow-actions` with `event: started`.
- **Module B** decides what fits (`fitting.begins_with`, `takes`) and what is carried: the
  first step's open slots only (`input_sources.carry_candidates`); a later step asks for its
  own when it is due (W-7 B). `prepare` serves the start and the switch
  (`services/process/workflow_preparation.py`).
- **The web app**: `features/threads/page/switch/` (the inline switch, outputs so far, a free
  Thread's "Choose a Workflow…"), the chooser's card slot in `WorkflowChoice`, and the log line.

## As built: the turn record is the only writer of a turn's status (2026-11-01)

Johannes accepted the design on 1 Nov, about 23:15 ("Yes, with all three defaults",
[his words](../sources/johannes-intent-2026-10-26.md)): turn record shape 2 with an eager
upgrade at startup (Q-1), the direct `server_failed` edges (Q-2, N1), and a legacy final record
with neither entry nor kept result reported and left alone (Q-4). The orchestrator decided
Q-3 (an in-process lane per turn now), Q-5 and Q-6. The rest of this section (N2, N3, N5 and
the departures below) is built provisionally, awaiting acceptance.

**One owner.** `TurnRepository.apply` (`persistence/turns.py`) is the only write of a turn
record. It reads the record, asks the pure `decide` (`domain/turn_control.py`) and writes the
decided record conditional on its `revision`; a lost write reads and decides again. Callers
issue commands and hold no conditions of their own. Every row below also needs the turn
*open*: no kept result and no entry's number.

| Command | Who | Allowed when | Writes |
|---|---|---|---|
| `Offer` | dispatch, hello, maintenance | queued (first send) or dispatched to the same connector, not accepted (resend); same attempt; not built-in | `dispatched`, the connector, `last_start` (the frame's message ID) |
| `Accept` | `turn.accepted` (its attempt), `turn.status` running, the agent's first tool call | dispatched, by its connector | `running`, waits cleared; when cancelling or decided: no move, `turn.cancel` |
| `Requeue` | retriable `turn.rejected` | dispatched; it answers the newest start (`in_reply_to == last_start`) | `queued`, next attempt, one wait |
| `Cancel` | a participant | queued, dispatched or running | queued: keeps `cancelled`, `none` (also after a retriable rejection, Q-6); otherwise `cancelling` and `turn.cancel` |
| `Lease` | built-in claims | claim: queued, no claim; renew: same token; take over: the lease ran out | token and expiry (facts) |
| `Keep` | every finisher | the connector it was sent to; the holder of the claim's token; a final rejection answering the newest start; a server end whose evidence holds (sent, or an `unknown` answer to this connection's cancel) | the result; a server end's contact: `none` while queued or never started, else `possible` |
| `Finish` | `TurnResults` after the entry | the entry's number not noted | the final state, the number, nothing kept, no waits |

A later finisher with the right to finish gets the result kept first, never
`idempotency_key_conflict`; a holder whose claim was taken over is refused (`ClaimLost`).

**Results** (`TurnResults`): `keep`, then `deliver` writes the `turn_finished` (or
`tool_turn_finished`) entry from the kept result, then `finish`. `recover` completes what a stop
or a failed write left: at startup every record with no entry's number, by the partial index
`unfinished_turns` (`created_at`, `_id`; `finished_entry` null); each maintenance sweep, the
kept results. A taken-over built-in turn is recovered from its entry or outputs, run again
only where its effect's owner reconciles it and nobody cancelled it (Q-5: a `cancelling` one
starts no new effect), otherwise `turn_interrupted`.

**Delivery lane** (Q-3): `ConnectorHub.lane(turn_id)` orders one turn's frames in this process:
an offer holds it from the access check through `turn.start`, a cancel from its write through
`turn.cancel`. Replies count only as answers to the newest frame they name
([connector-protocol.md, Delivery](connector-protocol.md#delivery-acknowledgements-and-idempotency)).
Several hub processes would need the connector's receipts instead.

**Stored turn records, shape 2** (`TURN_RECORD_VERSION`): `turn_record_version`, `revision`,
`completion` (the kept result; was a tool turn's `recorded_run`, ADR-0026 option A) and
`last_start`. `recover` runs `upgrade` first: one write per older record, conditional on its
shape, so a stopped upgrade resumes; it logs "N turn records written in shape 2", which the
deploy rehearsal checks with the count by shape (D-12). Reads take shape 1 as it is until
then, and any write upgrades its record. S5: a final record a stop left without its entry's
number gets it from its entry at startup; one with neither entry nor kept result is logged by
ID and left alone (Q-4). S8: a built-in turn claimed without a lease or token gets one that ran
out when it was last written, so the next sweep recovers it as any expired claim. S9 to S11
need no migration: `connector_id` and `dispatched_at` are never cleared, `cancel_reason` is
written only by the move to `cancelling`, and a never-sent turn is never `cancelling`.

Departures from the agreed sketch, each built provisionally:
- Two kinds of kept result, not three: an agent turn's `turn_finished` payload or a tool turn's
  run, each written by the connector, a built-in tool or the server.
- A connector's result is kept from any open state of the turn it was sent to, `queued`
  included, as before; it proves the turn ran.
- Renewing a lease and keeping a built-in result are conditional on the token alone, as in
  ADR-0026-D5, not also on an unexpired lease.
- `rejected_final` is gone: a final rejection is a `server_failed` end.
- A queued turn's server end, its connector revoked among them, records `none`; it was
  `possible`.
- Recovery reads the unfinished records in one query, not in pages.

## As built: maintained items rebuild by themselves (ADR-0044, 2026-11-03)

Johannes, 3 Nov 09:42: "it should ofc run byitself its no agent eunning and just tooling"
([his words](../sources/johannes-intent-2026-10-27-frontend.md)). Module B decides what is out of
date and commits the rebuild; module C runs it
(`threads/services/thread_actions/maintained_rebuilds.py`).

- **What is due.** Module B lists the open change sets whose head leaves a maintained item they
  concern out of date, with the first level of those items in rebuild order
  (`MaintainedItemService.rebuilds_due`).
- **One record per change set and head** (`threads_maintained_rebuilds`, states in
  `REBUILD_STATE_MACHINE`: running, waiting for host, committed, failed, superseded). Its host is
  the host of the change set's previous record, else the change set's opener.
- **A free Thread** (no Workflow), bound to that head and keyed by change set, head and attempt,
  so a repeated sweep or a restart starts nothing twice. It goes live on one of the host's online
  connectors; without one, the record waits for one.
- **One tool turn per item**, one at a time: the declared step with its declared parameters,
  keyed by the item. The item tool runs on the host's PC, as any item tool does (ADR-0015).
- **The commit.** When every item's turn gave its declared output, module B commits them at
  exactly that head (`commit_rebuilt`), keyed by change set and head. A turn that failed, or gave
  no artifact, fails the record with the connector's or B's reason.
- **A head that moves** ends the record: committed if B holds its keyed commit (one made before a
  stop), otherwise superseded, its open turn cancelled. A late result is never committed; B's
  verdict at the new head decides what runs next.
- **When it runs:** in the server's Threads background work, every maintenance interval, after
  recovery at startup.
- **"Rebuild on my PC"** (`MaintainedRebuilds.rebuild_here`): the caller becomes the record's
  host in a new attempt, with a Thread of their own. A turn the old host's PC was not sent yet
  is cancelled first; one it was sent may have run, so it is not moved (`thread_busy`, reason
  `rebuild_running`, with the Run and no turn). The
  move is conditional on the record's revision: of two callers the first wins. A failed record
  may move too, so another PC can try.
- **"Update from main"** (`MaintainedRebuilds.update_from_main`): module B updates the change set
  from `main`, and the rebuild at the new head keeps the last host.
- A rebuild turn's step key is the item's role.
