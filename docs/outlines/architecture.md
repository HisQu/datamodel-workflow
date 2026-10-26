# 2 · Architecture

Outline for sorting notes into `docs/architecture.md`. Not filled in directly. Comes after the requirements.

Structure follows arc42, condensed, with C4-style diagrams in Mermaid. Start once the
requirements are at least in `review`.

---

## 1. Architecture drivers

*The few requirements that shape the architecture most: top quality goals (from NFRs),
hard constraints (C-…) and the riskiest functional areas. Name them by ID.*

## 2. System context (C4 level 1)

*DMW as one box. Its users and every external system, with what flows across each edge.*

```mermaid
flowchart LR
  user([Researcher]) --> dmw[DMW]
  dmw --> ext[(external system)]
```

## 3. Solution strategy

*The handful of fundamental decisions and why, each linked to an ADR: architecture style,
language split, storage, execution model, frontend approach, deployment.*

## 4. Building blocks (C4 levels 2–3)

### 4.1 Containers

*Deployable/runnable units: processes, services, stores, the browser app. For each:
technology, responsibility, what it talks to and how.*

### 4.2 Components

*Inside each container: the components, their single responsibility and the interfaces
between them. Each component gets a spec in `docs/components/` (outline: [component.md](component.md)).*

| Component | Responsibility (one sentence) | Owns data | Provides | Requires | Spec |
|---|---|---|---|---|---|
| | | | | | |

### 4.3 Dependency rules

*Which component may depend on which, how this is enforced (e.g. import contracts in CI),
and where the boundary between languages runs.*

## 5. Runtime view

*Sequence diagrams for the use cases that matter most: e.g. run a recipe on one
document, pause for human review and resume, batch over a corpus, publish a data model
release, extract and export.*

## 6. Deployment view

*Environments (developer laptop, CI, single-server production, optional scale-out),
what runs where, configuration and secret handling, upgrade and migration path.*

## 7. Cross-cutting concepts

*One short section each, decided once for the whole system:*

- *Domain model and identities (references, hashing, versioning)*
- *Data contracts between components and languages (schema, serialisation, versioning)*
- *Persistence and transactions*
- *Provenance capture*
- *Errors and rule codes*
- *Configuration ownership*
- *Security: authentication, authorisation, secrets, sandboxing of untrusted RDF/SPARQL*
- *Observability: logs, metrics, traces*
- *Testing strategy: unit, contract, end-to-end; what runs offline*
- *Internationalisation and theming*

## 8. Quality scenarios

*Each NFR scenario from the requirements, mapped to the mechanism that satisfies it.*

## 9. Risks and technical debt

*Known risks, with mitigation and owner.*

---

## Change log

| Date | Change | By |
|---|---|---|
| 2026-10-12 | Skeleton created | Claude |
