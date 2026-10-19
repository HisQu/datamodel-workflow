# ADR-0006: One v2 repository with server, connector and frontend

- Status: accepted
- Date: 2026-10-19
- Deciders: Johannes
- Requirements: NFR-11, NFR-12. Source: [Q-11](../open-questions.md#q-11--repository-layout-for-a-polyglot-codebase),
  [approval](../sources/johannes-intent-2026-10-19.md#approval-of-the-architecture-decisions-and-quality-bar-same-day-verbatim).

## Context

v2 has a Python server, a TypeScript connector and a React frontend, and later Rust
code bound into Python. They share one message and API schema.

## Options

1. **One repository**, the `v2` branch, with one folder per program.
2. **One repository per program.** Independent releases, but schema changes need
   coordinated pull requests across repositories.

## Decision

Option 1:

```text
v2/
  docs/        design documents
  schema/      the shared API and message schema, generated from the server
  server/      Python backend (uv project)
  connector/   TypeScript connector
  frontend/    the existing frontend, carried over from v1's dev branch
  crates/      Rust code for Python, added when first needed
```

The existing frontend enters through a row in the carry-over matrix, not by default.

## Consequences

- One pull request can change the schema and every program that uses it.
- CI runs each program's checks separately, plus a check that the generated schema is
  up to date.
