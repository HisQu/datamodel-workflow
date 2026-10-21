# DMW v2: architecture and code audit, 2026-10-20

**Status:** audit for Johannes, not a decision. Baseline commit `bd9e84da` (branch `v2`).
**By:** Claude (Opus 5.5) with seven GPT-6.1-Sol review agents. Each agent audited one slice
read-only and wrote a detailed report with `path:line` evidence. Those seven reports are
in `.local/audit-2026-10-20/` (git-ignored). This document merges them, removes
duplicates, checks the most important findings against the code, and adds my own view.

| Slice | Detailed report |
|---|---|
| Server architecture, ownership, abstraction levels | `01-server-architecture.md` |
| Threads, runner, connector hub, live updates | `02-threads-runtime.md` |
| Project content, versioning, checks, knowledge data | `03-content-versioning-data.md` |
| Connector, tool runtime, tool SDKs, converters | `04-connector-tools.md` |
| Frontend | `05-frontend.md` |
| Configuration, errors, logging, performance | `06-crosscutting-performance.md` |
| Docs vs code, scope, decision governance | `07-docs-scope-governance.md` |

"Confirmed" below means the code path shows it, and in most cases a small probe with
fictional data reproduced it. No real data, database, provider or secret was touched.

---

## 1. The short version

1. **The skeleton is good.** The four modules are real. All 20 import contracts pass.
   No module reads another module's data. Explicit state machines are used almost
   everywhere. External libraries sit behind adapters. Paid agent calls are not
   repeated on an ordinary reconnect or restart. Files stay small. This is not v1's
   mess, and it does not need a rewrite.
2. **The guarantees the design promises are not yet true at the edges.** The log,
   Git and the journal are each sound inside themselves. Things break **between**
   them: between Git and MongoDB, between the Thread log and the proposals or
   extractions it triggers, and between a check and the write it guards. The same
   few patterns cause most of the high findings (§3).
3. **The host-PC trust boundary is weaker than it looks.** In a shared Thread, other
   people's messages steer an agent on the host's PC. Workspace settings still load,
   two approval rules can be bypassed, and the tool "sandbox" is a guardrail, not
   isolation (§4, AUD-14 to AUD-17).
4. **The domain core is the thinnest part (§4.9).** The server's ontology code is
   about 1,000 lines, all reads. Annotation review can't correct a span in the source.
   Nothing measures whether one Workflow version beats another. There is no
   corpus-wide execution. The consistency check misses contradictions that OWL 2 RL
   defines. The conflict check doesn't see extracted annotations. Meanwhile the supporting machinery (accounts 6.7k lines,
   process items 4.5k, the connector hub 3.4k, the API 10.8k) is large and polished.
   What makes DMW better than eXtreme Design is the expert's bottom-up loop, and that
   loop is the least proven part (§6.2).
5. **The process repeats a v1 risk.** About 114k lines of runtime code were written
   in two days. Eight ADRs are built but not accepted. MVP 2 and ADR-0021 (the process
   library as an RDF data model) started before MVP 1 was signed off. The v1
   retrospective names "scope grows mid-build" and "orchestration overhead outgrew
   the work" as why v1 stalled. Still, there are real differences from v1: frozen
   requirements, enforced boundaries, and small commits at the end (§6.5).

**My recommendation in one line (as first written):** freeze new platform features. Fix the five or six
integrity and trust bugs that a demo can hit. Then spend the next week on one
complete bottom-up journey with a real historian, and on a short decision docket for
Johannes.

> **Johannes decided otherwise on 2026-10-20** ([verbatim](sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim)):
> no freeze; the agreed scope is built in full, sequenced rather than cut. ADR-0021 is
> accepted in full: SHACL/RDF is the semantic gate, and Pydantic and the definition
> checks are syntactic only. Configuration stays "to the core", with one owner per
> setting and no split brain. Starter examples, pinned to versions, replace a gold set.
> MVP 2 is shown as a preview, built for real and not mocked. Where §6 and §7 below
> argue otherwise, they are kept as the record of what was weighed. §8 lists the
> decisions, and §9 adds the research results.

---

## 2. What is good (so it is kept)

- **Modular monolith, enforced.** One process, four modules, a kernel, and an API
  layer that only composes them. Import-linter checks the direction and the private
  internals. Collections are prefixed by their owner.
- **Explicit state machines** for users, sessions, invitations, connectors, tokens,
  Threads, turns, offers, change sets, extractions, exports and native workers
  (`kernel/state_machine.py`).
- **The Thread log is a sound sequencer.** It inserts with a unique `(thread, number)`
  index and retries, with no counter to leave gaps. Runner decisions append
  conditionally. The runner's decision function is pure and tested.
- **Paid calls are handled carefully.** The turn is journaled before it is
  acknowledged, provider contact is recorded before the call, and results are
  replayed until acknowledged. When unsure, recovery says "possibly billed" instead
  of retrying.
- **Fixed versions in Git are done well.** Blobs and trees are reused, refs are
  updated with an expected value, and triple diffs are real (RDFC-1.0 canonicalisation
  of blank nodes; reformatting shows no change).
- **The check engine is a real seam.** `kernel/checks.py` uses plain request and
  result types, so NRESE can implement it.
- **One error registry.** Python `ErrorCode` generates
  `schema/error-codes.schema.json`, which generates the connector's table. The
  ordinary HTTP → frontend error path is consistent.
- **Generated wire contracts** for the connector protocol and the live socket, with
  runtime validators that work under a strict CSP.
- **GTA reuse.** The duplicate provider clients were removed and a boundary check
  keeps them out. This is NFR-17 working.
- **Honest records.** Walkthroughs, timings, failure records and "resolved by
  implementation" notes are candid.

---

## 3. The five root causes behind most high findings

Most high-severity findings across the seven reports come from five patterns. Fixing
each pattern once, as a primitive, is cheaper and safer than fixing 30 individual bugs.

### RC-1 · Effects outside the authoritative record aren't durable or idempotent

The Thread log, Git and the connector journal are each authoritative. The effects that
follow from them are not: extraction intake, annotation proposals, tool proposals,
change-set state, export receipts, oversized results.

- The event bus catches and only logs handler errors. A step can succeed while its
  extraction or proposal never happens, and the Thread shows no problem. Nothing
  replays it after a restart. (SA-01, C-13)
