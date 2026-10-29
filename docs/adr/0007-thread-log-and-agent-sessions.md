# ADR-0007: Gap-free Thread logs, forks by reference, frozen turn input, agent sessions as caches

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-THREAD-2, FR-THREAD-4, FR-THREAD-5, FR-WF-6, NFR-4, NFR-16.
  Builds on [ADR-0004](0004-backend-stack-and-runner.md) (the log is the single source of
  truth; numbers from the server; conditional writes). Detail:
  [threads.md](../components/threads.md).

## Context

ADR-0004 fixed that a Thread has one ordered log. Four choices about that log are hard to
change once Threads exist, because stored entries, references and forks depend on them:
how numbers are given out, how a fork refers to its parent, what a turn records about its
input, and whether the agent's own conversation state counts as truth. v1 had repeated
desyncs between its own records and provider state
([v1 retrospective](../carry-over/v1-retrospective.md)).

## Options

1. **A counter document per Thread** (`$inc`, then insert). Simple, but a crash between
   the two leaves a gap, so "next number" and reconnecting by number lose their meaning.
2. **The unique index on (Thread, number) as the sequencer:** read the last number, insert
   the next; a duplicate key means another writer won. No gaps, no transactions.
3. **A fork as a copy** of the parent's entries, numbered from 1. Self-contained, but it
   doubles storage and breaks "the same entry" across forks.
4. **A fork by reference,** numbering continuing from the fork point. One copy of every
   entry; along any path a number is unique.
5. **Turn input recomputed** from versions when needed, or **frozen** in the request entry.
6. **Agent sessions as truth** (the provider's conversation is the history), or **as
   caches** (the log is the history; a lost session is rebuilt from it).

## Decision

Options 2 and 4. The rendered turn input is frozen in the `turn_requested` entry, with its
digest and every version used. Agent sessions are caches: a missing session means the next
turn starts a fresh session with a preamble rendered from the log. Streaming text is never
an entry; only the final result is.

## Consequences

- No gaps: a client that has seen entry *n* knows *n + 1* is next, so browser reconnects
  and connector results need no other cursor.
- `<thread id>#<n>` names an immutable Thread version (FR-THREAD-1, NFR-16).
- A fork costs one entry; reading a path walks the ancestors.
- Frozen inputs cost storage (bounded by `maximum_turn_input_bytes`) and make "what did the
  agent get" a lookup, not a reconstruction. Resuming re-sends the identical input.
- Forks and hand-offs work with any provider, without provider-native forking.
- Concurrency tests must cover many writers on one Thread.

## Amendment 2026-10-29: idle sessions give way (X-2)

Status: built provisionally, awaiting acceptance (PK-3).

The decision left open when a cache entry goes. Sessions closed only on save, close, hand-off,
a settings change, a reset or token expiry, while the connector admits at most
`maximum_agent_processes` agent processes. So with that many live Threads holding idle
sessions, the next Thread's agent turns were refused as busy for as long as the others stayed
live (X-2, the workflow walks of 29 Oct).

- **Decision.** The host's connector evicts as a cache does: when a new session needs a slot
  and none is free, the least recently used idle session closes and is reported
  `agent_session.closed`, reason `evicted`, under the new protocol feature
  `agent_session_eviction/1`. A busy session never gives way; with every slot busy, the turn
  waits in the server's queue, shown as waiting for a free agent slot on that PC. Detail:
  [connector.md CN-14](../components/connector.md#cn-14--agent-process-slots-an-idle-session-gives-way-x-2-29-oct),
  [threads.md T-5](../components/threads.md#t-5--agent-sessions-are-caches-the-log-is-the-truth).
- **Options weighed.** (1) Server-side eviction with the existing `agent_session.close`: works
  with installed connectors, but the server would guess which of the connector's limits refused
  the turn, and its view of which sessions are idle lags the connector's. (2) A higher default
  cap: moves the deadlock, costs memory on every PC (rule `native-low-memory`). (3) The connector
  evicts, atomically with admission: chosen; the owner of the slots decides who gives way.
- **Consequences.** A Thread keeps its agent's cached context only while it keeps its slot
  (F106's "hit cache"); an evicted Thread continues fresh from its log, as after a connector
  restart. The Thread used last keeps its session longest. Installed connectors 0.1.2 to 0.1.4
  never evict; their busy turns wait honestly until a slot frees.
