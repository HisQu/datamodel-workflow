# C-C2 · Memories: notes and verbatim Thread passages kept at hand

Status: revised 2026-10-21 after Johannes's "both can be valid … find out whats state of
the art, implement that!" ([verbatim](../sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)).
MEM-B1 to MEM-B4 are **built provisionally, awaiting acceptance** (see *As built*) ·
Owner: module C (`dmw.threads.memories`) · Container: DMW server · Language: Python 3.13

Revised 2026-10-27 for [ADR-0031](../adr/0031-work-happens-in-threads.md) D5, accepted
with Johannes's refinement: "Yes its own small thread and we can give permissions for it
in user settings and memory edits are possible through accessing them from the respective
thread or workflow views" ([verbatim](../sources/johannes-intent-2026-10-26.md#accepting-the-adrs-the-safety-questions-memories-and-libgit2-27-oct-morning)).
"User settings" reads as the person's own profile settings (DMW Grilling, recorded in
[decisions-frontend.md](../decisions-frontend.md) in commit 17bddb1b). MEM-1, MEM-2, MEM-5
and MEM-7 say what changed; the server part is **built provisionally, awaiting
acceptance** (*As built: ADR-0031 D5*).

Q-20 is revised ([status line](../open-questions.md#q-20--what-becomes-a-memory),
[verbatim](../sources/johannes-intent-2026-10-21.md#verbatim)): Thread history stays the
main memory, searched with `search_threads` and `read_thread_entries`
([threads.md T-13](threads.md#t-13--search-and-references-fr-thread-8)). Memories
complement it for "things that we definitely need verbatim from a thread". Unused ones are
cleaned up by a process, owners see a catalogue and can clean up at any time, and the goal
is to "shorten the load on the reading threads process".

## Responsibility

Keep a small, curated set of memories that agents and people need again: each one a title,
an optional note, and the exact Thread passages it rests on. Make them cheap to find and
read, track their use, and retire the ones nobody uses.

## Satisfies

FR-THREAD-8 (agents find and quote earlier Threads), FR-THREAD-9 (tools that condense
context), NFR-6 (no secrets), the privacy rules in [AGENTS.md](../../AGENTS.md#privacy-and-diagnostic-access-carried-from-v1).
Proposed new requirement (text for Johannes, not edited into
[requirements.md](../requirements.md)):

> **FR-THREAD-10 (should).** People and agents can keep memories: a note with the Thread
> passages it rests on, or a verbatim passage alone. Whether an agent's memory is kept at
> once or waits for a person is a project setting. Memories have an owner-visible
> catalogue, can be cleaned up at any time, and a cleanup process retires memories not
> used for a long time. *Acceptance:* an agent in a new Thread reads a memory's note and
> exact passages without searching Threads; a memory unused past the configured period is
> retired by the cleanup.

## State of the art (researched 2026-10-21)

Primary sources, all accessed 2026-10-21. "Agent, in turn" means the model writes through a
tool while it works; "background" means a separate pass over finished sessions.

| Product | Who writes | When | Review | Scope | How it is read | Size and staleness | User controls |
|---|---|---|---|---|---|---|---|
| **Claude Code** `CLAUDE.md` / auto memory ([docs](https://code.claude.com/docs/en/memory)) | `CLAUDE.md`: the user. Auto memory: Claude, from corrections and preferences, or when asked "remember …"; skips what the code or `CLAUDE.md` already say | Agent, in turn ("Saved 2 memories") | None before saving; plain files the user can open | `CLAUDE.md`: org, project, user. Auto memory: per repository, machine-local; on by default | `MEMORY.md` index loaded every session (first 200 lines or 25 KB); topic files read on demand | Near the limit Claude is told to merge or drop stale entries; exempt from the transcript retention sweep | `/memory` lists and opens files, toggles `autoMemoryEnabled`; `CLAUDE_CODE_DISABLE_AUTO_MEMORY=1` |
| **Claude API memory tool** ([docs](https://platform.claude.com/docs/en/agents-and-tools/tool-use/memory-tool)) | Claude, through the `memory` tool (`view`, `create`, `str_replace`, `insert`, `delete`, `rename`) | Agent, in turn; told to check memory first | The application's handler decides | Whatever store the application maps `/memories` to | Agent `view`s on demand ("just-in-time context retrieval") | Docs advise capping file size and "periodically delete memory files that haven't been accessed in a long time"; strip sensitive data in the handler | The application's |
| **Claude.ai** ([help](https://support.claude.com/en/articles/11817273-using-claude-s-chat-search-and-memory-to-build-on-previous-context)) | Claude "saves on its own", and the user can say "remember this" | Agent, during the chat ("as you chat, rather than summarizing conversations after they end"); the legacy system synthesised every 24 hours | None | Account memory plus one memory per project; a project can turn off account memory | Memory as context; chat search is a separate RAG tool with visible tool calls | Not stated; deleting a chat does not delete its memories | Settings → Memory lists topics to edit or delete; pause; reset; incognito; per-chat off; Team/Enterprise owners decide |
| **ChatGPT** (OpenAI help and release notes, via search; direct fetch refused with 403) | ChatGPT, automatically; the user can ask | During chats; reference chat history is a second, retrieved layer | None | Account; projects can be "project-only" | Saved memories as context; chat history retrieved; "Sources" shows which memories were used | Automatic memory management keeps relevant details "prioritized" by recency and frequency; version history | Manage, delete, restore versions, turn off, temporary chat |
| **OpenAI Codex** ([memories](https://learn.chatgpt.com/docs/customization/memories), [config](https://learn.chatgpt.com/docs/config-file/config-reference)) | Background extractor and consolidator; `AGENTS.md` for rules that must always apply | Background, after a chat is idle (`min_rollout_idle_hours` 6) | None; off by default (`features.memories`) | Local `~/.codex/memories/` | Injected into new sessions (`use_memories`) | `max_unused_days` 30: unused memories leave consolidation; secrets redacted; `disable_on_external_context` skips chats that used MCP or web search | `/memories` per chat; delete all; settings toggles |
| **Gemini CLI** ([Auto Memory](https://geminicli.com/docs/cli/auto-memory/)) | The agent edits Markdown memory files for explicit instructions; Auto Memory drafts patches | In turn for explicit instructions; Auto Memory in the background (sessions idle ≥ 3 h with ≥ 10 user messages) | Auto Memory: every patch waits in `/memory inbox` for approval; it may not edit project `GEMINI.md` | Project, subdirectory, private, global tiers | `GEMINI.md` tiers loaded; drafts never loaded | "Defaults to creating no artifacts unless the evidence is strong" | `/memory add · list · show · inbox`; experimental flag, off by default |
| **GitHub Copilot Memory** ([docs](https://docs.github.com/en/copilot/concepts/agents/copilot-memory), [engineering blog](https://github.blog/ai-and-ml/github-copilot/building-an-agentic-memory-system-for-github-copilot/)) | The agent, through a `store_memory` tool with `subject`, `fact`, `citations`, `reason` | Agent, in turn | None; repository facts only from users with write access | Repository facts for everyone with access; user preferences per user | Recent memories in the prompt; citations checked against the current branch before use ("only validated facts are used") | Unused for 28 days: deleted; use may reset the timer; a contradicted memory is stored again corrected ("self-healed") | Repository owners review and delete; users delete their preferences; admins turn it off per repository |
| **Cursor** ([1.2 changelog](https://cursor.com/changelog/1-2)) | Background-generated from chats, or on request | Background | "User approvals for background-generated memories to preserve trust" | Project | As rules | Not documented | Settings → Rules. A forum moderator reports the editor feature removed in 2.1 (not in the [2.1 changelog](https://cursor.com/changelog/2-1); unconfirmed) |
| **T3 Code** ([repository](https://github.com/pingdotgg/t3code)) | No memory store of its own; the harnesses it drives (Claude Code, Codex …) keep theirs | — | — | It keeps Codex's `memories/` local to each provider home instead of sharing it ([CodexHomeLayout.ts](https://github.com/pingdotgg/t3code/blob/main/apps/server/src/provider/Drivers/CodexHomeLayout.ts), `SHADOW_LOCAL_ENTRY_NAMES`) | — | — | — |

**The dominant pattern.**

1. **Two layers.** Rules people write (`CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, rules) are
   always loaded. Memories the agent writes are "a helpful recall layer" (Codex) beside
   them, never the place for rules that must hold.
2. **The agent writes, in the turn, through a tool.** Claude Code, the Claude API, Claude.ai,
   Copilot and Gemini all let the agent save while it works, and the user can always say
   "remember this". The write is visible (a notice or a tool call), not hidden.
3. **What the agent writes in a turn is kept at once; what a background pass writes waits.**
   Gemini's inbox and Cursor's approvals gate background extraction; no vendor gates
   in-turn writes for personal memory. Codex extracts in the background without review but
   is off by default.
4. **Shared scope is gated.** Copilot takes repository facts only from people with write
   access; Gemini Auto Memory may not touch the shared `GEMINI.md`; Claude Code's auto
   memory is personal and machine-local, and the shared file stays human-written.
5. **A small index always, details on demand.** Claude Code's 200-line index plus topic
   files; Claude's memory tool reads just in time; chat search is a separate tool.
6. **Evidence with the memory.** Copilot stores citations and checks them before use;
   its preferences may cite "direct user quotes". A wrong memory is replaced, not argued
   with.
7. **Unused memories expire.** Copilot after 28 days unused, Codex after 30; Anthropic
   advises deleting files not accessed in a long time; ChatGPT ranks by recency and use.
8. **The user sees, edits and deletes everything,** can switch memory off, and can keep
   one chat out. Deleting a chat does not delete memories drawn from it (Claude.ai,
   ChatGPT).

**Where vendors differ:** in turn (Claude, Copilot) versus background (Codex, Gemini Auto
Memory, Cursor); free text (Claude, Codex) versus fact plus evidence (Copilot); on by
default (Claude Code, Copilot individual plans, Claude.ai) versus off (Codex, Gemini Auto
Memory); and expiry by the store (Copilot, Codex) versus pruning by the agent (Claude Code).

**For DMW.** DMW follows the dominant pattern and Copilot's evidence: agents save in the
turn through an MCP tool, with a reason and the passages it rests on; people save too.
Personal agent memories are kept at once; project memories wait for a member by default,
because a project memory steers every member's agents and persistent memory is an
injection surface (Cursor's warning, [industry practice](../research/2026-10-20-r1-r2/industry-practice.md)
S18, S34). Both are a project setting, not code. No background extractor in the MVP: it
would read Threads with no person present.

## Concepts

| Term | Meaning |
|---|---|
| **Memory** | A title, an optional note, and 1 to 5 **sources**: spans of Thread entries in the same project. With no note the passage itself is the memory (verbatim); with a note the sources are its evidence. Source text is always read from the entry, never copied. |
| **Origin** | `person` (kept by a person) or `agent` (saved by an agent in a turn, with its reason and turn). |
| **Scope** | `project`: readable by the project's readers and offered to every agent turn in the project that may read memories. `personal`: readable only by its owner and offered only to turns run by the owner's agent (Q-101 (b)). No cross-project scope. |
| **Agent memory policy** | Per project and scope: `keep` (active at once), `confirm` (held until a person confirms) or `off` (agents may not save). |
| **Memory index** | Titles and IDs of the active memories a turn may read, within a token budget. |
| **Use** | An agent's `read_memories` of it in a turn. Listing in the index is not use. |

## Decisions

### MEM-1 · A memory is a note with its passages, never a copy

```text
Memory {
  memory_id, project_id, scope: project | personal, owner_user_id,
  title (≤ 120), note (≤ 1000) | null, reason (≤ 300) | null,
  sources: [{ entry: ThreadEntryRef, start, end }]    # 1..5, code points of the entry text
  origin: { kind: person | agent, user_id, turn_id | null },
  state, confirmed_by | null, confirmed_at | null, replaces: memory_id | null,
  created_at, updated_at, last_used_at | null, use_count, stale_since | null, retired_at | null,
  kept_in: thread_id | null,                          # ADR-0031 D5: its own small Thread
  attached_to: { thread_id, step_key | null } | null  # where it was kept from
}
```

- **Its own Thread and its origin (ADR-0031 D5).** `kept_in` is the memory's own small
  Thread. `attached_to` is the Thread, and step, it was kept from. The sources already
  name the Threads the passages lie in, but not the step, and a memory attached to a step
  may quote another Thread, so the origin is its own field. A Thread lists the memories
  kept from it (`?attached_to=<thread id>`), each with its `kept_in`; a memory's own
  Thread finds its memory with `?kept_in=<thread id>`.

- A source lies inside the text of a message, an agent's answer or a human step's comment.
  Tool results and step outputs are not sources: they are reproducible from versions.
- Agents and people give a source as `entry` plus `quote`, the first occurrence unless
  `occurrence` says otherwise, as `submit_annotations` anchors. The agent cannot invent
  text: a quote not in the entry is refused.
- Span length 1 to `maximum_span_characters` (default 4000). Entries never change (T-1),
  so a source resolves to the same text forever.
- The note is the only text DMW stores, and only when someone wrote one. It is screened
  against T-16's secret patterns, as are the sources.
- Collection `threads_memories`, owned by module C. Search runs over titles and notes, so
  the passage text is never indexed a second time.

### MEM-2 · Who creates a memory: people and agents, in Workflows (ADR-0031 D5)

Memories are made and reviewed by two library Workflows, each run a small Thread of its
own (ADR-0031 D5, built provisionally, awaiting acceptance):

| Workflow (`purpose`) | Steps | Runs when |
|---|---|---|
| **Keep a memory** (`keep_memory`) | `keep`: a person step (`keep_memory`, on request) with inputs `passages` and `origin`; then `review`: a person step (`review_memory`) on `keep`'s `result` | a person keeps a selection, from any Thread or step |
| **Review memories** (`review_memories`) | `review`: a person step (`review_memory`, on request) with input `memory` | a memory made outside a keep run waits; or a person reviews one |

- **A person keeps** passages in the keep step's view, today's **Keep as memory** dialog:
  title, optional note, scope and the passages. The answer creates the memory through the
  memories service, kept in that Thread and attached to the `origin` input. A personal
  memory is active at once. A project memory follows the project's agent memory policy:
  under `confirm` it is `proposed` and the review step waits, unless the keeper may
  approve project memories (then keeping is the confirmation); under `keep` (or `off`,
  which only stops agents) it is active. An active memory's answer records
  `ends_workflow`: the review step is skipped and the Workflow completes. Whoever may
  approve answers the review step, also while the Thread is saved, as curators answer
  change set reviews (ADR-0026 D2).
- **An agent saves** with `save_memory` (MEM-4) during a turn it runs, at most
  `maximum_saves_per_turn` (default 3). The tool call entry records it in the Thread, and
  the memory is attached to the turn's Thread and step. Its state follows the policy for
  its scope:

  | Policy | Agent memory becomes | Set by | Default |
  |---|---|---|---|
  | `keep` | `active` | | |
  | `confirm` | `proposed`, until confirmed or discarded | | |
  | `off` | refused with `permission_denied` | | |
  | project scope | | the project (a project administrator, `manage_members`) | `confirm` |
  | personal scope | | the host, in their own profile settings (`personal_memory_policy`) | `keep` |

  The memory then gets its own Thread, a **Review memories** run: a proposed memory waits
  in its review step, run with the memory as its value; an active one has the step
  skipped, so the run completes. So an agent's proposal is a waiting step, not only a
  catalogue entry. The HTTP keep route (API clients) does the same.
- **Who may** (module A, F17 style; **built provisionally, awaiting acceptance**): three
  project actions, each with a project rule naming the roles that may. Defaults match the
  rules before ADR-0031:

  | Action | Rule | Default roles | Before |
  |---|---|---|---|
  | `keep_project_memory` | `memory_keep_roles` | reader, contributor, project administrator | `comment` |
  | `approve_project_memory` | `memory_approve_roles` | contributor, project administrator | `propose_change` |
  | `edit_project_memory` | `memory_edit_roles` | project administrator; the owner always may | owner or `manage_members` |

  Personal memories stay their owner's: kept with `read_project`, confirmed, edited,
  retired and deleted only by them. The memories service asks module A once per operation
  through its `MemoryPermissions` port and decides there; routes and tools add no second
  check. Setting the project's agent policy and running the cleanup stay with project
  administrators (`manage_members`).
- **Replacing.** `save_memory` may name `replaces`: when the new memory becomes active, the
  old one is retired (Copilot's self-healing). Replacing a project memory follows the
  project policy like any save.
- **Keep as memory (web).** A person selects text in the Thread log; an action appears
  beside the selection. It starts a **Keep a memory** Thread and runs its keep step with
  the passages and the origin as input values; the step's view holds a title (the
  passage's first words), an optional note and the scope (project, or only me). Each selected part becomes one source:
  the web app finds the selected text in the entry's own text, ignoring Markdown marks and
  line breaks, and sends that exact text as the `quote` with the `occurrence` the person
  marked (as MEM-1 asks of agents). A selection may span several entries, at most five
  passages; parts that cannot be quoted (tool results, step outputs, text that is not in an
  entry's own text) are left out and the dialog says how many. Only messages, an agent's
  last answer and human step comments carry passages (MEM-1). Keeping needs no running
  Thread.
- **Seen in the Thread.** An agent's successful `save_memory` shows as a card in the log:
  "The agent kept a memory: *title*" or "The agent proposed a memory … It waits for a person
  to confirm it", with a link to the memory's own Thread (ADR-0031 D5; the catalogue
  before it). It is read from the tool call's record (`result_summary.state`), so it needs
  no new entry. A
  personal memory's card has no title (MEM-4). A failed save stays a collapsed tool call.
- **One place decides a pending memory** (OW-07). While a memory's review step waits in its
  own Thread, open and not closed, that step is where it is worded, confirmed or discarded;
  the Thread's own "kept here" card shows it read-only. Every other card ("kept from here",
  "My memories") shows a proposed memory with a Thread read-only, with the link to that
  Thread. When no step waits there (a closed Thread), the Thread's own card decides, as the
  server's `decide` does directly then (`memory_threads.py`).
- **Never into the user's own store.** The turn note tells the agent to save DMW memories
  only with `save_memory`; the connector keeps harness memory writing off
  ([AP-4](agent-profiles.md#ap-4--what-the-personal-layer-may-not-do)).

### MEM-3 · How agents read memories: a budgeted index, then exact reads

```mermaid
sequenceDiagram
  participant C as Threads (C)
  participant AG as Agent
  participant E as MCP endpoint
  C->>AG: turn note with memory index (IDs, titles) within budget
  AG->>E: read_memories([m3, m7])
  E->>C: resolve sources on the entries; record use
  C-->>E: note, verbatim passages, entry refs, Thread titles
  E-->>AG: result
  Note over AG,E: no fitting title? search_memories, then search_threads as today
```

- **Index in the turn note.** When a turn may call `read_memories`, T-4's preparation adds
  the active memories the turn may read, `id · title · scope`, most used and most recently
  used first, cut at `memory_index_budget_tokens` (default 1200, the order of Claude
  Code's 200-line index). The note is part of the frozen input, so the turn's record names
  exactly which memories it was offered (T-4, NFR-16). The heading names only what the turn
  is offered: it mentions `save_memory` only when the turn's tools include it.
- **Steps decide** by naming the tools, as for every DMW tool (W-12): a step without
  `read_memories` gets no index. Batch extraction steps (STRICT) leave them out, so their
  input stays small and comparable. Reply turns get them from the Thread's reply tools.
- **Reply tools by default.** A **new** Thread starts with `search_memories` and
  `read_memories` in its reply tools (`MEMORY_REPLY_TOOLS`), so a default reply turn is
  offered the index and can read. `save_memory` is not in the default: a reply turn reads
  memories and saves one only when its Thread's tools say so. The Thread's settings freeze
  the tools at its start (T-3), so **existing Threads are unchanged**; a host may add or
  remove them in the Thread's settings. When `[threads.memories] enabled` is false, new
  Threads start with no memory tools. Fork copies its parent's settings, as before. A
  reply turn that names a DMW tool requires a route with tools (CAP-3). So the default
  stays only while the chosen reply route offers tools: when the host picks a route
  without tools (**Go live…**, accepting a host offer) and the reply tools are still only
  the defaults, the form removes them and says so. A Thread that starts with no route
  keeps the defaults until one is chosen. Tools the host added are never removed; a route
  without tools stays unusable for such a Thread, and the route picker names the gap.
- **Exact reads.** `read_memories` returns the note, each source's verbatim text, entry
  ref and Thread title. `read_thread_entries` widens the view around a source.

### MEM-4 · MCP tools

Added to [mcp-endpoint.md's list](mcp-endpoint.md#tools) (text for that spec's owner):

| Tool | Input | Output | Action |
|---|---|---|---|
| `search_memories` | `query`, `limit` (≤ 20) | `hits: [{memory_id, title, note snippet, scope, last_used_at}]` | `read_project` |
| `read_memories` | `memory_ids` (1–10) | `memories: [{memory_id, title, note, scope, sources: [{entry, thread_title, text}]}]` | `read_project` |
| `save_memory` | `title`, `note` (optional), `reason`, `scope`, `sources: [{entry, quote, occurrence}]` (1–5), `replaces` (optional) | `memory_id`, `state` (`active` or `proposed`) | `comment` |

- A turn sees project memories and the memories personal to its host; never another
  person's personal memories.
- `read_memories` updates `last_used_at` and `use_count` and names each memory in the tool
  call's `references_read` (`memory:<id>`). `save_memory` records the title only for project
  scope, so a personal memory's title stays out of a Thread others read.

### MEM-5 · States

```mermaid
stateDiagram-v2
  [*] --> proposed: agent saves, policy confirm
  [*] --> active: person keeps, or agent saves with policy keep
  proposed --> active: confirmed
  proposed --> discarded: discarded or expired
  active --> stale: cleanup flags (unused past stale_after_days)
  stale --> active: used, or owner keeps it
  stale --> retired: owner retires, or grace period ends
  active --> retired: owner retires, or replaced
  retired --> active: owner restores
  proposed --> proposed: edited
  active --> active: edited
  stale --> stale: edited
  retired --> [*]: purged after retention_days
  discarded --> [*]: purged after retention_days
```

- One explicit state machine in `dmw.threads.memories.domain.states`; anything else is
  `illegal_state_transition`.
- Only `active` and `stale` memories are offered to agents and found by agent search.
- **Edit** (ADR-0031 D5): a new title or note, for whoever may change the memory (MEM-2),
  from its Thread or the Workflow view that uses it; the state stays. A retired or
  discarded memory is not edited (`illegal_state_transition`).
- **Delete** removes the record at once from any state, for the owner or a project
  administrator. Thread entries are untouched; a turn that used the memory still names it.

### MEM-6 · Cleanup is a Workflow

The rules belong in a shipped Workflow `memory-cleanup` (a DMW core process), so a project
can copy and change it:

| Step | Kind | Does |
|---|---|---|
| 1 · Flag unused | tool step `flag_unused_memories(stale_after_days)` | active memories not used (or, if never used, not created) for the period become `stale`; default 90 days |
| 2 · Ask | human step, per owner | the catalogue filtered to their stale memories: **Keep** (back to `active`) or **Retire** |
| 3 · Retire | tool step `retire_stale_memories(grace_days)` | stale longer than the grace period → `retired`; default 30 days |
| 4 · Expire proposals | tool step `expire_memory_proposals(proposal_expiry_days)` | unanswered proposals → `discarded`; default 14 days |
| 5 · Purge | tool step `purge_memories(retention_days)` | retired and discarded longer than `retention_days` → deleted; default 30 days |

- The server implements each step as one stateless operation over the store
  (`MemoryCleanup`). The Workflow ships as the library's "Clean up memories"
  (2026-10-21, `86c27290`); a project administrator can also run the same operations in
  order from the catalogue (**Run cleanup now**), with the configured defaults. Not built
  yet: a start permission on Workflows, a scheduled start, and one human step per owner.
- **Built-in tools.** Each tool step names one built-in tool of the step catalogue
  (processes.md P-3), implemented in `threads/preparation/step_catalogue/memory_cleanup_catalogue.py` and
  run by `threads/services/tool_turns/memory_cleanup_tools.py`. Each has one integer parameter, the
  period in days (1 to 3650, default as MEM-9), no inputs and one `text` output `report`,
  a sentence with the count:

  | Step | Built-in tool | Parameter (default) |
  |---|---|---|
  | 1 · Flag unused | `builtin:flag_unused_memories@1` | `stale_after_days` (90) |
  | 3 · Retire | `builtin:retire_stale_memories@1` | `grace_days` (30) |
  | 4 · Expire proposals | `builtin:expire_memory_proposals@1` | `proposal_expiry_days` (14) |
  | 5 · Purge | `builtin:purge_memories@1` | `retention_days` (30) |

  **Built provisionally, awaiting acceptance:** each cleanup tool checks at execution
  that the turn's acting user holds the same project administrator permission
  (`manage_members`) in the Thread's project as **Run cleanup now** (including with
  MEM-9's defaults), or fails with `permission_denied` before changing any memories.
- **Trigger.** A generic scheduled start of a Workflow (`[workflows.schedules]
  memory-cleanup = "weekly"`); the schedule only starts the run.
- Use resets staleness: a memory read while stale returns to `active`.

### MEM-7 · Memories in Threads; the catalogue as a list (ADR-0031 D5)

ADR-0031 D5 removes the **Memories** section: memories are kept, reviewed and edited in
Threads.

- **Each memory's own Thread** (`kept_in`) shows the memory, its passages and its waiting
  review step. The Threads list's "Waiting for you" group holds review steps the person may
  answer (ADR-0031 D4).
- **From the Thread or Workflow view that uses it** (Johannes, 27 Oct): a Thread lists the
  memories kept from it (`GET …/memories?attached_to=<thread id>`), each linking its own
  Thread. Editing the title or note (`PATCH …/memories/{memory_id}`) and retiring,
  restoring or deleting work from either view, under MEM-2's rules.
- **A person's own memories** stay listed in the profile (**My memories**, WA-8), with
  their own setting for their agents' personal memories (`personal_memory_policy`).
- The project's settings hold the agent policy for project memories and the three memory
  rules (MEM-2).
- The catalogue below remains the HTTP list the web app reads; the page goes.

Before ADR-0031, the **Memories** page (`/memories`, a section in the top bar, no sidebar)
showed the chosen project's catalogue; the profile page **My memories**
(`/profile/memories`) shows only the reader's personal memories in the chosen project:

```text
┌ Memories · RG project ─────────── [Search…] [Agent memories ▾] [Run cleanup now] ┐
│ State: (Active) Proposed  Stale  Retired     Scope: (All) Project  Mine          │
├──────────────────────────────────────────────────────────────────────────────────┤
│ "Petent role is a reified relation"   project · agent · used 3 d ago · 14 uses   │
│   Note: model the petitioner as a role, not a subclass.                          │
│   «we model the petitioner as a role, not a subclass, because …»  Thread #212    │
│   [Retire] [Delete]                                                              │
│ "Dates: Julian calendar before 1582"  personal · person · never used  [Confirm]… │
└──────────────────────────────────────────────────────────────────────────────────┘
```

- Rows: title, scope, origin, note, each source's quoted text (first 200 characters) with
  its Thread link, last used, uses, state. Actions by state: **Confirm** and **Discard**
  for proposals, **Keep** for stale, **Retire**, **Restore**, **Delete**.
- Who sees what: project memories, every project reader; personal memories, only their
  owner. Who may change: the owner retires, restores and deletes; project administrators
  may do that for every project memory and set the agent memory policy.

### MEM-8 · Privacy and deletion

- A source adds no data: it points into a Thread the reader can already read. A note is
  new text, screened for secrets, and deleted with the memory.
- Memories never leave their project: no cross-project scope, no export in the project Git
  clone, and never written into a harness's own memory store (MEM-2).
- Deletion is real: the record is removed, and a purge leaves nothing behind. If a Thread
  entry is ever redacted, every memory with a source in it is deleted.

### MEM-9 · Limits (configuration, `[threads.memories]`)

| Setting | Default |
|---|---|
| `enabled` | true |
| `project_agent_policy` | `confirm` (a project may change it) |
| `maximum_span_characters` | 4000 |
| `maximum_active_memories_per_project` | 500 (project scope) |
| `maximum_active_personal_memories` | 200 per user and project |
| `memory_index_budget_tokens` | 1200 |
| `maximum_saves_per_turn` | 3 |
| `stale_after_days` · `grace_days` · `proposal_expiry_days` · `retention_days` | 90 · 30 · 14 · 30 |

The cleanup periods are the defaults of **Run cleanup now**; the Workflow takes them as
parameters. Reaching a maximum refuses new memories with `content_limit_exceeded`.
`personal_agent_policy` is gone (ADR-0031 D5): each person sets it in their profile, and
it defaults to `keep`. The memory rules' defaults are under `[accounts.project_defaults]`
(`memory_keep_roles`, `memory_edit_roles`, `memory_approve_roles`).

## Provided interface

| Service · operation | Input → output | Errors |
|---|---|---|
| `memories.keep` | project, scope, title, note, sources, actor, kept in, attached to → memory | `secret_detected`, `content_limit_exceeded`, `invalid_value`, `permission_denied` |
| `memories.save_from_turn` | turn, scope, title, note, reason, sources, replaces, attached to → memory | same, `permission_denied` (policy `off`, or no keep right), `tool_call_limit_exceeded` |
| `memories.change` (`confirm`, `discard`, `keep`, `retire`, `restore`) | memory, event, actor → memory | `illegal_state_transition`, `permission_denied` |
| `memories.edit` | memory, title, note, actor → memory | `illegal_state_transition`, `permission_denied`, `secret_detected` |
| `memories.delete` | memory, actor | |
| `memories.catalogue` · `search` · `read_for_turn` | project, filters (attached to), reader → memories | |
| `memories.index_for_turn` | project, host → index lines | |
| `memories.rights` | project, person → what they may do (from module A) | |
| `memories.policy` · `set_policy` | project → policy for project memories | `permission_denied` |
| `memory_threads.ensure_keep_thread` | memory → memory with its own Thread | |
| `cleanup.flag_unused` · `retire_stale` · `expire_proposals` · `purge` | project, period → count | |

HTTP under `/api/projects/{p}/memories` with problem details like every route: `GET`
(`state`, `scope`, `attached_to`, `kept_in`), `GET /{memory_id}` (one memory, under the catalogue's read
rule), `POST` (keep, API clients), `PATCH /{memory_id}` (edit),
`POST /{memory_id}/{action}`, `DELETE /{memory_id}`; `GET`/`PUT /api/projects/{p}/memory-policy`
(`{project}`); the person's own setting in `GET`/`PATCH /api/accounts/users/me/preferences`
(`personal_memory_policy`). A memory step is answered through the Thread's human inputs:
`memory` for `keep_memory`, `choice` `confirm` or `discard` for `review_memory`.

## Invariants

1. A source's text is always its entry's text; DMW stores no copy.
2. Every source lies inside an entry text of a Thread in the memory's project.
3. A personal memory is read only by its owner and offered only to the owner's turns.
4. Only `active` and `stale` memories are offered to agents.
5. Every memory a turn was offered is in its frozen input; every memory it read is in its
   tool call record.

## Testing

State machine transitions; source validation (quote occurrence, span limit, secret
refusal); policy `keep`, `confirm`, `off`; scope filtering for another person's turn;
index budget cut-off; use tracking; cleanup over a fake clock with fictional memories;
purge leaves no record. Route tests for permissions. No tests for message wording.

## Build plan

| Slice | Content | State |
|---|---|---|
| MEM-B1 | Record, collection, state machine, service, policy, HTTP routes | built provisionally |
| MEM-B2 | MCP tools, use tracking, title and note search | built provisionally |
| MEM-B3 | Index in the turn note | built provisionally |
| MEM-B4 | Web: catalogue on the Threads page, en and de strings | built provisionally |
| MEM-B5 | `memory-cleanup` Workflow as library data, built-in tools for its steps, inbox notice | built-in tools and the library Workflow "Clean up memories" built provisionally (`86c27290`); inbox notice, scheduled start and start permission follow |
| MEM-B6 | **Keep as memory** on a Thread selection; a "memory saved" notice in the Thread; own page in the shell; "My memories" in the profile; memory tools in new Threads' reply tools | built provisionally |
| MEM-B7 | Generic scheduled Workflow start | follow-up |

## As built (2026-10-21, provisional)

- `server/src/dmw/threads/memories/`: `domain/` (records, states, sources, index, policy),
  `persistence/` (`threads_memories`, `threads_memory_policies`), `service/` (memories,
  cleanup). Wired in `ThreadsModule.memories`.
- MCP tools `search_memories`, `read_memories`, `save_memory` in
  `server/src/dmw/api/mcp/tools/memories.py`, registered in the MCP registry and declared in
  the step catalogue under the Thread history resource.
- Routes in `server/src/dmw/api/routes/threads/memories.py`.
- Web: `frontend/src/features/memories/` (catalogue, `MemoriesPage`, `MyMemoriesPage`,
  `keep/` for the selection and dialog, `MemorySavedBody` for the Thread card).
- New Threads' reply tools: `ThreadsPolicy.default_reply_tools`, set from
  `[threads.memories] enabled` in `threads/module.py`.
- Cleanup built-in tools: see MEM-6.

## As built: ADR-0031 D5 (2026-10-27, provisional)

- **Workflows.** "Keep a memory", "Review memories" and the `memories` skill ship in
  `server/seed/library`, authored through a change set and exported with history. Their
  steps use two human response kinds of module B (`steps.py`): `keep_memory` (its
  `origin` names the input holding the origin; the part `result` is the memory's ID, as
  text until ADR-0032 reserves `Memory`, marked `SEAM(types-ontology)`) and
  `review_memory` (its `input` names the memory; the part `choice`). A Workflow's
  `purpose` (`edit_item`, `keep_memory`, `review_memories`) lets the web app find them in
  `GET /api/projects/{p}/content/workflows`.
- **Answers.** `threads/services/thread_actions/memory_answers.py` names what the
  conversation asks; `threads/memories/services/step_answers.py` answers it through the
  memories service. A memory active at once records `ends_workflow` on the
  `human_input` entry; the path fold then skips every later step (`completes_here`).
- **Own Threads.** `threads/memories/services/memory_threads.py` starts a "Review memories"
  run for a memory kept by an agent or the HTTP route, finding the step by its response
  kind. A project without that Workflow keeps the memory without a Thread.
- **Permissions.** Module A: `keep_project_memory`, `edit_project_memory`,
  `approve_project_memory` with the project rules `memory_keep_roles`,
  `memory_edit_roles`, `memory_approve_roles`; `ProjectAccess.rule_roles` serves them and
  `make_release` alike. The person's `personal_memory_policy` is a user preference. Module
  C asks both through the `MemoryPermissions` port (`api/threads_ports.py` adapts module A),
  which replaced `MemoryCleanupPermission`; the pure rules are in
  `threads/memories/services/memory_rules.py`.

## Proposed changes to other specs

- [overview.md](../overview.md) row "Thread history as memory": "Thread history is the main
  memory. People and agents can keep memories, notes with the passages they rest on
  (memory.md); unused ones are cleaned up."
- [threads.md](threads.md): `Owns` gains `threads_memories` and `threads_memory_policies`;
  T-4's turn note gains the memory index; T-13 names the three memory tools.
- [mcp-endpoint.md](mcp-endpoint.md#tools): the three tools of MEM-4.
- [workflows.md](workflows.md): scheduled starts (MEM-B7).

## Open points

- **MEM-Q1:** Is project memory confirmation by a member with `propose_change` right, or
  should any member with `comment` confirm? (Built: `propose_change`.)
- **MEM-Q2:** Are 90 days unused, 30 days grace, 14 days for proposals and 30 days
  retention the right defaults? (Copilot uses 28 days unused, Codex 30.)
- **MEM-Q3:** Should personal agent memories also wait for confirmation by default? The
  state of the art keeps in-turn personal writes at once (built: `keep`).