- Replaying a completed entry creates a second proposal, because a proposal's origin
  is metadata, not an idempotency key. (SA-02, C-13)
- A merge publishes Git, then writes MongoDB. A concurrent send-back leaves the
  content merged in Git but recorded as `sent_back`, and a merge retry is then
  refused. A corpus merge interrupted between Git and MongoDB can't be recovered at
  all. (BD-02, BD-04)
- libgit2's multi-ref "transaction" applies refs one by one. It is not crash-atomic,
  although the code and spec say it is. (BD-01)
- A partial export loses the receipts of the graphs that already succeeded. (BD-16)
- An agent answer larger than the frame cap is dropped for good after the paid call.
  (CT-06, CT-20)

**One fix:** an *operation/effect journal*. Every cross-store operation or downstream
effect gets a stable identity, such as `(thread, entry, destination)` or
`(change set, operation)`. The receiver either returns the existing result or creates
it. A reconciler runs on startup and periodically, and failures become visible
problems in the Thread or the review. This is a small mechanism on the existing
stores, not a job engine.

### RC-2 · Guard, then unconditional write

Many commands load state, check it, then write without tying the write to the state
they checked.

- Two people answer one human step. Both answers commit, and the Thread can never be
  read again (`thread_log_invalid`). (C-02, reproduced)
- A message is checked as LIVE, the Thread closes, and the message lands after the
  close. (C-03)
- A host offer is marked accepted and the old host's sessions are closed **before**
  the log entry that makes it true. (C-05)
- The corpus base check is a preflight. An import in between can produce two
  documents with the same key. (BD-05, reproduced)
- Item-ID registration in two projects at once. (BD-13)

**One fix:** a *command primitive* for state-dependent writes: load, authorise,
validate, then append against the revision you checked; on contention, reload and
re-check. Runner decisions already do this. Use the same primitive for messages,
answers, host changes and merges.

### RC-3 · Checks validate the parts, not the result

- The merge gate checks the proposal's head. The merge then builds a new tree from
  the **current** `main` plus the proposal. Two proposals that each pass can merge
  into an inconsistent model. Reproduced: both `pass`, the second merged, and the
  merged model failed consistency. (BD-03)
- The conflict check compares base with proposal, never the final combined model, and
  it only walks Git items, not extracted annotations. (BD-14, DG-04)
- A built-in `run_checks` step resolves the change set's current head when it runs,
  not the frozen head. (C-17)

**Fix:** bind checks and acknowledgements to `(target head, proposal head, candidate
tree)`. Or, simplest for the MVP, require a proposal to be refreshed onto current
`main` before it can merge.

### RC-4 · Bounds checked after the allocation; heavy work on the event loop

- Triple, inference and quad limits are checked **after** parsing, reasoning or
  building the package. Time limits are checked between operations, so one query or
  reasoning call can run indefinitely. Worker queues are unbounded. (BD-07, CC-02)
- Dataset packaging, hashing and serialisation run synchronously on the async loop.
  A fictional 100,000-quad package blocked the loop for 0.34 s, and export builds
  both N-Quads and TriG. (CC-01, BD-09)
- Each project query loads every extraction record. (CC-03)
- Each runner load reads and folds the **whole** Thread history, and once more for
  every subscribed browser. Forks walk their ancestors one read at a time. Over a
  Thread's life the total work grows roughly quadratically. (C-14, CC-04)
- The connector journal clones, pretty-prints, fsyncs and renames the whole file on
  every transition, and grows forever. (CC-05)

**Fix:** admission before allocation; streaming and spooled exports; a killable worker
process for checks where hard limits matter; a verified checkpoint plus tail fold for
Threads; an append-style journal with compaction. **Rust is not the answer** to any of
these. They are dataflow problems, not language speed.

### RC-5 · Best-effort work sits on the critical path, and errors change meaning

- Appending an entry awaits every browser socket in turn, with no deadline. One
  stalled browser holds the per-Thread lock, delays the connector's acknowledgement
  and blocks other viewers. (C-06, CC-06)
- Live backfill asks for 1,001 entries but the read clamps to 200. A 701-entry Thread
  sends entries 1–200 and then claims it is at entry 701. (C-07, confirmed:
  `reads.py:143` against `maximum_backfill_entries = 1000`)
- A MongoDB outage turns into "invalid token" (upload auth, MCP grant) or a 4401/4403
  socket close (sign-in or access failure). The browser then stops retrying.
  (SA-03, CC-08)
- `LiveHub._send_state` drops every `DmwError` silently. FactStore, editor catalogue
  and item-name failures become "no data". (CC-12, FE-05)

**Fix:** bounded per-connection send queues with deadlines, so a socket is never
awaited inside a durable write. Catch only the expected authentication codes and let
everything else through the common problem path.

---

## 4. Consolidated findings

Severity: **H** = an integrity, provenance, security or liveness guarantee can fail;
**M** = a material reliability, scaling or maintainability gap; **L** = local. The
"Source" column gives the IDs in the detailed reports.

### 4.1 Fix before or at sign-off (small, and a demo can hit them)

| ID | Sev | Finding | Source | Size of fix |
|---|---|---|---|---|
| AUD-01 | H | **Connector can act on another connector's turns.** `turn.finished`, `turn.progress` and `agent_session.closed` skip the ownership check. `TurnResults.accept` receives `connector_id` but never compares it with `turn.connector_id`. | C-01 | Small: one central ownership check per message. |
| AUD-02 | H | **Read/search with no locations is approved.** `permissionAnswers.ts:51`: `[].every(...)` is `true`. | CT-04 | One line: fail closed. |
| AUD-03 | H | **Two answers to one human step corrupt the Thread for good.** | C-02 | Medium: conditional append (RC-2). |
| AUD-04 | H | **Live backfill stops at 200 entries** and then says it is at the head. | C-07 | Small: page until the head. |
| AUD-05 | H | **A fork at a waiting human step cannot continue**; re-requesting it makes the log invalid. | C-10 | Small to medium. |
| AUD-06 | H | **A pinned ontology module is read at the bound version, not the pinned one.** Selectors keep only the item ID. This is a silent provenance error. | C-09 | Medium. |
| AUD-07 | H | **Unsaved drafts are lost** when closing the Workflow editor, a step drawer, or a form that was saved once. | FE-01 | Small. |
| AUD-08 | M | **The agent answer points to the request entry, not the finish entry**, which breaks save-as-Workflow wiring. | C-11 | Small. |
| AUD-09 | L | **Typed-segment selector duplicates nested matches**, doubling downstream work. | C-19 | Small. |

