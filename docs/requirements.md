# DMW v2 requirements

**Status:** agreed by Johannes on 2026-10-19 after review ("yes and yes to the rest,
let's go") [S26], except v2's acceptance scenarios, open in
[Q-141](open-questions.md#q-141--which-end-to-end-scenarios-v2-must-pass); the quality targets are in §7 [S31].
Structure follows [the outline](outlines/requirements.md). The next target is an MVP
(§11).

Every item cites the statement it comes from, as a short key such as [S1] (see the
[source key](#source-key) at the end). Johannes's words are recorded verbatim in
[sources/johannes-intent-2026-10-19.md](sources/johannes-intent-2026-10-19.md).
Where his answers leave something open, this document names an open question (Q-…)
instead of filling the gap. The [overview](overview.md) explains how the parts fit.

Priorities: **must** = he stated it as needed; **should** = wanted, but timing or
form is open; **may** = he called it an option or "later".

## 1. Purpose and vision

DMW lets domain experts, researchers and ontology engineers build an ontology together
from a corpus of similar text documents, and then use it to extract knowledge at scale
with full provenance [S1 §1, §2, §5].

The standard method, eXtreme Design (XD), works top-down from competency questions.
Domain experts struggle with it: they cannot work out the questions, or cannot tell when
the list is complete. DMW works from two sides at once. It captures the experts' intent
as competency questions, and it gives them tools to work their way up from the data
[S22].

The main gain is collaboration. Today one expert ontology designer does everything and
limits how far ontologies can scale. DMW gives the whole team a process to put
consistent ontologies together, try them on the data right away, and see when a change
conflicts with earlier decisions [S23]. The process itself is a result: Workflows built
in DMW are as valuable as the data model [S2]. The ultimate goal is answering research
questions that could not be answered before [S1 §6].

## 2. Scope

### 2.1 In scope

- Collaborative, versioned ontology development from textual corpora [S1 §1].
- Saved, versioned Workflows of generic steps, run as shared, forkable chat Threads with
  an embedded LLM agent [S1 ¶1, ¶2; S3; S4].
- Competency questions managed inside DMW and checked as SPARQL [S10].
- Review of any new version, like a Git pull request [S5; S6; S7].
- Mass extraction, vetted on a few runs and then orchestrated by agents [S2].
- Export to, and exchange with, ResearchSpace with QLever, NRESE and later FactGrid
  [S1 §5].
- Ontology editing as in Protégé's main functions, eventually in DMW's frontend [S24].
- Annotation, if a team wants it [S24].

### 2.2 Out of scope

- **Processes on any kind of source.** DMW is specifically a Workflow creator and runner
  for building data models from textual sources made of similar documents [S24].
- **Being the only tool.** DMW connects to editors, query front ends and other apps, and
  partly includes their functions, instead of replacing them [S24].
- **Calling model providers from the server.** All provider traffic leaves from users'
  PCs [S13].

### 2.3 Domain neutrality

Any corpus works if it is a stack of documents that are similar to one another. RG is a
case study and an example, not the design centre [S1 §2]. The user decides how documents
are segmented and referenced, because they shape their own Workflow [S25 point 3].

## 3. Stakeholders and users

| Role | Who | Goals | Skill | Source |
|---|---|---|---|---|
| Domain expert | Historians and other researchers | Shape research questions; work on the data and discover what matters; extract and use knowledge | Knows the sources and questions; little RDF, LLM or ontology knowledge | [S1 §2, §4; S22] |
| Ontology engineer | Members of the team with RDF and ontology skills | Keep the ontology consistent with standards and modules; help experts | High | [S1 §2, §4] |
| Curator / reviewer | Whoever the admins choose, per process or item | Merge, send back or scrap proposed versions | Varies | [S5; S6; S23] |
| Project admin | Team lead or organiser | Decide who may do what, including who reviews | Moderate | [S23] |
| Operator | Whoever installs DMW locally or on a server | Run it without GPU, with little memory | Moderate to high | [S1 §3; S11] |

People who know RDF, LLMs and ontologies are assumed to work alongside the domain
experts [S1 §4].

## 4. Operating context

```mermaid
flowchart LR
  subgraph PC[Each user's PC]
    CON[Connector]
    AG[Agent CLIs on the user's subscriptions]
  end
  P[Model providers]
  subgraph SRV[DMW server or local install, no GPU]
    DMW[DMW]
  end
  EXT[ResearchSpace + QLever · NRESE · FactGrid]
  IDP[Optional shared login provider]
  CON <-->|steps and results| DMW
  CON --> AG
  AG -->|from the user's IP| P
  CON -->|API keys, from the user's IP| P
  DMW <-->|export and exchange| EXT
  DMW -.->|OIDC| IDP
```

- DMW runs locally on one PC or on a server without GPU [S1 §3].
- A connector on each user's PC runs all model calls, so the user's own IP talks to the
  providers [S13].
- Finished data goes to ResearchSpace with QLever and to NRESE, and later a reduced form
  to FactGrid. Data can also come back [S1 §5].
- Optionally, DMW shares a login with sibling apps through OAuth/OIDC [S9].

## 5. Use cases

| ID | Use case | Primary actor | Outcome | Source |
|---|---|---|---|---|
| UC-1 | Start a project: import a corpus, choose segmenting, link existing data model modules | Domain expert with engineer | A versioned corpus and starting model | [S1 §2; S25 points 3, 5] |
| UC-2 | Work bottom-up: discuss documents and the model with the agent in a Thread, using skills that condense context | Domain expert | Proposed model changes, annotations or competency questions | [S1 §1, ¶1; S22] |
| UC-3 | Capture intent as competency questions and check them as SPARQL | Domain expert | Versioned competency questions with check results | [S10; S22] |
| UC-4 | Collaborate live in a shared Thread hosted by one member; hand it off or fork it | Several team members | One consistent Thread history | [S3; S15; S16] |
| UC-5 | Review a proposed change set: see conflicts with earlier decisions, discuss, then merge, send back or scrap | Curator | A new fixed version, or a returned or scrapped proposal | [S5; S6; S7; S23] |
| UC-6 | Fork a Thread at an output and continue with other steps or versions; save the better path as a Workflow | Domain expert | A new Workflow version linked to its Thread | [S1 ¶2; S4] |
| UC-7 | Bring in an existing research workflow, fit it to the data model and automate it | Domain expert | A saved Workflow | [S23] |
| UC-8 | Vet extraction on a few documents, then start the whole run with one call to an orchestrator | Domain expert | Extracted data with provenance, at the lowest fitting cost | [S2] |
| UC-9 | Export and exchange data with ResearchSpace/QLever, NRESE and FactGrid | Domain expert or operator | Published data, and returned changes | [S1 §5] |
| UC-10 | Find past Threads and reference them in a new one | Anyone, or an agent through a skill | Earlier reasoning reused | [S18] |

## 6. Functional requirements

All rows were agreed on 2026-10-19 [S26].

### 6.1 Corpus (CORPUS)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-CORPUS-1 | Import any corpus that is a stack of similar text documents. | must | A second corpus with a different structure from RG imports without code changes. | [S1 §2] |
| FR-CORPUS-2 | Let the user define how documents are segmented, hierarchically, and how segments are referenced. | must | The RG split (entry → head and subentries) and a flat split are both set up through configuration. | [S25 point 3] |
| FR-CORPUS-3 | Version the corpus as a whole and each document; on update, rehash only what changed. | must | Updating one document creates a new corpus version; unchanged documents keep their hashes. | [S25 point 3] |
| FR-CORPUS-4 | Every reference to source text is a version plus an ID. | must | Any result opens the exact text version it came from. | [S25 point 3] |

### 6.2 Ontology and project content (MODEL)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-MODEL-1 | Keep the data model as OWL modules with SHACL shapes. | must | Modules and shapes load, are versioned and can be checked. | [S1 ¶4] |
| FR-MODEL-2 | Check TBox changes with SHACL. | must | A proposed change that violates a shape shows the violation before review. | [S1 ¶4] |
| FR-MODEL-3 | Manage competency questions inside DMW as versioned items, with optional SPARQL and example answer; import existing ones from the CQ Manager once. | must | Questions are created in a Thread or by hand, reviewed and versioned; a CQ Manager export imports. | [S10] |
| FR-MODEL-4 | Check competency questions as SPARQL against the data model built and its data. | must | Each question reports its outcome per model version, as [checks.md H-01](components/checks.md) defines it: pass, fail, cannot-run or not-checked. | [S10; S31] |
| FR-MODEL-5 | Logical checks of the ontology: consistency and unsatisfiable classes at least, through a connected tool or reasoner; full reasoning (for example with NRESE) may follow the MVP. | must | Inconsistency is reported with the axioms involved. | [S11; S26] |
| FR-MODEL-6 | People edit the model with DMW's simple forms and with agents in Threads. Protégé is for viewing only: a "Download the ontology file (with its imports)" action hands it the model, and DMW builds no round trip back from Protégé. Amended 2026-10-27 ([S29]); the download action is not built yet ([roadmap inputs §7](roadmap-inputs.md#7-knowledge-data-and-rdf)). | should | Classes, properties and axioms can be created and edited in DMW's forms or by an agent in a Thread, and browsed in DMW; the downloaded file, with its imports, opens in Protégé. | [S24; S26; S29] |
| FR-MODEL-7 | Built-in tooling for annotation steps: annotation is a core feature of any text corpus work, run as an instantiated Workflow, with labels from a versioned label list. Annotation export formats may be offered. | must | A team annotates documents through a Workflow and the annotations are versioned. | [S24; S6; S26] |
| FR-MODEL-8 | Keep the existing standards and data model modules in use, and check new work against them. | must | Imported standard modules take part in every check. | [S23] |
| FR-MODEL-9 | The build-out Workflow models a set of entries an expert selects (one or more regests or vitae): it finds what the model lacks, suggests terms and consolidates the suggestions; competency questions come from a separate Workflow. Added 2026-10-21 from Johannes's statement. | must | Experts select 1–N entries as one subject; the run proposes and consolidates terms the entries support. | [2026-10-21](sources/johannes-intent-2026-10-21.md#verbatim) |

### 6.3 Versions and review (VERSION)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-VERSION-1 | Anything users put under versioning gets fixed versions: steps, Workflows, ontology, shapes, competency questions, few-shot examples, label lists, corpus. | must | A merged version never changes; editing creates a new version. | [S6; S21; S25 point 5] |
| FR-VERSION-2 | Store versions lazily, Git-style, as changes rather than copies, in built-in Git-based source control. | must | Two versions differing in one module store only the difference; history is readable by standard Git tools. | [S8; S25 point 5; ADR-0003] |
| FR-VERSION-3 | A change that warrants a new version goes to review: merge, send back with feedback, or scrap as redundant or outdated. | must | Each outcome is recorded with reviewer, time and reason. | [S5; S6] |
| FR-VERSION-4 | Linked changes that come up together are reviewed together and merged all or nothing; items that belong together (TBox, shapes, competency questions, examples) can form one combined version. | must | A change set with an ontology change and its label list merges as one, or not at all. | [S7; S25 point 5] |
| FR-VERSION-5 | Any change to the core data model version triggers a conflict check on the existing items connected to it (few-shot examples first, also competency questions, shapes, annotations, Workflows), so people can review them. What counts as a real conflict versus an empty check is refined with use; default rules are in §6.10. | must | Changing a class used by an example flags that example for review. | [S23; S26] |
| FR-VERSION-6 | Comments and issues can be attached to any item: a Thread entry, an ontology element, a document, a version. | must | A comment on an ontology class is visible from the class and from the review. | [S1 ¶3; S8] |
| FR-VERSION-7 | Show changes to the ontology as triples or axioms, not text lines. | must | Reformatting a Turtle file shows no change; adding a property shows one. | [ADR-0003] |
| FR-VERSION-8 | Git repositories both locally and on the server, mirrored to an external Git host such as GitHub, as v1 does, so DMW can replace v1. Linkage is configurable, and the concerns are kept separate. Changes pushed to the mirror return as proposals. | must | A merged version appears on the mirror; a push to the mirror appears as a proposal. | [S8; S26; ADR-0003] |
| FR-VERSION-9 | One shared cloud workspace per project; a user can have several workspaces attached, with recoverable user and device branches and owner-only private areas. Added 2026-10-21 (ADR-0022, SC-1 to SC-4, SC-10). | must | Two users collaborate in one project workspace and adopt each other's changes; a new PC recovers acknowledged work. | [2026-10-21](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim); [SC](requirements-source-control.md) |
| FR-VERSION-10 | Check out only what a user works on; frozen material such as sources stays on the server and is read there. Added 2026-10-21 (SC-5 to SC-9). | must | Opening DMW stays within the accepted transfer ceilings (512 KiB first time, 256 KiB after; to be benchmarked). | [2026-10-21](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim); [SC](requirements-source-control.md) |
| FR-VERSION-11 | The server prepares and pre-merges candidates and delivers reviewable packages to the curator's inbox, without needing a curator's PC. Added 2026-10-21 (SC-11 to SC-17). | must | An offline curator finds checked proposals in the inbox; accepted heads stay unchanged. | [2026-10-21](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim); [SC](requirements-source-control.md) |
| FR-VERSION-12 | Merges can be squashed while the full change graph stays retained and expandable, with recorded provenance of who changed what. Added 2026-10-21 (SC-18, SC-19, SC-40). | must | The retained change graph replays to the squashed result's digest. | [2026-10-21](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim); [SC](requirements-source-control.md) |
| FR-VERSION-13 | Source control sits behind portable ports with durable, replayable events, so it can be swapped later (e.g. for one built on NRESE). Every recorded version reference stays resolvable through squash, archival, garbage collection and a backend migration. DMW is primary; GitHub receives a periodic backup batch only. Added 2026-10-21 (SC-20 to SC-40). | must | Retries and restarts lose no movement; old version references resolve after each operation; saving makes no GitHub call. | [2026-10-21](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim); [SC](requirements-source-control.md) |

> **Proposed new row (provisional, awaiting Johannes's acceptance), FR-VERSION-14** (28 Oct, spec
> consistency SC-11; [ADR-0033](adr/0033-readable-versions-and-lineage.md), accepted 27 Oct, D1).
> "Every item (Workflows and steps included), every corpus and the project's content as a whole
> shows a semantic version label proposed by DMW and confirmed by the person merging; each label
> names exactly one version, forever. The hash stays the identity, under Details." | must |
> *Acceptance:* "A merged prompt rewording shows 1.1.0 in the start list with its change line; the
> content as a whole has its own label; each label resolves to the same blob after squash and
> backup."

### 6.4 Steps and Workflows (WORKFLOW)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-WF-1 | One generic step: a prompt template filled by selectors (such as `{tags}`), the tools, skills and skill servers it may use, its context compaction method, and the model capabilities it needs. | must | The v1 NER and OPA processes are both expressed as configurations of this step, with no step-specific code. | [S1 ¶1; S4; S14] |
| FR-WF-2 | Save Workflows of steps as versioned items, and offer a library of Workflows for common tasks. | must | A saved Workflow can be selected, run and continued; older versions stay runnable. | [S1 §1, ¶2] |
| FR-WF-3 | Save a Workflow from a Thread, based on the steps and prompts it used. | must | "Save as Workflow" on a Thread creates a Workflow version linked to it. | [S3; S4] |
| FR-WF-4 | Never lock users into one Workflow: free conversation and ad-hoc steps are always possible. | must | A user can leave the Workflow path in a Thread at any point and continue freely. | [S23] |
| FR-WF-5 | One runner for every Workflow, interactive or corpus-wide; human actions are steps; a batch is the same Workflow over many documents. | must | The same Workflow runs on one document and on a corpus without changes. | [S25 point 1] |
| FR-WF-6 | Fix a run's inputs before it starts; resuming never repeats paid calls. | must | After a crash, a resumed run makes no call it had already completed. | [S25 point 2] |
| FR-WF-7 | Derived Workflows are stored with their exact ancestry and share pinned definitions with the Workflow they derive from (for example extraction derived from build-out), findable through the process vocabulary. Added 2026-10-21 from Johannes's statement. | must | The library and a process-vocabulary query find a Workflow's parent and its derived Workflows; updating the parent leaves existing versions unchanged. | [2026-10-21](sources/johannes-intent-2026-10-21.md#verbatim) |

### 6.5 Threads (THREAD)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-THREAD-1 | Running a Workflow creates a Thread, shown as a chat, saved and versioned, and continuable later. | must | A Thread can be closed, found and continued. | [S1 ¶2] |
| FR-THREAD-2 | Fork a Thread at any output and continue with other steps, inputs or versions; nothing reruns by itself. | must | A fork shares history up to the fork point; sibling forks do not affect each other. | [S4] |
| FR-THREAD-3 | Several users take part in one shared Thread: each talks to the agent in its chat and acts on its Workflow's person steps; people don't chat with each other there. | must | Two users each send a message to the agent and answer a person step in one Thread; every entry names its author. | [S3; S31] |
| FR-THREAD-4 | A shared Thread has one owner and, while live, one host who controls execution. Each participant's agent turns run on that participant's own connector and subscription (Q-101). The host's route serves the host's own turns and declared shared routes (administrator-held server keys, FR-CONN-3). Offline, the Thread is saved; it continues in the same Thread after an accepted hand-off (FR-THREAD-6), or as a fork. | must | When the host disconnects, the Thread is saved and no one's agent runs on another person's subscription; after an accepted hand-off the new host continues the same Thread from the server's log. | [S15; S31] |
| FR-THREAD-5 | One authoritative order of all entries, so no desyncs; all linked information is versioned and FAIR, so a Thread can be reproduced. | must | Messages sent at the same time by different users end up in one order for everyone; every entry names the exact versions it used. | [S15; S26] |
| FR-THREAD-6 | Hand-off by passing the host role, by a participant asking for it and the host approving (F55), on a live or a saved Thread, or by offering a fork. | must | All three work; every host change is recorded in the Thread. | [S3; S16; S31] |
| FR-THREAD-7 | Every chat message is a request to the agent and runs as one turn on its sender's route (FR-THREAD-4). Answering a person step never starts a model call. '@' inserts context (documents, artifacts, tools, memories) and '/' inserts skills and prompts; people are reached through person steps assigned to curators or groups. | must | A person-step answer triggers no model call; two participants' messages run as two turns, each on its sender's route. | [S17; S31] |
| FR-THREAD-8 | All Threads can be searched, and referenced from other Threads by people (mentions) and agents (skills or tools). | must | An agent in a new Thread finds and quotes a relevant earlier Thread. | [S18] |
| FR-THREAD-9 | The agent reaches DMW data through MCP tools and skills that shape and condense context to the relevant data and model parts. | must | A step can read a document slice and an ontology slice through tools, without the full corpus in context. | [S1 §1, ¶5] |

> **Proposed new row (provisional, awaiting Johannes's acceptance), FR-THREAD-10** (28 Oct, spec
> consistency SC-11; memory scope revised 29 Oct by J-01 (a), "Yes a", [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1420`,
> and "memories are personal and we can ofc still manage them there", `:1437`). Records Q-20's
> revisions and ADR-0031 D5 (accepted 27 Oct) for the memory design
> ([memory.md](components/memory.md)).
> "People and agents can keep memories: a note with the Thread passages it rests on, or a verbatim
> passage alone. Thread history stays the main memory. Memories are personal: only their owner
> sees them, and only turns the owner's agent runs read them. Whether an agent's memory is kept at
> once or waits for its owner is the owner's setting. A person keeps, changes, retires, restores
> and deletes their own memories in Threads, with the shipped Workflows. Memories stay in their
> project and are never shared through a library or with another project; what a project shares
> goes into reviewed items, skills or artifacts. Memories have an owner-visible catalogue, can be
> cleaned up at any time, and a cleanup process retires memories not used for a long time; a
> project administrator decides on the memories of former members." | should | *Acceptance:* "An
> agent in a new Thread reads its owner's memory's note and exact passages without searching
> Threads; a memory is visible only to its owner; a memory unused past the configured period is
> retired by the cleanup; an administrator keeps or deletes a former member's memory in Clean up
> memories."

### 6.6 Model access and connector (CONN)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-CONN-1 | A connector on the user's PC runs agent sessions with the user's own subscriptions (Claude Code, Codex and others), in the way T3 Code does, barebones. | must | A step runs through a logged-in agent CLI with DMW's tools available. | [S12] |
| FR-CONN-2 | API keys are a second route; the route is chosen per Thread or step. | must | The same step runs once via a subscription and once via an API key. | [S12] |
| FR-CONN-3 | All provider traffic leaves from the user's PC; the server never calls a provider. | must | With the connector offline, no model call happens anywhere. | [S13] |
| FR-CONN-4 | Keys stay on the PC by default; optionally in an account keychain stored on the server with state-of-the-art end-to-end encryption. | must | The server holds no readable key. | [S20] |
| FR-CONN-5 | The user configures what an agent may do on their PC, including local workspaces. | must | An agent can be limited to DMW tools, or given a chosen local folder. | [S13] |
| FR-CONN-6 | Offer only models with the capabilities a step needs (reasoning, text, tools/MCP, skills): a known shortfall blocks, an unknown capability shows a warning and runs; later, add scores from reviewed outputs. | must | A model known to lack tool use cannot be picked for a step that uses tools; a model whose tool use is unknown can be picked, with a warning. | [S14; S31] |
| FR-CONN-7 | Record usage metadata for every call where available. | must | Each step shows its model, route, tokens and cost where the provider reports them. | [S25 point 6] |

> **Proposed amendment (provisional, awaiting Johannes's acceptance), FR-CONN-3 and FR-CONN-4**
> (28 Oct, spec consistency SC-08; his revision of 21 Oct,
> [verbatim](sources/johannes-intent-2026-10-21.md#server-keys-batching-memory-profiles-source-control-same-morning-verbatim)).
> The rows above keep their text until he accepts.
> - **FR-CONN-3:** "Provider traffic leaves from the user's PC, with one exception: an account
>   administrator may hold API keys on the server, and the server calls providers with them only as
>   API keys (never a subscription, consumer login, agent CLI or connector), for users an
>   administrator approved for key use, within budgets (ADR-0023)." *Acceptance:* "With the
>   connector offline and no approved server grant, no model call happens anywhere; with a grant,
>   the call uses only an administrator's API key and is charged to the grant's budget."
> - **FR-CONN-4, acceptance only:** "The server holds no readable user key; administrator-held
>   server keys follow FR-CONN-3."

### 6.7 Extraction and data (DATA)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-DATA-1 | Vet extraction on a few runs before a large run. | must | A large run starts from vetted Workflow and model versions. | [S2] |
| FR-DATA-2 | Start a large extraction with one call to an agent orchestrator that picks the right model per job and condenses context to keep cost down. | must | The orchestrator shows its plan before starting; each document's result is inspectable and can be rerun. | [S2] |
| FR-DATA-3 | Extracted data carries provenance from recorded facts only, expressed with the project's core ontology. | must | Every extracted statement traces to its source version, step, Workflow version and model. | [S21; S25 point 4] |
| FR-DATA-4 | Export to ResearchSpace with QLever, and to NRESE. | must | An exported dataset loads in each target and keeps its provenance. | [S1 §5] |
| FR-DATA-5 | Transfer data back and forth with those targets. The MVP builds the forward direction; the ResearchSpace connection can wait. The exchange is designed so the backward direction and ResearchSpace plug in later without rework, and are built right away if that is simpler. | must | Changes made in a target can be brought back as proposals. | [S1 §5; S26] |
| FR-DATA-6 | Export a reduced version to FactGrid, later. Nothing is hardcoded for FactGrid's data model; the ResearchSpace export covers what is needed. | may | Later. | [S1 §5; S26] |
| FR-DATA-7 | Check data with SHACL and competency questions through one check contract, with native, low-memory engines now and NRESE later. | must | Swapping the check engine changes no other part of DMW. | [S11] |
| FR-DATA-8 | The extraction Workflow, once the model is complete, adds instance data only (no new terms). A "Plan the batches" step sizes the work by each vita's length, structure and complexity: one vita per call, several small vitae together, or one vita split at regest boundaries into parts that each repeat the head and get the earlier parts' results as context. Shared context is cached, runs resume per unit, and each unit's and each assembled vita's instance data can be reviewed on its own. Added 2026-10-21 from Johannes's statements. | must | The batch plan is reviewed before any paid call; assembling a split vita keeps its anchors; resuming never replays a completed call; a batch rejects new terms. | [2026-10-21](sources/johannes-intent-2026-10-21.md#verbatim) |

### 6.8 Access (ACCESS)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-ACCESS-1 | DMW's own accounts with email, password and invitations. An invitation is made from a group, or names groups; accepting it puts the person in them at once, and the account needs no approval (Johannes, 1 Nov 2026). | must | A local install works with no external login service. An invited person who accepts is active and in the invitation's groups without an administrator's approval. | [S9]; [1 Nov](sources/johannes-intent-2026-10-26.md) |
| FR-ACCESS-2 | Shared login (OAuth/OIDC) with sibling apps, also in a local setup, and direct app-to-app data transfer with scoped tokens, so apps share data in one space. | must | With a shared provider configured, one login works in DMW and a sibling app, locally and on a server. | [S9; S26] |
| FR-ACCESS-3 | Flexible permissions: admins decide who reviews what; different processes can have different curators. | must | Two Workflows with different curators each accept reviews only from their own. | [S6; S23] |
| FR-ACCESS-4 | Groups are permission sets: a group's permissions are set on the group, on one screen, and groups stand in one ordered list per scope. A person may do whatever any of their groups allows; the order decides only who manages whom (managers manage the groups below their highest one), and nobody gives a permission they don't hold. A project may switch an included installation group's permissions on or off there. Accepted by Johannes on 1 Nov 2026 (permissions revision 3). | must | Moving the old roles to groups changes nobody's access (the migration's proof); a manager can't edit a group at or above their highest one; a project that switches a group's permission off there takes it only from that group's part. | [1 Nov](sources/johannes-intent-2026-10-26.md) |
| FR-ACCESS-5 | Asking for access: wherever an action is refused for a missing permission, the person sees which one and who can grant it, and may ask for it. One decision, one screen component and one place for requests; one installation setting switches it on or off. Accepted by Johannes on 1 Nov 2026. | should | With the setting off, refusals still name what is missing and nobody can ask; with it on, any refused action offers the request, and granting it adds the person to a group. | [1 Nov](sources/johannes-intent-2026-10-26.md) |

### 6.9 User interface (UI)

| ID | Requirement | Priority | Acceptance criterion | Source |
|---|---|---|---|---|
| FR-UI-1 | First goal: reuse the current frontend and wire Threads and Workflows on top. | must | The existing views work against the new backend, plus Thread and Workflow views. | [S25 point 7; S26] |
| FR-UI-5 | Review the existing frontend as a UX designer would, from the user's point of view, to see what can be made more intuitive and consistent. | must | A written UX review with prioritised findings exists before the MVP frontend work. | [S26] |
| FR-UI-2 | Views for Threads, Workflows, Ontology and Source, combinable and linked to each other. | should | Final design is decided later, to avoid locking in early. | [S25 point 7] |
| FR-UI-3 | A Thread overview modelled on T3 Code; good search; multitasking. | should | Several Threads are visible with their status at once. | [S1 ¶3] |
| FR-UI-4 | Display Workflows graphically with an existing library (for example React Flow). | should | A Workflow renders as a graph of steps. | [S25 point 7] |

### 6.10 Default conflict rules (proposal)

Johannes asked for good defaults and trusts the design to refine them with use [S26].
When a new core data model version is proposed, DMW compares it with the previous one
and checks every connected item. Each finding gets one of three levels:

| Level | When | Examples |
|---|---|---|
| **Conflict** (review needed) | Something the item relies on is gone or now contradicts it. | A class or property the item uses was removed or renamed; a domain, range, cardinality or datatype changed so the item no longer fits; an item that passed SHACL or a competency question before now fails. |
| **Check** (look at it) | Something the item relies on changed meaning, but nothing is broken. | The superclass of a used class changed; a used class was split or merged; a label or definition of a used term changed. |
| **Info** (no action) | The change does not touch anything the item uses. | New classes or properties nobody uses yet; comment changes on unused terms. |

The rules are configuration, not code, so teams can tune them. Reviewing flagged items
also shows which patterns really matter.

## 7. Quality requirements

The targets below are measured and reported, never a gate for a deployment, and the first
deployment may meet looser values where a row says so (Johannes, 29 Oct, J-03: "don't want to
artificially block the deployment by these though and for the first deployment looser targets
are fine too", [S31]). Those looser values are the agents' reading of that allowance, not
numbers he gave.

| ID | Quality | Requirement | Measure | Source |
|---|---|---|---|---|
| NFR-1 | Usability, first and foremost | DMW must not be hard to use; ontology design must be easier, and better, than the standard way. | An interaction shows its result or its progress within 200 ms (Core Web Vitals' "good" INP); for the first deployment, 500 ms (the bound of "needs improvement"). Each live round runs scripted tasks (connect a PC, start a Workflow on an entry, review, accept) and records unaided task success and the System Usability Scale. | [S21; S22; S31] |
| NFR-2 | FAIR | The whole process follows FAIR, not only the data. | Every version, Workflow, Thread and dataset has a persistent identifier, metadata and a licence, and is retrievable. Details open ([Q-142](open-questions.md#q-142--the-fair-details-of-nfr-2)). | [S1 §5; S21] |
| NFR-3 | Provenance | Every result traces back to its evidence. | No extracted statement lacks a provenance link. | [S21] |
| NFR-4 | Reproducibility | A version is fixed and on its own enough to satisfy FAIR. | Re-reading any version later gives byte-identical content. | [S21] |
| NFR-5 | Error model | One consistent error model; nothing swallowed, nothing misbehaving silently. | Every failure reaches the user or log in one documented form. | [S21] |
| NFR-6 | Security | No leaked keys. | Keys the server holds are stored encrypted and are never readable back; keys never appear in logs, Threads or exports. This covers the administrators' server keys (ADR-0023), and the tokens of GitHub connections and the GitHub App's key (ADR-0035). The root secrets, the key-encryption key and the App's private key, are secret files outside the database. Amended 28 Oct (night) ([S30]). | [S20; S21; S30] |
| NFR-7 | Flexibility | No corset: users are not locked into one Workflow. | See FR-WF-4. | [S23] |
| NFR-8 | Cost | Extraction as cheap as possible: right model per job, compacted context. | Every batch reports the cost per document for each route; the target is the cheapest route that meets the step's requirements (FR-CONN-6). No figure in euros until the first full run is measured. | [S2; S31] |
| NFR-9 | Scalability and performance | Scales to mass extraction; performant and multitaskable. | At most 50 users, 10 working at once; corpora up to a million entries (20 Oct, Q-27). A Documents page and a search answer within 1 s at the 95th percentile at a million entries and a million results; for the first deployment, at the corpora it serves (RG: about 160,000 regests), until the Documents list is built for full scale (W-32). | [S1 §5, ¶3; S31] |
| NFR-10 | Resource use | Low memory; runs on servers without GPU and on a local PC. Checks and reasoning have clear memory bounds and efficient internal scheduling without overhead, so the app never runs out of memory. May follow the MVP, but the design must make it easy to add. | The whole DMW stack fits the share of the server host that its other apps leave it (16 GB, no swap), measured after the switch to v2 and kept 20 % below that share; a single check stays within its configured limits. For the first deployment the share is measured and reported, without the 20 % margin. | [S1 §3; S11; S26; S31] |
| NFR-11 | Maintainability | Concerns properly separated; state-of-the-art code quality; performance-heavy code in a compiled language such as Rust via PyO3. | Architecture rules enforced in CI. | [S19; S25 point 7] |
| NFR-12 | Replaceability | Every dependency isolated and swappable per component; good open source used instead of reimplementation, without deep lock-in. | Replacing one dependency touches only its component. | [S25 point 7] |
| NFR-13 | Configurability | Configurable to the core; no hardcoded defaults. | Every default lives in central configuration. | [S13; S25 point 7] |
| NFR-14 | Central concerns | One central place per cross-cutting concern (configuration, errors, providers, storage, and so on). | Each concern has one owner module. | [S25 point 7] |
| NFR-16 | Linkage | Linking the systems is a core engineering challenge: every link between items (sources, versions, Threads, Workflows, data) is versioned and FAIR, so results are reproducible. | Following any link gives the exact version it pointed to when it was made. | [S26] |
| NFR-15 | Few components | Fewer, less fragmented components. | See the overview's three programs and four modules. | [S19] |
| NFR-17 | Reuse of HisQu's own components (agreed 2026-10-20, revised 2026-10-26 and 2026-10-28) | Large, maintained HisQu components with a use of their own elsewhere are reused as pinned components, not rebuilt: GTA (LLM APIs), Embedding and its query index, and MongoDBAPI. Each keeps its own repository and owner; DMW improves it by pull requests there. Small code only DMW needs moves into the DMW module that owns its job, with attribution, and its copies elsewhere go by a pull request there. Moving, porting or rebuilding either kind needs a written trade-off (benefits, concerns, downsides) that Johannes has decided. Decided moves: the Ontology-Development processor scripts (27 Oct; the upstream removal PR follows once they are incorporated and understood) and haiu's lexical selectors, schema closure and gold set, re-implemented with attribution (CO-13, 27 Oct). Carries v1's non-goal V1-NG4. **Refactor branches** (28 Oct, night): while a component's refactor is under way, DMW pins its refactor branch by name and records the exact commit; the component merges its `main` into that branch regularly; at the refactor's release everything is merged in one sweep, a major version is tagged, DMW pins the tag and the other dependents move to it. | Every large component is a pinned dependency with a carry-over row; every moved piece has a carry-over row naming Johannes's decision and its attribution; no DMW code duplicates a pinned component's function without a decided trade-off. A refactor-branch pin names the branch and its exact commit. | [S27], [S28], [S30]; [the processor scripts' move](sources/johannes-intent-2026-10-26.md#rg-base-ontology-daniels-regest-viewer-the-upstream-hook-and-the-processor-scripts-27-oct-after-midnight); [V1-NG4](carry-over/v1-requirements-digest.md); ADR-0020 |

Where DMW pins them today:

- **GTA:** its `dev` branch, by exact commit, in `gta_requirement`: the server's in
  `server/src/dmw/kernel/configuration_defaults.toml` (`[threads.server_keys]`), the connector's
  as the default in `connector/schema/connector-config.schema.json`. Both name commit `8844849`;
  the branch is named in [provider-routes.md](components/provider-routes.md), not in the
  requirement string.
- **MongoDBAPI:** not a dependency of DMW today. DMW re-implemented its regest search (carry-over
  CO-12, "MongoDBAPI itself is not used") and records the source as branch
  `feature/regest_search` at `81a2cf6c` (`server/src/dmw/content/search/attached.py`). A pin, once
  DMW depends on it, follows the practice above.

## 8. Constraints

| ID | Constraint | Reason | Source |
|---|---|---|---|
| C-1 | Runs fully locally, and on a server without GPU. | Where the team works. | [S1 §3] |
| C-2 | No Java if possible; nothing memory-hungry. | Limited server resources; measured by NFR-10's memory target. | [S11; S31] |
| C-3 | All model calls go from users' PCs, from their IPs. | Users bring their own subscriptions and keys. | [S13] |
| C-4 | The corpus is a stack of similar text documents. | Defines DMW's purpose. | [S1 §2; S24] |
| C-5 | Built-in Git-based versioning with DMW's own reviews, issues and comments. | Accepted decision. | [ADR-0003] |
| C-6 | The current frontend stays as it is until the backend is rebuilt. | Avoid locking in a design early. | [S25 point 7] |
| C-7 | Competency questions live in DMW; the CQ Manager is imported once, not integrated live. | Decided. | [S10] |

> **Proposed amendment (provisional, awaiting Johannes's acceptance), C-3** (28 Oct, spec
> consistency SC-08; with FR-CONN-3). The row above keeps its text until he accepts.
> "Model calls through users' subscriptions and own keys go from users' PCs, from their IPs. The
> only server-side calls use administrator-held API keys for approved users (FR-CONN-3)." *Why:*
> "Users bring their own subscriptions and keys; administrator-held keys keep the app usable from
> the browser at demo stages and for first use, within providers' terms."

## 9. Assumptions and dependencies

| ID | Assumption or dependency | How it gets checked |
|---|---|---|
| A-1 | Domain experts work alongside people who know RDF, LLMs and ontologies. [S1 §4] | Confirm with the first project team. |
| A-2 | Users have their own model subscriptions or API keys. [S1 §3] | Ask each pilot user. |
| A-3 | Agent CLIs can be driven from the connector, for example through the Agent Client Protocol (as T3 Code does). [S12] | A spike with Claude Code and Codex. |
| A-4 | NRESE becomes deployable as the check engine; until then native stand-ins implement the same contract. [S11] | NRESE's own checkpoints. |
| A-5 | The provenance ontology is the `core` branch of `HisQu/Ontology-Development`, possibly with a later fix. [S25 point 4] | Johannes confirms the exact version. The RG seed pins it today (`server/seed/rg/items/artifacts/upstream-ontology-modules.json`); carry-over CO-7 records the first pin. |
| A-6 | ResearchSpace's deployed version supports OIDC, if shared login is wanted. [S9] | Check before relying on it. |
| A-7 | Few-shot examples, where used, are versioned with the ontology. [S25 point 5] | Confirm when examples are specified. |

## 10. Acceptance

The MVP is signed off by Johannes and Patrick together (20 Oct, Q-27). Open: which end-to-end
scenarios must pass for v2
([Q-141](open-questions.md#q-141--which-end-to-end-scenarios-v2-must-pass)). A first-build scope is proposed in
[Q-16](open-questions.md#q-16--first-build-scope).

## 11. MVP target

Johannes wants an MVP built soon [S26]. **Proposal** for its scope, to confirm with the
architecture (Q-16):

**In the MVP:**

- Corpus import with user-defined segmenting and versioned sources (FR-CORPUS-1 to 4).
- Ontology modules, SHACL shapes and competency questions, versioned in built-in Git,
  with SHACL checks, competency-question SPARQL and basic consistency checks
  (FR-MODEL-1 to 5, 8; FR-VERSION-1 to 4, 6, 7).
- Review with the default conflict rules (FR-VERSION-3 to 5).
- The generic step, Workflows, and shared, forkable Threads with a host (FR-WF-1 to 6;
  FR-THREAD-1 to 9).
- Annotation steps (FR-MODEL-7).
- The connector with both routes, keys on the PC, and capability filtering
  (FR-CONN-1 to 7), without the optional account keychain of FR-CONN-4.
- Provenance and forward export (FR-DATA-3, 4, 7; the forward part of FR-DATA-5).
- Own accounts and per-process curators (FR-ACCESS-1, 3).
- A project checkpoint download: the project's own Git as one Git bundle, for anyone who reads
  the project (F6; W-54; ADR-0042). Johannes, 29 Oct, J-02 (a) [S31]; 2 Nov, "Download only"
  [S32].
- The existing frontend reused, with Threads and Workflows wired on top, after a UX
  review (FR-UI-1, 5).

**Designed in, built after the MVP:** the backward exchange and the ResearchSpace
connection (FR-DATA-5), with writing corrections back to a cloud source (F8; it needs a
reverse converter for each source format and a reviewed upstream flow; J-02 (a) [S31]),
shared login (FR-ACCESS-2), the push-only backup to the project owner's own account, which
pushes the same checkpoint ("The automatic push mirror comes later, when someone needs it",
2 Nov [S32]), mirroring to an external Git host with pushes returning as proposals
(FR-VERSION-8), full reasoning and memory-bounded scheduling (FR-MODEL-5, NFR-10),
large orchestrated extraction (FR-DATA-1, 2), the ontology file download for Protégé
(FR-MODEL-6), and the optional account keychain (FR-CONN-4, ADR-0010), which Johannes
postponed: "keychain postpone i will pick it up myself when it is time" (28 Oct, night,
[S30]).

**Later:** FactGrid (FR-DATA-6), the final view design (FR-UI-2 to 4), and model
scores from reviewed outputs (the second part of FR-CONN-6).

## Source key

| Key | Statement (all 2026-10-19, verbatim in the source file) |
|---|---|
| [S1] | [Statement of intent](sources/johannes-intent-2026-10-19.md#verbatim): points §1–§6 and paragraphs ¶1–¶5 after them |
| [S2] | [Answer to Q-12, mass extraction](sources/johannes-intent-2026-10-19.md#answer-to-q-12-where-mass-extraction-llm-calls-run-same-day-verbatim) |
| [S3] | [Answer to Q-13, collaboration](sources/johannes-intent-2026-10-19.md#answer-to-q-13-collaboration-and-the-agent-comparison-same-day-verbatim) |
| [S4] | [Answer to Q-14, forks](sources/johannes-intent-2026-10-19.md#answer-to-q-14-what-reruns-when-a-thread-is-forked-same-day-verbatim) |
| [S5] | [Answer to Q-15, curating](sources/johannes-intent-2026-10-19.md#answer-to-q-15-what-curating-an-output-does-same-day-verbatim) |
| [S6] | [Answer to Q-21, what a review covers](sources/johannes-intent-2026-10-19.md#answer-to-q-21-what-one-review-covers-same-day-verbatim) |
| [S7] | [Answer to Q-22, linked changes](sources/johannes-intent-2026-10-19.md#answer-to-q-22-reviewing-linked-version-changes-together-same-day-verbatim) |
| [S8] | [Q-8 reply](sources/johannes-intent-2026-10-19.md#reply-to-q-8-source-of-truth-for-the-datamodel-same-day-verbatim), [follow-up](sources/johannes-intent-2026-10-19.md#follow-up-on-q-8-built-in-source-control-same-day-verbatim) and [decision](sources/johannes-intent-2026-10-19.md#decision-on-q-8-same-day-verbatim), versioning |
| [S9] | [Answer to Q-9, login](sources/johannes-intent-2026-10-19.md#answer-to-q-9-login-same-day-verbatim) |
| [S10] | [Answer to Q-23, competency questions](sources/johannes-intent-2026-10-19.md#answer-to-q-23-competency-questions-inside-dmw-same-day-verbatim) |
| [S11] | Q-4, checks and reasoning: [reply](sources/johannes-intent-2026-10-19.md#reply-on-q-4-check-engine-same-day-verbatim), [NRESE](sources/johannes-intent-2026-10-19.md#on-konclude-and-nrese-q-4-same-day-verbatim), [no Java](sources/johannes-intent-2026-10-19.md#constraint-on-q-4-no-java-low-memory-same-day-verbatim), [decision](sources/johannes-intent-2026-10-19.md#decision-on-q-4-and-question-about-robot-same-day-verbatim) |
| [S12] | [Answer to Q-6, connector](sources/johannes-intent-2026-10-19.md#answer-to-q-6-what-the-connector-runs-same-day-verbatim) |
| [S13] | [Provider traffic and Q-24, agent permissions](sources/johannes-intent-2026-10-19.md#on-provider-traffic-and-q-24-agent-permissions-on-the-pc-same-day-verbatim) |
| [S14] | [Answer to Q-25, model capabilities](sources/johannes-intent-2026-10-19.md#answer-to-q-25-assessing-models-for-tasks-same-day-verbatim) |
| [S15] | [Answer to Q-19, host](sources/johannes-intent-2026-10-19.md#answer-to-q-19-who-runs-the-agent-in-a-shared-thread-same-day-verbatim) |
| [S16] | [Answer to Q-26, hand-off](sources/johannes-intent-2026-10-19.md#answer-to-q-26-hand-off-and-the-host-role-same-day-verbatim) |
| [S17] | [Answer to Q-19, when the agent answers](sources/johannes-intent-2026-10-19.md#answer-to-q-19-when-the-agent-answers-same-day-verbatim) |
| [S18] | [Answer to Q-20, memory](sources/johannes-intent-2026-10-19.md#answer-to-q-20-what-becomes-a-memory-same-day-verbatim) |
| [S19] | [General guidance, fewer components](sources/johannes-intent-2026-10-19.md#general-guidance-same-day-verbatim) |
| [S20] | [Answer to Q-17, keys](sources/johannes-intent-2026-10-19.md#answer-to-q-17-storing-api-keys-same-day-verbatim) and [state of the art](sources/johannes-intent-2026-10-19.md#on-key-storage-and-the-level-of-detail-same-day-verbatim) |
| [S21] | [What must never happen](sources/johannes-intent-2026-10-19.md#what-must-never-happen-same-day-verbatim) |
| [S22] | [The standard way and DMW's approach](sources/johannes-intent-2026-10-19.md#the-standard-way-and-dmws-approach-same-day-verbatim) |
| [S23] | [How to notice DMW does better](sources/johannes-intent-2026-10-19.md#how-to-notice-dmw-does-better-than-xd-same-day-verbatim) |
| [S24] | [What DMW is not](sources/johannes-intent-2026-10-19.md#what-dmw-is-not-same-day-verbatim) |
| [S25] | [From v1: keep, drop, change](sources/johannes-intent-2026-10-19.md#from-v1-keep-drop-change-same-day-verbatim), points 1–7 |
| [S26] | [Review of the requirements draft](sources/johannes-intent-2026-10-19.md#review-of-the-requirements-draft-same-day-verbatim) |
| [S27] | [On reusing working components](sources/johannes-intent-2026-10-20.md#on-reusing-working-components-probing-and-adr-0017-same-day-verbatim) (2026-10-20): "Molecularity is a design chose we settled on at the very start", "one source of truth, clear ownership" |
| [S28] | [Accepting NFR-17](sources/johannes-intent-2026-10-20.md#accepting-nfr-17-and-mongodb-search-same-day-verbatim) (2026-10-20) |
| [S29] | [Answers to the open-decisions list](sources/johannes-intent-2026-10-26.md#answers-to-the-open-decisions-list-27-oct-evening) (2026-10-27): "(FR-MODEL-6: DMW forms plus agents for editing, Protégé for viewing, no round trip) yes" |
| [S30] | [Answers on tonight's decisions](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening) (2026-10-28, night): ADR-0023 with the NFR-6 wording, "3. accept" (`:1307`); NFR-17's refactor branches, "Can't we make sure in the pyproject toml it pins to the branch for the refactor and we do just make sure we do the merging all in one sweep when we finally release the refactored version." (`:1321`); the keychain, "keychain postpone i will pick it up myself when it is time" (`:1345`) |
| [S31] | [Answers on the open decisions](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening) (2026-10-29, about 03:45): J-01 "Yes a" (`:1420`); J-02 "yes agree (a)" (`:1421`); J-03 "are these realistic? If so sure -> don't want to artificially block the deployment by these though and for the first deployment looser targets are fine too" (`:1422`–`:1423`); J-04 and AM-1 to AM-9 "just do them we can bring em up later for a new review round if necessary" (`:1424`) |
| [S32] | Answers in the orchestrator's dialog (2026-11-02, about 09:10; `sources/johannes-intent-2026-10-26.md`, commit `5970d2e39`): on the project backup, "Download only (Recommended)", whose option read "Anyone who reads a project downloads its whole Git as one bundle file, and can mirror it to their own Git when needed. Nothing for you to set up. The automatic push mirror comes later, when someone needs it." |
| ADR-0003 | [Built-in Git-based versioning](adr/0003-built-in-versioning-and-collaboration.md) |

## Change log

| Date | Change | By |
|---|---|---|
| 2026-10-19 | First draft from Johannes's statements of 2026-10-19 | Claude |
| 2026-10-19 | Review applied: FR-DATA-5, FR-ACCESS-2, FR-MODEL-5, FR-MODEL-7 and FR-VERSION-8 raised to must; conflict rules (§6.10), FR-UI-5, NFR-16 and the MVP target (§11) added; agreed | Johannes, Claude |
| 2026-10-20 | NFR-17 (reuse of HisQu's own components, V1-NG4) added as a draft, awaiting Johannes | Claude |
| 2026-10-20 | NFR-17 agreed ([S28]) | Johannes |
| 2026-10-27 | FR-MODEL-6 amended: DMW's forms and agents in Threads edit the model; Protégé views a downloaded ontology file with its imports, no round trip ([S29]) | Johannes |
| 2026-10-28 | NFR-6 amended for keys the server holds (ADR-0023, ADR-0035); NFR-17's amendment of 26 Oct accepted, with the refactor-branch pins; the optional account keychain moved after the MVP (§11) ([S30]) | Johannes |
| 2026-10-29 | FR-THREAD-3, 4, 6, 7, FR-CONN-6 and FR-MODEL-4 amended as proposed (J-04, AM-1 to AM-3; [S31]) | Johannes |
| 2026-10-29 | §7: NFR-1, 8, 9, 10 and C-2 take measured, reported targets that never gate a deployment, looser for the first deployment where a row says so (J-03); §11: the checkpoint download and the backup join the MVP, write-back stays after it (J-02 (a)) ([S31]) | Johannes |
| 2026-11-02 | §11: the MVP builds the checkpoint download only; the push-only backup to the owner's account moves to "Designed in, built after the MVP" ([S32]) | Johannes |
