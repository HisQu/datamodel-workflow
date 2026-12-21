# Open questions

Decisions waiting for Johannes. Agents add proposals here instead of changing the design.
When decided: record the answer, link the ADR or requirement it became, set `decided`.

Format: context · options · input (evidence from v1 or practice) · status.

---

### Q-1 · Language split: what runs in Python, what in Rust?

- **Context:** orchestration likely stays in Python; data- and artifact-heavy code should
  move to a faster language where it pays off.
- **Candidates from v1:** RDF parsing and canonical hashing, snapshot closure building,
  SHACL/SPARQL/reasoning checks, text references and offset conversion, corpus
  import and segmentation, example retrieval and vector search.
- **Input:** decide the boundary per component, not up front. Write every cross-component
  contract as a language-neutral schema first (JSON Schema or protobuf), so the
  implementation language can change without touching callers. Pure, CPU-heavy functions
  suit in-process bindings (PyO3/maturin). Stateful engines such as a triplestore
  suit a separate service behind a capability contract. v1 already did this for the
  store with `dmw-store-check/1`, implemented by NRESE/OWL-RS.
- **Status:** decided by ADR-0004 (Python server, Rust through PyO3 where measured hot).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-2 · Frontend framework and how agnostic to be

- **Context:** a possible full frontend redesign that keeps v1's elements, design and
  themes in spirit, on a long-term framework, using as few framework-specific features
  as possible.
- **v1:** React 19 on Create React App (`react-scripts`, deprecated), Tailwind 3,
  TanStack Query, `@xyflow/react`, i18next. About 46.7k lines in `frontend/src`.
- **Input:** keep domain state, API access and view-models in plain TypeScript modules
  with no framework imports, and let the framework touch only rendering. Generate the API
  client from the backend schema. The node-graph library constrains the choice: xyflow
  ships React Flow and Svelte Flow. Design tokens (themes) as CSS custom properties work
  with any framework.
- **Status:** decided by Q-28 (the existing React frontend, restructured).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-3 · Persistence

- **Context:** v1 stores everything in MongoDB (through MongoDBAPI), with Git for
  ontology sources and content-addressed blobs for snapshots.
- **Options:** keep MongoDB; PostgreSQL (relational + JSONB, transactions, mature
  migrations); SQLite for single-node installs. Possibly an append-only event log for
  threads and provenance, plus a content-addressed blob store for artifacts.
- **Input:** v1 needed compare-and-set revisions, append-only histories, operation
  replay and a replica-set check to get transactions out of MongoDB. Those needs suggest
  evaluating a transactional relational store.
- **Status:** decided by ADR-0003 and ADR-0004 (Git for versioned content, MongoDB for app records).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-4 · Triplestore and reasoning boundary

- **Context:** v1 decided DMW owns frozen inputs, comparisons and decisions, while an
  external store owns SHACL, query and reasoning execution, behind a capability-based
  contract tested with mocks.
- **Open:** keep this boundary? Which store(s) for production: Fuseki, QLever, OWL-RS/NRESE?
  Is ResearchSpace integration a requirement?
- **Since then:** checks inside DMW are SHACL on TBox changes
  ([intent ¶4](sources/johannes-intent-2026-10-19.md)) and competency questions run
  as SPARQL against the data model built
  ([answer to Q-23](sources/johannes-intent-2026-10-19.md#answer-to-q-23-competency-questions-inside-dmw-same-day-verbatim)).
  The targets for finished data are ResearchSpace with QLever, and NRESE (intent §5).
- **Input (Claude):**
  - A competency question asks about instances, so its SPARQL needs data: the
    model's few-shot examples or extracted data for a model version. On the ontology
    alone, DMW can only check that the classes and properties the query uses exist.
  - NRESE (`Documents/OWL-RS`) already does SPARQL 1.1, SHACL Core and SHACL-SPARQL, and
    OWL reasoning. Its README calls it a hobby project; its development branch has
    open performance and resource work (`docs/STATUS.md`).
  - pySHACL plus rdflib or Oxigraph are small, embeddable and mature. They are slower
    and have less reasoning.
  - DMW only needs a narrow check contract: "run these shapes and these queries on
    this model version plus this data, return a report". v1 already had one
    (`dmw-store-check/1`, see Q-1).
- **Options:** (a) NRESE as the check engine from the start; (b) an embedded
  pySHACL/Oxigraph engine first, NRESE plugged in later behind the same contract;
  (c) both behind the contract, chosen per installation.
- **Johannes (2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#reply-on-q-4-check-engine-same-day-verbatim)):**
  leans towards (b) moving into (c) too, but wants an engine that also reasons:
  "Konclude on its branch + Oxigraph or something", or "just HermiT or Openllet".
- **Input (Claude), checked on GitHub 2026-10-19:**
  - *Two kinds of reasoning are needed.* TBox reasoning after an ontology change
    (is it consistent, which classes are unsatisfiable, the inferred hierarchy) needs
    an OWL 2 DL reasoner. Data checks (SHACL, competency-question SPARQL) need data
    with inferences added, for which OWL 2 RL rules are usually enough.
  - *ROBOT* (`ontodev/robot`, BSD-3, release 1.9.11 on 2026-10-01) is one Java tool
    that bundles HermiT and ELK. It also converts formats, runs SPARQL and writes
    quality reports, and it is what ODK uses. HermiT is maintained in the `owlcs` fork
    (pushed 2026-10).
  - *Konclude* (`konclude/Konclude`, C++) is much faster on large ontologies. Its
    last release is v0.7.0 from 2021, but a fix for a classification deadlock was
    merged on 2026-10-18.
  - *Openllet* (`Galigator/openllet`): last release 2.6.5 in 2019. Not recommended.
  - *Oxigraph* (pushed 2026-10-18) is a fast embeddable SPARQL store with no reasoning
    and no SHACL. *pySHACL* can add RDFS or OWL 2 RL inferences before validating
    (via the `owlrl` package).
- **Proposal:**
  - TBox reasoning: ROBOT with HermiT (ELK for large, simple ontologies). Konclude can
    be added behind the same contract when speed matters.
  - Data checks: Oxigraph (or rdflib) plus pySHACL with OWL 2 RL inference, for SHACL
    shapes and competency-question SPARQL.
  - NRESE later replaces both behind the same check contract on servers.
  - Cost: a Java runtime in the deployment, for ROBOT.
- **Johannes (2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#on-konclude-and-nrese-q-4-same-day-verbatim)):**
  he is in contact with Konclude's author, Andreas Steigmüller. NRESE is already on par
  in many areas, so using it is "only a matter of time".
- **Evidence (NRESE `docs/STATUS.md`):** OWL 2 DL coverage of 410 right and 0 wrong on the
  W3C suite (7 October); consistency on commit, classification and realisation in the
  store. Its reference runner (`benches/reasoning/dl`) runs HermiT, ELK, Openllet and
  KoncludeCLI, and records 30 wrong answers from Konclude 0.7. Performance gates are
  still open.
- **Revised proposal:** NRESE is the target engine for all checks: SHACL, competency
  questions and DL reasoning. DMW talks to it only through a narrow check contract.
  Until NRESE is ready to deploy, a stand-in implements the same contract: ROBOT with
  HermiT for the TBox, and pySHACL with OWL 2 RL plus Oxigraph for data. Konclude is
  not needed in DMW.
- **Johannes (2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#constraint-on-q-4-no-java-low-memory-same-day-verbatim)):**
  no Java if possible; anything that uses a lot of memory is ruled out. That is why
  the team leaned towards QLever.
- **Input (Claude), checked on GitHub 2026-10-19:** native, light options with no JVM:
  - `reasonable` (Rust, BSD-3, Python bindings, pushed 2026-10-05): OWL 2 RL rules
    on RDF, for adding inferences before data checks.
  - `whelk-rs` (Rust, MIT, pushed 2026-06): OWL EL classification.
  - `horned-owl` (Rust, LGPL-3.0, pushed 2026-10-11): reads and writes OWL.
  - Oxigraph (Rust) for SPARQL; pySHACL for SHACL.
  - Konclude (C++, native binary) for full OWL 2 DL, as an optional process.
  - QLever (C++, Apache-2.0, pushed 2026-10-18): fast SPARQL on large data, but no
    reasoning and no SHACL. It suits the published output, not the checks.
- **Revised proposal (no Java):**
  - Data checks: pySHACL plus `reasonable` for OWL 2 RL inferences, on an
    Oxigraph or rdflib graph. Competency questions run as SPARQL on the same graph.
  - TBox reasoning: NRESE as soon as it can be deployed. Until then, OWL 2 RL
    consistency checks through `reasonable`, plus Konclude as an optional native
    binary for full DL classification.
  - Query and export target: QLever behind ResearchSpace, and NRESE (intent §5).
  - Everything sits behind the one check contract, so NRESE replaces the stand-ins
    without changing DMW.
- **Status:** decided for now, 2026-10-19 ("for now we can probably live with your proposed
  solution yes"): the no-Java proposal above. Data checks use pySHACL with `reasonable`
  on Oxigraph or rdflib. TBox reasoning uses NRESE once it can be deployed, with
  `reasonable` and optional Konclude until then. QLever and NRESE are the query and
  export targets. Everything sits behind one check contract. NRESE's path to replacing
  ROBOT was given to Johannes as a checkpoint list in chat on 2026-10-19.

### Q-5 · Deployment model

- **Context:** "easy deployment", production-ready, work-agnostic.
- **Options:** single-host container stack (Compose) as the reference install; optional
  Kubernetes/Helm later; desktop/local mode for developers. One installation per
  organisation (v1 non-goal: several customers on one installation).
- **Status:** open
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-6 · Model provider layer

- **Context:** v1 depends on GTA for all provider communication and adds DMW Connect (a
  paired local runner for subscription logins).
- **Open:** keep GTA as an external dependency with a contract? Is the local runner in
  v2's first release? Which providers must work on day one (KISSKI, OpenAI, Gemini,
  Anthropic)?
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-6-what-the-connector-runs-same-day-verbatim)):**
  the connector and Thread handling should work like T3 Code, but barebones: no
  extras such as context hand-off between providers. API keys come on top as a second
  route, and the route is a choice.
- **Evidence (T3 Code, `pingdotgg/t3code`, MIT, TypeScript, checked 2026-10-19):**
  a local server starts the agent CLIs the user is already logged into (Claude Code,
  Codex, Cursor, OpenCode and others) and gives each Thread an MCP connection back
  to the app. Its orchestration adds provider switching, context hand-off, subagent
  graphs, checkpoints and rollback (`docs/orchestration-v2/`). Several providers are
  driven through the Agent Client Protocol (ACP, `agentclientprotocol`, Apache-2.0,
  with a Python SDK). Claude Code (`zed-industries/claude-agent-acp`) and Codex
  (`zed-industries/codex-acp`) have ACP adapters.
- **Proposal (barebones):**
  - *Connector*: a small program on the user's PC. It connects outward to the DMW
    server, reports which agents and models are available, and runs each step it
    receives through ACP. The agent gets DMW's MCP server, scoped to that one Thread,
    and the connector streams the session back.
  - *API-key route*: the connector calls the provider directly with the user's key.
    All provider traffic leaves from the user's PC (see Q-17). Most providers (OpenAI, Gemini, Anthropic, KISSKI, Ollama) accept
    the OpenAI-compatible chat format, so one thin client covers them.
  - *Route choice*: per Thread or per step, the user picks "my agent subscription
    through my connector" or "API key X". The gateway only routes; the Thread records
    which route, model and usage each step had.
  - *Thread store*: a Thread, its entries in order (author, message, tool call,
    result, versions used), and its runs. A fork is a new Thread pointing at its
    parent and fork point. Continuing a fork starts a fresh agent session with the
    entries up to the fork point as context, which works for any provider. There is
    no provider-native fork and no hand-off machinery.
- **Status:** answered for the connector, the local runner and the routes.
- **Correction (2026-10-20):** the recorded answer never covered the first question, "keep
  GTA as an external dependency with a contract?". GTA was not mentioned, and the API-key
  route was then built as TypeScript clients in the connector without that trade-off being
  put to Johannes. Settled by ADR-0020 on his delegation
  ([verbatim](sources/johannes-intent-2026-10-20.md#on-reusing-working-components-probing-and-adr-0017-same-day-verbatim)):
  GTA is DMW's single LLM-API component, a pinned separate repository run by the
  connector as a local sidecar for API-key routes and imported by DMW's Python tools
  ([carry-over CO-2](carry-over/carry-over-matrix.md); NFR-17, draft).

### Q-7 · Workflow execution engine

- **Context:** v1 built its own queue, worker, checkpoints and resume on MongoDB.
- **Options:** keep a minimal own runner (one recipe, one loop); use a durable-execution
  engine (e.g. Temporal); a task queue (e.g. Celery or Dramatiq) with own checkpoints.
- **Input:** requirements drive this: human pauses that last days, no repeated paid
  calls after a crash, and resume from the last completed step.
- **Status:** decided by ADR-0004 and ADR-0007 (a small runner over the Thread log; connectors do the work).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-8 · Source of truth for the data model

- **Context:** v1 reads and publishes ontology modules through a GitHub App on the
  Ontology-Development repository.
- **Open:** stay Git-hosted (GitHub only, or any Git)? How do ODK/ROBOT checks fit in?
- **Johannes (2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#reply-to-q-8-source-of-truth-for-the-datamodel-same-day-verbatim)):**
  GitHub should not be the only place to push to. Perhaps an own Git instance on the
  server; since DMW must run fully locally, a Git host option might as well be included.
  He asked whether that is too much.
- **Input (Claude):** separate Git *storage* from a Git *host*.
  - Git itself needs no server: a repository is a folder. DMW can keep one Git
    repository per project on its own disk and run fully locally with nothing extra.
  - Versioned items are text: ontology modules, SHACL shapes, Workflow and step
    definitions, prompts, label lists, few-shot examples. All of them fit in that
    repository, so Git *is* the one versioning mechanism: a proposal is a branch, a
    merge is a merge commit, and a change set (Q-22) is one branch touching several files.
  - Review state (who reviewed, sent back, scrapped) lives in DMW, pointing at commits.
    DMW's review is the only review, so there are not two pull-request systems.
  - A Git host is then optional: DMW can mirror the repository to Forgejo/Gitea on the
    same server, GitLab or GitHub. Forgejo is one small container, so offering it in
    the deployment is cheap. Changes pushed there from outside come back into DMW as
    a proposal branch for review.
  - Not in Git: Threads, users, comments, the call log (MongoDB) and extracted data
    (RDF stores), because they are large or change constantly.
- **Johannes, follow-up (2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#follow-up-on-q-8-built-in-source-control-same-day-verbatim)):**
  he wants Git-like source control built in, together with the collaboration features
  (comments, issues). He asks whether there is an easy, free option, or whether DMW
  should implement it, since the Git features needed are limited and DMW has its own UI.
- **Input (Claude) on build or embed:**
  - *Embed Forgejo or Gitea* (free; Gitea is MIT, Forgejo GPLv3+). Its API gives
    branches, pull requests, reviews, issues and comments. But comments and issues
    there attach to repositories, files and lines. They cannot point at a Thread
    entry, an ontology class, a corpus document or a few-shot example. It also brings
    a second user and permission system to keep in sync with DMW's, and a second UI
    that DMW would hide.
  - *Build a thin layer* on a Git library (pygit2 or dulwich) for commit, branch,
    diff, merge, log and tag, plus three MongoDB collections: issues, comments and
    reviews. Each comment or issue points at any DMW item, including a commit or
    branch. Permissions come from DMW's own projects and curators.
  - The one hard part is the same either way: diffs and merges of Turtle should
    compare triples, not text lines, so reviewers see "class X gained property Y".
    A Git host would not do that for us.
  - **Recommendation: build the thin layer.** Keep the optional mirror push to any
    Git host for FAIR publication and ODK checks.
- **Status:** decided 2026-10-19 ("So yes we take it"): build the thin layer.
  See [ADR-0003](adr/0003-built-in-versioning-and-collaboration.md).

### Q-9 · Authentication and authorisation

- **Context:** v1 has its own JWT login, email via Resend, and project roles (reader,
  researcher, reviewer, curator, admin) with task permissions.
- **Options:** keep own auth; OIDC (institutional login, shared with ResearchSpace).
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-9-login-same-day-verbatim)):**
  DMW needs its own accounts (email and password, invitations), so it works offline and
  locally. Because integrations such as the CQ Manager are an integral part of the
  design, DMW also needs the option of OAuth shared between apps. The apps can then
  live under one roof, share one login, and transfer data directly with each other.
- **Proposal (Claude):**
  - DMW always has its own accounts. That is all a local install needs.
  - DMW also speaks OpenID Connect (OIDC, the login layer on top of OAuth 2). On a
    server, the operator can switch on one shared identity provider that DMW, the CQ
    Manager, ResearchSpace and later apps all trust. Free options include Keycloak
    (complete but heavy), Authentik, and Zitadel.
  - App-to-app data transfer uses OAuth tokens with narrow scopes, for example
    "read questions of project X". DMW never forwards a user's password or its own
    session token to another app.
  - Permissions (curators, who may write in a Thread) stay in DMW regardless of how
    someone logged in.
  - Whether ResearchSpace's deployed version supports OIDC must be checked before
    relying on it.
- **Still open:** which identity provider, chosen when the first integration is built.
- **Status:** answered; login approach as above, provider choice deferred.

### Q-10 · Migration from v1

- **Open:** must v2 import v1 data (corpus in `RG_raw`, annotations, threads, results)? Or
  is v2 a fresh start with only the corpus re-imported?
- **Status:** open
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-11 · Repository layout for a polyglot codebase

- **Context:** Python, Rust and TypeScript in one product.
- **Options:** one monorepo with per-language workspaces (uv workspace, Cargo workspace,
  npm/pnpm workspace) and a shared `contracts/` folder for schemas; or separate repos
  per component.
- **Status:** decided by ADR-0006 (one v2 repository with server, connector, frontend).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-12 · Where mass-extraction LLM calls run

- **Context:** keys and subscriptions stay on people's PCs, behind a local connector
  ([intent §3](sources/johannes-intent-2026-10-19.md)). Mass extraction over a whole
  corpus can take hours.
- **Options:** (a) extraction runs only through connected PCs, so a PC has to stay
  online while it runs; (b) a project may also store API keys on the server for
  unattended runs; (c) both, chosen per run.
- **Input:** v1 had both kinds: personal or instance keys, plus a local runner
  ("Connect", see the [glossary](glossary.md)). Subscription logins (chat plans) are
  usually meant for interactive use, so pay-per-use API keys are the safer basis for
  corpus-scale runs.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-12-where-mass-extraction-llm-calls-run-same-day-verbatim)):**
  modelling and extraction can both run locally. Extraction is first vetted on a few
  runs. Then the user makes a single call to an agent orchestrator, which sets up the
  whole run, picks the right model for each job and condenses context to keep cost
  down. Running with the user's own API keys also works, which needs a safe per-user
  key store (Q-17). The Workflow built this way is as much a result as the data model.
- **Status:** answered; goes into the requirements once the overview is agreed.

### Q-13 · What the "Agents on social media channels" comparison means

- **Context:** intent ¶3 compares collaboration to "the Agents on the social media
  channels at Anthropic": hand off, share and collaborate on Workflows, and curate
  outputs.
- **Open:** which parts of that matter? For example: others can watch a Thread live;
  others can continue someone's Thread; a Thread can be handed to a colleague; a feed
  of team activity. Who may write into another person's Thread, and who may only comment?
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-13-collaboration-and-the-agent-comparison-same-day-verbatim)):**
  it means an agent that sits in a Slack-like chat and listens to the humans. Beyond
  comments, DMW needs Thread hand-off, several users writing in the same shared Thread,
  and Workflows that support several users talking with agents in such a Thread
  continuously. The main purpose is still to model the Workflow and save it based on
  the kinds of prompts used. Looser human talk about the data model need not become
  Workflow steps; it may be kept as memories to refer back to.
- **Still open:** who may write in or take over someone else's Thread (permissions) is
  part of Q-9.
- **Status:** answered; see [overview §3](overview.md#shared-threads).

### Q-14 · What reruns when a Thread is forked

- **Context:** a Thread can be forked at any output and repeated with new versions of
  the data from that point on (intent ¶2).
- **Options:** (a) the fork starts at that point and the user steps it forward;
  (b) the fork reruns the rest of the Workflow automatically, pausing at human steps;
  (c) the user chooses each time.
- **Input:** v1 lesson: resume and rerun must never repeat paid calls silently
  (V1-K5 in [v1-retrospective.md](carry-over/v1-retrospective.md)).
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-14-what-reruns-when-a-thread-is-forked-same-day-verbatim)):**
  closest to (a), with more freedom. A fork works like a thread fork in ChatGPT: the instantiated Workflow
  continues from the chosen output, but with other process nodes. So the rest gets
  other inputs and versions: a newer data model, another description of which
  annotation labels matter, a better compaction method, other skill servers. Nothing
  reruns automatically.
- **Status:** answered; see [overview §2](overview.md#2-nine-ideas).

### Q-15 · What curating an output does

- **Context:** outputs must be curatable at any point, and "good prompts win and get
  saved and improved" (intent ¶2, ¶3).
- **Open:** does curating mark an output good or bad, accept it into the extracted
  data, make it a prompt example, promote its prompt into a new Workflow version, or
  some of these? Who may curate?
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-15-what-curating-an-output-does-same-day-verbatim)):**
  curating works like a reviewer on a Git pull request. The reviewer can merge it
  (for example into the extracted data), send it back to be done again with feedback
  when it isn't ready, or scrap it as redundant, obsolete or outdated.