If any of these can't be fixed in time, show them to Patrick as known limitations
rather than finding them live.

### 4.2 Integrity and provenance (next 1–2 weeks)

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-10 | H | RC-1: no durable effect identity. Duplicate or missing proposals and extractions; Git/Mongo merge split-brain; corpus merge not recoverable; libgit2 transaction not crash-atomic. | SA-01/02, C-13, BD-01/02/04, BD-16 |
| AUD-11 | H | RC-3: merged result never checked; two passing proposals can make an inconsistent model. | BD-03, C-17 |
| AUD-12 | H | **OWL 2 RL consistency gives false passes.** `prp-npa1`, `prp-adp` and `eq-diff3` all returned `pass`. The hand-written contradiction rules are a subset of RL. Until the subset is complete, report "incomplete", never "pass". | BD-06 |
| AUD-13 | H | **Extraction graphs aren't stable across mapping changes.** The same extraction IRI serialises to different bytes after a mapping change, and dataset releases can PUT different bytes under the same graph IRI. This breaks NFR-4. | BD-08 |
| AUD-14 | H | RC-2 elsewhere: message after close, host-offer effects before the log, corpus base race, cross-project item-ID race. | C-03, C-05, BD-05, BD-13 |
| AUD-15 | H | **Built-in tool turn claimed before a crash stays open forever**; no reconciler covers server-owned DISPATCHED turns. Online connectors that never answer can keep a Thread busy forever. | C-04, C-15 |
| AUD-16 | H | **Streamed agent text bypasses secret screening.** Only the final message is redacted; progress deltas are broadcast and kept raw. | C-08 |
| AUD-17 | M | Tool turns aren't handled consistently by save-as-Workflow, history preambles and provenance; each consumer branches on agent types. | C-18 |

### 4.3 Host-PC trust boundary (before anyone but the developers runs tools or shares a Thread)

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-18 | H | **Workspace configuration loads into the agent.** Claude ACP 0.93 uses `settingSources: ["user","project","local"]`, and DMW passes only cwd and MCP. A dedicated `CLAUDE_CONFIG_DIR` does not stop project hooks or MCP. `restrictive_mode` is optional. | CT-02 |
| AUD-19 | H | **A write to the agent configuration folder can be approved via an in-workspace alias.** Membership is checked on the resolved path, the deny-list on the lexical one. | CT-03 |
| AUD-20 | H | **Tool runtimes are trusted-code guardrails, not a sandbox.** Node permissions and Python audit hooks are documented by their own projects as not a security boundary. ADR-0020 says tool networking is blocked; the code does not block it. | CT-01, CT-12, CT-13 |
| AUD-21 | H | **Starting a second connector (another server) deletes the first one's live session and run folders.** Locks are per server; the folders are global. | CT-07 |
| AUD-22 | H | **ACP setup and close RPCs have no timeout**; a hung adapter blocks a turn and shutdown forever. Unhandled rejections after journal failures. | CT-05, CT-08, CT-24 |
| AUD-23 | M | **Usage per call is incomplete (FR-CONN-7).** Paid probes leave no usage record; ACP usage is per prompt; failed or cancelled API calls are mostly unrecorded; a GTA call can still be sent after cancellation. | CT-10, CT-11 |
| AUD-24 | M | **Startup opens real agent sessions to probe models**, against the connector spec's initialise-only rule. | CT-18 |

**Plain-language consequence:** today, a shared Thread lets every participant steer an
agent that runs with the host's workspace settings and hooks. Tool consent protects
against *unreviewed* tools, but a reviewed tool still runs with the PC owner's full
rights. That is acceptable for a developer demo, as long as consent says it plainly.
It isn't acceptable for a team of historians on their own laptops.

### 4.4 Performance and resource bounds

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-25 | H | RC-4: post-hoc limits, unbounded worker queues, uninterruptible checks. | BD-07, CC-02 |
| AUD-26 | H | Exports and packaging block the event loop; both formats are built in memory. | CC-01, BD-09 |
| AUD-27 | H | Full-history reload and fold per runner step and per subscriber; ancestor walk per fork. | C-14, CC-04 |
| AUD-28 | H | Connector journal rewrites the whole file on every transition, with no retention while running. | CC-05 |
| AUD-29 | H | Live fan-out on the durable path; snapshots never evicted without viewers; a huge `message_index` makes a huge allocation. | C-06, C-12, CC-06, CC-07 |
| AUD-30 | M | Corpus update parses every stored document; history reads are eager up to 100,000 commits; review lists are N+1; the "to review" filter is applied after the page limit. | BD-11, BD-12, BD-15 |
| AUD-31 | M | Frontend: 1.63 MB main bundle (389 kB gzip) because routes load eagerly; no virtualisation for long Threads; no shared query cache, so review cards each fetch the member list. | FE-08, FE-13, FE-14 |

The RG import (72,070 entries, 37 minutes) is the only scale measurement. There is no
shared, repeatable synthetic workload yet. Build one before choosing optimisations.

### 4.5 Error model and observability

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-32 | H | **Log redaction checks field names only.** Exception messages and causes go to the log verbatim, so a driver or parser error can carry prompt text. Tool stderr is logged raw. | CC-11, CT-19 |
| AUD-33 | H | Dependency failures become authentication failures (upload, MCP, live socket). | SA-03, CC-08 |
| AUD-34 | M | MCP HTTP refusals aren't RFC 9457; tool exceptions aren't logged; the problem ID isn't the HTTP request ID. | CC-09 |
| AUD-35 | M | No end-to-end correlation: native workers lose request context, WebSockets have no request binding, connector logs lack Thread and step IDs. | CC-10 |
| AUD-36 | M | Frontend: the live connection state has no consumer, so a refused socket looks healthy. Several failures become `null` or blank panes. | FE-04, FE-05 |
| AUD-37 | M | Malformed JSON in a complex `DMW_*` variable escapes as `SettingsError`, bypassing the structured configuration failure. | CC-14 |

