# ADR-0004: Typed Python backend with FastAPI, MongoDB and a log-based Thread runner

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: FR-THREAD-5, FR-WF-5, FR-WF-6, NFR-5, NFR-10, NFR-11 to NFR-16.
  Source: [approval](../sources/johannes-intent-2026-10-19.md#approval-of-the-architecture-decisions-and-quality-bar-same-day-verbatim),
  [architecture §3](../architecture.md#3-solution-strategy).

## Context

DMW needs one backend that the team can maintain, that runs locally and on a small
server, and that does not repeat v1's desync problems. Heavy model work runs on users'
connectors, so the server mostly records, orders, versions and checks. Johannes asked
for robust status handling, stateless code where possible, no duplicated code, clear
separation of concerns, strong typing, explicit names, and tests for what matters.

## Options

1. **Python with FastAPI, MongoDB, and a small runner over the Thread log.** Team
   skills and v1 experience; typed with Pydantic and mypy in strict mode; Rust via
   PyO3 where measured hot.
2. **A durable-execution engine (for example Temporal) for runs.** Strong guarantees,
   but a heavy extra service (Java or Go server) and more memory than C-2 allows.
3. **A Rust backend.** Fast and safe, but slower to build and change for this team now.

## Decision

Option 1.

- Python 3.13, FastAPI, Pydantic v2. `mypy --strict` and Ruff in CI.
- MongoDB for app records, through the official async PyMongo driver, behind
  repository ports.
- Status changes are explicit state machines: every status, transition and the event
  that causes it is a named, typed value. A transition that is not allowed is an error,
  never ignored.
- The Thread log is the single source of truth for a Thread. Entries get their number
  from the server only. Writes are conditional on the expected last number, so two
  writers can never interleave silently.
- Domain logic is pure functions over typed values wherever possible. State lives only
  in repositories behind ports.
- Tests cover the crucial parts: state machines, ordering and concurrency, versions and
  references, diffs, checks and the error model. Trivial code gets no tests for its own
  sake.

## Consequences

- One language for the server, with Rust only where it pays.
- The runner stays small, because connectors do the heavy work, and a crash recovers
  from the log.
- Concurrency control relies on conditional writes in MongoDB. Tests must cover
  simultaneous writers.
- Switching the job model later (for example to a dedicated worker for checks) touches
  only the runner port.
