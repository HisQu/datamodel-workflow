# DMW v2 system design

The design is written top-down. Each layer is agreed before the next one starts, and a
lower layer never decides something a higher one leaves open.

```mermaid
flowchart LR
  R[1 · Requirements<br/>what and how well] --> A[2 · Architecture<br/>components and how they interact]
  A --> C[3 · Component specs<br/>one per component, top-down]
  C --> M[4 · Carry-over<br/>what v1 contributes to each component]
  M --> B[Build<br/>v2 feature branches]
```

## Documents

| # | Document | Settles | Status |
|---|---|---|---|
| 1 | [01-requirements.md](01-requirements.md) | purpose, users, scope, functional and quality requirements, constraints | skeleton |
| 2 | [02-architecture.md](02-architecture.md) | system context, building blocks, interactions, deployment, cross-cutting concepts | skeleton |
| 3 | [components/](components/README.md) | one spec per building block: responsibility, interfaces, data, invariants | template only |
| 4 | [carry-over/](carry-over/README.md) | v1 inventory, retrospective, and later the carry-over matrix | inventory + retrospective |
| – | [adr/](adr/README.md) | architecture decisions that are hard to reverse | 2 accepted |
| – | [glossary.md](glossary.md) | one meaning per term | seeded from v1, unconfirmed |
| – | [open-questions.md](open-questions.md) | decisions waiting for Johannes | seeded |

## Conventions

- **IDs.** Functional `FR-<area>-<n>`, quality `NFR-<n>`, constraint `C-<n>`, decision
  `ADR-<nnnn>`, open question `Q-<n>`. IDs are never reused; a dropped item keeps its ID
  with status `dropped`.
- **Traceability.** Every component spec lists the requirement IDs it satisfies. Every
  requirement is satisfied by at least one component, or it is explicitly out of scope.
- **Requirement statements** use *must* (binding), *should* (expected, can be traded off
  with a reason) and *may* (optional). Each has a testable acceptance criterion.
- **Diagrams** are Mermaid in the Markdown itself (C4-style levels: context → container →
  component). No binary diagram files that can't be diffed.
- **Status** of each document and item: `draft` → `review` → `agreed`. Only Johannes moves
  something to `agreed`.
- **v1 references** use workspace-relative paths, e.g.
  `legacy/dmw/datamodel-workflow-refactor/docs/Contracts.md`. They resolve locally, not
  on GitHub.

## Working mode

Johannes writes and decides. Agents answer specific questions with evidence from v1 and
established practice, and record proposals under [open-questions.md](open-questions.md).
Changing an `agreed` item needs an entry in that item's change log stating what changes,
why, and what it removes.