### 4.6 Abstraction levels, ownership, modularity

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-38 | M | **Public surfaces are too wide.** `dmw.content` exports 256 names (66 with no direct consumer), including raw `ChangeSetService`, `WriteFile` and `RemoveFile` beside the reviewed operations. A caller can bypass review legally. Threads exposes its storage and records; Knowledge exposes its concrete store. | SA-04, SA-05, SA-09, SA-13 |
| AUD-39 | M | **Authorisation lives in routes, not services.** Review services take caller-supplied coverage and grants; extraction curation trusts its caller. MCP and new callers must remember to re-check. | BD-10, SA-08 |
| AUD-40 | M | **Durable domain types import the connector wire protocol** (`threads/domain/turn_entries.py`), so stored history follows transport evolution. | SA-07 |
| AUD-41 | M | **The database port is driver-shaped, not domain-shaped.** It speaks Mongo query syntax. Threads, Knowledge and Accounts bind to concrete repositories, so their crucial recovery tests need MongoDB. Content shows the better pattern, with an in-memory fake. | SA-06, BD-17 |
| AUD-42 | M | **Typed escape hatches around the state machines.** `turns.py` `transition(changes=...)` can overwrite the computed state. | SA-11 |
| AUD-43 | M | **Duplicated rules across languages and doors.** Competency-question selection exists twice (MCP and preparation). Prompt, skill and graph rules are repeated in the frontend. The review and knowledge-data decoders are hand-written beside the generated OpenAPI types. | SA-08, FE-06, FE-19 |
| AUD-44 | M | **Frontend features import each other's internals.** There are 83 cross-feature imports over 32 feature pairs, with no boundary rule. | FE-12 |
| AUD-45 | M | **The agent-runtime port covers only `run`.** Probe, admission, session ownership and runtime selection are ACP-specific. This matters for Johannes's "replaceable by T3 later" wish (ADR-0019). | CT-16 |
| AUD-46 | M | **Inconsistent layer vocabulary** per module (`domain/service/persistence` vs `model/project/records/services`). Flat folders of 20–24 files in `threads/service`, `content/process` and `accounts/service`. `kernel/config.py` is 770 lines. | SA-14 |
| AUD-47 | L | Missing import-linter contract for pygit2; no layer contracts inside modules; no collection-ownership check. | SA-10 |
| AUD-48 | L | Copied corpus I/O, hashing and memory helpers across the three converters; the two tool SDKs drift. | CT-22, CC-18 |

### 4.7 Configurability

"Configurable to the core, no hardcoded defaults" is **partly true and partly
over-applied**:

- **Under-applied:** sweep and shutdown timers, cache sizes, search limits and page
  sizes are in code (server, connector and frontend). Deployment facts (ports,
  origins, body limits) need edits in four places: Compose, nginx, the setup script
  and the defaults. nginx's fixed 65 MiB cap overrides any server import limit.
  (SA-12, CC-13, CT-20)
- **Over-applied:** the server alone has 185 leaf settings. Nobody can operate that.
  The schema minimum for the frame size gives a tool result budget of 0 bytes, which
  shows that relationships between settings aren't validated. (CT-20)
- **Hidden behaviour:** `step_dmw_tools` silently expands named tools through a code
  compatibility rule, so what a saved step does depends on the release. (SA-12)

**Recommendation:** a small *installation profile* (origin, storage, resource budget,
concurrency, credentials by reference). Derive the dependent bounds from it. Group
expert overrides by owner. Validate cross-field relationships. Keep protocol
constants, schema versions and units as constants: those aren't "defaults".

### 4.8 Governance and scope

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-49 | H | **Eight ADRs are proposed (0008, 0012–0016, 0018, 0021); seven are already implemented**, including persisted formats, public IRIs, provenance mapping and the tool-execution boundary. Those are exactly the hard-to-reverse contracts the ADR rule exists to protect. | DG-01 |
| AUD-50 | H | **MVP rows missing or only stand-in-proven.** CQ Manager import (FR-MODEL-3) was deferred by a lower document. QLever/NRESE acceptance is proven only against a pyoxigraph stand-in. Corpus-wide execution (FR-WF-5) is absent. Conflict coverage of annotations is incomplete. | DG-02 to DG-04 |
| AUD-51 | H | **NFR-17 exceptions without a recorded decision.** Ontology-Development behaviour is rebuilt; old duplicate embedding tools are kept. | DG-09 |
| AUD-52 | M | Of the 99 Q-IDs, 29 are open, 2 partly answered, 60 decided, 5 resolved by implementation and 3 superseded. Binding policy, routine engineering and future ideas share one queue. | DG-11, DG-12 |
| AUD-53 | M | `architecture.md` no longer describes the build. GTA, uv/Python and the tool environments are missing from the deployment view; accepted stack choices are still marked proposed; the keychain is placed in M4 but not built. | DG-06 |
| AUD-54 | M | The pre-commit gate was skipped on several commits ("full check pending on WIP"). The full gate skips 166 MongoDB tests. There is no tracked register of the security review series (H-1…L-10) or its residual risks. | DG-15, DG-16 |
| AUD-55 | M | The connector test suite installs private, Git-pinned GTA on every run, so the pure journal and permission tests can't run offline. | CT-21 |

### 4.9 Domain core: the bottom-up loop that makes DMW better than XD

These are not code defects. They are the product's differentiator being the least built
and least measured part. They belong on the same list as the bugs.

