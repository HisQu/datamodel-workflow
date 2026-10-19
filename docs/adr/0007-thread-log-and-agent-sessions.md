# ADR-0007: Gap-free Thread logs, forks by reference, frozen turn input, agent sessions as caches

- Status: proposed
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
