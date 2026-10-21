# C-C2 · Memories: verbatim Thread passages kept at hand

Status: proposal for Johannes, 2026-10-21; revision in progress: Johannes wants both person-created and agent-created memories, following the state of the art ([verbatim](../sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)) · Owner: module C (`dmw.threads.memories`) ·
Container: DMW server · Language: Python 3.13

Q-20 is revised ([status line](../open-questions.md#q-20--what-becomes-a-memory),
[verbatim](../sources/johannes-intent-2026-10-21.md#verbatim)): Thread history stays the
main memory, searched with `search_threads` and `read_thread_entries`
([threads.md T-13](threads.md#t-13--search-and-references-fr-thread-8)). Memories
complement it for "things that we definitely need verbatim from a thread". Unused ones are
cleaned up by a process, owners see a catalogue and can clean up at any time, and the goal
is to "shorten the load on the reading threads process".

## Responsibility

Keep a small, curated set of pointers to exact Thread passages that agents and people
need again, make them cheap to find and read, track their use, and retire the ones
nobody uses.

## Satisfies

FR-THREAD-8 (agents find and quote earlier Threads), FR-THREAD-9 (tools that condense
context), NFR-6 (no secrets), the privacy rules in [AGENTS.md](../../AGENTS.md#privacy-and-diagnostic-access-carried-from-v1).
Proposed new requirement (text for Johannes, not edited into
[requirements.md](../requirements.md)):

> **FR-THREAD-10 (should).** People and agents can keep a verbatim Thread passage as a
> memory. Memories have an owner-visible catalogue, can be cleaned up at any time, and a
> cleanup process retires memories not used for a long time. *Acceptance:* an agent in a
> new Thread reads a memory's exact passage without searching Threads; a memory unused
> past the configured period is retired by the cleanup Workflow.

## What others do

| Product | What a memory is | Who writes it | How it is read | Cleanup and catalogue |
|---|---|---|---|---|
| Claude Code auto memory | One Markdown file per fact with a `type`, plus a `MEMORY.md` index, one line per memory, per repository and machine | Claude, from corrections and preferences | The first 200 lines or 25 KB of the index at every session start; topic files read on demand | Plain files the user edits or deletes; `/memory` lists them; Claude is reminded to merge or drop stale entries when the index nears its limit. Memory files are kept out of the transcript retention sweep ([docs](https://code.claude.com/docs/en/memory#auto-memory)) |
| Codex memories | Summaries, durable entries and evidence from earlier chats under `~/.codex/memories/` | A background extractor after a chat has been idle; off by default; secrets redacted; `disable_on_external_context` skips chats that used MCP or web search | `memories.use_memories` injects them into new sessions | `memories.max_unused_days` (default 30) drops unused memories from consolidation; **Delete Codex memories** resets the store. "Rules that must always apply belong in `AGENTS.md`"; memories are "a helpful recall layer" ([docs](https://learn.chatgpt.com/docs/customization/memories), [config reference](https://learn.chatgpt.com/docs/config-file/config-reference)) |
| Claude.ai | Topics saved while chatting; each project has its own memory | Claude, or the user ("remember this") | Project memory plus account memory; chat search is a separate RAG tool with citations to the chats | Settings → Memory lists topics to edit or delete; deleting a chat does not delete its memories ([help](https://support.claude.com/en/articles/11817273-using-claude-s-chat-search-and-memory-to-build-on-previous-context)) |
| Gemini CLI Auto Memory, Cursor | Proposed memory and skill patches from past sessions | A background analyser | After approval | Gemini holds patches in an inbox until approved; Cursor warns that untrusted input can create misleading memories ([industry practice](../research/2026-10-20-r1-r2/industry-practice.md), S18, S34) |

Three lessons for DMW. First, everyone pairs a **cheap index loaded every time** with
**detail read on demand**. Second, automatic extraction writes *summaries*, which is what
Johannes does not want: a memory here must be verbatim. Third, persistent memory is an
injection surface (Cursor's warning), so a person confirms what agents propose.

## Shapes compared

| | **A · Anchored passage (recommended)** | B · Versioned content item | C · Extracted fact |
|---|---|---|---|
| A memory is | a pointer to a span of one Thread entry, with a title | a `memory` item in project content (Git), reviewed in change sets like skills | free text an agent writes from Threads, as Codex and Claude do |
| Verbatim | yes, by construction: the text is the immutable entry (T-1) | yes if copied, but a copy | no: a summary |
| Duplication | none; the text lives once, in the Thread | a second copy in Git | a third form |
| Clean up "anytime" | a delete removes the record; nothing else changes | deletion stays in Git history; a change set and review per cleanup | easy |
| Privacy | follows the Thread's readers; deletion is real | personal data lingers in history | extractor may lift personal content anywhere |
| Who may create | person marks; agent proposes, person confirms | contributors propose, curators merge | the extractor |
| Fits Q-20 | yes: "only an option for things that we definitely need verbatim" | heavier than asked; memories are not project knowledge to version | contradicts "verbatim" |
| Effort | about 7 days | about 10 days, plus review load | about 5 days, plus evaluation of extraction |

**Recommendation: A.** A memory is a bookmark with a title, not a document. The Thread
stays the truth and the memory makes one passage reachable without a search.

## Concepts

| Term | Meaning |
|---|---|
| **Memory** | A record that names a span of one Thread entry (`ThreadEntryRef` plus code-point start and end), with a title, a scope and a state. Its text is always read from the entry. |
| **Scope** | `project`: readable by the project's readers and offered to every agent turn in the project. `personal`: readable only by its owner and offered only to turns the owner's own agent runs (Q-101 (b)). No Thread scope (the Thread already holds it) and no cross-project scope (projects stay self-contained, as skills do in [SK-1](skills.md#sk-1--four-scopes-held-by-ordinary-collections-moving-is-a-copy-through-a-change-set)). |
| **Memory index** | The titles and IDs of the active memories a turn may use, within a token budget. |
| **Use** | An agent's `read_memories` of it in a turn, or a person's mention of it in a message. Listing in the index is not use. |
| **Cleanup Workflow** | The `memory-cleanup` Workflow (process as data) that flags, asks about and retires unused memories (MEM-6). |

## Decisions

### MEM-1 · A memory is an anchored span, never a copy

```text
Memory {
  memory_id, project_id, scope: project | personal, owner_user_id,
  anchor: { entry: ThreadEntryRef, start: int, end: int },   # code points in the entry text
  title: str (≤ 120), note: str | null (≤ 300, why it matters),
  state, created_by: { kind: person | agent_proposal, user_id, turn_id | null },
  confirmed_by: user_id | null, created_at, confirmed_at,
  last_used_at, use_count, stale_since | null, retired_at | null, revision
}
```

- The span must lie inside the entry's text field (`message`, agent answer, human
  comment). Tool results and step outputs are not anchors: they are reproducible from
  versions ([mcp-endpoint.md](mcp-endpoint.md#what-is-recorded)), so a memory of them
  would be a stale copy. A whole entry is a span from 0 to its length.
- Span length: 1 to `maximum_span_characters` (default 4000). Longer passages are split
  or left in the Thread.
- Because entries never change (T-1, invariant 2), the anchor resolves to the same text
  forever. Bindings (content version, subject) are read from the Thread at that entry,
  not stored again.
- Collection `threads_memories`, owned by module C. Unique (project, anchor) per scope
  and owner, so the same passage is not kept twice.

### MEM-2 · Who creates a memory: a person marks, an agent proposes

- **A person marks a passage** in a Thread they can read: select text → **Keep as
  memory**, choose scope, edit the title. The memory is `active` at once; marking is the
  confirmation. Project scope needs the A action `comment` (the same as writing in the
  Thread); personal scope needs `read_project`.
- **An agent proposes** with `propose_memory` (MEM-4). The proposal appears as a card in
  the Thread with the quoted span and **Keep** · **Edit** · **Discard**. A personal
  proposal is confirmed by the owner of the agent's turn. A project proposal is confirmed
  by a project member with `propose_change`, because a project memory steers every
  member's agents. **Built provisionally, awaiting acceptance** (it decides who may
  approve). Proposals not answered in `proposal_expiry_days` (default 14) expire.
- No background extractor. Agents propose only inside a turn they are running, at most
  `maximum_proposals_per_turn` (default 3).

### MEM-3 · How agents read memories: a budgeted index, then exact reads

```mermaid
sequenceDiagram
  participant C as Threads (C)
  participant AG as Agent
  participant E as MCP endpoint
  C->>AG: turn input with memory index (titles, IDs) within budget
  AG->>E: read_memories([m3, m7])
  E->>C: resolve anchors on the entries; record use
  C-->>E: verbatim spans, entry refs, Thread titles
  E-->>AG: result
  Note over AG,E: no fitting title? search_memories, then search_threads as today
```

- **Index in the turn input.** T-4's preparation adds a `memories` block: `id · title ·
  scope · last used`, sorted by `use_count` and recency, cut at
  `memory_index_budget_tokens` (default 1200, about 60 lines, the same order as Claude
  Code's 200-line index). The block is part of the frozen turn input, so a turn's
  provenance names exactly which memories it was offered (T-4, NFR-16).
- **Steps decide.** A step setting `memories: index | search_only | none` (default
  `index` for reply turns, `search_only` for steps). Batch extraction steps (Johannes's
  second Workflow, STRICT) set `none` so their input stays small and comparable.
- **Exact reads.** `read_memories` returns the verbatim span, the entry ref, the Thread
  title and the content version at that entry. The agent can widen the view with
  `read_thread_entries` around the anchor, as today.
- **Search.** `search_memories` searches titles, notes and the anchored text, in the same
  MongoDB text index port as `search_threads` (`ThreadSearch`, T-13). It is cheaper than a
  Thread search because only kept passages are indexed.

### MEM-4 · MCP tools

Added to [mcp-endpoint.md's list](mcp-endpoint.md#tools) (text for that spec's owner):

| Tool | Input | Output | Action |
|---|---|---|---|
| `search_memories` | `query`, `limit` (≤ 20), `scope` filter | `hits: [{memory_id, title, snippet, scope, last_used_at}]` | `read_project` |
| `read_memories` | `memory_ids` (1–10) | `memories: [{memory_id, title, note, text, entry, thread_title, content_version}]` | `read_project` |
| `propose_memory` | `entry` (`ThreadEntryRef` in this project), `quote` (must occur in the entry; first occurrence unless `occurrence`), `title`, `why`, `scope` | `memory_id`, state `proposed` | `comment` |

- Personal memories are visible only to turns run by their owner's agent; another
  participant's turn sees only project memories.
- `propose_memory` anchors by quote, as `submit_annotations` does, so the agent cannot
  invent text. The span is checked against T-16's secret patterns again.
- `read_memories` records each ID in the `tool_call` entry's `references_read`, which
  updates `last_used_at` and `use_count`.

### MEM-5 · States

```mermaid
stateDiagram-v2
  [*] --> proposed: agent proposes
  [*] --> active: person marks
  proposed --> active: confirmed
  proposed --> discarded: discarded or expired
  active --> stale: cleanup flags (unused past stale_after_days)
  stale --> active: used, or owner keeps it
  stale --> retired: owner retires, or grace period ends
  active --> retired: owner retires
  retired --> active: owner restores (within retention)
  retired --> [*]: purged after retention_days
  active --> [*]: deleted now
  stale --> [*]: deleted now
  discarded --> [*]: purged after retention_days
```

- One explicit state machine in `dmw.threads.memories.states`, with the transitions above
  and `illegal_state_transition` otherwise.
- `retired` memories are not offered to agents or found by search, but stay in the
  catalogue so a mistake can be undone.
- **Delete** is a hard delete of the record at once, for the owner and for project
  administrators. The Thread entry is not touched; turns that used the memory still name
  the entry ref, so provenance does not break.

### MEM-6 · Cleanup is a Workflow, not code

The rules live in a shipped Workflow `memory-cleanup` (a DMW core process, owned by the
DMW vocabulary like other core processes), so a project can copy and change it:

| Step | Kind | Does |
|---|---|---|
| 1 · Find unused | tool step, built-in tool `select_unused_memories(stale_after_days)` | active memories with `last_used_at` (or `confirmed_at`) older than the period; default 90 days |
| 2 · Flag | tool step `mark_memories_stale` | state `stale`, `stale_since` now; one inbox notice per owner (personal) or per project administrator (project) |
| 3 · Ask | human step, per owner | the catalogue filtered to their stale memories: **Keep** (back to `active`, `last_used_at` reset) or **Retire**; no answer within `grace_days` (default 30) counts as retire |
| 4 · Retire | tool step `retire_stale_memories` | retire what is still stale after the grace period |
| 5 · Purge | tool step `purge_retired_memories(retention_days)` | hard delete retired and discarded memories older than `retention_days` (default 30) |

- **Trigger.** A generic scheduled start of a Workflow: configuration names the Workflow
  and the interval (`[workflows.schedules] memory-cleanup = "weekly"`); the schedule
  only *starts* the run, the logic is the Workflow. Until that scheduler exists, a
  project administrator starts it from the catalogue (**Run cleanup now**).
- Use resets staleness: a memory read between steps 2 and 4 returns to `active`.
- A later step can propose merges of near-duplicate titles (an agent step that proposes,
  a person confirms). Not in the first build.

### MEM-7 · The catalogue

Project → **Memories**, and Profile → **My memories** (personal memories across the
user's projects, each labelled with its project).

```text
┌ Memories · RG project ─────────────────────── [Search…] [Run cleanup now] ┐
│ State: (Active) Proposed  Stale  Retired     Scope: (All) Project  Mine  │
│ Unused for: [any ▾]   Thread: [any ▾]                       [Select all] │
├──────────────────────────────────────────────────────────────────────────┤
│ ☐ "Petent role is a reified relation"        project · used 3 d ago · 14 │
│   «we model the petitioner as a role, not a subclass, because …»        │
│   Thread: Petent modelling #212 · kept by A. Example                    │
│   [Open in Thread] [Edit title] [Retire] [Delete]                        │
│ ☐ "Dates: Julian calendar before 1582"        personal · used 41 d ago · 2│
│ …                                                                        │
├──────────────────────────────────────────────────────────────────────────┤
│ Selected: 0   [Retire] [Restore] [Delete]                                │
└──────────────────────────────────────────────────────────────────────────┘
```

- Columns: title, scope, quoted span (first 200 characters), Thread and entry link, who
  kept it, last used, uses, state. Bulk retire, restore and delete.
- **Proposed** shows agent proposals waiting for confirmation, with the same actions as
  the Thread card.
- Who sees what: project memories, every project reader; personal memories, only their
  owner. Who may change: the creator and the confirmer edit title and note, retire and
  restore; project administrators may do all of that and delete any project memory.

### MEM-8 · Privacy and deletion

- A memory adds no data: it points into a Thread the reader can already read. A project
  memory's readers are a subset of the Thread's readers; a personal memory is only its
  owner's.
- Memories never leave their project: no cross-project scope, no export in the project
  Git clone (memories are not project content), and never written into a harness's own
  memory store ([agent-profiles.md AP-4](agent-profiles.md#ap-4--what-the-personal-layer-may-not-do)).
- Deletion is real: the record is removed, and a purge leaves nothing behind. If a Thread
  entry is ever redacted (an erasure request), every memory anchored to it is deleted.
- Spans are screened against T-16's secret patterns when kept; a match is refused with
  `secret_detected`.
- Screenshots and examples use fictional content, as everywhere.

### MEM-9 · Limits (configuration, `[threads.memories]`)

| Setting | Default |
|---|---|
| `maximum_span_characters` | 4000 |
| `maximum_active_project_memories` | 500 per project |
| `maximum_active_personal_memories` | 200 per user and project |
| `memory_index_budget_tokens` | 1200 |
| `maximum_proposals_per_turn` | 3 |
| `proposal_expiry_days` | 14 |
| `read_memories` IDs per call | 10 |

The cleanup periods (`stale_after_days` 90, `grace_days` 30, `retention_days` 30) are
parameters of the cleanup Workflow, not server settings. Reaching a maximum refuses new
memories with `content_limit_exceeded` and points at the catalogue.

## Provided interface

| Service · operation | Input → output | Errors |
|---|---|---|
| `memories.keep` | entry, span, title, scope, actor → memory | `secret_detected`, `content_limit_exceeded`, `invalid_value` |
| `memories.propose` | turn, entry, quote, title, why, scope → memory | same, `tool_call_limit_exceeded` |
| `memories.confirm` · `discard` · `retire` · `restore` · `delete` · `keep_stale` | memory, expected revision, actor → memory | `illegal_state_transition`, `revision_conflict` |
| `memories.edit` | memory, title, note, expected revision → memory | `revision_conflict` |
| `memories.list` · `search` · `read` | project, filters, actor → memories | |
| `memories.index_for_turn` | turn → index block | |
| `memories.record_use` | turn, memory IDs | |

HTTP under `/api/projects/{p}/memories` and `/api/me/memories`, with idempotency keys and
problem details like every route. Live updates of proposal cards ride on the Thread's
WebSocket (T-15) as a `memory_changed` message.

## Invariants

1. A memory's text is always its anchor's text; DMW stores no copy.
2. Every anchor lies inside an entry text of a Thread in the memory's project.
3. A personal memory is read only by its owner and offered only to the owner's turns.
4. Only `active` and `stale` memories are offered to agents.
5. Every memory a turn was offered or read is named in that turn's records.

## Testing

State machine transitions (every pair, legal and illegal); anchor validation (span
inside the text, quote occurrence, secret refusal); scope filtering for another
participant's turn; index budget cut-off; use tracking from `references_read`; the
cleanup Workflow end to end on a fake clock with fictional memories; purge leaves no
record. Not trivia: no tests for title length messages.

## Build plan

| Slice | Content | Effort |
|---|---|---|
| MEM-B1 | Record, collection, state machine, service, HTTP routes | 1.5 d |
| MEM-B2 | MCP tools, use tracking, `ThreadSearch` index for memories | 1 d |
| MEM-B3 | Index block in T-4's turn preparation; step setting `memories` | 0.5 d |
| MEM-B4 | Web: **Keep as memory** on a selection, proposal card, catalogue pages, en and de strings | 2 d |
| MEM-B5 | Built-in tools and the `memory-cleanup` Workflow; **Run cleanup now**; inbox notice | 1.5 d |
| MEM-B6 | Generic scheduled Workflow start (shared with other periodic processes) | 0.5 d |
| | **Total** | **about 7 days** |

## Proposed changes to other specs

- [overview.md](../overview.md) row "Thread history as memory": replace "There is no
  separate memory store." with "Thread history is the main memory. Verbatim passages that
  must stay at hand can be kept as memories (memory.md), which are cleaned up when unused."
- [threads.md](threads.md): `Owns` gains `threads_memories`; T-4's preparation gains the
  memory index; T-13 names `search_memories` and `read_memories`.
- [mcp-endpoint.md](mcp-endpoint.md#tools): the three tools of MEM-4.
- [workflows.md](workflows.md): the step setting `memories`; scheduled starts (MEM-B6).

## Open points

- **MEM-Q1:** Is project memory confirmation by a member with `propose_change` right, or
  should any member with `comment` confirm? (Proposal: `propose_change`, MEM-2.)
- **MEM-Q2:** Is 90 days unused, 30 days grace and 30 days retention the right default
  for the cleanup Workflow?
