# DMW system design

The design of DMW, from requirements down to one specification per component. A reader who
wants to check or reuse DMW starts here:

- [evaluation/reuse-example/](evaluation/reuse-example/README.md): the process ontology
  applied to records that DMW did not write, without the platform.
- [evaluation/statement-audit/](evaluation/statement-audit/README.md): the queries that trace
  an accepted statement to its passage, versions and decisions, and their expected answers.
- [requirements.md](requirements.md), [architecture.md](architecture.md),
  [components/](components/) and [adr/](adr/README.md): what DMW must do, how it is built,
  and the decisions that are hard to reverse.
- [publication/](publication/README.md): licences, ontology releases, w3id.org and citation.

How the design is written: Johannes Mitschunas describes the system in plain English, and
coding agents sort his notes into the structured documents below and bring back questions
where something is unclear. The folders under "Folders and files" also hold the working
material of that process: research notes, reviews, plans and demo scripts.

```mermaid
flowchart LR
  N[notes/<br/>plain English, free form] --> R[requirements.md<br/>what and how well]
  R --> A[architecture.md<br/>components and how they interact]
  A --> C[components/<br/>one spec per component]
  C --> M[carry-over/<br/>what v1 contributes]
  M --> B[Build<br/>v2 feature branches]
```

## Folders and files

| Path | What it holds |
|---|---|
| [notes/](notes/README.md) | **Where to write.** Free-form notes plus a short guide on what's worth covering. |
| [sources/](sources/) | An index, by date and subject, of the owner's statements that the design cites. Their recorded text is kept in the project's private record. |
| [overview.md](overview.md) | Draft picture of how DMW v2 works, for discussion before the requirements. |
| [requirements.md](requirements.md) | Requirements, agreed 2026-10-19, with the MVP target. |
| [architecture.md](architecture.md) | The skeleton of the build: containers, modules, dependency rules, and the owner of each concern ([code-map.md](code-map.md#who-owns-what)). Read it before building. |
| [archive/](archive/README.md) | Dated snapshots and documents the build has overtaken, kept for the record. |
| [ux-review.md](ux-review.md) | UX review of the existing frontend (M0), with findings and carry-over candidates. |
| [mvp2/](mvp2/scope.md) | MVP 2, proposed 2026-10-20: a second demo on annual reports (intangible disclosures): scope, ingestion, data model start, authoring UI with mockups, demo Workflows, build plan. |
| [components/](components/) | One spec per component, filled in as each one is built. |
| [research/](research/README.md) | **The literature knowledge base** and the research reports behind the design: curated paper metadata, source notes, audits and what they mean for DMW. Start at the [reading guide](research/index.md) and the [papers by area](research/wiki/Papers%20by%20area.md). The catalogue is [papers.toml](research/papers.toml), with one record per paper in [meta/](research/meta/). |
| [outlines/](outlines/README.md) | The structures Claude sorts notes into (requirements, architecture, component). Not filled in directly. |
| [carry-over/](carry-over/README.md) | v1 inventory, retrospective, digest of v1 requirements; later, the carry-over matrix |
| [adr/](adr/README.md) | Decisions that are hard to reverse |
| [publication/](publication/README.md) | Making DMW public, resolvable and citable: licences, the public repository, ontology releases, w3id.org, Zenodo, FAIR checks |
| [glossary.md](glossary.md) | One meaning per term; seeded from v1, unconfirmed |
| [open-questions.md](open-questions.md) | Decisions waiting for Johannes, with Claude's input |

## Conventions for the sorted documents

- **IDs** keep items discussable: `FR-<area>-<n>`, `NFR-<n>`, `C-<n>`, `ADR-<nnnn>`, `Q-<n>`.
  IDs are never reused.
- **Traceability:** each item links to the note it came from. Each component lists the
  requirements it satisfies.
- **Status:** `draft` → `agreed`. Only Johannes marks something agreed.
- **Diagrams:** Mermaid, inside the Markdown.
- **v1 references:** workspace-relative paths such as `legacy/dmw/...`, which resolve
  locally only.

## Local scratch ownership

Every `.local/<folder>/` scratch or retained data folder has one `.owner.toml`:

```toml
owner = "p5"
purpose = "Fictional cleanup-check fixtures"
created = 2026-10-25
expires = 2026-10-27
keep = false
```

`owner` names the responsible person or package; `purpose` says why it exists.
`created` and `expires` are ISO calendar dates (expiry is inclusive). `keep` is a
required boolean: true records intentional retention, false marks disposable scratch.
Retention still needs an expiry review; `keep = true` does not suppress expiry warnings.
`just check-local` lists missing, invalid or expired ownership files, stopped containers
and dangling volumes labelled `dmw.owner`, and system-temp `dmw-*` entries older than
two days. It prints size and age (Docker volume size may be unavailable), always exits
zero, and never deletes. Folder age uses last modification time; Docker age uses
creation time. Folder sizes exclude links, junctions and private `agent-profiles`
folders. Run it manually; it is separate from `just check`.