- **Still open:** who may curate is part of Q-9; what exactly is reviewed as one unit
  is Q-21.
- **Status:** answered; see [overview §2](overview.md#2-nine-ideas).

### Q-16 · First build scope

- **Context:** the [overview](overview.md) names six backend parts, an MCP server and
  a PC connector.
- **Proposal:** first build is one Workflow (annotate, feedback, propose) on a small
  fictional corpus, two users, the connector, Thread forking, and an ontology change
  checked with SHACL. Export and sync come next.
- **Since then:** Johannes wants an MVP soon. Proposed scope in
  [requirements §11](requirements.md#11-mvp-target), build order in
  [architecture §9](architecture.md#9-mvp-build-order).
- **Status:** decided: the MVP scope in requirements §11, built as milestones M0 to M6.

### Q-17 · Safe storage of per-user API keys

- **Context:** users can run with their own API keys, which needs "some safe space to
  store those per user without any leakage"
  ([answer to Q-12](sources/johannes-intent-2026-10-19.md#answer-to-q-12-where-mass-extraction-llm-calls-run-same-day-verbatim)).
- **Options:** (a) keys never reach the server: they stay in the connector on the
  user's PC, in the operating system's keychain; (b) an encrypted per-user store on
  the server, for runs that must continue while the PC is off; (c) both, with (a) as
  the default.
- **Input:** for (b), established practice is:
  - encrypt each key with a master key held outside the database (environment
    secret or a key-management service);
  - decrypt only inside the gateway, at the moment of the call;
  - the browser can set or replace a key, but can never read it back;
  - keys are kept out of logs, Thread history, exports, backups in clear text and
    LLM context.
  v1 already separated personal keys, instance keys and the local runner
  ([glossary](glossary.md): "Connection", "Connect"). Recommendation: (c).
- **Since then (Johannes, 2026-10-19, [verbatim](sources/johannes-intent-2026-10-19.md#on-provider-traffic-and-q-24-agent-permissions-on-the-pc-same-day-verbatim)):** the connector and everything else
  must run from the user's PC, so that the user's own IP connects to the providers.
  The server never calls a provider. Read with this, keys belong on the PC (option
  (a)). The server store (b) would only serve server-side calls, which are ruled out.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-17-storing-api-keys-same-day-verbatim)):**
  keys are kept locally. Optionally, a user can store them in a keychain on their
  account, encrypted on the server. (His earlier "less fragmented overall components
  are probably better" was general guidance, applied to the parts in the overview.)
- **Input (Claude):** a key that must be used again cannot be hashed, because hashing
  cannot be reversed. It has to be encrypted. Since the server never calls a provider,
  it never needs to read a key. So the account keychain can be end-to-end encrypted,
  as in a password manager:
  - the connector encrypts keys with a secret only the user has, such as a passphrase
    or a recovery key;
  - the server stores only the encrypted blob;
  - another of the user's PCs decrypts it after the user enters that secret;
  - a server breach then exposes no usable keys. The price is that a forgotten
    passphrase means re-entering the keys.
- **Johannes (2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#on-key-storage-and-the-level-of-detail-same-day-verbatim)):**
  "it should be state of the art".
- **Status:** answered: local by default, optional account keychain, state-of-the-art
  end-to-end encryption. The exact scheme belongs in the component specification.

### Q-18 · Vetting before an orchestrated extraction run

- **Context:** extraction runs are "first vetted on a few runs", then handed to an
  agent orchestrator with a single call
  ([answer to Q-12](sources/johannes-intent-2026-10-19.md#answer-to-q-12-where-mass-extraction-llm-calls-run-same-day-verbatim)).
- **Open:** what must the few runs show before the big run starts? Who signs off: the
  user who starts it, or someone else in the team? Should the orchestrator stop by
  itself on a cost ceiling, or when error or SHACL-violation rates are too high?
- **Proposal:** the orchestrator is a Workflow, not a separate part (see
  [overview §3](overview.md#mass-extraction)). The user sets a budget and stop
  conditions in the single call; the orchestrator shows its plan and the expected
  cost before it starts.
- **Status:** open
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-19 · When the agent answers in a shared Thread

- **Context:** several users write in one Thread and the agent "listens to the humans"
  ([answer to Q-13](sources/johannes-intent-2026-10-19.md#answer-to-q-13-collaboration-and-the-agent-comparison-same-day-verbatim)).
- **Options:** (a) the agent answers every message; (b) the agent answers only when
  addressed (for example `@agent`) or when a Workflow step is due; (c) a per-Thread
  setting.
- **Input:** chat agents in Slack usually answer only when mentioned, so humans can talk
  to each other without paying for or waiting on a model call. If two people write
  while the agent is working, the usual pattern is to queue the new messages and give
  them to the agent together on its next turn.
- **Proposal:** (b) as the default. New messages that arrive while the agent is working
  are queued, and every message shows its author.
- **Answer (Johannes, 2026-10-19, [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-19-who-runs-the-agent-in-a-shared-thread-same-day-verbatim)):** a
  shared Thread is shared by a host, and the host runs it. When the host is offline,
  the Thread is saved, and others can pick it up only from the server copy. That is a
  fork, not a live shared Thread. Routing must prevent data desyncs.
- **Answer on when the agent answers (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-19-when-the-agent-answers-same-day-verbatim)):**
  a setting per Thread, chosen by the host. The default is that the agent answers only
  when addressed or when a Workflow step is due. Messages that arrive while it works are
  queued and handed over on its next turn.
- **Status:** answered; see [overview §3](overview.md#shared-threads).
- **Revised 2026-10-29** (J-04, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`): every chat message is a
  request to the agent, people are reached through person steps (his F70 of 28 Oct), and a saved
  Thread continues in place after an accepted hand-off: [FR-THREAD-4, 6 and
  7](requirements.md#65-threads-thread). The answers above are kept as history.

### Q-20 · What becomes a memory

- **Context:** loose talk about the data model may be kept "as memories so we can
  reference those when something goes different directions"
  ([answer to Q-13](sources/johannes-intent-2026-10-19.md#answer-to-q-13-collaboration-and-the-agent-comparison-same-day-verbatim)).
- **Options:** (a) a user marks messages, or a passage, as a memory; (b) the agent
  proposes a short memory at the end of a talk and a user confirms it; (c) both.
- **Original questions (historical):** are memories visible to the whole project? Can they be edited or retired
  when the model moves on? Should a memory link to the Thread point and ontology
  version it was about?
- **Proposal:** (c). Each memory links to its Thread point and ontology version, is
  visible project-wide, and can be marked outdated but never silently deleted.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-20-what-becomes-a-memory-same-day-verbatim)):**
  none of these. Memory is simply the Thread history: past Threads that can be
  searched, found and referenced by other models or agents through skills, or by
  mentions. There is no separate memory item.
- **Status:** answered 2026-10-19; **revised 2026-10-21** ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): memories are kept as well, for what must be available verbatim from a Thread, complementing the Thread history (which stays the main memory). Memories have a catalogue visible to their owner, a cleanup process that retires memories not used for a long time, and users can clean them up themselves at any time. Design: [components/memory.md](components/memory.md), revised for accepted ADR-0031. Sharing memories in a library (F83) was proposed and withdrawn on 28 October: memories keep this design ([verbatim](sources/johannes-intent-2026-10-26.md#overnight-decisions-and-memories-back-to-their-existing-design-28-oct-night)).
- **Revised 2026-10-29** (J-01 (a), [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1420`): "Yes a": memories are personal only; what the whole project should know becomes a reviewed project item, a skill or an artifact. The requirement text is FR-THREAD-10's proposed row ([requirements §6.5](requirements.md#65-threads-thread)).

### Q-21 · What one review covers

- **Context:** curating works like reviewing a Git pull request: merge, send back, or
  scrap ([answer to Q-15](sources/johannes-intent-2026-10-19.md#answer-to-q-15-what-curating-an-output-does-same-day-verbatim)).
- **Options:** (a) one output at a time, such as one proposed ontology change or one
  document's extracted data; (b) a whole Thread branch, with all the changes it made
  since its fork point, like a pull request from a branch; (c) either, chosen by the
  person asking for review.
- **Input:** in Git, a pull request is a branch, and a review covers all its commits.
  If (b), the shared data model would work like a main branch, and a Thread branch would
  propose changes against the version it started from.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-21-what-one-review-covers-same-day-verbatim)):**
  a review is needed only when a change warrants a new version of something. Anything
  the operators or users put under versioning can warrant a review: a process, a
  Workflow, the ontology data model, the few-shot examples for a version, or an
  annotation label list. Different processes can have different curators.
- **Status:** answered; see [overview §2](overview.md#2-nine-ideas). Whether several
  linked version changes are reviewed together is Q-22.

### Q-22 · Reviewing linked version changes together

- **Context:** anything versioned can warrant a review, and changes are often linked: an
  ontology change can make the annotation label list and the few-shot examples for
  that version change too
  ([answer to Q-21](sources/johannes-intent-2026-10-19.md#answer-to-q-21-what-one-review-covers-same-day-verbatim)).
- **Options:** (a) each item's new version is reviewed on its own, by that item's
  curator; (b) linked new versions are proposed together as one change set and merged
  together or not at all; each curator still approves their own items.
- **Input:** (b) is how a Git pull request touching several files works. It prevents a
  new ontology version going live without the label list and examples that belong to it.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-22-reviewing-linked-version-changes-together-same-day-verbatim)):**
  if the changes appear together, they are reviewed together. So option (b) whenever
  linked new versions come up together; a change that comes up alone is reviewed alone.
- **Status:** answered; see [overview §5](overview.md#5-where-data-lives).


### Q-23 · Competency questions: inside DMW or in the CQ Manager

- **Context:** Johannes: "maybe we don't need the CQ Manager, as Competency Questions
  would be easier managed inside DMW? But who knows"
  ([answer to Q-9](sources/johannes-intent-2026-10-19.md#answer-to-q-9-login-same-day-verbatim)).
  DMW finds competency questions bottom-up while working with the data (intent §2).
- **Evidence:** CQ Manager (`HisQu/CQ-Manager-Backend` and `-Frontend`, last pushed
  2026-10-16) is a student project in Python (Litestar, SQLAlchemy) with its own login
  (email and password, JWT). It has these domains:
  - projects and groups, with manager, engineer and member roles;
  - questions, each with text, a comment, a reference, an example answer, a type, an
    optional SPARQL query and a catalogue index;
  - versions of each question;
  - comments, ratings, history, tags and topics;
  - consolidations: an engineer merges several questions into one result question;
  - terms (terminology), each with a definition, an optional concept IRI and annotated
    text passages.
- **Input:** with [ADR-0003](adr/0003-built-in-versioning-and-collaboration.md), DMW
  already gets versions, reviews, comments, issues, projects and roles. Most of the CQ
  Manager overlaps with that. Inside DMW, a competency question would be one more
  versioned item: text, an optional SPARQL query, an example answer and tags. The
  agent can propose questions in a Thread, and they go through the normal review.
  Consolidation becomes a merge, and terms are close to the annotation label list.
- **Options:** (a) manage competency questions inside DMW, and import existing ones
  from the CQ Manager once; (b) keep the CQ Manager as the place for questions and
  sync them both ways; (c) inside DMW, with a live link to the CQ Manager for teams
  who already use it.
- **Recommendation:** (a). DMW gains one item type and loses a whole integration. The
  shared login of Q-9 stays useful for ResearchSpace and later apps.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-23-competency-questions-inside-dmw-same-day-verbatim)):**
  (a). Besides the SHACL checks, competency questions will later need to be checked as
  SPARQL against the data model that was built.
- **Status:** decided 2026-10-19. Competency questions are a versioned item in DMW.
  Existing questions are imported from the CQ Manager once. No live integration.
  Which engine runs the checks is Q-4.

### Q-24 · What an agent may do on the user's PC

- **Context:** on the subscription route, the connector starts Claude Code, Codex or a
  similar agent on the user's own PC (Q-6). These agents can normally read and write
  files and run shell commands.
- **Options:** (a) DMW tools only: the agent runs in an empty folder, its file and shell
  tools are switched off, and only DMW's MCP server and approved skills are allowed;
  (b) the user may allow selected local folders or tools per Thread; (c) no limits.
- **Input:** a shared Thread means other people's messages steer an agent on your
  machine. (a) prevents that becoming access to your files. Thread content stays on
  the server either way.
- **Proposal:** (a) by default, (b) only by the PC owner's explicit choice.
- **Answer (Johannes, 2026-10-19, [verbatim](sources/johannes-intent-2026-10-19.md#on-provider-traffic-and-q-24-agent-permissions-on-the-pc-same-day-verbatim)):**
  configurable by the user. Configurability is a big plus: local workspaces let agents
  do things they otherwise can't, because they won't access data on the server. Users
  must still understand the models' limits, so which tasks each model can do must be
  fairly assessed (Q-25).
- **Status:** answered. DMW-only tools as the safe default stays a proposal.

### Q-25 · Assessing which models can do which tasks

- **Context:** "it must be fairly assessed which tasks can be done with which models",
  so users understand the models' limits ([verbatim](sources/johannes-intent-2026-10-19.md#on-provider-traffic-and-q-24-agent-permissions-on-the-pc-same-day-verbatim)).
  Extraction should also use "just the right model for each job" (answer to Q-12).
- **Options:**
  - (a) Curated labels: maintainers mark each step type with the models known to
    work, and the UI warns otherwise.
  - (b) Measured per project: reviewed (merged) outputs become test sets, and each
    model is scored on them for each step. The vetting runs of Q-18 produce exactly
    this evidence.
  - (c) Both: (a) as a start, replaced by (b) as reviewed data accumulates.
- **Input:** public benchmarks say little about a specific corpus and ontology. The
  team's own reviewed outputs are the fairest test. Each score should name the model,
  the step and Workflow versions, the test set and the date, because providers change
  their models.
- **Proposal:** (c). The step picker shows each model's score and cost for that step,
  and flags models with no evidence yet.
- **Answer (Johannes, 2026-10-19, [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-25-assessing-models-for-tasks-same-day-verbatim)):** both
  eventually, but first only sort by raw capabilities: no non-reasoning model for
  reasoning, no non-text model for text, and no model that cannot use MCP or skills
  for steps that use them.
- **Proposal for the first version:**
  - Each step declares the capabilities it needs, for example `reasoning`, `text`,
    `tools` (MCP), `skills`, `image input`, and a minimum context size.
  - Each model the connector reports has the same capability list. It comes from the
    provider or agent where they report it, otherwise from a capability file that
    DMW maintains, as T3 Code does with its model manifest.
  - The step picker offers only models that have every capability the step needs.
    A model with unknown capabilities is shown as unknown, not as suitable.
  - Scores from reviewed outputs (option (b)) come later.
- **Status:** answered; first version is capability filtering.

### Q-26 · Hand-off and the host role

- **Context:** hand-off is required (answer to Q-13). A shared Thread has one host who
  runs it; when the host is offline, others can only fork it (answer to Q-19).
- **Options:** (a) hand-off passes the host role to another participant while the
  Thread is live, and from then on their connector runs it, in the same Thread;
  (b) hand-off is just a fork that the old host offers to someone; (c) both.
- **Input:** with (a), the agent's next turn may run on another PC with other local
  files and other models. The Thread must record the host change, and steps that
  relied on the old host's local workspace may not be repeatable by the new host.
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-26-hand-off-and-the-host-role-same-day-verbatim)):**
  both possible, so option (c).
- **Status:** answered.
- **Revised 2026-10-29** (J-04, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`): the host role is also passed
  or asked for on a saved Thread, which then continues in place ([FR-THREAD-4 and
  6](requirements.md#65-threads-thread)). The answer above is kept as history.

### Q-27 · Measurable quality targets and sign-off

- **Context:** the [requirements draft](requirements.md) names the qualities Johannes
  asked for, but most have no measure yet: usability (NFR-1), FAIR details (NFR-2),
  cost (NFR-8), scale and speed (NFR-9), memory (NFR-10). The acceptance section has
  no scenarios or sign-off yet, and the exact core-ontology version for provenance
  (A-5) is unconfirmed.
- **Open:**
  - How would you judge "easy to use"? For example, a domain expert completes a set
    task alone in a test session.
  - Rough sizes: largest corpus, number of concurrent users, and the memory available
    on the server.
  - Which end-to-end scenarios must pass for v2, and who signs them off?
- **Status:** closed 2026-10-29 (J-03); remainders in Q-34, Q-141, Q-142 and A-5. Earlier scope and sign-off answers remain recorded below.
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)
- **Decided 2026-10-29** (J-03, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1422`–`:1423`): "are these realistic? If so sure -> don't want to artificially block the deployment by these though and for the first deployment looser targets are fine too". NFR-1, NFR-8, NFR-9, NFR-10 and C-2 carry measured, reported targets that never gate a deployment, with looser first-deployment values where a row says so ([requirements §7](requirements.md#7-quality-requirements)). Its remainders went to their own owners: v2's acceptance scenarios to Q-141, public resolution of IRIs (the FAIR details) to Q-34, and the provenance ontology's version to A-5, which points to the RG seed's pin; NFR-2's FAIR details to Q-142. **Closed.**

### Q-28 · How much of the existing frontend may change in the MVP

- **Context:** C-6 keeps the current frontend as it is until the backend is rebuilt, and
  FR-UI-1 reuses it with Threads and Workflows wired on top. The
  [UX review](ux-review.md) found 29 issues (9 high), including no stable routes per
  item, long LLM runs locked in modals with a batch scheduler running in the browser,
  raw error text, jargon, and broken competency-question editing.
- **Options:** (a) only removals of broken parts and wiring to the new backend;
  (b) also the structural fixes the new views need: routes per item, a data layer
  separated from the 1,073-line `App.tsx`, the error model, EN/DE fixes; (c) a full
  rework.
- **Proposal:** (b). The look stays (Tailwind, themes, shared components); only the
  structure under it changes where Threads, Workflows and reviews need it.
- **Further questions from the review (later):** keep all four themes; skip the landing
  page locally; Reviews as its own section; configurable display IDs such as RG's `3/57`;
  per-document model output in the Source view; a results table for vetting runs;
  project-specific names for system terms. See [UX review §7](ux-review.md).
- **Answer (Johannes, 2026-10-19,
  [verbatim](sources/johannes-intent-2026-10-19.md#answer-to-q-28-frontend-changes-in-the-mvp-and-code-organisation-same-day-verbatim)):**
  both (a) and (b). The existing frontend is carried into `v2/frontend`; broken parts are
  removed, it is wired to the new backend, and the structural fixes are made while the
  look stays. Files are kept under about 500 lines and folders organised, and code may be
  condensed where functionality is kept.
- **Status:** answered.

### Q-29 · Who counts as the curator of an item

- **Context:** FR-ACCESS-3: admins decide who reviews what, and two Workflows with
  different curators each accept reviews only from their own. The
  [accounts spec](components/accounts.md#concepts) stores a curator assignment as a
  project, a user, an item kind and optionally one item.
- **Options:**
  - (a) *Additive:* a kind-wide curator curates every item of that kind; an item curator
    curates only that item. Both may review an item that has both.
  - (b) *Most specific wins:* if an item has its own curators, only they review it;
    kind-wide curators cover only items without their own.
  - Separately: do project or account administrators curate everything implicitly, or
    only where assigned?
  - Separately: is "outputs of Workflow X" (for example annotations a Workflow
    produced) a scope of its own, or are those reviewed by the curators of their item
    kind?
- **Input:** (a) is simple to explain and to check; FR-ACCESS-3's criterion holds as long
  as no one is a kind-wide Workflow curator. (b) lets one person curate "everything
  else" without overruling item curators. v1 has project-wide reviewer and curator
  roles only (`legacy/dmw/datamodel-workflow/src/datamodel_workflow/auth.py`).
- **Proposal:** (a); administrators are not implicit curators (they can assign
  themselves); outputs are reviewed by the curators of their own item kind until a
  Workflow-specific scope is needed. This is what module A builds now. Changing the rule
  later touches only the pure permission function, but stored assignments would need
  review.
- **Status:** decided 2026-10-20: curator scopes add up; administrators are curators only when assigned. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))

### Q-30 · Corpus re-imports through review

- **Context:** Today a corpus import or re-import commits straight to `main` of the corpus repository ([content spec](components/content.md), open point P-1). Should a re-import of an existing corpus become a change set that goes through review, like other versioned items (FR-VERSION-3)?
- **Options:** (a) imports commit directly, as now; (b) the first import commits directly, re-imports become change sets; (c) every import is a change set.
- **Proposal:** (b): a first import has nothing to review against, but a changed corpus can affect annotations, examples and extracted data.
- **Status:** decided 2026-10-20: re-imports go through review, or can be done directly only by a curator. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))

### Q-31 · Pre-split input documents

- **Context:** v1 delivered documents already split into sections. The v2 import splits documents with declarative rules (content spec, P-2). Should pre-split input also be accepted?
- **Options:** (a) only rule-based splitting; (b) also accept input that already carries its segments.
- **Proposal:** (b), because some corpora arrive segmented and re-splitting them risks errors.
- **Status:** decided 2026-10-20 by v1 evidence: accept documents that arrive already split. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim)) Built in MVP 2 (build plan M2-B1): a segmentation with `"source": "input"` takes each document's own tree, checked against its text ([content D-6, D-7](components/content.md#d-7--import-input)).
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-31](carry-over/v1-decisions-for-open-questions.md#q-31)

### Q-32 · Safe split patterns

- **Context:** Segment boundary rules are regular expressions run with Python `re`, which has no timeout, so a badly written pattern could hang the server (content spec, P-3).
- **Options:** (a) limit patterns to a safe subset checked on save; (b) run them with a linear-time engine such as the `re2` family; (c) run them in a bounded worker with a timeout.
- **Proposal:** (b) if a maintained, lightweight binding is available; otherwise (a). Claude will settle this in a follow-up, as it is a safety fix, not a design choice.
- **Status:** decided 2026-10-19 as (b): patterns run on RE2 (`google-re2`), checked on save; a named group `start` replaces lookarounds ([content spec D-6](components/content.md#d-6--segmentation-is-declarative-versioned-configuration)).

### Q-33 · Segment count rules

- **Context:** Should a segmentation configuration be able to require counts, such as "exactly one head per entry", and flag documents that break them (content spec, P-4)?
- **Options:** (a) no counts; (b) optional min/max counts per segment type, reported as import findings.
- **Proposal:** (b): it catches source errors early without blocking the import.
- **Status:** decided 2026-10-20 by v1 evidence: optional count rules per segment type, reported at import. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-33](carry-over/v1-decisions-for-open-questions.md#q-33)

### Q-34 · IRI form of references

- **Context:** Every version needs a resolvable IRI for FAIR access (architecture §7). Its exact form waits for the FAIR details in Q-27 (content spec, P-5).
- **Options:** Decided on its own: Q-27 closed on 2026-10-29 with the quality targets only.
- **Proposal (M6):** HTTP IRIs under one configured base, one path form per kind, resolved by the server: [ADR-0012](adr/0012-iris-under-one-configured-base.md), [knowledge-data.md K-4](components/knowledge-data.md#k-4--identifiers-proposal-for-q-34). A w3id.org redirect can sit in front later.
- **Since 2026-10-20:** ADR-0012 is accepted and the hosted base sits behind w3id.org ([identifiers.md](components/identifiers.md), Q-77). What stays open is public resolution, this question's own.
- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2331)): released and exported things resolve for everyone; work in progress requires sign-in and project access (Q-142).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-35 · Where the web app is served, and the API's path

- **Context:** The server serves its routes at the root (`/health`, `/accounts`, `/projects`, `/content`). The web app calls the API under `/api`, which the Vite dev server forwards with the prefix stripped (`frontend/vite.config.ts`). v1's `nginx.conf` was not carried over, and `compose.yaml` has no web app yet. Architecture §6 allows "static files served by the server or a small web server". Without a prefix, app routes such as `/projects` or `/sources` and API routes share one namespace.
- **Options:** (a) the server mounts its API under `/api` and serves the built app from `frontend/dist`: one process, one origin, no CORS; (b) a small web server serves `dist` and forwards `/api` to the server with the prefix stripped; (c) API and app both at the root, kept apart by path names.
- **Proposal:** (a), the fewest moving parts (NFR-15). The frontend needs no change for (a) or (b); only its dev proxy would stop stripping the prefix under (a).
- **Status:** decided 2026-10-20 by v1 evidence: one public origin; the server mounts routes under /api (public IRIs at /id/); a web container serves the app and forwards /api (with WebSockets) and /id. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **Built** 2026-10-20: every route under `/api` (IRIs at `/id/`, health at `/api/health/*`), a `web` container (nginx-unprivileged, SPA fallback, `/api` with WebSockets and `/id` forwarded unchanged, `limit_req` on the account requests) on `127.0.0.1:8080`, the server reachable inside compose only; TLS in front, documented in `server/README.md` and `frontend/README.md`. The Vite proxy no longer strips `/api`; the connector adds `/api` itself.
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-35](carry-over/v1-decisions-for-open-questions.md#q-35)

### Q-36 · Self-registration, password reset and email verification screens

- **Context:** The carried sign-in screens offer "create an account", "forgot password" with a reset link, and email verification by link (v1 `legacy/dmw/datamodel-workflow/frontend/src/auth/`). The v2 accounts API being built has first-administrator setup, invitations whose acceptance creates the account, and cookie sessions, but no self-registration, reset or verification. FR-ACCESS-1 asks for "email, password and invitations". A local install may have no mail server.
- **Options:** (a) replace "create an account" with "accept an invitation" (the token link), and drop reset and verification; (b) as (a), and add password reset and email verification to accounts when mail sending exists; (c) keep self-registration.
- **Proposal:** (b). Until it is decided, the screens stay, wired to typed seams that show "coming in milestone M1".
- **Status:** decided 2026-10-20: reuse v1's sign-up, with email through Resend as in v1. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))
- **Built** 2026-10-20: `EmailSender` port with adapters `none` (default) and `resend`, mail sent in the background; registration (`self_registration`: `off`, `with_approval` (default), `open`), verification and reset links (SHA-256, 30 minutes, single use, newest only), states `pending_verification → pending_approval → active` (and `rejected`), an approval list for administrators, throttling per email and client address, answers that reveal no account. With `none`, administrators approve unverified accounts. See [accounts.md](components/accounts.md#sign-up-and-mail-q-36).
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-36](carry-over/v1-decisions-for-open-questions.md#q-36)

### Q-37 · The project in the address

- **Context:** The UX review proposes routes such as `/p/:project/sources/:docId@:version` (UX-1). Projects arrive in M1 (the server already has `/projects` routes). The web app's routes are not project-scoped yet; all of them are built in one module (`frontend/src/app/appPaths.ts`), so adding a project segment is one change.
- **Options:** (a) every working route names the project, `/p/<project id>/…`; (b) the project is chosen in the shell and kept out of addresses.
- **Proposal:** (a): a link must name everything needed to open the same item again (NFR-16), and users can work in two projects in two tabs.
- **Status:** decided 2026-10-20 by v1 evidence: the project is part of the address. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-37](carry-over/v1-decisions-for-open-questions.md#q-37)

### Q-38 · v1 run and review dialogs not carried over

- **Context:** In CO-1 these were removed, because they talk only to v1 routes and the UX review moves their work to Threads (M3) and change-set review (M5): annotation and ontology generation dialogs and forms, the annotation review dialog, the ontology review and merge dialog with its entity cards (`legacy/dmw/datamodel-workflow/frontend/src/components/ontology/review/`), batch, export, branches, ontology import with version bump, the competency-question panel and the per-document ontology output. The merge review's interaction is the review's best seed for change-set review (UX-25).
- **Options:** (a) re-carry the merge-review components from `legacy/` when M5 starts, through a new carry-over row; (b) restore them in `v2/frontend` now, unwired.
- **Proposal:** (a): they need rework for all item kinds anyway, and unwired code would drift from the views it should fit.
- **Input (M5):** the change-set review was written new for every item kind ([reviews.md](components/reviews.md), `frontend/src/features/reviews/`); the v1 cards were design evidence only (cards per item, an open-items counter, "next open item", blocking findings), so no carry-over row was needed. The other dialogs stay removed.
- **Status:** decided 2026-10-20: closed; nothing to re-carry, their work lives in Threads and reviews.
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-38](carry-over/v1-decisions-for-open-questions.md#q-38)

### Q-39 · Checks in a bounded worker process

- **Context:** The check engine runs inside the server process, in a worker thread ([checks spec](components/checks.md#limits-and-scheduling-nfr-10)). Triple limits and a time budget between steps bound it, but one running step (a pySHACL validation, a SPARQL query, the OWL 2 RL closure) cannot be stopped inside the process. A pathological query can run past the budget and hold memory until it ends. NFR-10 asks that the app never runs out of memory.
- **Options:** (a) keep the in-process engine and its limits; (b) run each check run in a separate worker process with a hard time limit and a memory cap (a Job Object on Windows, `RLIMIT_AS` on Linux), killed when it exceeds them; (c) wait for NRESE, which runs as its own service with its own limits.
- **Input:** (b) costs about a second per run for starting Python with rdflib and pySHACL, unless a worker is kept warm. It fits behind the same `CheckEngine` contract, so nothing else changes.
- **Proposal:** (a) for the MVP, (b) before untrusted users can write queries or a server is shared widely; (c) replaces both when NRESE is ready.
- **Status:** decided 2026-10-20 by v1 evidence: checks move to a separate, killable worker pool with a memory cap (after the MVP). ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-39](carry-over/v1-decisions-for-open-questions.md#q-39)

### Q-40 · Merging a change set whose checks fail

- **Context:** Checks run on every change-set head and the report is shown to the reviewer ([content spec D-13](components/content.md#d-13--checks-on-change-sets)). In M2 a failing, missing or stale check run does not block a merge. FR-MODEL-2 asks only that violations show before review.
- **Options:** (a) never block; the reviewer decides; (b) block on any `fail`, allow `cannot_run`; (c) block on `fail` and `cannot_run`, with an override reason recorded by the reviewer; (d) per item kind or per project, by configuration.
- **Proposal:** (c) from M5, when review decisions carry reasons: nothing broken is merged silently, and a reviewer can still accept a known gap.
- **Input (M5):** built as the least committal option that still merges nothing silently ([reviews.md R-3](components/reviews.md#r-3--inconsistency-and-new-shapes-violations-block-a-merge-other-open-findings-need-an-acknowledgement-q-40)): a merge with failing, not-runnable or missing checks, a missing conflict check, or `conflict`-level findings needs an acknowledgement naming the exact runs and a note, which is recorded with the merge; nothing blocks. Switching to (b) or (c) changes only `open_findings` and the acknowledgement check.
- **Status:** decided 2026-10-20: logical inconsistency blocks a merge; other failing checks and conflicts need the explicit acknowledgement as built. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim)) Built: a failing consistency check refuses the merge with `merge_blocked_by_inconsistency` (R-3, D-13).
- **Revised 2026-10-29** ([his words](sources/johannes-intent-2026-10-26.md), 29 Oct about 15:05: "Yes please, it needs to do a SHACL revision, either or a revision on the modelling itself, so that we can be sure it actually stays consistant"): a SHACL violation blocks a merge too, with no acknowledgement override; the change set is revised, its shapes or its model. Built provisionally, awaiting acceptance, as a ratchet ([R-3](components/reviews.md#r-3--inconsistency-and-new-shapes-violations-block-a-merge-other-open-findings-need-an-acknowledgement-q-40)): only `sh:Violation`s the change brings that its base did not have block (`merge_blocked_by_shape_violations`); pre-existing ones are listed and still need the acknowledgement; warnings, infos, `cannot_run` and `not_checked` don't block. A blocked merge goes back through the review's send-back (F95's loop), and the process item editor checks a draft against the same shapes before it is saved.

### Q-41 · Merging two changes to one RDF item

- **Context:** A merge stops when the change set and `main` both changed the same item ([content spec D-5](components/content.md#d-5--change-sets-are-branches-merges-are-atomic-compare-and-swap)). For ontology modules, the triple-level diff (D-12) could merge both sides as sets of triples instead. But a set merge can give a model nobody wrote: one side changes a range to X, the other to Y, and the result has both.
- **Options:** (a) keep item-level conflicts: the second change set is updated by hand; (b) merge by triples when the two sides touch disjoint terms (D-12's touched terms), otherwise conflict; (c) always merge by triples and rely on the checks.
- **Proposal:** (b), in M5 together with the conflict check, which already computes touched terms.
- **Input (M5):** not built: merges stay item-level (option (a)) until this is decided. The conflict check's term changes (`dmw.content.conflicts.term_changes`) are what (b) would compare.
- **Status:** decided 2026-10-20 by v1 evidence: merge automatically when the changed terms don't overlap; otherwise decide per term. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-41](carry-over/v1-decisions-for-open-questions.md#q-41)

### Q-42 · Who may write in and host a shared Thread, and whose rights the agent uses

- **Context:** Q-13 left open who may write in or take over someone else's Thread (part of Q-9). Module A's actions today are `read_project`, `comment`, `propose_change`, `manage_members`, `manage_curators` and `review_change` ([accounts spec](components/accounts.md#concepts)). In a shared Thread every participant's messages steer one agent, which runs on the host's subscription and acts through DMW's tools ([threads spec T-6](components/threads.md#t-6--whose-messages-the-agent-answers), [MCP endpoint](components/mcp-endpoint.md#handling-one-tool-call)).
- **Options:** (a) map onto existing actions: writing messages and human inputs needs `comment`; starting, hosting, forking and accepting a hand-off need `propose_change`; the agent acts with the host's rights; (b) new actions such as `write_in_thread` and `host_thread`; (c) a participant list per Thread, chosen by the host.
- **Input:** (a) changes nothing in A. A reader could then ask the host's agent for a change set they could not propose themselves; it still needs review, and each turn records whose messages it covered. Participants' messages, with their display names, go to the host's provider; the web app should say so in every shared Thread.
- **Proposal:** (a) for M4. While a Thread is saved only the host writes (threads T-8, from the Q-19 answer). A per-Thread "invited participants only" setting later, if teams need it.
- **Status:** decided 2026-10-20: as built (writing needs comment rights; starting, forking and hosting need propose rights; the agent acts with the host's rights). ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))
- **Revised 2026-10-29** (J-04, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`): whose connector and subscription run
  each turn is now [FR-THREAD-4](requirements.md#65-threads-thread) as accepted, its shared routes included, built in [threads.md T-6](components/threads.md#t-6--whose-messages-the-agent-answers). Who may
  write, start, fork and host stays as above; the account of whose agent runs a turn is history.

### Q-43 · Where accepted annotations live

- **Context:** FR-MODEL-7: annotations are versioned. An annotation step's output is stored in the Thread log, anchored to exact document and label list versions ([workflows spec W-6](components/workflows.md#w-6--outputs-have-named-parts-of-typed-kinds)). Accepting it into the data is a review (Q-15: merge it, "for example into the extracted data").
- **Options:** (a) a new item kind `annotation_set` (one per document and label list) in project content, accepted through a change set like any item; (b) RDF graphs in module D (Web Annotation), accepted by a review record; (c) both: curated as items in B, exported to D as RDF.
- **Input:** (a) reuses versioning, review and the conflict check, which already lists annotations among the items connected to the model (FR-VERSION-5), and makes accepted annotations usable as few-shot material. One file per document keeps Git trees sharded. v1 modelled provenance with `fco_extraction`, extending Web Annotation (V1-D16).
- **Proposal:** (c): `annotation_set` items reviewed in M5, exported as Web Annotation RDF with provenance in M6.
- **As built:** the two kinds the decision expects are built apart, each with one review. Content annotations (what a document contains) are `dmw-annotation-set/1` artifacts in project content, proposed as a change set in module B and merged there. Extraction results (provenance annotations and instance data) live in module D: a curator of their label list accepts provenance annotation results, and instance-data results require `review_change` on the project's `knowledge_data` curation scope (K-9a). They export as Web Annotation RDF with PROV-O. D doesn't record content annotations, so no annotation is reviewed twice ([knowledge-data.md K-1](components/knowledge-data.md#k-1--which-thread-outputs-are-data-and-what-stays-a-proposal); Q-75). They aren't shown on a document's page yet (F84, D-02).
- **Status:** decided 2026-10-20: annotations are reviewed, versioned items as in v1. When created from a label list and the ontology, their version is bound to that ontology version. Two kinds are expected: annotations of what a document contains, and thorough provenance annotations that map completely to the data model and come with extraction processes. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))

### Q-44 · What a DMW skill is

- **Context:** a step names the "skills and skill servers it may use" (FR-WF-1); skills "bundle instructions and tools, for example to boil the context down" (overview §2). Agents such as Claude Code keep their own skill folders on the PC.
- **Options:** (a) agent-local skills by name, installed in the host's agent profile, plus skill servers (MCP servers configured on the connector); (b) also DMW skills as versioned items (instructions and a tool list), served to agents as MCP prompts or resources; (c) DMW skills only.
- **Input:** (a) works now, but a Workflow then depends on what each host installed, and the connector cannot enforce which agent-local skill an agent uses. (b) makes skills FAIR and shareable like prompts, at the cost of one more item kind.
- **Proposal:** (a) for M3 ([workflows spec W-3](components/workflows.md#w-3--one-generic-step-agent-and-human-are-its-two-kinds)); (b) once a team has a skill worth sharing.
- **Status:** decided 2026-10-20: a skill is a small Markdown file of instructions with a description of one sentence at most, as in MCP, plus scripts or tools the skill calls, as modern LLM harnesses do. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))

### Q-45 · Models whose capabilities are unknown

- **Context:** ACP reports no model capabilities. DMW knows them from what the connector observes or from its manifest, otherwise they are `unknown` ([connector spec CN-4](components/connector.md#cn-4--capability-discovery-and-reporting)). The Q-25 proposal shows unknown as unknown, not as suitable.
- **Options:** (a) never selectable for a step that needs the unknown capability; (b) selectable by the host with an explicit override, recorded in the turn; (c) selectable without notice.
- **Proposal:** (b): hosts often know their model, and the override stays visible in the Thread and in provenance. Until decided, the build does (a).
- **Status:** superseded 2026-10-20: model capabilities are not hardcoded; they are discovered from providers and grow with them, building on GTA. Redesign proposed in [capabilities.md](components/capabilities.md) and [ADR-0017](adr/0017-capabilities-as-discovered-facts.md). ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-45](carry-over/v1-decisions-for-open-questions.md#q-45)

### Q-46 · Default isolation of agents on the PC

- **Context:** Q-24 is answered (configurable by the user); its safe default is still a proposal. The connector narrows an agent with an empty working folder, a dedicated agent profile and its answers to permission requests, but that is not an operating-system sandbox ([connector spec CN-8](components/connector.md#cn-8--permissions-and-isolation-on-the-pc)).
- **Open:** (1) is `dmw_tools_only` the default profile? (2) dedicated agent profiles by default, which costs one extra login per agent, or the user's normal profile with its own MCP servers, hooks and skills? (3) an `ask` setting that shows permission requests to the host in the web app? (4) a stronger boundary (a container or a separate OS user) for shared Threads?
- **Proposal:** (1) yes; (2) dedicated by default; (3) after the MVP; (4) documented as an option, not built.
- **Status:** decided 2026-10-20: as built (DMW tools only, in an empty folder, until the PC owner allows more). ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim)) Revised 21 October: extend the user's own agent setup by default ([agent-profiles.md](components/agent-profiles.md)). This differs from the connector's permission profile. Stronger OS isolation and any undecided permission UI remain separate questions. Provisional, 1 Dec (threads.md T-3c, awaiting acceptance): the empty folder becomes the Run's box, which every profile lets the agent read and edit (not its inputs or skills), and the built-in profile runs programs only where the harness's own OS sandbox confines them to the box (`execute = "sandboxed"`: Linux and macOS today, not Windows).

### Q-47 · Removing content from an append-only Thread log

- **Context:** Thread entries never change ([threads spec T-1](components/threads.md#t-1--one-append-only-gap-free-log-per-thread)). A participant may still paste personal data, or a secret the screening misses (T-16).
- **Options:** (a) never; (b) the host or a project administrator replaces an entry's content with a tombstone that keeps its number, kind, author, time and digest, recorded as a new entry with a reason; (c) delete whole Threads only.
- **Proposal:** (b). Provenance that relied on the entry keeps the digest.
- **Status:** decided 2026-10-20: a redact action hides content but keeps a fingerprint and who redacted it and why. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))

### Q-48 · PCs without an operating-system keychain

- **Context:** the connector keeps its device key and API keys in the OS keychain and stops if none is usable ([connector spec CN-9](components/connector.md#cn-9--keys-stay-on-the-pc-by-default-fr-conn-4)), as v1 Connect did. Headless Linux machines often have no Secret Service.
- **Options:** (a) fail closed, as now; (b) an age-encrypted file under a passphrase asked at start; (c) environment variables.
- **Input:** (c) leaks keys into process listings and child processes, including agents.
- **Proposal:** (a) for the MVP; (b) when someone needs a headless connector.
- **Status:** decided 2026-10-20 by v1 evidence: fail closed when there is no OS keychain. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-48](carry-over/v1-decisions-for-open-questions.md#q-48)

### Q-49 · One subject per Thread

- **Context:** a Thread binds at most one subject, a document or segment, for its selectors ([threads spec](components/threads.md#concepts)). A batch is many Threads (FR-WF-5). The overview's session begins with "pick documents".
- **Options:** (a) one subject; several documents through batches or through tools; (b) a list of subjects, with selectors over all of them.
- **Proposal:** (a). A list can be added later without breaking anything; `subject_text` would gain an index.
- **Status:** decided 2026-10-21 for (b) by FR-MODEL-9 ("Experts select 1–N entries as one subject") and W-15 S-1 ("`ThreadBindings.selection`: 0 to 200 references, ordered and distinct … When it is set, `subject` is its first entry") ([requirements](requirements.md), [workflows.md W-15](components/workflows.md#w-15--selected-entries-and-the-plan-executor-lane-x-design-2026-10-21))
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-50 · Cost limits before the orchestrator

- **Context:** v1 reserved usage before and settled it after every call (V1-K13). The MVP records usage per turn ([threads spec T-12](components/threads.md#t-12--usage-fr-conn-7)) but sets no budget; Q-18 puts budgets on the orchestrator.
- **Options:** (a) none until the orchestrator; (b) per-Thread limits on turns, tokens or cost, set by the host and checked before each request; (c) per-project limits set by administrators.
- **Proposal:** (a) for M3 and M4, with a `limits` field already in every turn; (b) together with Q-18.
- **Status:** decided 2026-10-20 by v1 evidence: unknown usage is never 0; limits are in tokens and calls. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-50](carry-over/v1-decisions-for-open-questions.md#q-50)

### Q-51 · Problem statuses and titles in the exported protocol schema

- **Context:** the exported connector-protocol schema carries the problem `code` as an enum, but not each code's HTTP `status` and `title` from `kernel/errors.py`. The connector must send both in every problem, so it keeps a copy of the table for the codes it raises (`connector/src/protocol/problems.ts`). A copy can drift from the registry.
- **Options:** (a) keep the copy, checked by a contract test against the examples; (b) export a `code → {status, title}` table next to the schema (`schema/connector-protocol/problem-codes.json`) and generate the connector's table from it; (c) let the connector send only the code and the server fill in status and title.
- **Proposal:** (b): one registry, generated like the types (NFR-14).
- **Status:** decided 2026-10-20 by v1 evidence: one exported table of problem codes. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-51](carry-over/v1-decisions-for-open-questions.md#q-51)

### Q-52 · Pairing routes in the OpenAPI document

- **Context:** the device authorization routes (`POST /connectors/device-authorizations`, `…/poll`; [connector-protocol.md](components/connector-protocol.md#pairing-http)) are not in `schema/openapi.json` yet. The connector's pairing client follows the spec and checks the answers at runtime (`connector/src/pairing/deviceAuthorizationClient.ts`); it is the one hand-written wire shape in the connector.
- **Options:** (a) generate the pairing types from `schema/openapi.json` once the routes are there; (b) keep the hand-written shapes.
- **Proposal:** (a), when module A's routes land; also confirm `public_key` is the raw 32-byte key as base64url without padding, as the connector sends it.
- **Status:** open
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-53 · Interrupted turns that never reached a provider

- **Context:** [connector.md CN-12](components/connector.md#cn-12--crash-reconnect-and-the-journal) reports every turn that was accepted but not finished at a restart as `provider_contact: possible`. The journal marks a turn `running` immediately before the first prompt or request leaves the PC, so a turn still journaled as `accepted` certainly reached no provider.
- **Options:** (a) always `possible`, as written; (b) `none` for turns still `accepted`, `possible` (or `confirmed`) for later states.
- **Input:** (b) lets the runner release the covered messages again (threads.md T-6), which is safe because nothing was paid; it never repeats a turn that may have reached a provider.
- **Proposal:** (b). The connector does (b) now; switching to (a) is one line in `interruptedTurnResult`.
- **Status:** decided 2026-10-20 by v1 evidence: a turn that never left the PC may be released. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-53](carry-over/v1-decisions-for-open-questions.md#q-53)

### Q-54 · Codex asks for MCP tool approval through elicitation

- **Context:** the Codex ACP adapter (`@agentclientprotocol/codex-acp` 2.2) routes approvals of MCP tool calls through ACP elicitation, not `session/request_permission`. The connector offers no elicitation (CN-1: no approvals UI), so Codex may decline its own calls of DMW's tools unless its approval policy trusts the `dmw` server. Not yet tried with a real Codex login.
- **Options:** (a) offer elicitation and answer approval requests for `dmw` and allowed skill servers by the profile, as permission requests are; (b) configure the dedicated Codex profile to trust the `dmw` MCP server; (c) leave Codex without DMW tools.
- **Proposal:** check with a recorded real session first (architecture §10); then (b) if the profile setting exists, else (a).
- **Status:** answered by evidence 2026-10-19: codex-acp 2.2.2 asks through `session/request_permission` (kind `execute`, `_meta.is_mcp_tool_approval`), not elicitation. The connector answers it by the tool's server, as option (a) proposed for elicitation: `allow_once` for `dmw` and allowed skill servers, deny otherwise. Checked with a real Codex turn on fictional data ([connector.md, As built](components/connector.md#as-built-providers-and-capability-facts)).
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-55 · A turn result larger than the frame limit

- **Context:** a `turn.finished` must fit one frame (`maximum_frame_bytes`, 4 MiB by default). A very long answer or many tool calls could exceed it; the connector then cannot deliver the result, which stays in its journal and is never acknowledged.
- **Options:** (a) truncate `agent_messages` from the start, keeping the last (the answer), and record the truncation in the result; (b) fail the turn with `content_limit_exceeded` and send no messages; (c) split results over several frames (a protocol change).
- **Proposal:** (a), with a new optional field `truncated_messages: int` (additive within `dmw-connector/1`).
- **Status:** decided 2026-10-20 by v1 evidence: cut over-long results and mark the cut. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-55](carry-over/v1-decisions-for-open-questions.md#q-55)

### Q-56 · A problem code for a missing API key

- **Context:** a turn on an API-key route whose key is not in the keychain fails before any provider is contacted. No registry code fits; the connector uses `agent_unavailable` with a detail.
- **Options:** (a) keep `agent_unavailable` for both routes; (b) add `api_key_missing` (503), raised by the connector at admission, not retriable.
- **Proposal:** (b): the web app can then tell the host to run `dmw-connector keys set <name>`.
- **Status:** decided 2026-10-20 by v1 evidence: a separate problem code for a missing API key. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-56](carry-over/v1-decisions-for-open-questions.md#q-56)

### Q-57 · Presence and capabilities in the list of connectors

- **Context:** [connector-protocol.md](components/connector-protocol.md#pairing-http) says `GET /connectors` returns "the user's connectors with presence and last report". The route returns ID, state, device, paired and revoked times only (`ConnectorBody`). The web app's Connectors page (`/profile/connectors`) says "coming in milestone M3" in place of online state, agents and models (`frontend/src/milestones/plannedFeatures.ts`, `connectorStatus`).
- **Options:** (a) add to `ConnectorBody` a `presence` (`online`, `last_seen_at`) and a summary of the last capability report (agents with name, version and status; models with `observed_at`); (b) a separate `GET /connectors/{id}/status`; (c) only in Thread views, where a connector is picked.
- **Proposal:** (a), once the hub tracks connections; the web app then drops the "coming in M3" line.
- **Input (M3 server part 2):** built as (a) with the whole report: each item of `GET /connectors` has `status {online, report_received_at, report}` ([connector-protocol.md](components/connector-protocol.md#as-built-in-m3-server)). `last_seen_at` is not tracked yet.
- **As built:** `status.last_seen_at` added; the Connectors page shows online or last seen, and the reported agents.
- **Status:** resolved by implementation (option (a))

### Q-58 · Administrators finding other users' connectors

- **Context:** an administrator may revoke any connector (`DELETE /connectors/{id}`), but `GET /connectors` lists only the caller's own (`connector_pairing.list_connectors`). An administrator cannot find the ID of someone else's connector, for example of a lost laptop, in the web app.
- **Options:** (a) `GET /connectors?scope=all` for administrators, with each owner's display name; (b) a user's connectors on an account administration page, when there is one; (c) leave revoking others' connectors to the server's tools.
- **Proposal:** (a), shown on the Connectors page as a second list for administrators.
- **Status:** decided 2026-10-20 by v1 evidence: administrators may list other users' connectors. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-58](carry-over/v1-decisions-for-open-questions.md#q-58)

### Q-59 · The key fingerprint during pairing

- **Context:** the pairing page shows the device's key fingerprint (RFC 8628 §5.4 asks the page to show what is being paired), but `dmw-connector pair` prints only the code and the address (`connector/src/cli/commands/pairCommand.ts`), so the user has nothing to compare the fingerprint with. The code and the PC name are what the user can check today.
- **Options:** (a) the connector prints the fingerprint next to the code, in the server's form (first 16 bytes of the key's SHA-256, hexadecimal in groups); (b) the page hides the fingerprint during pairing and shows it only in the list.
- **Proposal:** (a): it costs one line in the connector and lets a careful user match the PC exactly.
- **Status:** open
- **v1 evidence:** none found; recommendation in [carry-over/v1-decisions-for-open-questions.md#other](carry-over/v1-decisions-for-open-questions.md#other)

### Q-60 · How the recipient of a host offer learns of it

- **Context:** `POST /threads/{t}/host-offers` returns the offer to the host only. No route lists the offers made to a user, and no entry is appended (T-2 has `fork_offered` but no host-offer kind), so the recipient cannot see the offer in DMW. The web app gives the host a link to send, `/threads/<id>/host-offers/<offer id>`, where the recipient accepts with a connector or declines (`frontend/src/features/threads/hosting/`). The host can withdraw only while the dialog is open: after a reload the offer ID is gone.
- **Options:** (a) `GET /host-offers?to=me` (and `?thread=` for the host's own), shown as an inbox; (b) append a `host_offered` entry (and `host_offer_closed` on decline, withdraw or expiry), so the offer appears live in the Thread like a fork offer; (c) keep the link.
- **Input:** T-9 calls the hand-off "recorded in the Thread" (FR-THREAD-6); the acceptance is recorded (`host_changed`), the offer is not. Fork offers already work as (b) and need no link.
- **Proposal:** (b), with (a) for the host's withdraw button after a reload.
- **As built:** (a): `GET /host-offers` (the caller's open offers, only in projects they can read) and `GET /threads/{t}/host-offers` (the host's own, for withdrawing). The web app shows them in an inbox in the Threads sidebar with a badge on the Threads tab; the link stays as a fallback. (b) is not built: T-2 has no host-offer entry kind, and adding one is a spec change.
- **Status:** decided 2026-10-20: keep the inbox as built.
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-60](carry-over/v1-decisions-for-open-questions.md#q-60)

### Q-61 · Status of each Thread in the Thread list

- **Context:** `GET /projects/{p}/threads` returns title, state, host and last activity (`ThreadListItemBody`). The T3-style list (FR-UI-3) also shows working, waiting for a human, failed and unread. The web app reads `GET /threads/{id}` for each of the first 30 rows and follows each on the live socket from its last entry, which is one request per row and uses 30 of the socket's 50 subscriptions.
- **Options:** (a) add to the list item what the projection already holds: `last_entry_number`, the open turn's state, the open human step, and the last turn's outcome; (b) a project-level live feed (Q-62) that sends these; (c) keep the per-row reads.
- **Proposal:** (a): the list then needs one request, and rows follow live only while visible.
- **As built:** (a): each list line carries last entry number, the open turn and its state, the open human step, last turn failed and a failed step, from the projection ([threads.md](components/threads.md#as-built-for-the-web-apps-gaps-q-57-q-60-to-q-65)). The sidebar reads no Thread by itself.
- **Status:** resolved by implementation

### Q-62 · Project-wide live updates for the Thread list

- **Context:** the browser socket follows single Threads (T-15). A Thread another user starts or forks, and activity in Threads the browser does not follow, appear only when the list is read again; the web app reads it again when the window gets the focus back and after the user's own starts and forks.
- **Options:** (a) a `subscribe_project {project_id}` message on `/threads/live` that pushes a `thread_listed` item (the list item of Q-61) whenever a Thread of the project is created or changes state; (b) poll the list; (c) keep refresh on focus.
- **Proposal:** (a), additive to `schema/thread-live/`.
- **As built:** (a), with the whole list (`thread_list`) as the answer to each `subscribe_project`, so a reconnect resumes by subscribing again; then one `thread_listed` line per change.
- **Status:** resolved by implementation

### Q-63 · Which models can run a Thread's steps, before it goes live

- **Context:** the host picks agent and model from the connector's report. Whether a model has what a step requires (`required_capabilities`) is decided only on the server, from the capability manifest, when a turn is prepared; a mismatch becomes a `capability_mismatch` problem entry (T-4). The web app can filter only by readiness (installed, logged in, key present), and says that DMW checks each step.
- **Options:** (a) the connector status adds, per agent and model, the manifest's answer (yes, no or unknown per capability, and context tokens), and the web app compares it with the steps of the Thread's Workflow; (b) a route that runs the T-4 capability check for a Thread and a proposed route; (c) as now.
- **Proposal:** (b): one rule in one place, and the dialog can grey out models with the missing capabilities named.
- **As built:** (b), carrying (a)'s answer too: `GET /threads/{t}/route-options?connector_id=` lists each reported route with the manifest's capabilities and, per turn of the default route, what it lacks or may lack. The dialog marks such models and does not put them live. Unknown counts as missing until Q-45 is decided.
- **Status:** resolved by implementation
- **Revised 2026-10-29** (J-04, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`): how an unknown capability is treated
  is now [FR-CONN-6](requirements.md#66-model-access-and-connector-conn) as amended; [CAP-3](components/capabilities.md#cap-3--resolution-and-matching-happen-in-one-place-on-the-server) owns the matching rule. The
  account above is kept as history.

### Q-64 · The agent mention in the browser

- **Context:** whether a message addresses the agent is decided on the server: its text contains `[threads] agent_mention` (T-6). The composer says before sending whether the agent will answer, and mirrors the rule with the shipped default `@agent` (`frontend/src/features/threads/composer/mentions.ts`). An installation that changes the setting would see a wrong hint.
- **Options:** (a) add `agent_mention` to the Thread overview (`GET /threads/{id}`); (b) a small client-configuration route for settings the web app must mirror; (c) keep the default.
- **Proposal:** (a).
- **As built:** (a): `agent_mention` in `GET /threads/{id}`; the composer uses it.
- **Status:** resolved by implementation

### Q-65 · The server address a connector pairs with, as the web app shows it

- **Context:** a connector pairs with `threads.connector_hub.public_origin`. The web app shows `dmw-connector pair <its own origin>` (Connectors page, and the "no connector" help when a Thread goes live), and the pairing code's `verification_uri_complete` points at the public origin, where no web app is served in development. In development the two origins differ (`127.0.0.1:5173` and the server's port).
- **Options:** (a) expose the public origin to the web app and show it in the command; (b) settle it with Q-35 (one origin for app and API); (c) keep it.
- **Proposal:** (b) for deployments, (a) until then.
- **As built:** (a): `GET /connectors/server-address` returns the configured `public_origin` (or `null`), and the web app shows `dmw-connector pair <origin>` with it. Q-35 is untouched.
- **Status:** decided 2026-10-20 with Q-35: one origin, so the pairing link always lands on the web app.
- **Built** 2026-10-20 with Q-35: `public_origin` is the one origin of app and API; `compose.yaml` sets `http://127.0.0.1:8080`. `GET /api/connectors/server-address` stays as the source of the pairing command.
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-65](carry-over/v1-decisions-for-open-questions.md#q-65)

### Q-66 · Where "read up to" is kept

- **Context:** the unread marker of the Thread list compares a Thread's last entry with the last entry the user saw, which the web app keeps in the browser's local storage (`frontend/src/features/threads/data/readMarks.ts`). It does not follow the user to another browser or PC.
- **Options:** (a) the server keeps, per user and Thread, the last entry read (one small record, written when a page shows entries); (b) the browser only.
- **Proposal:** (b) for the MVP; (a) when users work across devices.
- **Status:** open
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-66](carry-over/v1-decisions-for-open-questions.md#q-66)

### Q-67 · Approvals when curator assignments change

- **Context:** a review decision records the touched items its reviewer curated when deciding ([reviews.md R-2](components/reviews.md#r-2--merge-needs-every-touched-items-curator)); the merge counts those. If an administrator removes an assignment after someone approved, the approval still counts.
- **Options:** (a) coverage is fixed at decision time (as built); (b) the merge asks module A again for every approver and drops approvals of people who no longer curate the item.
- **Input:** (a) keeps decisions immutable and explainable ("Bo approved the question as its curator on that day"). (b) needs a principal for each approver and changes old outcomes after the fact.
- **Proposal:** (a).
- **Status:** decided 2026-10-20: earlier approvals keep counting after a curator role is removed ("what's done is done"). DMW keeps a history of which permissions existed when, so it can later enter the data model. ([verbatim](sources/johannes-intent-2026-10-20.md#verbatim))
- **Built** 2026-10-20: every grant and revocation of memberships, project roles and curator assignments is an immutable event with actor and time (`accounts_permission_events`); `permissions_at` answers who held what at a time, per project or item; review decisions store `reviewer_grants`; older records are reconstructed once. Admin view: the Projects page. See [accounts.md](components/accounts.md#permission-history-q-67).

### Q-68 · Conflict rules per project

- **Context:** the conflict check's levels are server configuration, `[content.conflict_rules]`, and every run records the rules it used ([reviews.md R-5](components/reviews.md#r-5--the-conflict-check-fr-version-5-requirements-610)). §6.10 says "teams can tune them"; one installation may host several teams.
- **Options:** (a) installation-wide settings (as built); (b) a versioned `conflict_rules` item in each project's content, reviewed like any change; (c) both, the item overriding the settings.
- **Proposal:** (a) until a second team needs other rules, then (c).
- **Status:** decided 2026-10-20 by v1 evidence: installation-wide rules now; projects may only narrow them later. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-68](carry-over/v1-decisions-for-open-questions.md#q-68)

### Q-69 · Few-shot examples in prompts

- **Context:** few-shot examples are now items (`few_shot_example`, [reviews.md R-6](components/reviews.md#r-6--few-shot-examples-become-an-item-kind)): an input text, an expected output graph, notes and tags. They take part in checks as data and are what the conflict check looks at first. No selector renders them into a step's prompt yet (W-4).
- **Options:** (a) a selector `few_shot_examples@1` (by tags or pinned items, rendering input and output, with a reduction ladder for compaction); (b) examples only through a tool the agent calls; (c) both.
- **Input:** v1 retrieved examples by similarity (Embedding repositories); a deterministic selector keeps turns reproducible (NFR-4), similarity search could become a later selector version.
- **Proposal:** (a), with the format confirmed by Johannes first.
- **Input (2026-10-20):** Johannes wants v1's similarity selection back as a tool call DMW controls. Proposed answer (c), joined by recorded references: a sub-workflow of tool steps selects examples by similarity and records the exact `item_refs`; the selector `few_shot_examples@1` renders them, or tagged or pinned examples ([vector-search.md V-7](components/vector-search.md#v-7--few-shot-example-selection-q-69)).
- **Status:** decided 2026-10-20 by v1 evidence: a fixed selector in v1's example format, plus a similarity-search tool whose results are recorded. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **Built provisionally, awaiting acceptance (2026-10-20):** `few_shot_examples@1` with a ranking, tag or pinned source ([vector-search.md, As built](components/vector-search.md#as-built-local-embedding-tools-and-few_shot_examples1-2026-10-20)). Open parts got the narrowest default: v1's block format (`--- EXAMPLE n: name ---`, source text, expected Turtle, notes), tags match all given tags, at most 20 examples. Johannes confirms the format.
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-69](carry-over/v1-decisions-for-open-questions.md#q-69)

### Q-70 · Who may resolve an issue

- **Context:** anyone who may comment can open, resolve and reopen issues ([reviews.md R-7](components/reviews.md#r-7--comments-and-issues-on-any-item-fr-version-6)). GitHub lets authors and maintainers close; review tools often let only the author or a curator resolve.
- **Options:** (a) anyone with `comment` (as built); (b) the issue's author and the curators of its subject; (c) a new action `resolve_issue`.
- **Proposal:** (a) for the MVP: every change is recorded with actor and reason, and reopening is one click.
- **Status:** decided 2026-10-20 by v1 evidence: anyone who may comment can resolve an issue. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-70](carry-over/v1-decisions-for-open-questions.md#q-70)

### Q-71 · Which property a new definition uses

- **Context:** the ontology browser proposes "add definition" for a term without one ([content.md D-15](components/content.md#d-15--ontology-reads-m3) reads `skos:definition`, IAO's definition and `rdfs:comment`). A new definition needs one property; as built it is `skos:definition`. Editing an existing definition keeps the property it has.
- **Options:** (a) always `skos:definition` (as built); (b) the property most terms of the version already use; (c) a project setting.
- **Proposal:** (a) for the MVP; (c) if a project follows OBO conventions (IAO_0000115).
- **Status:** open
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-71](carry-over/v1-decisions-for-open-questions.md#q-71)

### Q-72 · Types of individuals in the term card

- **Context:** the term card ([content.md D-15](components/content.md#d-15--ontology-reads-m3)) has parents (`rdfs:subClassOf`, `rdfs:subPropertyOf`), domains and ranges, but not the classes an individual is typed with. The browser therefore lists individuals flat and shows their types only in the term's Turtle.
- **Options:** (a) add `types` (named classes from `rdf:type`) to the card, so individuals hang below their classes and the card says "Gerold Erdacht is a Monk"; (b) leave cards as they are.
- **Input:** agents reading term cards (MCP `search_ontology_terms`) would see types too; the card grows by one list.
- **Proposal:** (a).
- **Status:** decided 2026-10-20 by v1 evidence: show individuals' types. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-72](carry-over/v1-decisions-for-open-questions.md#q-72)

### Q-73 · Proposing changes while looking at an older version

- **Context:** the browser offers its simple edits (add or rename a label, edit a definition, add a subclass) only on the latest model version. A new change set branches from `main`, and each patch names the module version it was made on (D-17), so a patch made on an older version would fail with `content_version_conflict` whenever the module changed since.
- **Options:** (a) latest version only (as built; older versions say "switch to the latest version"); (b) allow it and let the server refuse a stale patch; (c) rebase the patch onto the latest version when its triples still apply.
- **Proposal:** (a).
- **Status:** decided 2026-10-20 by v1 evidence: edits only on the latest version. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-73](carry-over/v1-decisions-for-open-questions.md#q-73)

### Q-74 · Large ontologies in the browser

- **Context:** `GET /projects/{project}/content/ontology/terms` returns every term card of a model version in one response, and the browser builds its trees from it. That suits project ontologies of hundreds to a few thousand terms. A large standard module added as an item (FR-MODEL-8) could hold tens of thousands.
- **Options:** (a) one response (as built); (b) page the listing and load subtrees on demand (children of a term); (c) a size limit with a message, choosing a module first.
- **Proposal:** (a) for the MVP; (b) when a project adds a large standard module.
- **Status:** decided 2026-10-20 by v1 evidence: one response now, load subtrees on demand later. ([v1 evidence](carry-over/v1-decisions-for-open-questions.md); [Johannes's rule](sources/johannes-intent-2026-10-20.md#verbatim))
- **v1 evidence:** see [carry-over/v1-decisions-for-open-questions.md#q-74](carry-over/v1-decisions-for-open-questions.md#q-74)

### Q-75 · Who accepts extraction results into the knowledge data

- **Context:** a Thread output that is data becomes an extraction result in state `proposed`; only accepted results enter a dataset version ([knowledge-data.md K-1](components/knowledge-data.md#k-1--which-thread-outputs-are-data-and-what-stays-a-proposal)). Q-15 makes curation a review; Q-29 makes curators per item.
- **Options:** (a) a curator of the result's label list (`review_change` on that item); (b) a curator of the Workflow that produced it; (c) a new action `curate_data` per project.
- **Input:** (a) needs no new concept: every annotation set names exactly one label list version, and whoever curates the labels judges whether they were applied well. (b) fails for ad-hoc runs without a Workflow.
- **As built (M6, historical):** (a), before K-9a moved instance data to `knowledge_data` curators.
- **Decision:** content annotation artifacts use B's normal review. D's annotation results require a label-list curator; instance-data results require `knowledge_data` coverage ([K-9a](components/knowledge-data.md#k-9--instance-data-a-second-kind-of-extraction-result-m3-4-q-113-q-118), accepted 21 October). ADR-0028 governs self-acceptance.
- **Status:** answered; finer dataset scoping is a separate future question.

### Q-76 · Which action creates datasets, versions and exports

- **Context:** creating a dataset version releases data under a licence; an export sends it to another system ([knowledge-data.md, Provided interface](components/knowledge-data.md#provided-interface)). Module A has no action for either.
- **Options:** (a) `propose_change` (contributors), since only accepted results enter a version; (b) project administrators only; (c) a new action `publish_data`, assignable like curators.
- **Input:** a version cannot hold anything a curator did not accept, and every version and export records who made it. An export to a shared QLever or NRESE is outward-facing, which argues for (c) once teams share targets.
- **As built (M6, historical):** (a), the least committal option.
- **Release decision (27 October, [F17](decisions-frontend.md#f17--a-permission-of-its-own-for-releases)):** a distinct make-releases permission; project administrators by default, configurable per role in project Rules. Release and export are separate Workflow effects (ADR-0026).
- **Status:** release authorization decided; target/export authorization remains open where not covered by another accepted rule.

### Q-77 · The namespace of DMW's own terms in exported data

- **Context:** provenance needs a few terms PROV-O and Dublin Core lack: roles (`host`, `model`, `connector`, `reviewer`, `curator`), activity types (`AgentTurn`, `HumanReview`, `Acceptance`) and recorded values (`inputDigest`, `requestedModel`, `routeKind`, `stepKey`). As built they live at `{iri_base}/terms#…`, which the server resolves ([ADR-0012](adr/0012-iris-under-one-configured-base.md)).
- **Options:** (a) keep them under each installation's base; (b) one fixed namespace for every installation, such as a w3id.org address registered for DMW; (c) add them to the core ontology (`HisQu/Ontology-Development`).
- **Input:** (a) gives two installations different IRIs for the same term, which hurts FAIR interoperability (I2). (b) needs a registration; (c) mixes tool terms into the domain ontology.
- **Proposal:** (b) before the first export leaves the team; (a) until then.
- **Answer (Johannes, 2026-10-20, [verbatim](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim)):** (b), w3id.org, "and we can still transfer/move later. We should tho make sure we can still modualrize within the namespace with more snamespaces and named graphs where applicable!" Layout: [identifiers.md](components/identifiers.md). Root `https://w3id.org/hisqu/`, with one owner per sub-namespace. DMW's vocabularies sit at `…/dmw/<vocabulary>#` (`dmwp:` at `…/dmw/process#`, `dmwt:` at `…/dmw/terms#`), and the hosted server's data at `…/data/`. Named graphs are per extraction result, provenance and dataset version. The `dmwt:` move waits until after the 2026-10-21 sign-off, because it changes stored graph bytes (ID-6).
- **Status:** answered

### Q-78 · Withdrawing an accepted extraction result

- **Context:** curation is `proposed → accepted | rejected`, final in both directions ([knowledge-data.md, States](components/knowledge-data.md#states-and-lifecycle)). A result accepted by mistake stays accepted; dataset versions that hold it never change (NFR-4).
- **Options:** (a) no withdrawal; a later dataset version simply leaves it out; (b) `accepted → withdrawn` with a reason, so it cannot enter new versions; (c) (b) plus a mark on the versions that hold it.
- **Proposal:** (b) when the first team asks; (a) holds until then, since membership is explicit per version.
- **Status:** open

### Q-79 · Running the exchange against real QLever and NRESE

- **Context:** the M6 end-to-end run pushed a dataset version through the Graph Store Protocol to a local pyoxigraph stand-in and wrote the QLever file hand-off, because neither QLever nor NRESE was installed. QLever's documentation describes `PUT ?graph=` with an access token and `PERSIST_UPDATES`; NRESE serves `/dataset/data` ([ADR-0014](adr/0014-exchange-through-graph-store-and-files.md)).
- **Answered (2026-10-20):** disposable real Docker targets pass FR-DATA-4's forward
  exchange through the production exporter port: QLever `8317448` (official image
  pinned by digest) and NRESE 0.1.0 from OWL-RS `fcd5122` (official Dockerfile).
  Three opt-in tests pass: accepted fictional release, three named graphs,
  SPARQL provenance query, unchanged re-push, restart persistence and replacement
  of a changed graph; NRESE also answers an isolated `dmw-store-check/1` reasoning
  request with the expected unsatisfiable class. No exporter mismatch was found.
  [Exact builds, commands, API limits and evidence](demo/2026-10-21/exchange.md).
- **Still open, separate deployment question:** whether ResearchSpace reads the named
  graphs directly or needs a union default graph. This run uses explicit `GRAPH`
  joins and does not claim ResearchSpace acceptance.
- **Status:** answered for QLever/NRESE forward exchange; ResearchSpace deployment remains open.

### Q-80 · Condensing the v1 workflow for the MVP example

- **Context:** the v1 development workflow ships as the MVP's working example, condensed to what is useful (Johannes, 2026-10-20). [v1-workflow-as-processes.md](components/v1-workflow-as-processes.md) marks each of 36 v1 steps keep, condense or drop. These calls are Johannes's; each is a yes or no.
- **Questions:** (a) seed the abbreviation table from v1's built `eindeutigeAbk.json` (a carry-over row)? (b) drop the WebProtégé export and IRI rewriting and import existing modules once as Turtle? (c) seed the label list from v1's `annotation_label_classes.md` (a carry-over row)? (d) keep the trigger-coverage check in the MVP example? (e) drop retrieval evaluation (test pairs, `embed_eval`) until the retrieval research? (f) use a local Ollama embedding model for the demo? (g) drop the INCEpTION round trip, with DMW's span editor as the review? (h) one optional plan step before proposing, with STRICT and SUGGEST as two prompt versions? (i) put the regest's ABox into the change set as a few-shot example rather than extracted data? (j) run the equivalence check before proposing, in place of v1's merge-review matching? (k) keep the AI review step as optional? (l) run the demo on a small sample of real RG regests instead of fictional ones?
- **Proposal:** yes to all but (l); fictional data until (l) is answered (AGENTS.md).
- **Answers (Johannes, 2026-10-20,
  [verbatim](sources/johannes-intent-2026-10-20.md#answers-to-q-80-condensing-the-v1-workflow-and-q-81-same-day-verbatim)),
  status per item:**

  | Item | Status | Answer |
  |---|---|---|
  | (a) | decided | Reuse v1's embedding flow: "just use the embedding flow from before, we already have the embedding no need to redo it all, just make sure the transition is smooth". The table and expansion come through the `embedding` package ([vector-search.md V-3](components/vector-search.md#v-3--abbreviation-expansion-is-a-preceding-tool-step), revised; CO-3). |
  | (b) | open | He is not sure v1 had a WebProtégé export; needs the evidence put to him. |
  | (c) | decided in direction | The label list must follow the core ontology, with a contract to generate label lists and ways to adjust them as the ontology changes; the seed itself is not decided ([label-lists.md](components/label-lists.md), Q-88). |
  | (d) | open | He asked what "triggers" means; needs explaining. |
  | (e) | open, proposal rejected | Not "drop retrieval evaluation": he wants a robust setup that errors out less, lets the LLM correct, and checks that annotated text exists. He asked what was meant. |
  | (f) | decided: no | Not a local Ollama model: "why we don't reuse what we have?". Same model and package as v1 (vector-search V-4, revised; CO-3). |
  | (g) | decided: yes | Drop the INCEpTION round trip; reuse what the workflows already rebuilt. |
  | (h) | decided, differently | Not one plan step with STRICT and SUGGEST: two Workflows, modelling mode and extraction mode, both instantiated in the MVP example. |
  | (i) | decided: yes | With the ABox view following Daniel's issue (#115). |
  | (j) | decided in direction | Keep the functionality, condense the merge dialog; a new design for curation, merge and candidate proposals ([curation-ui.md](components/curation-ui.md)). |
  | (k) | decided, differently | An example assistant step that can refer to Workflows, artifacts, steps and Threads, in place of v1's AI review. |
  | (l) | decided: yes | Set up the whole RG store locally; later also on the server in place of v1, but do not replace v1 yet (CO-5). |
- **Status:** partly decided: (a), (f), (g), (h), (i), (k), (l) decided; (c), (j) decided in
  direction; (b), (d), (e) open.

### Q-81 · Reviewed tools on users' PCs by default

- **Context:** item tools run on the host's connector in their own empty folder, with no access to the user's files by declaration and no keys ([processes.md P-5, P-6](components/processes.md#p-5--only-reviewed-tool-versions-run), [ADR-0015](adr/0015-tools-run-on-the-hosts-connector.md)). Q-46 decided that agents get DMW tools only until the PC owner allows more.
- **Options:** (a) `item_tools = "allow"` in the shipped default profile, because only curator-reviewed code runs and it sees only its run folder; (b) `deny` by default; the PC owner turns it on once; (c) ask once at pairing.
- **Proposal:** (c), with (a) preselected.
- **As built (2026-10-20, security review H-1):** `item_tools = "allow"` stays the profile
  default, and the connector asks once per tool **version** instead of once at pairing:
  `[tool_consent] mode = "ask"` (default), `"trusted_projects"` or `"never"`. The owner
  answers with `dmw-connector tools approve` after seeing name, version, author, reviewers,
  runtime and dependencies; an unanswered version fails its turn with
  `tool_consent_required` ([connector.md](components/connector.md#as-built-consent-to-each-tool-version)).
  Johannes to confirm or change the default.
- **Status:** open

### Q-82 · Testing tools before review

- **Context:** a tool proposed by a tool-building Thread cannot run until a curator merges it ([processes.md P-5](components/processes.md#p-5--only-reviewed-tool-versions-run)). Curators would like to see it work first.
- **Options:** (a) merge-then-run only (MVP); (b) a curator's approval of the exact change-set head allows trial runs and runs the tool's declared tests as a check; (c) a WASM runtime that runs unreviewed tools with no file or network access, for trial runs and tests.
- **Proposal:** (a) now, (c) after the MVP, (b) on top of (c).
- **Status:** open

### Q-83 · A shared store for derived data

- **Context:** embedding indexes and expanded texts stay on the PC that made them; another host rebuilds them on a cache miss, which can cost embedding calls ([ADR-0018](adr/0018-curated-artifacts-and-local-derived-data.md)).
- **Options:** (a) PC only (MVP); (b) the connector uploads derived data by digest to a server store, bounded by a quota, and other connectors download it; (c) a team-chosen object store.
- **Proposal:** (a) for the MVP; (b) when two hosts work on the same corpus-scale index.
- **Status:** open

### Q-84 · Corpus-wide similarity search

- **Context:** the MVP index is an exact cosine search bounded by `maximum_index_units` (50,000), enough for examples and ontology terms ([vector-search.md V-5](components/vector-search.md#v-5--indexes-are-derived-data-on-the-hosts-pc)). RG has about 160,000 regests; a corpus may hold a million.
- **Options:** (a) an approximate index library on the PC (usearch, sqlite-vec) behind the SDK's `VectorIndex` port; (b) QLever or NRESE text and vector features, if they offer them; (c) only scoped searches.
- **Proposal:** (a) when a Workflow needs corpus-wide search; until then (c).
- **Update 2026-10-25:** [Phase 2](research/embedding-evaluation.md#phase-2) encoded the whole 72,696-document corpus; its exact index fits in 213 MB. The current 50,000-unit limit is below that corpus size. Raise the limit above 72,696 or remove it, keeping resource checks explicit, before requiring an approximate index for this corpus. This is a proposal, not an accepted spec change.
- **Status:** proposal, awaiting Johannes

### Q-85 · Review progress visible to the team before a decision

- **Context:** on the condensed review page, each reviewer marks units (a term, an item, a duplicate) as OK or "needs change" before approving ([curation-ui.md CU-5](components/curation-ui.md#cu-5--marks-per-unit-verdicts-that-roll-up-into-one-decision)). Marks never count as approval; R-1's decisions still do. A "needs change" note is a comment at once either way.
- **Options:** (a) marks are visible to everyone on the review as soon as they are made, with the reviewer's name; (b) private until the reviewer submits a decision, as GitHub's pending reviews; (c) private, with a per-reviewer switch to share.
- **Input:** (a) gives the team live progress ("Cy looked at 9 of 13"), avoids two curators checking the same unit, and lets a co-curator take over where someone stopped, which is the collaborative point of [2026-10-19](sources/johannes-intent-2026-10-19.md#how-to-notice-dmw-does-better-than-xd-same-day-verbatim). (b) lets a reviewer think before others see a half-formed view.
- **Proposal:** (a).
- **Status:** open

### Q-86 · Few-shot examples with open interpretation questions

- **Context:** an explained example keeps its open interpretation questions as content, for example "Does 'Nirgend. dioc.' belong to Gerold or to the monastery?" ([abox-view.md AB-4](components/abox-view.md#ab-4--open-interpretation-questions-travel-with-the-example)). Daniel records such points as caveats to resolve with the historians later (issue #115).
- **Options:** (a) such an example may be merged and used in prompts, with its open questions shown next to it; (b) it may be merged, but few-shot selection skips it until its questions are answered; (c) it cannot be merged while a question is open.
- **Input:** (a) shows the model how uncertainty is marked, and keeps the historians' pace from blocking modelling. (c) keeps examples clean but stalls the ones that matter most. The selector parameter `open_questions` (`render` or `skip_example`) supports (a) and (b) per step, so a Workflow can still choose.
- **Proposal:** (a) as the default, with `skip_example` available per step.
- **Status:** open

### Q-87 · The graph view of instance data in the MVP

- **Context:** Nico asked for a graphical view where "man zieht an den Knoten und die kommen mit" (issue #115). The ABox view's overview, source and reasoning tabs follow Daniel's viewer; a force-directed graph tab is designed as a second wave ([abox-view.md AB-6](components/abox-view.md#ab-6--working-with-the-view)).
- **Options:** (a) after the MVP; (b) in the MVP, read-only (drag, zoom, click a node to select its statement), about one extra day.
- **Input:** Daniel reviews mainly in his structured viewer, which the MVP view reproduces. React Flow is already in the app for the Workflow view; a force layout needs one small library more.
- **Proposal:** (a).
- **Status:** open

### Q-88 · New ontology terms and the label list

- **Context:** a label list is generated from the ontology by a rule set and adjusted by people ([label-lists.md L-5](components/label-lists.md#l-5--new-candidates-wait-for-a-decision)). When the ontology gains a term the rules select, it can become a label at once or wait for a decision. Measured on v1's main ontology, v1's own written criteria as rules select 451 classes; the hand list chose 166 of them (151 found by the rules).
- **Options:** (a) new candidates wait: they are listed in the review of the ontology change for an include or exclude, in bulk where wanted; (b) they become labels at once, and people exclude what they do not want; (c) per rule set.
- **Input:** (b) would have added about 300 unwanted labels to the main list. (a) costs one decision per new term, made in the same review as the ontology change, which is when the team knows why the term was added. (c) is already possible: the setting `new_candidates` is part of each rule set.
- **Proposal:** (a) as the default of the seed rule sets.
- **Status:** open

### Q-89 · Annual reports in the MVP 2 demo

- **Context:** MVP 2 demonstrates DMW on annual reports for a researcher who studies intangible disclosures ([docs/mvp2/scope.md](mvp2/scope.md), [Johannes, 2026-10-20](sources/johannes-intent-2026-10-20.md#mvp-2-a-second-demo-with-annual-reports-same-day)). The reports are public but protected by copyright, and they name persons. The design keeps PDFs and converted text local (git-ignored `.local/`, a disposable local project), drops chapters about named persons (remuneration report, board members and mandates), and uses fictional content in docs, mockups and tests ([ingestion.md IN-7 to IN-9](mvp2/ingestion.md#in-8--privacy-and-copyright)).
- **Options:** (a) Bayer AG, Mercedes-Benz Group AG and SAP SE, fiscal years 2024 and 2025, German editions, local only; (b) the companies and years the researcher actually studies, if Johannes can name them; (c) English editions; (d) fictional reports only, as MVP 1's seed.
- **Input:** (a) gives three intangible profiles (acquired rights and goodwill impairment; capitalised development costs; human capital) and a ready cross-part link (Bayer 2025's management report section "Immaterielle Ressourcen" and its note 14). Text and data mining for research is allowed (§ 60d UrhG), short quotations too (§ 51 UrhG). (b) makes the demo more convincing for the researcher and changes only `reports.toml`. (d) is safe but does not show the scale problem the researcher has.
- **Proposal:** (a), switching to (b) if the researcher names companies before the build.
- **Status:** decided 2026-10-20: Bayer, Mercedes-Benz and SAP, 2024 and 2025, German editions; copies the companies filed in the Bundestag lobby register are acceptable sources, with the companies' own URLs recorded ([verbatim](sources/johannes-intent-2026-10-20.md#on-the-mvp-2-sources-and-ingestion-as-a-process-same-day-verbatim)). Ingestion itself is to be shown as a DMW process, not only as an external script.

### Q-90 · IFRS taxonomy for research use

- **Context:** the IFRS Accounting Taxonomy (XBRL) is the standard vocabulary for recognised intangible assets. It is not published as RDF or OWL. Its terms of use allow free non-commercial use such as preparing and viewing reports; other uses, for example analysis, data services and products, need a licence from the IFRS Foundation. The EU-endorsed standards texts (Regulation (EU) 2023/1803) may be reproduced within the EEA ([datamodel.md DM-2](mvp2/datamodel.md#dm-2--standards-to-build-on-and-their-licences)).
- **Options:** (a) cite taxonomy concept names only, as identifiers in an annotation property (`ia:xbrlConcept "ifrs-full:Goodwill"`), and quote the EU-endorsed texts; (b) ask the IFRS Foundation whether research use allows importing the intangible-asset part of the taxonomy as an ontology module; (c) take concepts later from companies' ESEF filings, which use them as tags.
- **Input:** (a) is enough for the demo and for alignment later. (b) helps only if the researcher needs the taxonomy's full hierarchy and labels inside DMW.
- **Proposal:** (a) for MVP 2; (b) only if the researcher asks for the full taxonomy.
- **Status:** open

### Q-91 · Figures as structured data in extraction mode

- **Context:** extraction mode records classified annotations (span, label, note) as knowledge data ([knowledge-data.md K-1, K-3](components/knowledge-data.md#k-1--which-thread-outputs-are-data-and-what-stays-a-proposal)). For a figure, the amount, unit, scale and date are only in the note text. Structured values (typed literals, checked by shapes) appear only in the ABox examples of modelling mode ([datamodel.md DM-7](mvp2/datamodel.md#dm-7--one-abox-example-to-show-filling-the-model)). The researcher's questions are partly quantitative.
- **Options:** (a) keep this for MVP 2; (b) add an extraction output contract that writes ABox statements with evidence to knowledge data, checked by the shapes before acceptance (about one more day across module D, the MCP tools and prompts); (c) a tool step that turns annotated table rows into values (number formats, scale from the caption), without an LLM.
- **Input:** (b) is what "filling the model with LLMs" means for figures, and MVP 1 deferred it (v1-workflow-as-processes E2). (c) is cheaper but covers tables only.
- **Proposal:** (a) for the demo; (b) as the next step after MVP 2, with (c) as a helper tool inside it.
- **Status:** decided by D27 (26 Oct, accepted; [decisions-pending-2026-10-26.md](decisions-pending-2026-10-26.md#d27--extraction-modes-that-only-annotate-seed-audit-f03)):
  extraction states instance data with evidence, option (b). Built for MVP 2's "Extract disclosures" on 2 Nov
  (seed-d2-f2).

### Q-92 · Page and position attributes on segments

- **Context:** annual-report segments must lead back to the PDF page. MVP 2 keeps a page map in document metadata (`pages`: PDF page, printed label, start offset), so any span maps to its page without a format change ([ingestion.md IN-6](mvp2/ingestion.md#in-6--metadata-and-pages)). Segments themselves carry only type, ordinal and span (content D-4).
- **Options:** (a) keep pages in metadata; (b) a new document format version with optional attributes per segment (page, bounding box), which a PDF view could use to highlight evidence.
- **Input:** (a) works today and for any corpus with pages. (b) is needed only for highlighting on the PDF page itself; it changes stored documents and the import format.
- **Proposal:** (a) now; (b) when a PDF view with highlighting is wanted.
- **Status:** open

### Q-93 · Probing a model from the web app

- **Context:** a model whose provider does not report a capability (OpenAI and KISSKI report model IDs only; no provider reports client tool use) cannot run a step that needs it until it is probed, observed in a turn or asserted ([capabilities.md, As built](components/capabilities.md#as-built)). Probing is a connector command today (`just connector-probe <route> <model>`), and it may cost one small paid request.
- **Options:** (a) keep probing on the PC only; (b) a **Probe** button in **Go live…** that asks the host's connector to probe (a `capabilities.probe` server message, the host confirming the cost); (c) probe automatically before a first turn.
- **Input:** (c) spends the user's money without asking. (b) is one protocol message and one connector handler; the facts arrive as now, with the source `probed`. Project overrides already cover teams that know their models.
- **Proposal:** (b), after MVP 2.
- **Status:** decided by Johannes 2026-10-20, none of the options as written: "i don't see
  the benefit for a manual process we can show the status somewhere where we have those
  connector information set up in the settings or sth similiar to what T3 code does"
  ([verbatim](sources/johannes-intent-2026-10-20.md#on-reusing-working-components-probing-and-adr-0017-same-day-verbatim)).
  - No manual **Probe** button. Probing is automatic, and its results are cached and saved,
    so a capability that does not change is not probed again (ADR-0017's acceptance).
  - When a route runs out of credit or quota, its status is updated and the turn falls
    back to the next allowed route.
  - Route and capability status is shown on a connector settings and status page, as T3
    Code does.

### Q-94 · Gemini's OpenAI-compatible endpoint and Responses-only OpenAI models

- **Context:** Gemini API turns use Google's OpenAI-compatible endpoint, which Google calls beta; Gemini 3 tool calls need their thought signatures sent back, which the connector does by keeping unknown tool-call fields. Some OpenAI models are served only by the Responses API, which the chat-completions client does not speak ([connector.md, As built](components/connector.md#as-built-providers-and-capability-facts)).
- **Options:** (a) keep the compatible endpoint and chat completions, and add a native client when one falls short; (b) add a native Gemini `generateContent` client and an OpenAI Responses client now.
- **Input:** each native client is one more client behind the same interface, no change to the server. None of the fakes shows a gap; no real key was available to check.
- **Proposal:** (a), and check each with a real key before the MVP 2 sign-off.
- **Status:** superseded 2026-10-20 by ADR-0020: API-key routes go through the GTA
  component, which uses each provider's newest native API with full caching. The
  connector's own TypeScript API clients are removed.

### Q-95 · Carry-over of GTA's capability ideas

- **Context:** [capabilities.md](components/capabilities.md#reuse-from-gta-checked-2026-10-20) says GTA's capability work enters v2 through a carry-over row when the work package is built. It is built: source labels, "no evidence is unknown", connection facts and bounded probes were ported as ideas into the TypeScript connector; no GTA code and none of its static model tables were taken.
- **Options:** (a) add row CO-2 (`legacy/deps/GTA-refactor`, branch `refactor/completion-contract`, ideas only, no code); (b) no row, because no code or data entered.
- **Proposal:** (a), so the source of the rules stays traceable.
- **Status:** superseded 2026-10-20 by ADR-0020. GTA becomes a pinned dependency, so its
  pinned version is the provenance of its capability rules. The ideas that were ported
  before that are recorded as [CO-2](carry-over/carry-over-matrix.md), to be replaced by
  the component.

### Q-96 · Choices made while moving API-key routes to GTA

- **Context:** building ADR-0020 ([connector.md, As built](components/connector.md#as-built-providers-and-capability-facts)) needed three choices the ADR and Q-93 leave open.
- **Choices made, for review:**
  1. **`tools` on API routes.** GTA runs tool calls natively where its probe saw one and
     emulates them otherwise, so every API model can use DMW's tools. The connector reports
     `tools = true` for the whole route (`reported`, like every ACP agent), and the probe
     before the first turn with tools only chooses native or emulated. The server's
     "unknown counts as missing" therefore never blocks an API route on `tools`. The
     alternative, `tools` unknown until probed, needs the server to let a turn through to be
     probed first.
  2. **Fallback routes are a Thread setting.** "The next route the Thread allows" needs an
     order the host chose, since another route can bill another account. `fallback_routes`
     is an ordered list in the Thread's settings, empty by default. **Go live…** offers it
     as an ordered picker (2026-10-19).
  3. **OpenAI strict tool schemas.** 16 of DMW's 18 MCP tool schemas have optional
     properties and so fail OpenAI's strict rules; the Responses API makes them required
     when it can normalize them. GTA's `ToolDefinition` has no `strict` field. Proposed GTA
     change: an optional `strict: bool | None` on `ToolDefinition` that the OpenAI Responses
     adapter sends as given, and `strict: false` when it is `None`, as the Vercel AI SDK and
     Open WebUI now do. DMW would then send its tools unchanged.
     **Done 2026-10-19:** GTA's [pull request 30](https://github.com/HisQu/GTA/pull/30) added
     it (contract 1.1.0); DMW pins that commit and sends every tool with `strict: false`.
- **Proposal:** keep 1 and 2.
- **Status:** open.

### Q-97 · A workspace folder as a tool input

- **Context:** "Ingest text documents" ([own-corpus.md](demo/mvp2/own-corpus.md)) converts a
  whole folder of the host's workspace. A tool input today is one `workspace_file`, which
  the connector copies into the run folder and hashes, so the Thread records the file's
  SHA-256 (Q-81). For a folder, the tool `convert_text_documents` takes the folder's path as
  `text`, reads the workspace the profile opens (`item_tools_workspace = "read"`), checks
  that the path stays inside it, and records each file's SHA-256 in the documents'
  metadata (`source_sha256`). The corpus change set therefore names the files, but the
  tool run's provenance does not.
- **Proposal:** a `workspace_folder` value kind next to `workspace_file`: the connector
  confines the path, copies or hashes every file under it, reports the list with digests
  in the turn, and the SDK exposes it as `input_folder(name)`. Tools then never resolve
  workspace paths themselves. Until then the text-value form stays.
- **Status:** open.

### Q-98 · Who may read, and so pin, a library project

- **Context:** [process-governance.md PG-5](components/process-governance.md#pg-5--modules-a-library-of-generic-items-projects-that-bind-them-by-role) lets a project pin a library's version and run its Workflows without copies. A Thread's host then runs library tools, and the project's members read library items. Today a reference to another project's item is refused (security M-3).
- **Options:** (a) a library is readable by every signed-in user of the server; (b) a library's administrators list the projects that may pin it; (c) a library's members only, so a project's pinners must also be library members.
- **Input:** (a) is simplest and suits a shared HisQu library; (b) keeps control with the library's owners at the cost of one list; (c) mixes membership with reuse.
- **Proposal:** (b), with (a) as a per-library switch for public libraries.
- **Johannes (2026-10-26, JD-2):** "if thigns you bring into a project are visible to everyone then thats fine i think -> that you can pin the libraries that are under your access anyways -> (b) sounds clunky, but we migth just make that configurable setting for the permission system anyways" ([statement](sources/johannes-intent-2026-10-26.md#docker-build-cache-jd-1-jd-2-jd-3-and-gta-access)).
- **Status:** decided (JD-2): whoever can read a library may pin it into a project they can change; everything pinned into a project is visible to its members, libraries reached through a pinned library included; (b) is a library's project rule `pinning_projects`, off by default. Built ([process-governance.md, As built](components/process-governance.md); [accounts.md ST-2](components/accounts.md#st-2--what-is-applied-today-and-the-seams)): one admission in module A for the HTTP routes and MCP; only pins an edit adds or moves are admitted, so pins in place keep working.

### Q-99 · Does retiring an item stop Threads that are already running

- **Context:** [process-governance.md PG-6](components/process-governance.md#pg-6--the-lifecycle-is-an-explicit-state-machine): a retired item never runs. Retiring is also the security stop for a bad tool.
- **Options:** (a) no new turns with a retired item anywhere, including running Threads; (b) running Threads may finish, only new Threads are refused.
- **Input:** (a) makes retirement an effective stop; (b) is gentler but leaves a known bad tool running.
- **Proposal:** (a). A Thread then forks onto the migrated Workflow.
- **Johannes (2026-10-20):** stop running work only when that is the intent; results of running jobs can still be valid; "We need to only sort for bad apples" ([statement](sources/johannes-intent-2026-10-20.md#answer-to-q-99-retiring-and-running-threads-same-day-verbatim)). Merging a result or a new item version never deprecates or retires anything: Threads pin item versions, and only an explicit lifecycle edit changes the state (PG-6).
- **Revised proposal:** (c) two kinds of end. *Retire* (housekeeping: obsolete, merged into another item) refuses new Threads and batch items, and lets running ones finish; their results stay valid. *Withdraw* (a bad apple: wrong or unsafe) is reachable from any state in one change set, stops running Threads and batch items before their next turn, and lists results that came from the item for re-review (PCQ-1) without deleting them. Waits for Johannes's confirmation.
- **Status:** decided (c), Johannes, 2026-10-20 ("Yes please do that!"). Built
  ([process-governance.md PG-6 and As built](components/process-governance.md#pg-6--the-lifecycle-is-an-explicit-state-machine)):
  retiring refuses new Threads and batches with `item_retired` and lets running work
  finish; withdrawing (a new state, with a reason) also stops running Threads and batch
  items before their next turn with `item_withdrawn`, pauses a batch without counting a
  run of failures, and PCQ-9 lists its results for re-review. Who may withdraw (the item's
  curators; project administrators too?) is built provisionally as the item's curators.

### Q-100 · A data namespace per research project

- **Context:** Johannes wants to "modularize within the namespace with more namespaces and named graphs" (Q-77). [ADR-0012](adr/0012-iris-under-one-configured-base.md) gives each installation one base (`…/hisqu/data/` on the hosted server). Projects are kept apart there by `projects/{id}`, by datasets and by named graphs ([identifiers.md](components/identifiers.md)).
- **Options:** (a) one base per installation, as built; (b) a base per project, owned by the project and fixed before its first export, so that, say, the RG project publishes under `…/hisqu/rg-dmw/`. The resolver at `/id` would serve both bases.
- **Input:** (b) makes every IRI function take the project's base. That includes users and software agents, which belong to no project. Two projects would then name the same user differently. (a) needs nothing new.
- **Proposal:** (a) for the MVP; (b) when a second research project publishes on its own.
- **Status:** open.

### Q-101 · Whose account answers a participant's message in a shared Thread

- **Context:** [Q-19](#q-19--when-the-agent-answers-in-a-shared-thread) and [Q-42](#q-42--who-may-write-in-and-host-a-shared-thread-and-whose-rights-the-agent-uses) run every turn of a shared Thread on the host's agent and subscription ([threads T-6](components/threads.md#t-6--whose-messages-the-agent-answers)). Johannes expected participants' turns to be relayed to their own agents ([D-5 reply](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim)). Research AR-1 ([audit §9.1](architecture-audit-2026-10-20.md#91-ar-1-consumer-subscriptions-team-use-and-quotas), audit decision D-7) reports that a consumer login (Claude Pro/Max, ChatGPT Plus/Pro, Google AI) may not answer other people's prompts; the host being present doesn't change that. The citation audit confirms Anthropic's clause; for OpenAI the clause is confirmed and its reach to a team bot is inference ([citation audit](research/literature/ar1-ar2-audit-research-citation-audit.md)).
- **Options:** (a) as built: the host's agent answers every turn, and colleagues' turns may use only DMW's tools; (b) each participant's turn runs on that participant's own connector and agent, with the Thread context relayed. The host route stays for the host's own turns, and for API-key or institutional credentials whose terms allow serving authorised users.
- **Input:** (b) follows C-3 (each user makes their own requests) and Johannes's expectation. The Slack integrations of Anthropic and OpenAI also have each user connect their own account. (b) means a participant without a running connector gets no answer; the turn waits and says so. It touches Q-19, Q-42, overview §3, threads T-6, and fork and hand-off routing.
- **Proposal:** (b). Nothing is built until Johannes confirms.
- **Status:** decided 2026-10-20: (b) ([statement](sources/johannes-intent-2026-10-20.md#answers-on-shared-threads-and-vocabulary-hosting-same-day-verbatim)). Not built yet; it changes Q-19, Q-42, overview §3, threads T-6, and fork and hand-off routing.
- **Built, and accepted 2026-10-29** (J-04, [his words](sources/johannes-intent-2026-10-26.md#tonights-build-terra-reviews-f106-the-dmw-ontology-28-oct-evening), `:1424`): option (b) is [FR-THREAD-4](requirements.md#65-threads-thread),
  built in [threads.md T-6](components/threads.md#t-6--whose-messages-the-agent-answers). "Not built yet" above is history.

### Q-102 · Gemini over ACP on a personal Google login

- **Context:** the connector lists Gemini CLI over ACP (`gemini --experimental-acp`, [connector.md](components/connector.md)); it isn't installed on the build PC. AR-1 says Google forbids third-party wrappers around Antigravity on consumer plans, and the second audit review extends that to Gemini CLI ([audit §9.1](architecture-audit-2026-10-20.md#91-ar-1-consumer-subscriptions-team-use-and-quotas)). Johannes: "Antigravity is also wrapped in T3 i think doing it this way should be safe" ([statement](sources/johannes-intent-2026-10-20.md#a-second-review-of-the-audit-and-gemini-over-acp-same-day-verbatim)).
- **Options:** (a) keep Gemini over ACP for a user's own turns, like Claude Code and Codex; (b) offer Gemini only through the API-key route (GTA, built; the paid tier in the EEA) or an Enterprise login.
- **Input:** the [citation audit](research/literature/ar1-ar2-audit-research-citation-audit.md) (C-S06, C-S32, C-X01) found: Antigravity's FAQ says "Using third-party software, tools, or services to access Antigravity is a violation of our Terms of Service", and that clause names Antigravity only. Gemini CLI's ACP guide describes the mode as "designed for programmatic control, primarily for IDE and other developer tool integrations". No source makes Zed a special exception. Own-user use of Gemini CLI over ACP is an inference from that documentation, not a ruling on DMW. That T3 Code wraps Antigravity is no evidence either way, since T3 is bound by the same terms. The current guide uses `gemini --acp`; the flag reference still lists `--experimental-acp`.
- **Proposal:** (a): the user's own genuine Gemini CLI session, for their own turns only, never for someone else's message (Q-101). Never wrap Antigravity or reuse Google's login directly. When Gemini CLI is installed, use the flag the installed version supports.
- **Status:** open; the evidence supports (a).

### Q-111 · DMW's own data model as a project DMW manages

- **Context:** the term alignment brief named the role `reference_vocabulary`. Lane B had introduced `reference_vocabularies` earlier the same day (`6f9c74f3`), and the helper kept that name ([checks.md TA, as built](components/checks.md#as-built-2026-10-20)). The brief's name came from the design written in chat, without looking up the roles in use. Nothing could catch it: a role is a free string (`RoleName`, a pattern only), defined by its use. A library item reads `{"role": …}` and a bindings artifact binds `roles: {…}`, but nothing declares which roles exist, what each means, or which schema its item follows. DMW's other own terms are in the same position: the process vocabulary (`dmwp:`, ADR-0021), the terms vocabulary (`dmwt:`, `kernel/dmw-terms.ttl`), the artifact schemas (`dmw-bindings/1`, `dmw-reference-vocabularies/1`, …). They are repository files and Python constants, checked by tests, but not by DMW's review, naming rules, term alignment or competency questions. Johannes wants DMW to apply "its own rules also for its own datamodel changes", with the same self-auditing and introspection as the projects it manages ([statement](sources/johannes-intent-2026-10-20.md#term-alignment-as-built-workflows-the-terms-dmws-own-model-same-day-verbatim)).
- **Proposal, a sketch:**
  1. A project "DMW data model", seeded before the library. Its ontology modules are DMW's own vocabularies: `dmwp:`, `dmwt:`, and a role catalogue in which each role is a `dmwp:Role` with a label, a definition and the artifact schemas its item may follow (each a `dmwp:ArtifactSchema`).
  2. It binds its own reference vocabularies by the same role (PROV-O, SKOS, Dublin Core terms, P-Plan, the FCO core), so a new DMW term passes AL-1 to AL-5 like an RG term. A name that matches an existing one ignoring case, `_`/`-` and plural (`reference_vocabulary` against `reference_vocabularies`) is a violation unless it is mapped or explained.
  3. Process shapes for every project: a step or tool reads only declared roles; a bindings artifact binds only declared roles, each to an item of a declared schema. Questions: roles declared but never read, roles read but not declared.
  4. The code pins a release of that project, as it pins the FCO core. The server's Turtle files are exported from it, and a test fails if a role or schema constant in the code is missing from the pinned release. A change to DMW's own model then goes: change set in DMW, review, release, repin in the code.
- **Options:** (a) as sketched; (b) declarations in code only (one role and schema registry module, with a test over the seed items), no DMW project; (c) (b) now, moved into the project as (a) later.
- **Proposal:** (a). It moves where DMW's own vocabulary is decided, so it needs an ADR before it is built.
- **Status:** decided in principle 2026-10-21: (a). Johannes on 2026-10-20 ("DMW kinda becoming a project … managed by the DMW", [verbatim](sources/johannes-intent-2026-10-20.md)) and 2026-10-21 ("the DMW has its own extendable vocab that can be extended by projects in their own namespaces for their own workflows", [verbatim](sources/johannes-intent-2026-10-21.md#verbatim)). An ADR is written before it is built; the core skill `vocabulary-extension` sends proposals for DMW's own vocabulary to that project.

### Q-112 · Model gaps found by extraction, as data

- **Context:** Johannes: whether a new term fails the checks "depends on if it was the extraction workflow or if it was the workflow that asked for suggestions" ([statement](sources/johannes-intent-2026-10-20.md#term-alignment-as-built-workflows-the-terms-dmws-own-model-same-day-verbatim)). The two are separated by construction: extraction mode's "Extract knowledge from the entry" writes annotations to knowledge data with the released model's labels and cannot propose ontology changes. Only modelling mode's "Propose the model change" may propose ontology modules. PS-13 applies to that step; AL-1 to AL-5 apply to every change set that adds terms, whoever made it. RG's `01a15a07…` and `01a15a65…` came from modelling mode. But a gap that extraction finds (a span no label fits) survives only in its prose answer (prompt rules 3 and 6): in chat, not as data.
- **Proposal:** extraction records each gap as structured output: the quote, its segment reference, the nearest label and why it does not fit. Modelling mode's "Find term candidates" can take open gaps as input, and a question lists the gaps no change set has answered. The alignment rules stay where terms are added.
- **Status:** open.

<!-- Q-113 to Q-121: MVP 3, ResearchSpace and source connections (docs/mvp3/scope.md). -->

### Q-113 · What ResearchSpace shows: annotations or instance data

- **Context:** MVP 3 asks for ResearchSpace entity pages of the RG classes and individuals ([mvp3/scope.md](mvp3/scope.md#3--extraction-and-release)). A release today holds Web Annotations: spans classified by labels and class IRIs ([knowledge-data.md K-3](components/knowledge-data.md#k-3--graphs-web-annotation-the-core-ontology-and-prov-o)). The library's extraction step has output kind `annotations` (`server/seed/library/items/steps/extract-knowledge-from-the-entry.json`). There are no individuals to show. v1 extracted instance data (`accepted.abox` in `legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/export/projection.py`). Q-43's decision expects a second kind: "thorough provenance annotations that map completely to the datamodel and come with extraction processes".
- **Options:** (a) annotations only, plus model and source graphs: ResearchSpace shows class pages and annotated segments, no individuals; (b) a second extraction output, instance data, in which every statement names its evidence span and is checked against the shapes, built in MVP 3; (c) (a) in MVP 3, (b) after.
- **Input:** modelling mode already produces instance data as few-shot examples (`output_turtle`), so agents can write it, and the ABox view ([abox-view.md](components/abox-view.md)) is designed to review it. A correction in ResearchSpace ("this date is wrong") only makes sense on statements about individuals; on annotations it can only relabel a span. (b) costs about three days ([build plan M3-4](mvp3/build-plan.md#milestones)).
- **Proposal:** (b), the smallest version: one result per entry, shapes as the gate, per-result curation (per-statement curation later).
- **Johannes (2026-10-20):** DMW's output must be "a full fledged ontology"; build on Daniel's stack (FCO 0.7.0, RGO 0.5.0 with its worked regests) and the other ontologies, with examples for one regest, "or maybe even a full petitioners vitae" ([statement](sources/johannes-intent-2026-10-20.md#the-ontology-as-the-output-and-daniels-stack-same-day-verbatim)). The model side (TBox, shapes, questions, example individuals) is built; the gap is instance data extracted against it, Q-43's second kind.
- **Status:** decided 2026-10-20 ([verbatim](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)): (b), instance data in full. QLever is the store for now, so the HisQu team's proposed setup can be tested; NRESE is being built out to replace QLever later.
- **Plan:** [M3-12](mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release) moves the RG project to the pinned ontology base first; [M3-4](mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release) extracts instance data against it; [M3-5](mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release) releases it to QLever with model and source graphs.

### Q-114 · How a new upstream source version is detected and pulled

- **Context:** RG_data is a Git repository. No declaration grants an item tool network access, and review is the boundary ([processes.md P-4 and the Node runtime](components/processes.md#p-4--where-tools-run)), the server never reaches users' PCs, and tools run on the host's connector (ADR-0015). Today a person updates a local clone and runs the converter (`tools/rg`); the manifest records `source_commit` as the tool reads it.
- **Options:** (a) manual: a person pulls the clone in the host's workspace; the Workflow "Update the source" starts from a human step and the connector reports the checkout's commit, branch and clean state as recorded facts; (b) (a), plus the server checks a configured public HTTPS remote's head (`git ls-remote`, read-only, no credentials) and shows "upstream ahead" on the Sources page; (c) the connector fetches through a built-in operation with network access to the configured remote only, granted at pairing; (d) the server keeps a mirror of the remote and serves it to the connector.
- **Input:** (a) needs no new rights and already gives exact provenance. (b) adds one outbound read-only call on the server and makes "detected" real for public sources. (c) gives the connector its first network right outside agents. (d) puts upstream credentials on the server for private remotes.
- **Proposal:** (b) for MVP 3; (c) when a team wants one-click pulls.
- **Status:** decided 2026-10-20 ([verbatim](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)): no manual pulling. People are connected through the app to their workspace, which updates on demand or, by default, automatically when the source updates. Sources and workspaces live on DMW's own Git instance (not GitHub, which rate-limits), and a user connecting from a new PC finds their work saved in their workspace in DMW's cloud. Source control is a component with clear ownership boundaries that can be swapped later (for example for a source control built on NRESE). This needs an ADR: hosted workspaces, the Git host, and the source-control port.
- **Plan:** [ADR-0022](adr/0022-hosted-workspaces-and-a-source-control-port.md) (proposed); [M3-10](mvp3/build-plan.md#lane-s--sources-and-workspaces) the Git host and the `RepositoryHost` port, [M3-11](mvp3/build-plan.md#lane-s--sources-and-workspaces) hosted workspaces, [M3-1](mvp3/build-plan.md#lane-s--sources-and-workspaces) the source connection with automatic updates. Open parts: Q-122 to Q-125.

### Q-115 · Results anchored to a changed source text

- **Context:** references name exact blobs, so nothing breaks when a corpus changes: an old annotation is still true of the old text (content D-2). The question is whether it carries forward. Today nothing lists what rests on changed segments: the conflict check (reviews R-5) connects items to terms only. The RG update changed 57,326 of 72,070 documents ([walkthrough](demo/rg/README.md#reviewed-source-update-fr-corpus-3)). The saved run on `10600302` no longer matches ([rg-source-update.md](research/rg-source-update.md#saved-runs)).
- **Options:** per anchor, classified as text unchanged, moved, changed or removed: (a) nothing carries forward; everything anchored to a changed document is re-run or kept as historical; (b) anchors whose segment text is unchanged or whose quote is found once are carried forward as a proposed revision (bulk accept by a curator); changed and removed ones are flagged for re-review, re-run or withdrawal; (c) as (b), but unchanged-text anchors carry forward without review.
- **Also open:** may an accepted result anchored to a document version that is not in the current corpus version enter a new dataset version? Proposal: yes, only with a recorded "kept as historical" decision; the dataset version names the corpus version it reflects.
- **Input:** (c) moves data without a person's decision, which the review rules avoid elsewhere. (a) wastes the 14,744 unchanged documents' work and costs model calls. (b) keeps "nothing silently kept or dropped" with one bulk decision for the easy cases.
- **Proposal:** (b). Withdrawal needs Q-78's `withdrawn` state, so Q-78 (b) would be built with it.
- **Status:** decided 2026-10-20 ([verbatim](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)): (b). Frequent source changes should be avoided; better workflows for them (baselines on an NRESE backbone, or Git for old versions) are planned for a later update.
- **Plan:** [M3-3](mvp3/build-plan.md#lane-s--sources-and-workspaces): the impact report, one bulk carry-forward decision, re-review of changed anchors; Q-78's `withdrawn` is built there.

### Q-116 · The unit of the backward direction

- **Context:** [K-8](components/knowledge-data.md#k-8--the-backward-direction-designed-not-built-fr-data-5) and ADR-0014 read DMW's own named graphs back and list statements added elsewhere "never merged". The trial reads ResearchSpace's form code ([RS-4](research/researchspace-trial.md#rs-4--how-an-edit-is-stored-key-input-for-k-8)): forms insert into `http://www.researchspace.org/resource/g/data` and delete without a GRAPH clause, so a correction removes the old triple from DMW's graph and puts the new one in ResearchSpace's graph. Runtime behaviour is pending.
- **Options:** (a) Shape A, the store is the meeting point: reconcile reads DMW's graphs (deletions) and the target's configured edit graphs (insertions whose subject DMW issued), one proposed revision per affected result; an export guard refuses to overwrite a changed graph; (b) Shape B, DMW-generated forms write change records (old value, new value, user, time) into a proposal graph and never touch DMW's graphs; (c) K-8 unchanged.
- **Input:** (c) drops every corrected value as "outside DMW's graphs". (a) needs no product code and keeps ResearchSpace's own editing; it amends ADR-0014's rule. (b) records who and when per edit but needs a form generator for ResearchSpace templates and a new ADR. Comparison in [mvp3/scope.md](mvp3/scope.md#candidate-shapes).
- **Proposal:** (a), pending the trial's runtime check of RS-4; (b) if in-place deletes turn out unreadable.
- **Trial result (2026-10-20, [RS-4](research/researchspace-trial.md)):** on Blazegraph, editing a person's name deleted the four name triples from DMW's graph and wrote the new name, with who and when, into ResearchSpace's shared graph `…/resource/g/data`; no earlier version is kept. On QLever, DMW's graph stayed unchanged, so the person had two names. Re-exporting after an edit puts the old value back beside the edit. So `GET ?graph=<IRI>` alone misses every edit: (a) must read per resource across graphs, and the export guard is needed; (b), forms for DMW's types writing into a graph DMW owns, was not tested.
- **Status:** Decided in principle 2026-10-20; R5 returned 2026-10-21. [ADR-0025](adr/0025-write-back-from-companion-apps.md) (accepted by Johannes, 21 October) makes the backward unit an attributable proposal with explicit additions and deletions against an identified published revision, captured before save and passed through DMW's Workflow, checks and curator inbox. A store diff detects drift only. M3-7 builds the real ResearchSpace capture path; no detection stand-in (Q-127).
- **Plan:** [M3-7a](mvp3/build-plan.md#lane-k--researchspace-as-a-dmw-process) builds now: the library Workflow "Correct knowledge data", result revisions with the editor as author, the export guard. [M3-7b](mvp3/build-plan.md#lane-k--researchspace-as-a-dmw-process) connects ResearchSpace to that step after R5. Building before R5: Q-127.

### Q-117 · Who made an edit in ResearchSpace, and shared login

- **Context:** a proposal from ResearchSpace needs "who, where, when". ResearchSpace records no provenance for form edits; only patterns using `?__useruri__` name the user (RS-4). Q-9 is answered (own accounts, OIDC as an option, provider later); A-6 asks whether ResearchSpace supports OIDC (*pending the trial, RS-5*). Knowledge-data invariant 7: no user name or e-mail in a graph.
- **Options:** (a) the importing DMW user only; the editor is unknown; (b) an account link: a curator links a ResearchSpace user IRI to a DMW user ID; linked editors are named by DMW ID, unlinked ones as an opaque agent keyed by a digest of the IRI; (c) shared OIDC login in MVP 3 (FR-ACCESS-2), so both apps know the same subject.
- **Input:** (a) loses the historian's authorship. (c) is the full answer but is a separate requirement with its own provider choice, about three days, and depends on RS-5. (b) is half a day and survives the move to (c), since the link becomes the OIDC subject.
- **Proposal:** (b) in MVP 3; (c) with FR-ACCESS-2 after it.
- **Status:** Decided in principle 2026-10-20; R4 returned 2026-10-21. [ADR-0024](adr/0024-identity-for-companion-apps.md) (proposed) recommends Hydra as the OIDC engine with DMW accounts, login and sessions retained. Every human edit maps an issuer-qualified, pseudonymous app subject to an active DMW account. Hydra and this identity design were accepted by Johannes on 21 October; live integration and resource validation remain implementation checks.
- **Plan:** [M3-8a](mvp3/build-plan.md#lane-k--researchspace-as-a-dmw-process) builds now: a stable, non-personal subject per DMW user toward a connected app. [M3-8b](mvp3/build-plan.md#lane-k--researchspace-as-a-dmw-process) the sign-in mechanism, after R4.

### Q-118 · Stable IRIs for extracted individuals

- **Context:** if a re-run or carried-forward revision mints new IRIs for the same individuals, an edit made in ResearchSpace attaches to an IRI the next release no longer has. Result IRIs are `{base}/extractions/{thread}/{entry}` ([identifiers.md](components/identifiers.md)); individuals have no form yet.
- **Options:** (a) individuals under their result, `{base}/extractions/{thread}/{entry}/entities/{local}`, new per result; (b) as (a), but a revision (imported, carried forward, re-run on the same entry) keeps the IRIs of what it revises, by a recorded mapping; (c) project-wide entity IRIs `{base}/entities/{uuid}` minted once and reused by later extractions that resolve to them.
- **Input:** (c) is entity resolution, out of MVP 3. (a) breaks the round trip. (b) keeps IRIs stable along one result's lineage and leaves (c) open.
- **Proposal:** (b).
- **Johannes (2026-10-20):** a full petitioner's vita is a possible target ([statement](sources/johannes-intent-2026-10-20.md#the-ontology-as-the-output-and-daniels-stack-same-day-verbatim)). A vita joins one person across many entries, which needs (c), project-wide entity IRIs with entity resolution. (b) does not block it: a later resolution step can link (b)'s IRIs with `owl:sameAs` or replace them by a reviewed mapping.
- **Status:** decided 2026-10-20 ([verbatim](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)): (b), stable IRIs for the same extracted entity. No entity matching in extraction: interpretation (unifying people across entries, a petitioner's vita) is a separate, later layer of rules, axioms and reasoning on top of the extracted data, built as Workflows inside DMW, because historians differ in their approaches.
- **Plan:** [M3-4](mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release) mints individuals under their result; [M3-3](mvp3/build-plan.md#lane-s--sources-and-workspaces), [M3-7a](mvp3/build-plan.md#lane-k--researchspace-as-a-dmw-process) and [M3-5](mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release) keep their IRIs along every revision.

### Q-119 · RG text and data in ResearchSpace

- **Context:** `server/seed/rg/README.md`: everything with RG text "needs DHI permission before publication". ResearchSpace pages are meant to show sources. The store ResearchSpace reads is a copy outside DMW's permission checks.
- **Options:** (a) source graphs carry keys, paths and versions only; pages link back to DMW for the text; (b) source graphs carry segment text when the corpus is marked publishable (a corpus setting, off by default); (c) text always, local stacks only.
- **Input:** (a) is safe anywhere; (b) lets a cleared corpus show its text; (c) risks a copy leaving the PC.
- **Proposal:** (b), off for RG until permission is confirmed; the MVP 3 run stays local.
- **Status:** decided 2026-10-20 ([verbatim](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)): ResearchSpace runs locally for MVP 3, for the demonstration. The DHI's publication is expected soon; until then nothing with RG text leaves the PC.
- **Plan:** [M3-6](mvp3/build-plan.md#lane-r--researchspace-local): a local stack on loopback only; what source graphs carry is Q-126; where the Git host runs is Q-125.

### Q-120 · Which store ResearchSpace uses in MVP 3

- **Context:** ResearchSpace keeps its own configuration in its `default` repository, which must accept SPARQL Update (RS-2). Its official compose uses Blazegraph `2.2.0-20160908`, unmaintained, 3.2 GB heap (RS-1). It has a deprecated QLever repository type; whether QLever works as `default` is *pending the trial (RS-2)*. NRESE passes DMW's exchange ([exchange.md](demo/2026-10-21/exchange.md)). Memory, licence and maintenance are *pending (RS-6, RS-7)*.
- **Options:** (a) Blazegraph as shipped; (b) QLever as `default`; (c) NRESE as `default`; (d) Blazegraph for ResearchSpace, with DMW exporting to QLever and NRESE as well.
- **Input:** the trial decides what works; Johannes decides what is acceptable to run, given "no Java, low RAM" for DMW itself and ResearchSpace being Java either way.
- **Proposal:** decide after the trial's RS-2 and RS-7 results; the plan treats the store as configuration.
- **Trial result (2026-10-20, [trial](research/researchspace-trial.md)):** ResearchSpace v4.1.0 (2025-05-21, AGPL-3.0) runs on its own Blazegraph (image from 2016, no longer developed). QLever works as its store only behind a small token proxy, and keyword search and the Finder come back empty there (they use a Blazegraph-only search). DMW pushes into ResearchSpace through its `/rdf-graph-store` endpoint, which needs Basic auth; the exporter sends Bearer only. Memory with 1 GB heaps after browsing: 1.8 GiB in total with Blazegraph, 1.3 GiB with QLever (the official defaults reserve 8.5 GB). The trial recommends (d): Blazegraph for ResearchSpace, DMW exporting to it as well as to QLever and NRESE.
- **Status:** decided 2026-10-20 ([verbatim](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)): (b), QLever as ResearchSpace's store (the HisQu team is already experimenting with it and reports it works); NRESE kept in mind for later. Work the trial found: the write token (a proxy or the one-line upstream fix) and search, which must use QLever's text search instead of Blazegraph's.
- **Plan:** [M3-6](mvp3/build-plan.md#lane-r--researchspace-local) QLever as ResearchSpace's only store, the token per Q-128; [M3-13](mvp3/build-plan.md#lane-r--researchspace-local) search through QLever's text search.

### Q-121 · What an edit in ResearchSpace may change

- **Context:** a ResearchSpace user can edit any statement in the store, including class labels or new classes, not only instance data.
- **Options:** (a) knowledge-data corrections only; statements about model terms are listed, and a person can open a DMW issue (reviews R-7) from them; (b) statements about model terms become a proposed ontology change set; (c) both kinds, plus ResearchSpace's own new entities as proposals.
- **Input:** (b) bypasses modelling mode's term alignment (AL-1 to AL-5) unless the change set runs the same checks, which it would; but a change set from a store diff has no rationale or evidence. (a) keeps the model where it is designed.
- **Proposal:** (a) in MVP 3.
- **Status:** Decided in principle 2026-10-20; R5 returned 2026-10-21. [ADR-0025](adr/0025-write-back-from-companion-apps.md) (accepted by Johannes, 21 October) routes supported instance corrections through knowledge-data revision review, and schema, mappings and new modelling needs through modelling change sets. Identity changes and competing interpretations need explicit workflows. All changes retain evidence and authorship; using a model predicate on an individual is not itself a model change. No ResearchSpace write bypasses DMW review.
- **Plan:** [M3-14](mvp3/build-plan.md#lane-k--researchspace-as-a-dmw-process): model graphs are read-only in ResearchSpace; a captured statement about a model term starts modelling mode's "Propose the model change" and its checks.

<!-- Q-122 to Q-129: MVP 3 round 2, sources, workspaces and ResearchSpace (docs/mvp3/scope.md). -->

### Q-122 · Where a source's primary copy lives

- **Context:** RG_data's maintainers push to GitHub. Johannes wants DMW's own Git instance so that DMW is not rate-limited by GitHub ([Q-114](#q-114--how-a-new-upstream-source-version-is-detected-and-pulled)). [ADR-0022](adr/0022-hosted-workspaces-and-a-source-control-port.md) (proposed) lets a source repository be a pull mirror or DMW's own.
- **Options:** (a) DMW pull-mirrors the upstream (by webhook, or on an interval set per source); maintainers keep pushing to GitHub; every PC and Workflow fetches from DMW only. (b) DMW is primary: maintainers push to DMW, which push-mirrors to GitHub for publication. (c) (a) now; (b) per source once its maintainers agree.
- **Input:** (a) changes nothing for the RG team and already removes the rate limit, since only the mirror talks to GitHub. (b) makes every push an event at once and lets DMW's checks run before publication, but it moves where the RG team works and needs the push mirror (FR-VERSION-8).
- **Proposal:** (c).
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): DMW's own Git host is primary. GitHub is only a backup mirror, pushed once in a while (not on every change) so the data stays reachable from outside, probably one new `DMW-data` repository under HisQu with subfolders and branches per project and checkout. Designed so GitHub's compute and rate limits are never reached. Creating the GitHub repository needs Johannes's go-ahead.
- **Update, 2026-11-02** (his choice "Download only (Recommended)", `sources/johannes-intent-2026-10-26.md:2356`): the MVP builds the project checkpoint download only, the project's own Git as one Git bundle that readers mirror to their own Git by hand ([ADR-0042](adr/0042-project-checkpoint-is-one-git-bundle.md), built provisionally). "The automatic push mirror comes later, when someone needs it" (requirements §11).

### Q-123 · What a hosted workspace is, and who sees it

- **Context:** Johannes: users on a new PC find "their work saved in their workspace in our cloud" ([statement](sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)). Today a connector workspace is a local folder known to the server by name only ([connector.md CN-3](components/connector.md#cn-3--local-configuration)). ADR-0022 gives it a repository on the server.
- **Options:** scope: (a) one workspace per user and project; (b) one per user across projects; (c) also shared team workspaces per project. Visibility: (i) owner only, administrators have no read route (backups only); (ii) owner and project administrators.
- **Input:** (a) matches permission profiles and Threads, which are per project, and keeps one project's sources out of another. (b) is simpler for someone in one project but mixes sources and rights. (c) duplicates what project content and review are for. Workspaces hold personal notes, so (ii) lets administrators read personal data.
- **Proposal:** (a) with (i); deleted with the account; a configurable size limit. Shared material goes through project content and review.
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): one project is one cloud workspace, shared by everyone working on the project; a user can have several workspaces attached, and a workspace can also hold user-specific data. Merging and syncing between users go through the source-control mechanisms, and adopting each other's changes must be easy: collaboration is a key aspect of the platform.

### Q-124 · Whose connector runs an automatic source update

- **Context:** "Update the source" converts with a reviewed tool, and tools run on a host's connector ([ADR-0015](adr/0015-tools-run-on-the-hosts-connector.md)). Johannes wants updates automatic by default, but a host may be offline.
- **Options:** (a) the source connection names a host (the curator who set it up); the Thread waits until that connector is online, and another curator can take it over; (b) the first online connector of any curator who opted in takes it; (c) the converter runs on the server as a vetted built-in tool.
- **Input:** (a) is predictable and fits shared-Thread hosting (Q-42); it waits while that person is away. (b) never waits but runs on someone's PC without them starting it. (c) contradicts ADR-0015 for item tools and puts conversion memory on the server (C-2).
- **Proposal:** (a) with "take over"; (b) later as an opt-in pool.
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): curators do the final inspection and merge only. Incoming changes, a source update included, arrive prepared in the curator's inbox; users work on their pre-merged states and propose merges; the curator, as with pull requests, sends changes back with comments, accepts them, or makes small fixes, all recorded with provenance (who changed what). Merges can be squashed on the final commit so the ontology is not overloaded, in a standard way that keeps the information and can be expanded to the full change graph later.

### Q-125 · Where DMW's Git host runs for MVP 3

- **Context:** MVP 3 is demonstrated locally ([Q-119](#q-119--rg-text-and-data-in-researchspace)). "Our cloud" means the hosted server, which is in transition. Nothing with RG text leaves the PC until the DHI publishes, and a hosted RG_data mirror and workspaces would hold RG text on the server.
- **Options:** (a) local only for MVP 3: the local stack is the cloud, and two connector data folders stand for two PCs; the hosted server follows the server transition and the DHI's publication; (b) also on the hosted server, with fictional and non-RG sources only until publication.
- **Input:** (a) proves the mechanism without moving RG text. (b) also proves the real network path (TLS, a real second PC), but competes with the server transition.
- **Proposal:** (a).
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): on the server. The RG texts are published on RG Online and DMW works directly with the DHI, who give permission, so RG text may be on the hosted server. The server may pre-merge for user workspaces that need syncing. This replaces Q-119's "nothing with RG text leaves the PC".

### Q-126 · Segment text in exported source graphs

- **Context:** M3-5's source graphs describe document and segment versions ([build plan](mvp3/build-plan.md#lane-x--ontology-base-extraction-and-release)). Q-119 decided that ResearchSpace runs locally and RG text stays on the PC; it did not choose what the graphs carry.
- **Options:** (a) keys, paths and versions only; pages link to DMW for the text; (b) each export target lists the corpora whose text it may receive, empty by default; the local stack lists RG for the demo; (c) text always.
- **Input:** without text a ResearchSpace page shows the statements but not the regest they came from. (b) shows it locally and turns publication into one reviewed setting once the DHI publishes. (c) lets text reach any target.
- **Proposal:** (b).
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): the source graph carries the full text of each petitioner's vita with its hierarchical parts, referenced directly in the graph; linking to a published source is the alternative. Moving text out of the graph later stays possible.

### Q-127 · Building the ResearchSpace side before R4 and R5 return

- **Context:** Q-116 and Q-117 wait for research tasks [R4](research/tasks/2026-10-20-R4-sso-for-a-self-hosted-research-platform.md) and [R5](research/tasks/2026-10-20-R5-provenance-first-write-back-from-editing-layers.md). DMW's side (M3-7a, M3-8a) is built now; the ResearchSpace adapter (M3-7b) and sign-in (M3-8b) need the research.
- **Options:** (a) wait: M3-7b and M3-8b start when the reports are back, and the round-trip test stops before ResearchSpace edits; (b) provisional stand-ins on fictional data and the local stack only, marked "built provisionally": a per-resource read that detects ResearchSpace edits about DMW-issued IRIs and opens a correction Thread in which a person confirms the change before it counts as anyone's answer, and ResearchSpace test accounts linked to fictional DMW users. R4 and R5 then replace them.
- **Input:** (b) exercises the whole path and the export guard against ResearchSpace's real behaviour early; the risk is a stand-in hardening into the design. (a) is cleaner and leaves the ResearchSpace lane untested until late.
- **Proposal:** (b), never shipped as the answer.
- **Status:** resolved 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): R4 and R5 came back ([reports](research/2026-10-21-r4-r5/)), so the ResearchSpace side is built on their results, without stand-ins.

### Q-128 · The ResearchSpace write token: proxy or upstream fix

- **Context:** Q-120 chose QLever. ResearchSpace's Bearer-token repository ignores `mph:writable`, so it cannot write to QLever; the trial put a 15 MiB nginx proxy in front that adds the token ([RS-2](research/researchspace-trial.md#rs-2--the-store-can-researchspace-use-qlever)). A one-line fix in `SPARQLBearerTokenAuthRepositoryFactory` would remove it; it has not been proposed upstream.
- **Options:** (a) the proxy in the local stack; (b) the proxy now, and a pull request with the fix to ResearchSpace; (c) a patched image DMW builds.
- **Input:** (b) also helps the HisQu team's own QLever setup; a pull request is a public contribution, so Johannes decides whether and under whose name. (c) is an unofficial build to maintain.
- **Proposal:** (b).
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): whatever fix is performant and least work; "just make it work". The proxy in the local stack works today and stays; no upstream pull request is needed for MVP 3.

### Q-129 · Which types people edit in ResearchSpace in MVP 3

- **Context:** the trial's Q-RS-3: DMW's types have no ResearchSpace forms; each editable type needs a resource configuration and a form, which M3-6 generates. After M3-12 the types are FCO's and RGO's.
- **Options:** (a) viewing only; corrections in DMW (M3-7a); (b) two or three types, for example a person, a petition and its date, named once M3-12 has mapped them; (c) every class of the instance data.
- **Input:** (b) tests the loop MVP 3 is about at a bounded cost. (c) multiplies forms to check against FCO's patterns. (a) leaves ResearchSpace editing out of MVP 3.
- **Proposal:** (b).
- **Status:** Answered in part 2026-10-21; [ADR-0025](adr/0025-write-back-from-companion-apps.md) specifies generic, shape-driven forms by default for supported instance patterns, plus reusable FCO pattern forms. Every class can have a generated page, but unsupported or ambiguous edits route to DMW with context rather than receive an unsafe writable form. MVP 3 verifies real FCO/RGO patterns and publishes generation coverage; universal editing is not yet demonstrated. This recommendation was accepted with ADR-0025 on 21 October.

### Q-130 · Splitting a change set during review

- **Context:** a curator may want to merge the agreed part of a change set and keep discussing the rest. v1 had no split: one generated TBox was accepted or rejected as a whole, unit by unit only for its entities. v2 merges a change set all or nothing ([content.md](components/content.md), FR-VERSION-4), and [curation-ui.md](components/curation-ui.md) does not design a split. The comparison of 2026-10-20 found it missing; Johannes's parity note asks for v1's choices, which a split goes beyond.
- **Options:** (a) no split: the curator sends back with "split the abbey part out", and the proposer (or an agent in the Thread) makes two change sets; (b) "Move to a new change set" on selected units: one commit removes their statements and items from this change set, and a new change set on the same base adds them, with a link both ways and the discussion of those units moved along; (c) partial merge: merge the approved units only, and leave the rest open on a rebased head.
- **Input:** (a) needs nothing new and keeps "merge all or nothing" simple; it costs a round trip. (b) keeps all or nothing and the review record per change set; it needs unit-level extraction (the same statement grouping the term units use) and fails where units depend on each other (a new class and the property whose range it is), which the conflict check would then report. (c) breaks FR-VERSION-4 and the rule that a decision names one exact head.
- **Proposal:** (a) for the MVP; (b) next, refused with the list of dependent units where a selection is not closed.
- **Status:** decided 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)): (a) for the MVP, as proposed; (b) later, if (a) proves inadequate.

### Q-132 · Public sub-modules for `dmw.content`

- **Context:** `server/src/dmw/content/__init__.py` is 906 lines and exports 406 names. Every other module imports content only through it (contract `content-internals-private`). See [code-structure-2026-10-25.md](code-structure-2026-10-25.md), owner question 2.
- **Options:** (a) keep one package root; (b) a few named public sub-modules such as `dmw.content.corpus` and `dmw.content.process`, with the contract changed to allow exactly those; (c) one root whose `__init__` is generated from per-area lists.
- **Proposal:** (b).
- **Status:** decided 2026-10-25 ([verbatim](sources/johannes-intent-2026-10-25.md)): (b). Built 2026-10-25 as move-only commits: the public sub-modules are `dmw.content.public.*`, and the import-linter contract `content-public-only-outside` allows only those from outside `dmw.content`.

### Q-133 · Readable JSON, separate from the forms that are hashed

- **Context:** Johannes, 2026-10-25: JSON should be readable, with the innermost brackets not split over three lines ([verbatim](sources/johannes-intent-2026-10-25.md)). Today DMW writes repository JSON in one form (`canonical_json_bytes`: sorted keys, two-space indent, every member on its own line, D-4). It also hashes that same form for process content digests (`content_digest`, PS-10). Separately, it hashes in RFC 8785 (`connector_hub/protocol/jcs.py`, `connector/src/protocol/canonicalJson.ts`) and in four more ad-hoc compact forms (`threads/batching/plan.py`, `process/batch_artifacts.py`, `process/skill_rendering.py`, `tools/researchspace-config/reviewed-tool.py`). Exported schemas and `openapi.json` use unsorted two-space indent, saved seed runs use one-space indent, and the web app shows `JSON.stringify(value, null, 2)`.
- **Options:** (a) keep the layout as is; (b) one readable layout everywhere JSON is written for people: two-space indent, sorted keys where the file is stored, and a container that holds only scalars written on one line when it fits in 100 columns; (c) as (b), but any container that fits in 100 columns goes on one line, at any depth.
- **Input:** (c) is the most compact, but small edits re-wrap whole blocks, so diffs get noisy. (b) keeps diffs line-sized. Either layout must stop being an identity: hashes move to RFC 8785 alone, so layout can change without changing any digest. Moving `content_digest` to RFC 8785 changes the stored digests once and needs a digest format version.
- **Proposal:** (b), in this order: one RFC 8785 helper in `kernel` that every digest uses, with versioned migration of the stored digests (`content_digest`, batch plan `scope_digest`) after the batch MVP rows are signed off; then the readable layout as one function per language (Python `kernel`, TypeScript shared), proven by one shared golden file; then each writer switches to it, and a one-time reformat commit per repository.
- **Status:** decided 2026-10-25 ([verbatim](sources/johannes-intent-2026-10-25.md)): (b), as proposed, enforced project-wide by checks. Migration done 2026-10-25 (proposed "do it now, while v2 has only seed and test data"; Johannes: "Yes i agree"), in 4eb80e17: item files are written in the readable layout and `just check-json-layout` covers them; every stored digest over a JSON value is `sha256-jcs:` over RFC 8785, and a `sha256:` one is refused (content D-4); the frozen legacy forms are deleted; every seed was rewritten and repinned.

### Q-134 · Abbreviation expansion changes `et` to `etas`

- **Context:** the current abbreviation table expands the Latin conjunction `et` to `etas`. The [embedding evaluation](research/embedding-evaluation.md#phase-2) found this corruption in the expanded corpus used for retrieval.
- **Options:** (a) retain the inherited table; (b) correct this mapping after historian review; (c) disable all abbreviation expansion.
- **Input:** `et` is common, so the mapping changes many entries. Disabling expansion also discards useful expansions. A table change changes preprocessing identity and requires rebuilding affected vectors.
- **Proposal:** (b), with a small HisQu/Embedding PR and an explicit updated table digest; keep the current recipe until Johannes accepts the correction.
- **Status:** open

### Q-135 · Few-shot vectors cover only the first 128 tokens

- **Context:** the processes seed's [`embed-units.py`](../server/seed/library/items/tools/embed-units.py), lines 79–82, uses one whole-text vector: multilingual MPNet reads only the first 128 tokens. v1 averaged one vector per sub-entry. This differs from Q-80's instruction to reuse the earlier embedding flow.
- **Options:** (a) keep first-128-token vectors; (b) match v1 by averaging sub-entry vectors; (c) use token chunks as in the evaluation.
- **Input:** (a) drops later content; (c) covers long text but differs from v1's semantic boundaries. The seed is being migrated by another package today; this question does not change that tool.
- **Proposal:** (b), through a small HisQu/Embedding PR, followed by a seed update and rebuilt indexes with the new preprocessing identity. Evaluate alternatives separately before replacing the inherited flow.
- **Status:** open

### Q-136 · Long corpus-review actions as durable operations

- **Context:** on full RG (72,696 documents) the impact read, the merge and the bulk carry-forward ran longer than one browser request (M3-9-C6, [click path](demo/mvp3/README.md)). For the demo they keep their synchronous routes, with a ten-minute client limit, a disabled button, and a read-only re-check after a timeout instead of a resubmit; one decision runs per corpus update at a time, guarded in the server process only ([reviews.md](components/reviews.md), As built). The impact read now takes about one second.
- **Options:** (A) durable review operations: a stored operation with identity, progress and result, run in the background, polled by the browser, reconciled after a restart; (B) curator actions as Thread events; (C) in-memory tasks with polling, lost on restart; (D) as built: synchronous routes with guards.
- **Input:** A is a new concept used across the server and needs an ADR. B ties Reviews to Threads and needs workflow and ownership decisions. C can't recover after a restart. D has no cross-process guard.
- **Proposal:** (A) when a second server process or longer actions appear; (D) until then.
- **Status:** open

### Q-137 · Superseded values on ResearchSpace pages

- **Context:** exports never remove a graph (K-7), and QLever's default graph is the union of all graphs (RS-2). After a correction, ordinary ResearchSpace pages show both the old and the corrected value (M3-9-G1 in [build-plan.md](mvp3/build-plan.md), M3-9-C15 in the [click path](demo/mvp3/README.md)).
- **Options:** (a) generated pages read values only from the graphs of the current publication's release (`dcterms:hasPart`); (b) the exporter removes superseded members, with reference counting across datasets; (c) keep the union and mark superseded values.
- **Input:** (a) changes only the generator and keeps every release intact. (b) decides what a target holds and touches K-7.
- **Proposal:** (a).
- **Status:** decided 2026-10-25: (a), built in `3a1508a5`.
- **As built:** generated pages, form reads and suggestions, label paths and Finder use only the named graphs listed by the configured release's `dcterms:hasPart`. Generating for an older release keeps it readable; DMW and the target retain history. Form saves keep their publication target. Individual pages show who, which Thread result and when from release-listed PROV-O graphs. The exporter already lists each result's provenance graph; omitted membership is reported in the generated manifest rather than changing the exporter. M3-9-G1/C15 are resolved; live rendering remains for the rehearsal after merge.
- **Shapes configuration:** ontology modules must be release members; shapes may be supplied separately by item-version IRI or a clearly labelled fixture IRI until M3-9-G2 lands. Manifest and coverage output record those IRIs in `separately_supplied_shapes_graphs`. Separate shapes configure forms without widening value reads.

### Q-138 · Review provenance of seeded items

- **Context:** seed provenance carries item versions and change sets, but no authors, reviewers or approval decisions, so seeded tools show no review. The connector now says so truthfully (M3-9-C16, [seed-compatibility.md](demo/mvp3/seed-compatibility.md)). Recording an approval during seeding would invent a review and was refused.
- **Options:** (1) a real, explicit review by the importing curator, never automatic; (2) show who merged the imported change, without counting it as a review; (3) carry the source project's authors, reviewers and decisions through export and import as external history.
- **Proposal:** keep the truthful display; (3) if historical reviews must be kept. Whether an external review can satisfy local policy is Johannes's decision.
- **As built, provisionally, awaiting Johannes (2026-10-26, package `seed-format`, [seed-format.md](demo/mvp3/seed-format.md), ADR-0027 §7):** (3). Seed exports carry authors, transitions, decisions, original reviewed heads, comments and coverage as external evidence; only an administrator exports or restores it, since it carries emails. The review page shows it apart from local decisions, and it never counts as a local approval. A sent-back recording is replayed with a local `request_changes` decision under the operator's name, carrying the historical reason. Unknown actors become passwordless invited placeholders without memberships; signing up with their email mails a password-reset link, never the account. Matching needs verified email on both sides. Readers other than administrators see actor names only. Still Johannes's: whether external evidence may ever satisfy local policy (recommendation: never; explicit local review).
- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2332)): seeded items never count as reviewed or approved. His [25 Oct question](sources/johannes-intent-2026-10-25.md#L158) (lines 158–160) had gone unanswered.

### Q-139 · Binding an existing import to its source commit

- **Context:** a source connection created after seeding says "imported none", because the seed's import carries no source provenance (M3-9-C5, [seed-compatibility.md](demo/mvp3/seed-compatibility.md)).
- **Options:** (1) import the source normally at the baseline commit; (2) a verified binding: the server converts the named commit and selection and binds only if the result equals the existing import exactly; (3) future seeds carry verified source provenance.
- **Proposal:** (2), with an explicit sample scope; (1) is the route until then. Who may bind, and how a sample counts against a source scope, are Johannes's decisions.
- **As built, provisionally, awaiting Johannes (2026-10-26, package `seed-format`, [seed-format.md](demo/mvp3/seed-format.md), ADR-0027 §7):** (3) for new seeds. A seed's corpus evidence names the repository, exact commit, converter pin, selection (`all` or keys) and payload and segmentation digests. The server checks the digests, keys, metadata, segmentation and the merged converter version, then records the evidence with a normal merge. It does not rerun the converter, so the derivation stays a claim. A later connection takes the commit as its baseline only if the repository matches, the mirror has the commit, the preparer checked it and the evidence belongs to the corpus's current import. A sample keeps its scope: it stays `update_available`, and its next full import starts without an old commit. Existing seeds are not repaired; (2) stays a separate path and (1) stays available. Still Johannes's: who may bind, and how a sample counts against a source scope.
- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2333)): whoever may import into a corpus may bind it to its source commit; a sample never counts as the whole source. This follows his [25 Oct choice of (3)](sources/johannes-intent-2026-10-25.md#L162) (lines 162–165).

### Q-140 · Who may own a continuing grant to a private repository

- **Context:** Johannes asked for a GitHub connection, built modular so other providers can follow (27 Oct, point 5, [verbatim](sources/johannes-intent-2026-10-26.md)). [ADR-0035](adr/0035-external-connections-and-a-github-app.md) builds it provisionally: a GitHub App, a person's own connection, and a binding of one repository to one project's source. The research report's H-01 (`.local/ux-review/oauth-integrations/report.md` §1.3, §6) leaves to Johannes whether a source may instead rest on a **project's** grant, which outlives the person who made it.
- **Options:** (a) person-owned only: a source stops when its connecting person is disabled, loses `manage_curators` in the project, or disconnects (as built); (b) a project grant on the App installation, recorded with the authorizing person and the project, run by a service actor whose eligibility A decides; (c) both: person by default, a project grant where the repository's owner approves the project's audience and unattended processing.
- **Input:** (a) is the safe default and needs no new role. (b) and (c) need an accepted management action, a service actor for update Threads (today the caller hosts them, D-18, Q-124 (a)) and a rule for who may disconnect. For RG_data and Ontology-Development the report recommends (c) only when the HisQu organisation approves the project's audience.
- **Proposal:** (a) now; (c) once Johannes names who approves a project grant and who hosts its update Threads.
- **As built, provisionally, awaiting Johannes (2026-10-27, package `github-connection`):** (a). `ConnectionOwnerKind.PROJECT` exists and every path refuses it. Binding a repository is the importing person's consent to copying it for the project's members, and the Cloud form asks for it explicitly.
- **Status:** decided for now, 2026-10-27 ([his words](sources/johannes-intent-2026-10-26.md#L684), lines 684–687: “Agree”): (a); (c) waits for the HisQu repository owners' agreement, then who approves a project grant and hosts its update Threads.

### Q-141 · Which end-to-end scenarios v2 must pass

- **Context:** Q-27 asked which end-to-end scenarios must pass for v2 and who signs them off. The
  MVP's sign-off is settled: Johannes and Patrick together (20 Oct,
  [verbatim](sources/johannes-intent-2026-10-20.md#verbatim)). Q-27 closed on 2026-10-29 with the
  quality targets only (requirements §7), so the scenarios move here.
- **Input:** the consolidation's W-42 ("live acceptance at one commit") runs one scripted round per
  wave; NFR-1's live rounds already script connect a PC, start a Workflow on an entry, review and
  accept.
- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2329): “yes we already agreed on 3”): three end-to-end runs, one per 20 Oct acceptance criterion, walked by Lotta or Patrick; UC-1 to UC-10 run alongside as a non-blocking regression list.

### Q-142 · The FAIR details of NFR-2

- **Context:** NFR-2 asks that the whole process follow FAIR: every version, Workflow, Thread
  and dataset has a persistent identifier, metadata and a licence, and is retrievable. Its
  details sat in Q-27, which closed on 2026-10-29 with the quality targets only (J-03); the
  FAIR details were not part of them. Public resolution of IRIs is Q-34's own question.
- **Open:** which metadata each kind carries, under which licence by default, and how a
  version stays retrievable once its project is archived.
- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2331): “yes”): CC BY 4.0 by default, changeable by the project before first export; released and exported things open to everyone and remain retrievable after archival. Metadata follows Dublin Core and DCAT; work in progress requires project access (Q-34).

### Q-143 · Recorded-history replays (D-13)

- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2330)): keep the built replay behaviour; only installation administrators may mark recorded-history replays, SHACL violations do not block those replays, and an inconsistency still blocks.

### Q-144 · NRESE November goal

- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2334)): confirm the reversible NRESE-backed RDF profile for data model checks and ResearchSpace publication, with text/vector search qualified separately; start the 2-day probe once Q-141's MVP runs pass.

### Q-145 · Turn-status design

- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2308), lines 2308–2313): the turn record alone writes status through one allowed-moves table; the first result is kept and blocks later starts. All three defaults accepted: rehearse then upgrade stored records once at startup; add direct failed edges for server-ended unsent turns; report and leave old finished records without results alone.

### Q-146 · HisQu/Embedding licence (E-1)

- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2315), lines 2315–2320): Apache-2.0.

### Q-147 · Step condition ownership (D-10)

- **Status:** decided 2026-11-01 ([his words](sources/johannes-intent-2026-10-26.md#L2315), lines 2315–2320): (b), the condition belongs on the review step itself.

### Q-148 · Who decides contested items in the ontology slicer's gold set

- **Context:** the ontology slicer (ontology compaction, haiu's method in DMW) is measured against a gold set. Some
  items are contested, for example `Weihe Aufschub` against `Weihe Beschleunigung`, `Entsendung`, and entries with no
  event (`.local/ux-review/ontology-compaction/report.md`, Q-OS-4).
- **Options:** (a) Johannes; (b) Daniel; (c) the historians.
- **Input:** Johannes, 27 Oct: "This will be discussed if we get a good overview over what our tool does and understand
  and own it, then we ll discuss these cases with the historians. So first finish that." (`:835`). The builder prepares
  `questions-for-historians.md`.
- **Proposal:** (c), with the prepared questions, once the slicer is finished and its before-and-after measurement
  stands.
- **Status:** deferred by Johannes until the tool is finished

### Q-149 · When the process ontology's 2.0.0 ships

- **Context:** F29 says "adding: minor; removing or changing meaning: major". On 29 Oct Johannes chose "(b) collect the
  breaking changes into one 2.0.0 that ships together with the SHACL change" and asked "Collect some more, what are the
  changes right now?" (`:1722`–`:1724`). The candidates so far are selector kinds and `dmwp:modelUse` as terms instead
  of strings, plus the P-9 and ADR-0026 gaps (relay, 29 Oct about 15:50). `dmw-process.ttl` is at `1.2.0-dev`.
- **Options:**
  - (a) Ship 2.0.0 once the listed candidates are built.
  - (b) Ship at a fixed date with what is ready.
  - (c) Keep collecting until a named feature needs a breaking change.
- **Input:** a major release is his. Stored data that uses the changed terms needs a migration, proven on a
  disposable copy, because the server database is permanent.
- **Proposal:** (a). The orchestrator brings him the list with each change's migration when it is complete.
- **Status:** open (collecting)
