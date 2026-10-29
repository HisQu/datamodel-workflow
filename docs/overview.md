# How DMW v2 works: overview

**Status:** draft for discussion, 2026-10-19. This is not the requirements or the
architecture yet. It says how the pieces could fit together so Johannes can correct
the picture before anything is specified. The source is
[Johannes's statement of intent](sources/johannes-intent-2026-10-19.md), cited below
as *intent §n* (points 1–6) and *intent ¶n* (the paragraphs after them, counted from
¶1). Everything marked **proposal** is Claude's input, not his.

## 1. In one paragraph

Researchers, domain experts and ontology engineers load a corpus of similar documents.
They work through it at their own pace in chat **Threads** with an embedded LLM. Each
Thread runs a saved **Workflow**, a chain of generic **steps**. A step is one prompt plus
the tools and data it may use. As they go, the team shapes a shared **ontology** of
modules and SHACL shapes, version by version. When the model is good enough, the same
kind of Workflow runs over the whole corpus as a mass extraction. The results go out to
ResearchSpace, QLever, NRESE or FactGrid, and can come back again. Everything is
versioned, can be rerun, and can be discussed and curated by the team. (Intent §1, §5,
§6, ¶1–¶4.)

### Why this beats the standard way

The industry's standard method is mostly eXtreme Design (XD), which works top-down from
competency questions. That is hard for domain experts: they often cannot work out the
competency questions, or cannot tell when their list is complete. They want to work on
the data and discover for themselves what matters.

DMW therefore works from **two sides at once**. It captures the domain experts' intent
as competency questions, and it gives them tools to work their way up from the data.
The two meet in one ontology
([verbatim](sources/johannes-intent-2026-10-19.md#the-standard-way-and-dmws-approach-same-day-verbatim)).

**How you notice it works** ([verbatim](sources/johannes-intent-2026-10-19.md#how-to-notice-dmw-does-better-than-xd-same-day-verbatim)):

- **Experts start from their own way of working.** They bring the workflows they
  normally use to answer research questions, fit them to the data model, automate them
  and extract data at scale.
- **Consistency comes naturally.** The existing standards and data model modules are
  set up so that the checks are satisfied along the way.
- **No single bottleneck.** This is the main selling point. Today one expert ontology
  designer does everything and limits how far ontologies can scale. DMW gives the
  whole team a proper process to put consistent ontologies together.
- **Apply right away.** A change can be tried on the data at once, to see whether it
  works as intended.
- **Conflict feedback.** When a change comes in, DMW shows which earlier decisions it
  now conflicts with, so the team can decide, and discuss if needed, whether it is a
  good or bad design choice.
- **Someone approves.** Someone reviews and approves in the end. Admins decide who,
  through a flexible permission system.

## 1a. What must always hold

From Johannes's answer on what must never happen
([verbatim](sources/johannes-intent-2026-10-19.md#what-must-never-happen-same-day-verbatim)):

1. **Easy to use, first and foremost.** DMW is a tool to make ontology design easier,
   and better than the standard way of designing ontologies. It must not be hard to use.
2. **FAIR is the key.** The whole process follows the FAIR principles (findable,
   accessible, interoperable, reusable), not only the data it produces.
3. **Provenance in the data model.** Every result can be traced back to its evidence.
   Lost evidence and untraceable results are two sides of the same failure.
4. **Fixed versions.** A version never changes, and a version is always enough on its
   own to satisfy FAIR.
5. **A consistent error model.** Errors are reported the same way everywhere. Nothing
   misbehaves silently, and no error is swallowed.
6. **No leaked keys.** (Johannes: "obvious".)
7. **No corset.** Users are never locked into exactly one Workflow. Too much strictness
   and DMW loses to standard LLM chat apps at once ([verbatim](sources/johannes-intent-2026-10-19.md#how-to-notice-dmw-does-better-than-xd-same-day-verbatim)).

## 1b. What DMW is, and is not

From Johannes's answer ([verbatim](sources/johannes-intent-2026-10-19.md#what-dmw-is-not-same-day-verbatim)):

- **It is** a Workflow creator and runner for building data models from textual
  sources: documents that share some similarities.
- **It is not** a tool that runs processes on everything, for every kind of source.
- **It overlaps with, connects to, and partly includes** other tools, instead of being
  cleanly separate from them:
  - *Ontology editing:* Protégé's main functions should end up in DMW's frontend, so
    the backend must support them. Protégé stays usable alongside.
  - *Annotation:* DMW is also an annotation tool if a team wants it to be.
  - *Querying, chat, document handling:* DMW connects to tools for these and
    integrates them where its Workflows need them.

## 1c. Carried over from v1, and how DMW is built

From Johannes's answer on v1 ([verbatim](sources/johannes-intent-2026-10-19.md#from-v1-keep-drop-change-same-day-verbatim)). These are agreed directions for the
requirements; the [carry-over matrix](carry-over/) records them row by row later.

**Kept from v1:**

1. **One recipe, one runner.** Human actions are steps, and a batch is the same Workflow
   over many documents.
2. **Frozen preparation.** A run's inputs are fixed before it starts, and resuming never
   repeats paid calls.
3. **Source versions, user-defined segments.** The corpus as a whole has versions too;
   it mostly stays the same, and only what changed is rehashed. Version plus ID link
   every reference to its source. Documents can be split hierarchically. In RG, for
   example, a petitioner's entry splits into a head and subentries; a head plus a
   subentry summarises one actual source document. The user decides which segmenting
   and referencing they need, because they shape their own Workflow.
4. **Provenance only from recorded facts,** expressed with the core ontology draft on
   the `core` branch of `HisQu/Ontology-Development`, possibly with a later fix
   (open PR #68 is a candidate; to confirm).
5. **Versioned together.** TBox, SHACL shapes, competency questions, and few-shot
   examples where there are any, form one combined version where they belong together.
   Storage is lazy and Git-style: changes are stored, not full copies
   ([ADR-0003](adr/0003-built-in-versioning-and-collaboration.md)).
6. **Usage metadata** wherever possible.
7. **The current frontend stays and is not touched for now.** Designing the final
   frontend early would lock in a design too soon. The views needed are at least
   Threads, Workflows, Ontology and Source, in different combinations and linked to
   each other. The first goal is the current frontend with Threads and Workflows
   connected, once the backend is rebuilt.

**How DMW is built:**

- **Rebuild the backend without v1's tech debt,** with concerns properly separated
  into components.
- **Performance-heavy code in a compiled language,** such as Rust bound into Python
  through PyO3.
- **Good, state-of-the-art code quality** as the minimum.
- **Use good open-source tools rather than reimplementing,** for example React Flow
  to display Workflows. Every dependency stays isolated, so it can be swapped out
  component by component without deep lock-in.
- **Configurable to the core:** no hardcoded defaults.
- **One central place per cross-cutting concern,** such as configuration, errors,
  providers and storage. Each such concern is collected, referenced and managed in one
  place, so it is easy to understand, fix or swap out.

## 2. Nine ideas

| Idea | What it is | From |
|---|---|---|
| **Corpus** | A stack of documents that are similar to each other. Any corpus works if it has that shape; RG is the first case study. | intent §2 |
| **Ontology** | The data model as OWL modules plus SHACL shapes. It grows bottom-up from the data. Competency questions are found along the way, not fixed up front, and live in DMW (Q-23). TBox changes are checked with SHACL; competency questions are checked as SPARQL against the data model built. | intent §2, §6, ¶4 |
| **Step** | The one generic process step. A prompt template, filled by **selectors** such as `{tags}`, plus the tools, skills and skill servers the LLM may use, and the context compaction method. It also declares the model capabilities it needs (reasoning, text, tools/MCP, skills), so only fitting models can be picked (Q-25). NER and OPA are not separate programs: they are two configurations of this step. | intent ¶1; Q-14 answer |
| **Workflow** | A saved, versioned chain or graph of steps. It can be written up front, or saved from a Thread based on the prompts used there. The library holds Workflows for common tasks, and good prompts get kept and improved. Modelling the Workflow is the main purpose. | intent §1, ¶2; Q-13 answer |
| **Thread** | One run of a Workflow, shown as a chat. It is shared: several users write in it, the agent listens and answers, and a Thread can be handed off to someone else. It is a tree. Forking works like in ChatGPT: you pick an output and continue from there, but with other steps, and so with other inputs and versions. Examples are a newer data model, a different description of which annotation labels matter, a better compaction method, or other skill servers. Nothing reruns by itself. Threads are versioned, saved and can be continued. | intent ¶2, ¶4; Q-13, Q-14 answers |
| **Thread history as memory** | Thread history is the main memory: all Threads can be searched, found and referenced by people (mentions) and agents (skills or MCP tools). People and agents can also keep notes with exact Thread passages. An owner-visible catalogue and a cleanup Workflow complement history search. See [memory.md](components/memory.md) and ADR-0031. | Q-13, Q-20 answers |
| **Skill / tool** | How the LLM reaches DMW data. A DMW MCP server gives tools such as "search the corpus" or "show this part of the ontology". Skills bundle instructions and tools, for example to boil the context down to what matters. | intent §1, ¶5 |
| **Versioned item** | Anything the operators or users put under versioning: a process (step), a Workflow, the ontology data model, the few-shot examples for a version, an annotation label list, a competency question. A change that warrants a new version can go to review. Each kind of item, or each process, can have its own curators. | Q-21 answer |
| **Discussion and curation** | Any item can be commented on: a Workflow, a Thread point, an output, an ontology change. Curating means reviewing a proposed new version, like a Git pull request: **merge** it (for example into the extracted data), **send it back** to be done again with feedback, or **scrap** it as redundant, obsolete or outdated. Conversation itself happens in shared Threads, not in comments. | intent ¶3; Q-13, Q-15, Q-21 answers |

## 3. A session, start to finish

```mermaid
sequenceDiagram
  actor R as Researcher
  participant UI as DMW app
  participant T as Threads
  participant C as Connector on the researcher's PC
  participant M as DMW MCP endpoint
  R->>UI: pick documents + a Workflow (e.g. "annotate, then propose classes")
  UI->>T: start Thread
  T->>T: step 1: fill prompt template ({tags} from current ontology)
  T->>C: step queue hands the step to the host's connector
  C->>C: run it with the host's agent subscription or API key
  C-->>M: agent calls tools (read document, read ontology slice)
  C-->>T: answer, usage
  T-->>UI: output appears in the chat
  R->>UI: discuss, give feedback, or fork at this output
  UI->>T: next step: propose ontology change
  T->>M: check proposed TBox change with SHACL
  R->>UI: share the proposal with the team for discussion
```

### Shared Threads

A Thread works like a team chat channel with an agent in it that listens to the
humans (answer to Q-13):

- **Several users write in the same Thread**, and the agent answers them. This goes
  on continuously, not as one-off runs.
- **Hand-off:** a user can hand a Thread to a colleague in two ways (Q-26). Either
  the host role passes to them while the Thread is live, and their connector runs it
  from then on, in the same Thread, with the change recorded. Or the host offers them
  a fork.
- **Comments** stay available on any item, in addition to the chat.

**Every shared Thread has a host** (answer to Q-19):

- The host controls execution; each participant's agent turns run on that participant's
  own connector and subscription ([FR-THREAD-4](requirements.md#65-threads-thread)).
- While the host is online, the Thread is **live**: others write in it and see the
  agent's answers as they come.
- Every chat message is a request to the agent; people are reached through person steps
  ([FR-THREAD-7](requirements.md#65-threads-thread)).
- When the host goes offline, the Thread is saved on the server. It continues in the same
  Thread after an accepted hand-off, or as a **fork** ([FR-THREAD-4 and 6](requirements.md#65-threads-thread)).

**Proposal: how to avoid desyncs.**

- The server keeps the one authoritative, ordered log of every Thread. Every message
  and every agent result gets the next number there, so there is only ever one order.
- Participants send messages to the server, never to the host directly. The server
  passes them to the host's connector.
- The connector posts each result with the log number it answered. If the log has moved
  on, the server records the result in order, and the agent sees the newer messages on
  its next turn. Nothing is overwritten.
- Files in the host's local workspace stay on the host's PC. The Thread records what
  the agent read and produced, not a copy of the workspace.

**Proposal: two kinds of entries in a Thread.**

| Entry | What it is | What happens to it |
|---|---|---|
| **Step** | A prompt-driven exchange with the agent: template, selectors, tools, output. | It can be saved into a Workflow. "Save as Workflow" collects the steps and the kinds of prompts used, so the Workflow grows out of real work. |
| **Talk** | Looser messages between humans, or with the agent, about the data model. | It is not turned into Workflow steps. It stays in the Thread, which can be searched and referenced later (Q-20). |

The Thread tree still holds both kinds of entry in order, so the full history is never lost.
Only the step entries go into a saved Workflow.

**Proposal: forks are how good prompts win.** Each fork is a variant of the Workflow
from its fork point on: other steps, prompts, compaction or skill servers. Sibling forks
from the same output can be compared side by side. Saving the better branch as a
Workflow makes it a new Workflow version, which links back to the Thread and fork it
came from.

### Mass extraction

Mass extraction runs differently from modelling (answer to Q-12):

1. **Vet on a few runs.** The team runs the extraction Workflow on a few documents
   and checks the results.
2. **One call to an orchestrator.** The user then makes a single call to an agent
   orchestrator, which sets up the whole run. The user decides; the agents organise
   themselves.
3. **Cheap by design.** The orchestrator picks the right model for each job, and
   compacts and condenses context wherever it can.

Both modelling and extraction can run locally, through the user's connector. Running
with the user's own API keys also works.

The Workflow that comes out of this is a result in its own right, as much as the
data model ("the overall workflow building is as much a result as the datamodelling
itself").

**Proposal:** the orchestrator is not a new part. It is itself a Workflow whose step
has tools to plan the run, pick models per job, and start, watch and retry child
Threads, one per document or batch. So it reuses the step, the Thread tree and the
step queue. Each document's result stays inspectable and can be rerun, and the
orchestrator Workflow can be versioned and improved like any other.

## 4. The parts

**Proposal**, made less fragmented on Johannes's guidance ("less fragmented overall
components are probably better"). There are three programs and four modules inside the
server. Each module owns its data; the others use its functions, never its tables.

```mermaid
flowchart LR
  subgraph PC[Researcher's PC]
    CON[Connector<br/>agents, subscriptions, API keys, local workspace]
  end
  subgraph Server[DMW server, one backend, no GPU]
    API[Web API and MCP endpoint]
    ACC[A Accounts and projects]
    CNT[B Project content<br/>versions and reviews]
    THR[C Threads<br/>runner and step queue]
    DAT[D Knowledge data<br/>checks, export, sync]
  end
  UI[Web app]
  CHK[Check engine<br/>stand-in, later NRESE]
  EXT[ResearchSpace · QLever · NRESE · FactGrid]
  UI --> API
  CON <-->|steps out, results back| THR
  CON -->|tool calls| API
  API --> ACC & CNT & THR & DAT
  CNT & DAT --> CHK
  DAT <--> EXT
```

**Three programs:**

| Program | What it is |
|---|---|
| **DMW server** | One backend with the four modules below. It serves the web API and the MCP endpoint. Both are just two doors into the same functions, not separate parts. |
| **Web app** | Workflows, Threads, Corpus and Ontology views, with a Thread overview like T3 Code's. |
| **Connector** | Barebones T3 Code on the user's PC. It connects outward to the server and runs each step through the agent the user is logged into (Claude Code, Codex and others via the Agent Client Protocol), or directly with the user's API keys. The route is chosen per Thread or step (Q-6). All provider traffic leaves from the PC. Keys stay on the PC; optionally the user keeps them in an account keychain, stored encrypted on the server (Q-17). The user configures what the agent may do there, including local workspaces (Q-24). |

**Four modules inside the server:**

| # | Module | What it does | Main data |
|---|---|---|---|
| A | **Accounts and projects** | Own accounts (email and password, invitations), so DMW runs locally. Optional shared login (OIDC) with sibling apps, and scoped OAuth tokens for app-to-app transfer (Q-9). Members, roles and curators. | users, projects, members |
| B | **Project content** | Everything a project versions, and its reviews: corpus documents, ontology modules and SHACL shapes, competency questions, Workflow and step definitions, prompts, label lists, few-shot examples. Built-in Git-like versioning: proposal branches, triple-level diffs, merge, send back, scrap. Issues and comments on any item ([ADR-0003](adr/0003-built-in-versioning-and-collaboration.md)). Sends TBox and competency-question checks to the check engine. | project Git repository; documents; reviews, issues, comments |
| C | **Threads** | Shared Threads with a host, live or saved, forks and hand-offs. The numbered log that prevents desyncs. The runner, which walks a Workflow's steps, and the step queue, which hands each step to the host's connector. Search over all Threads. "Save as Workflow" from a Thread's steps. | threads, entries, runs, usage, search index |
| D | **Knowledge data** | Extracted data with provenance back to its document and Thread entry. Data checks (SHACL, competency questions) through the check engine. Export to and sync back from ResearchSpace with QLever, NRESE and FactGrid. | extracted graphs, check reports, exports, sync state |

Compared with the earlier draft, the LLM gateway became the step queue inside Threads,
because it only routes steps to connectors. Corpus, Ontology and the versioning and
collaboration layer became one content module, because they share one versioning and
review mechanism. The MCP server became a second door into the same backend.

(Intent §3, ¶4; answers to Q-6, Q-8, Q-9, Q-17, Q-19, Q-24.)

## 5. Where data lives

**Proposal**, to be decided under [Q-3](open-questions.md#q-3--persistence) and
[Q-8](open-questions.md#q-8--source-of-truth-for-the-data-model):

- **One Git repository per project, on DMW's own disk**, for every versioned item:
  ontology modules, SHACL shapes, Workflow and step definitions, prompts, label lists
  and few-shot examples. No Git host is needed to run locally. Optionally the
  repository is mirrored to a Git host: Forgejo/Gitea on the same server, GitLab or
  GitHub ([ADR-0003](adr/0003-built-in-versioning-and-collaboration.md)).
- **MongoDB** for app records: users, projects, corpus documents, Thread trees,
  comments, review records and the call log (intent ¶4).
- **Extracted data** as RDF, one named graph per document run, with provenance.
  It is pushed to QLever/ResearchSpace or NRESE for querying.

**One versioning and review mechanism for every kind of item, built on that Git
repository** (decided, [ADR-0003](adr/0003-built-in-versioning-and-collaboration.md)). Steps, Workflows, ontology modules, example sets and label lists
all work the same way. A new version starts as a proposal branch. A curator merges it,
sends it back or scraps it, and merged versions never change again. DMW keeps the review
record and is the only place reviews happen. Changes pushed to a mirror from outside
come back as a proposal branch.

New versions that come up together, such as an ontology change with its label list and
examples, are reviewed together as one change set (answer to Q-22).

Versioning rule for everything: nothing is overwritten. A change makes a new version,
and a Thread node records the exact versions it used. That is what makes "fork here
and rerun with newer data" possible (intent ¶2).

## 6. The small core

Intent ¶5 asks for the haiu process (about 53,000 lines today) to shrink to "a simple
python script or two or three". **Proposal:** the core is three small pieces:

1. **`step`**: fill the template using the selectors, hand it to the connector
   with the allowed MCP tools, and store the answer as a Thread node with the versions
   it used.
2. **`workflow`**: walk the steps of a Workflow, pause where a human answers, and fork
   or rerun from a node.
3. **`mcp_server`**: tools over corpus, ontology and data.

The old NER + OPA pipeline then becomes a Workflow definition, not code. This is an
illustration only, not a format decision:

```yaml
workflow: annotate-and-model
version: 3
steps:
  - id: annotate                    # was NER
    prompt: prompts/annotate.md     # uses {document} and {tags}
    selectors:
      tags: ontology.classes(module="core")
    tools: [corpus.read, ontology.search]
  - id: feedback
    human: true                     # researcher comments or edits
  - id: propose                     # was OPA
    prompt: prompts/propose-classes.md
    inputs: [annotate, feedback]
    tools: [ontology.search, ontology.check_shacl]
```

## 7. The app

Four entry points: Workflows, Threads, Corpus and Ontology. The Thread overview is
modelled on T3 Code: many Threads side by side, their status at a glance, and
multitasking. Search everywhere. Mockups come after this overview is agreed, using
the frontend design skill (intent ¶3).

## 8. Questions for Johannes

New questions are in [open-questions.md](open-questions.md), Q-12 to Q-25:

- **Q-12** Where mass-extraction calls run: answered, see §3.
- **Q-13** Collaboration: answered, see "Shared Threads" in §3.
- **Q-14** Forking: answered, see §2 (Thread).
- **Q-15** Curating: answered, see §2 (Discussion and curation).
- **Q-16** Which parts belong in the first build?
- **Q-17** API keys: answered, on the PC, optionally in an encrypted account keychain.
- **Q-18** What do the vetting runs have to show before the orchestrated run?
- **Q-19** Shared Threads: answered, then revised 29 Oct (J-04): [FR-THREAD-4, 6 and 7](requirements.md#65-threads-thread).
- **Q-20** Memories: revised 21 October; kept memories complement searchable history.
  Workflow creation and editing follow ADR-0031.
- **Q-21** What a review covers: answered, see §2 (Versioned item).
- **Q-22** Linked changes: answered, see §5.
- **Q-23** Competency questions: decided, they live in DMW.
- **Q-24** Agent permissions on the PC: answered, configurable by the user.
- **Q-25** Model fitness: answered, first sort by raw capabilities.
- **Q-26** Hand-off: answered, pass the host role or offer a fork.