| ID | Sev | Finding | Source |
|---|---|---|---|
| AUD-56 | H | **Annotation review can't correct a span in the source.** Active review lists quotes and confirms or comments on the whole result; a correction needs another agent submission. The carried-over `AnnotationTextEditor.tsx` is not mounted anywhere, and it counts UTF-16 offsets where the wire contract counts code points, so it needs an adapter and tests (non-BMP text, selection across controls) before reuse. FR-MODEL-7's "a team annotates documents" is met only through the agent. | FE-15; `docs/demo/mvp2/RUNBOOK.md:191-192` |
| AUD-57 | H | **Ontology work is thin.** Server: about 1,000 lines (`content/ontology/` 692 plus `services/ontology.py`), all reads: search, terms, slice, term details, cards, usage. Frontend: viewer, hierarchy and relation trees, a raw Turtle editor, and term-edit proposals through patches. There are no structured operations to create or edit classes, properties, restrictions or axioms (FR-MODEL-6 is *should* and after the MVP, but it is how experts and engineers shape the model). The consistency check has false passes (AUD-12). RG's core module has no shapes yet (`docs/roadmap-inputs.md:56`). | DG-MVP table; BD-06 |
| AUD-58 | H | **Nothing measures whether one Workflow version beats another.** Forks and save-as-Workflow exist, but there is no gold set per corpus and no per-version score (annotation precision and recall against the gold set, competency-question pass rate, shape violations per document, cost per document). "Forks are how good prompts win" (overview §3) and "the Workflow is as much a result as the datamodel" can't be shown, and FR-CONN-6's later "scores from reviewed outputs" has no data source. RG examples are picked by tag, not similarity (`docs/demo/rg/README.md:120`). | DG-14, DG-MVP table; research task R-2 |
| AUD-59 | H | **No corpus-wide execution.** One runner exists, but a Workflow can't be run over a corpus or a selection of documents. FR-WF-5 ("the same Workflow runs on one document and on a corpus without changes") is in the MVP list (§11), while the orchestrator (FR-DATA-1/2) is deferred. So UC-8, the payoff of the whole modelling effort, has no path, even a simple one. With C-3 kept (D-1), this run happens on the user's own connector, so it must be resumable across sleep, restart and reconnect without repeating paid calls; the journal already gives the basis. | DG-MVP table (FR-WF-5); `docs/roadmap-inputs.md:38` |

**Smallest useful versions.** AUD-56: highlight annotations on the source segment, and
let the reviewer move a span or change its label, submitted as a new version with
provenance. AUD-57: create class or property, set its parent, label and definition,
domain and range, as structured proposals beside the Turtle editor. AUD-58 (as
decided by Johannes): starter examples built by Opus, pinned to content versions,
audited by Johannes with the historians, and updated or dropped as the model evolves.
Each Workflow version and fork gets a score table against the pinned example version.
That table has several layers, not one score (§9.2). AUD-59: "run this Workflow over these N documents" as N child Threads on the
user's connector, with a progress list, a concurrency limit, and resume.

---

## 5. Answers to the specific audit questions

**Abstraction levels.** These are right at the module boundary and inconsistent
inside. The kernel, ports and pure domain functions sit at the right level. The
problems are wire types in durable domain types (AUD-40), raw Git and change-set
primitives in a public façade (AUD-38), application policy in HTTP and MCP adapters
(AUD-39, AUD-43), and a database port that speaks Mongo (AUD-41). Fix: a thin
transport-independent *application layer* per module that owns authorisation and use
cases; adapters only parse, authenticate and render.

**Ownership.** Data ownership is clean. **Responsibility** ownership is not:
processing after a step has no owner (RC-1), lifecycle and supervision in the
connector have no owner (AUD-22), and configuration for deployment facts has no owner
(§4.7). Each needs exactly one.

**Configurability.** See §4.7: centralise what operators need, stop counting literals.

**Modularity.** It is good where it matters. The four modules, the connector's
journal/hub/route split and the tool-runtime port are real seams. The weak seams are
the agent-runtime port (AUD-45) and the frontend feature graph (AUD-44). Don't split
modules further. Narrow their surfaces instead.

**Performance.** Fine for one user and short Threads. It won't hold for mass
extraction or long shared Threads without fixing RC-4 and RC-5. The first ceilings
are the full-history fold, the journal rewrite, the export dataflow and socket
fan-out, not Python. Single-process is a hard assumption today, because presence, the
event bus and native store access are in-process. Don't add workers until that's
designed.

---

## 6. My own view: the aim, the intent and the decisions

### 6.1 The aim is right, and genuinely new

Two ideas are worth defending hard:

1. **Bottom-up modelling from the data, with competency questions captured along the
   way**, as the alternative to eXtreme Design for domain experts who can't write the
   questions up front.
2. **The process itself is a versioned, reviewable result**, next to the data model,
   with provenance from recorded facts.

The second is unusual and fits how research groups actually work. Keeping workflows,
prompts, skills and ontology under one versioning and review mechanism is coherent.

### 6.2 But the effort is going into the platform, not the differentiator

You call DMW a *complementary* workflow tool. The codebase is turning into a
*platform*. It has its own accounts, invitations and mail, permissions, a review
system, a Git UI, process authoring with similarity ranking and duplicate detection, a
tool runtime with consent, a capability-discovery system, a device-pairing protocol,
and now a proposed process meta-model in RDF. Each piece is well made. Together they
are what v1's retrospective warned about.

The parts that would make a historian say "this is better than how I worked before"
are thin or unproven:

- **Annotation correction in the source text doesn't exist.** Review is a list of
  quotes plus "confirm". The carried-over span editor isn't mounted, and it uses UTF-16
  offsets against a code-point contract (FE-15).
- **Ontology work is about 1,000 lines on the server, all reads**; editing is term-edit proposals or raw Turtle (AUD-57). The
  consistency check has false passes (AUD-12), and RG's core has no shapes yet.
- **No one measures whether a Workflow version is better than another.** "Forks are
  how good prompts win" needs a comparison. I first proposed a small gold set per corpus.
  Johannes decided on pinned starter examples instead (§8, §9.2), with per-version scores
  for annotation precision and recall and for CQ pass rate.
  Without it, "the Workflow is a result" can't be evaluated, and FR-CONN-6's "scores
  from reviewed outputs" has no data to come from.
- **Mass extraction (UC-8)** is the stated payoff and has no corpus-wide execution at
  all.

**Advice:** pick the two or three things only DMW does: the bottom-up loop with
evidence, process-as-result with provenance, and conflict feedback on change. Make
those excellent and measured. Treat everything else as integration (Protégé, QLever,
ResearchSpace, an IdP), as the intent itself says ("overlaps with, connects to, and
partly includes").

### 6.3 Decisions I'd challenge

**a) "All model calls from the user's PC" (C-3), combined with "the host runs the
agent for everyone".** *Decided by Johannes, 2026-10-20: C-3 stays. "The policy is that
users do their own requests, if we call from server the users or our connector and IP
get banned probably."* The text below is kept as the record of what was weighed. The
consequences now have to be handled inside C-3: mass extraction must survive a sleeping
or offline PC (resume without repeating paid calls, which the journal already supports),
and the shared-Thread trust boundary needs a conservative default (D-5).

The original concern: it is the most expensive decision in the design:

- Every user who wants an LLM must install and pair a Node connector, a uv/Python GTA
  sidecar, agent CLIs and tool environments. That works against "easy to use, first
  and foremost" for historians.
- Mass extraction depends on someone's laptop staying awake for hours.
- It creates the shared-Thread trust boundary in §4.3: colleagues' messages become
  prompts on the host's PC, with the host's workspace and hooks.
- It may conflict with the providers' subscription terms. Personal Claude or ChatGPT
  plans may not allow serving other people's requests, or driving the CLI
  programmatically for a team. This needs checking (research task R-1). **Answered by
  AR-1 (§9.1): they don't allow it.** This affects the host model of shared Threads,
  not only C-3.

**Suggestion, without breaking the architecture:** allow a *headless connector*. That
is the same connector, run by an operator on a server, with an institutional key (for
example KISSKI). It is still "a connector", so C-3's real goals (no keys on the DMW
server process, provider traffic outside the server) hold. It gives mass extraction a
home and gives non-technical users LLM access without installing anything. Reframe
C-3 as "the DMW server never holds a key or calls a provider", not as "only from a
personal PC". This is your call, so I list it as a decision, not a fix (D-1 below).

**b) "Configurable to the core, no hardcoded defaults."** Taken literally it has
produced 185 settings and still left the deployment facts scattered. The real goal is
*no hidden behaviour, one owner per setting*. See §4.7. *Decided by Johannes: keep
configuration to the core. The fix is single sources of truth: each setting is owned
and configurable at the right level, and each component declares which settings it
accepts. "Stop adding settings" is rejected. The §4.7 fixes stand under that intent:
one owner for deployment facts, cross-field validation, and derived bounds as checks.*

**c) "Everything users version goes through Git and review."** Right for identity and
immutability. But two stores (Git and MongoDB) with no publication protocol cause most
of the integrity bugs (RC-1). Either add the operation journal, or keep more review
state in Git itself (refs and notes) so there's one commit point. Also make review
*proportional*: a corpus import is a batch, an ontology change is triples, executable
code needs four eyes. Derived data never enters the queue (ADR-0018 already says
this).

**d) ADR-0021 (the process library as an RDF data model with SHACL governance).** The
idea is elegant: the same primitives for the process as for the ontology. But it would
be a *third* rule authority next to Pydantic and the definition checks, before there
is a second team or a pilot failure that needs it. **Defer it.** Keep a read-only
derived process graph for FAIR export and impact queries if it's cheap. Library
bindings and lifecycle can come when a second project actually pins a library.
*Decided by Johannes: ADR-0021 is accepted in full and built properly the first time.
SHACL/RDF is the semantic gate, and no corpus gets copies of generic items. The
remaining risk is the "third authority" one. It is avoided by giving each rule one
owner: syntax in Pydantic, semantics in SHACL. A semantic rule that today lives in
Python definition checks moves to a shape instead of being kept twice.*

**e) MVP 2 before MVP 1 is accepted.** The annual-reports demo is a good test of
corpus neutrality (A2-7 is the right criterion). But it doubles the surface to rehearse
the day before sign-off, and some MVP 1 rows are open (AUD-50). Present it as a
preview, not as acceptance. *Decided by Johannes: a preview ("where it's heading,
and how corpus-agnostic it is"). Everything shown must really work, not be mocked up.
All of §11 is built, even if acceptance shifts.*

**f) Rust/PyO3, T3 Code, more components.** I agree with the auditors: not now. None of
the bottlenecks is language speed, and T3's ACP layer doesn't solve the isolation
problem (its own docs say agents act under their native sandbox rules). Finish the
runtime port first (AUD-45). Then T3 becomes a cheap experiment later, as you wanted.

### 6.4 Decisions I'd keep, even though they cost

- **Host plus reference forks.** Given C-3, a single host is the honest model for who
  pays and where the agent runs, and reference forks keep provenance cheap. Simplify
  the *UI vocabulary* ("waiting for host", "continue as my fork"), not the model.
- **Gap-free log with frozen turn input.** This is the backbone of reproducibility.
  Add checkpoints; don't weaken it.
- **GTA and Embedding as separate pinned components.** It is the right ownership.
  Finish the Ontology-Development and Embedding exceptions the same way (AUD-51).
- **The four-module monolith.** Keep one process.

### 6.5 How the project is run

The process produces specs, ADRs, questions and code faster than one owner can decide
and accept them. Evidence: eight implemented-but-proposed ADRs, deferrals made by
lower documents, carry-over rows added afterwards, and an acceptance status that lags
the code. It doesn't mean the code is bad. It means **validated shared understanding
is the scarce resource**, not model output. Concretely:

1. ~~**Freeze platform features until sign-off and one real-user session.**~~
   *Rejected by Johannes: don't wait for historians; show them the best version.*
   What remains is sequencing: correctness, security and the core loop go first in
   each batch.
2. **A one-page decision docket** for the eight proposed ADRs and the provisional
   policies built into code (Q-34/77 IRIs, Q-75/76 curation and publication
   authority, Q-81 consent). For each: what exists, what it would cost to change, a
   recommendation. Accept, reject or delegate.
3. **Delegate reversible engineering explicitly** (schema mechanics, fingerprint
   display, test layout) so it stops reaching you as questions. Escalate only durable
   identifiers, exported semantics, user authority, execution boundaries and paid-call
   behaviour.
4. **One acceptance ledger**: requirement → scenario → exact revision → result →
   limitation → your and Patrick's verdict. Generate the status views from it.
5. **Let observed user failure earn new abstractions.** Watch a historian start,
   annotate, correct, model and review without help before adding another layer.
6. **Serialise integration in the shared checkout** (one integrator, per-area owners)
   and make the disposable-Mongo integration tests part of the release gate.

---

## 7. Plan

**Before tomorrow's sign-off (2026-10-21):** AUD-01, AUD-02, AUD-04, AUD-07 (small). If
there's time, AUD-03, AUD-05 and AUD-08. Disclose AUD-06, AUD-11, AUD-12 and the §4.3
trust boundary as known limitations. Run demo Threads with one host and no tools on
colleagues' PCs.

**Next 1–2 weeks:**
1. The command primitive (RC-2) and the effect/operation journal (RC-1), with tests
   at every intermediate state.
2. Check the merged candidate tree (RC-3); complete or honestly limit the RL
   contradiction rules (AUD-12); freeze the extraction mapping (AUD-13).
3. The connector lifecycle supervisor, ownership namespacing, a fail-closed approval
   policy, and a per-adapter launch policy that disables project settings (AUD-18 to
   AUD-22). **AUD-18 decided otherwise** (Johannes, 2026-10-20,
   [statement](sources/johannes-intent-2026-10-20.md#the-agents-own-capabilities-stay-on-same-day-verbatim)): the agents keep
   their own settings and capabilities, because the user opts in to their own agent; the
   dedicated profile only keeps unticked personal tools out ([onboarding.md OB-3a](components/onboarding.md#ob-3a--bring-the-users-own-login-and-tools-johannes-2026-10-20)).
4. Bounded socket senders; backfill paging; screening of streamed text; redaction of
   exception text (RC-5, AUD-16, AUD-32).
5. The domain core (§4.9): annotation correction in the source text (AUD-56), pinned
   starter examples plus a layered score per Workflow version for RG (AUD-58, §9.2),
   corpus-wide execution on the user's connector within provider quotas (AUD-59, §9.1),
   and structured class and property proposals (AUD-57).
6. The decision docket and the acceptance ledger.

**After that:** Thread checkpoints, the journal store, streaming exports and a killable
check worker (RC-4), measured on one shared synthetic workload. Narrow the public
surfaces and add a service-level authorisation layer (AUD-38, AUD-39). Finish the
runtime port (AUD-45). Lazy routes, a query cache and virtualisation in the frontend.

---

## 8. Decisions for Johannes

| ID | Decision | My recommendation |
|---|---|---|
| D-1 | Allow a *headless connector* on an operator's server with an institutional key, as the home for mass extraction and for users without a local install? | **Decided 2026-10-20 (Johannes): no.** Users make their own requests from their own connector; server-side calls risk bans of users, the connector and the IP. C-3 stays as written. **Revised 2026-10-21 ([verbatim](sources/johannes-intent-2026-10-21.md#verbatim)):** the server may call providers, through API keys only (never a connector or a subscription), set up by an administrator who holds the keys, and usable only by users an administrator has approved for key use, so budgets are not overrun. The PC keychain stays. Design: ADR-0023 (in progress). |
| D-2 | Freeze new platform work (ADR-0021, further MVP 2 authoring) until MVP 1 acceptance and one historian session? | **Decided 2026-10-20 (Johannes): no freeze.** Build the agreed scope in full; MVP 2 is a preview that really works. ADR-0021 is accepted in full (SHACL is the semantic gate). Configuration stays to the core, with one owner per setting. Starter examples replace a gold set (AUD-58). |
| D-3 | Accept, reject or delegate the eight proposed ADRs, starting with the built ones (0008, 0012, 0013, 0015)? | **Decided: all accepted** (133d04bd). |
| D-4 | For the MVP, require a proposal to be refreshed onto current `main` before merge (simple), or check the merged candidate (complete)? | **Decided: refresh first.** Bringing a change set up to date must itself be a process that DMW can run. |
| D-5 | What may a shared-Thread participant cause on the host's PC? Proposed: DMW tools only by default; workspace access only for the host's own turns. | **Decided for tools: DMW tools only by default.** **Reopened by AR-1 (§9.1):** whose *subscription* answers a participant's message. Johannes's own expectation ("they would run the thread relayed to their own agents if they share the context") is what the providers' terms require. |
| D-6 | CQ Manager import, QLever/NRESE target proof and corpus-wide execution: build them for MVP 1, or amend §11 explicitly? | **Decided: build all three** (scope as agreed). CQ import (0374cdab) and the real-container QLever/NRESE proof (e5f50823) have landed. Corpus-wide execution (AUD-59) is open. |
| D-7 | In a shared Thread, whose model account answers a participant's message? Today: the host's (Q-19, Q-42). AR-1: a consumer login (Claude Pro/Max, ChatGPT Plus/Pro, Google AI) may not answer other people's prompts. | Each participant's turn runs on their own connector and agent, with the Thread context relayed. This is what Johannes expected in his D-5 reply. The host route stays for the host's own turns and for credentials whose terms allow serving authorised users. Drop Gemini over ACP on personal logins. |

---

## 9. Research results AR-1 and AR-2

Johannes ran the audit's two research tasks. The originals are filed unchanged in
[research/2026-10-20-audit-research/](research/2026-10-20-audit-research/README.md).
Their citations were audited the same day ([citation audit](research/literature/ar1-ar2-audit-research-citation-audit.md),
[synthesis](research/literature/ar1-ar2-synthesis.md), LIT-894 to LIT-938, IMP-183 to
IMP-189): 35 sources supported, 15 partly, two unreachable. The points below include
its corrections. Conclusions marked inference are still inference.

### 9.1 AR-1: consumer subscriptions, team use and quotas

**Finding.** Driving your *own* subscription through the vendor's own agent for your
*own* work is documented: Claude Code on Pro/Max, embedded unmodified with each user's
own login; Codex CLI on ChatGPT Plus/Pro. This is narrower than "any program may use
the login": products built on the Agent SDK are directed to API keys, and a sentence
about individual usage limits is no general licence (citation audit C-X03). Letting
*other people's* prompts run on one person's consumer subscription is not allowed:

- **Anthropic** forbids it explicitly. Pro/Max credentials may not route requests
  "on behalf of" other users. Where Claude Code is embedded, every end user
  authenticates with their own credentials.
- **Google** forbids third-party wrappers around Antigravity on consumer plans.
- **OpenAI** forbids making an account "available to anyone else". That this covers a
  team bot is the report's inference.
- **KISSKI/SAIA:** "DO NOT share your API key". Group use should be declared in the
  application.

The PC owner being present at the machine doesn't change any of this. What decides is
who the end user is, not where the process runs. API keys and organisation contracts
are the documented path for multi-user use.

**What it means for DMW.**

1. **C-3 is confirmed.** Johannes's ban-risk reasoning matches the terms. Each user
   makes their own requests from their own connector.
2. **The shared-Thread host model conflicts with the terms on consumer logins.**
   Q-19 says "the host runs it", and Q-42 records that the agent "runs on the host's
   subscription". So a participant's message becomes a request on the host's Claude
   Pro/Max or ChatGPT plan, which is the case the terms exclude. "DMW tools only"
   limits what such a turn may *do*, not *whose account pays*. Johannes's reply to D-5
   already points to the compliant design: each participant's turn runs on that
   participant's own connector and agent, with the shared Thread context relayed to it.
   The host model can stay for turns the host writes, and for API-key or institutional
   credentials whose terms allow serving authorised users (to be checked for each
   provider). A user's consumer login never answers someone else's message.
   **Decision for Johannes (new D-7).** It touches Q-19, Q-42, overview §3,
   threads T-6, and fork/hand-off routing.
3. **Gemini: Antigravity and Gemini CLI are different products** (corrected by the
   citation audit, C-X01). Antigravity's FAQ forbids third-party access to
   *Antigravity*. Gemini CLI documents its ACP mode for "IDE and other developer tool
   integrations", and no source makes Zed a special exception. A user's own Gemini CLI
   session over ACP for their own turns is therefore defensible (inference, not a
   ruling on DMW). Wrapping Antigravity, or reusing Google's backend login directly, is
   not. The current guide uses `gemini --acp`; the reference still lists
   `--experimental-acp`. Q-102.
4. **Mass extraction (AUD-59) has to respect quotas.** The Pro/Max limits assume
   "ordinary, individual usage". OpenAI recommends API keys for automation. KISSKI's
   base quota is 10 requests per minute, 200 per hour, 400 per day and 3,000 per month.
   A corpus run on the user's connector therefore needs a per-provider rate budget and
   must run over several days with resume. API-key routes are the default for batches,
   and subscription agents the default for interactive work.
5. **KISSKI terms:** non-commercial research only, no personal data, and a short
   usage report. The RG application should name DMW's use, including group use if
   shared Threads ever use one key.

### 9.2 AR-2: how to tell whether one Workflow version is better

**Finding.** The literature has no single "ontology quality" score. It also has no
benchmark yet that runs the whole chain from raw corpus to OWL against one frozen
reference: corpus → terms → concepts → taxonomy → relations → axioms → CQs → pitfalls.
Rich, well-annotated output is not the same as good modelling:

- High CQ coverage can coexist with pitfalls: 0.91 strict coverage, yet wrong domains
  and ranges (ESWC 2025).
- OntoGenix has more pitfalls than human-built ontologies (59 against 38) but saves
  8–58 % of modelling time.
- Non-taxonomic relations are the weak spot: about 50 F1 (LLMs4OL).
- A single gold graph penalises legitimate alternative designs.
- Human review stays justified throughout.

These numbers hold within each study's setting (citation audit): the two CQ
proportions come from different experiments, OntoGenix's savings are effort estimates
on six datasets, and the relation F1 is the 2023 UMLS task, not a general ceiling.
AR-2's sample sizes, repetitions and thresholds below are its proposals, not
requirements from the literature. The literature also doesn't show that local
SHACL/SPARQL checks are equivalent to OOPS!.

**What it means for DMW.**

1. **It supports Johannes's starter-example decision.** A fixed gold set is naive in
   the literature as well. Pinned starter examples, audited with the historians and
   updated or dropped as the model evolves, are the right reference. Each comparison
   then runs against one pinned example version. Reviewers grade a deviation as
   *wrong*, *incomplete* or *different but defensible*. The third grade is not an error.
2. **Score in layers, never as one number.** Formal validity: parses, SHACL
   violations, reasoner consistency. Span and term precision and recall against the
   examples, which needs AUD-56's offsets to be right. Taxonomy F1 on direct edges
   after transitive reduction, plus an ancestor F1. Relation F1. Per axiom type.
   Strict CQ coverage, separate from "minor-fix" coverage; CQ import has landed.
   Pitfalls per 100 axioms, done as local SHACL/SPARQL checks rather than sending
   data to the external OOPS! service. Cost, tokens and wall-clock time.
3. **The cheapest real signal is already in the review flow:** how often a result is
   accepted unchanged, edited or rejected, and how long the repair takes. OntoGenix
   shows that the time saved is the benefit that can actually be measured. Record
   this per Workflow version from reviews. It is FR-CONN-6's missing data source.
4. **A run manifest per run:** exact model ID and revision, parameters, prompt and
   skill hashes, corpus and example versions, Workflow commit, tokens, cost and time.
   DMW has most of this through pinned versions and frozen turn input. AUD-23
   (incomplete usage) is the gap. Subscription agents over ACP expose neither
   temperature nor seed. Comparisons therefore repeat each run (5–10 times) or use
   the API-key route.
5. **Keep the reference examples out of the evaluated context.** If starter examples
   also serve as few-shot examples (RG examples are picked by tag today), the
   comparison measures recall of the examples. Split the examples into a development
   part and an evaluation part.
6. **Two tiers.** In the product, a per-version score table is enough. For a paper
   (R3 related work, IMP-177/182): paired tests (McNemar on CQ outcomes, paired
   permutation or bootstrap), primary endpoints fixed in advance, and a
   10–15-percentage-point practical threshold.
7. **A publication opening.** DMW's span-anchored chain from evidence to term, class,
   axiom and CQ is exactly the raw-corpus-to-ontology benchmark the literature says
   is missing.

---

## Change log

| Date | Change | By |
|---|---|---|
| 2026-10-20 | First version, from seven review slices | Claude |
| 2026-10-20 | D-1 decided by Johannes: C-3 stays (users make their own requests) | Johannes, Claude |
| 2026-10-20 | §4.9 domain-core findings AUD-56 to AUD-59 added at Johannes's request | Claude |
| 2026-10-20 | Johannes's decisions on D-2 to D-6 recorded in §1, §6, §7 and §8 (earlier text kept as the record); §9 adds research results AR-1 and AR-2; D-5 reopened on subscriptions as D-7 | Claude |
| 2026-10-20 | §9 corrected after the citation audit of AR-1 and AR-2: Gemini CLI is not Antigravity; own-subscription use narrowed; AR-2's numbers scoped to their studies | Claude |
