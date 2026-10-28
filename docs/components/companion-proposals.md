# C-CP · Companion proposals: ResearchSpace saves as DMW proposals

Status: design record for M3-7 and M3-14, 2026-10-21, built provisionally, awaiting
acceptance where it decides who may submit · Owner: lane R (companion-app adapter) ·
Implements the accepted [ADR-0025](../adr/0025-write-back-from-companion-apps.md), with
identity from the accepted [ADR-0024](../adr/0024-identity-for-companion-apps.md)
([accounts.md, As built M3-8](accounts.md#as-built-sign-in-for-companion-apps-m3-8-2026-10-21)).

This is the `/architect` sketch, written as the design record (orchestrator, 2026-10-21:
ADR-0025 is accepted, so the build proceeds; a choice that departs from it stops the
build and goes to Johannes). It composes existing ports. It adds no second curation,
review or Thread mechanism.

## CP-1 · Path of one save

```mermaid
sequenceDiagram
  actor H as Historian (signed in through DMW)
  participant G as RS gateway (DMW-owned)
  participant R as ResearchSpace
  participant API as DMW API composition
  participant A as Module A
  participant D as Module D
  participant C as Module C (Threads)
  H->>G: POST .../form-persistence/sparql (updates, graph = publication marker)
  G->>R: SELECT ?__useruri__ with the browser's cookie only
  R-->>G: .../resource/user/<app subject>
  G->>API: capture (service token, actor, updates, marker, capture_id)
  API->>A: resolve_actor(app, issuer, subject), current membership
  API->>D: build envelope against the immutable base package; admit (idempotent)
  API-->>G: 202 proposal recorded
  G-->>H: saved (pending review)
  API->>C: fork base result's Thread at its output; answer review_output as historian
  C->>D: knowledge handoff records the corrected result, state proposed
```

The save never reaches ResearchSpace's own persistence, so it never writes a graph.

## CP-2 · Choices

| Question | Choice | Why (ADR-0025 reference) |
|---|---|---|
| Capture point | A DMW-owned gateway in front of ResearchSpace intercepts `POST …/form-persistence/sparql` and forwards all else unchanged. No Java, nothing compiled against AGPL code. | §2 "persistence extension/adapter"; orchestrator decision 2026-10-21 |
| Actor | The gateway asks ResearchSpace who the session is (`BIND(?__useruri__ AS ?u)`, with only the browser's cookie). The local name of the user IRI is the app subject. No browser field names a person. DMW resolves it through `CompanionIdentityService.resolve_actor`, then checks project membership. | §2 trusted server-side attestation; ADR-0024 |
| Service credential | One bearer token per app, configured in DMW as a SHA-256 digest. It authenticates the gateway and can never name a human by itself: the subject must resolve to a live link of an active account. | §2 |
| Base | Generated forms set `targetGraphIri` to the dataset version IRI they were generated for, so the save names the publication the editor saw. DMW checks that a receipt of that version exists for the app's export target. | §3 `publication_version`, `export_record_id`, `target_id` |
| Explicit quads | DMW runs the captured updates on a scratch in-memory Oxigraph holding only the base package, then diffs. The envelope stores additions and deletions as full quads in their result's assertion graph. The SPARQL text is kept only as a digest; it is never run against DMW's store or QLever. | §3 "explicit quad sets, not arbitrary SPARQL to execute against the current store" |
| Workflow answer | Fork the base result's Thread at its output entry with the library Workflow "Correct knowledge data" (one `review_output` step), then record the corrected output as the historian's answer, with `client_key` = proposal ID. The existing knowledge handoff makes a `HumanGeneration` result with `reviewed_output` = base, and `_entity_root` keeps its IRIs (Q-118 (b)). | §4; reuses W-11 and K-9 |
| Curation | D's existing curation (accept or reject a proposed result) and the Data view, plus the new checks of CP-6. | §4 "proposed D results use D's curation decision" |
| Retry | Idempotency key `(app_id, capture_id)`: same bytes give the same answer, different bytes give `409`. The admission record is durable before the `202`. An outbox sweep delivers the Workflow answer and recovers after a crash. | §3, §7 |

## CP-3 · The capture (gateway → DMW)

`POST /api/companion-apps/{app_id}/captures`, `Authorization: Bearer <app service token>`,
body `dmw-companion-capture/1`:

| Field | Meaning |
|---|---|
| `schema` | `"dmw-companion-capture/1"` |
| `capture_id` | UUID made by the gateway for one browser save; reused on retries |
| `actor` | `{"issuer": …, "subject": …}` as resolved by the gateway from the session |
| `captured_at` | gateway clock |
| `marker_graph` | the form's `targetGraphIri` (the dataset version IRI) |
| `repository` | ResearchSpace repository name, normally `default` |
| `updates` | the SPARQL update strings ResearchSpace generated, in order |
| `software` | `dmw-rs-gateway/<version>` |
| `page` | `Referer` of the save, or `null` |

Answers: `202 {"proposal_id", "state": "recorded"}`, or a problem: `401` for the service token,
`403` `companion_actor_not_linked` or not a member, `409` `capture_conflict`, `422` for an
unsupported edit (CP-5) with the reason. The gateway passes `4xx` answers back to the browser.
It answers `503` only when DMW cannot be reached after its retries.

## CP-4 · The envelope `dmw-companion-proposal/1` (stored by D)

The fields of ADR-0025 §3. In MVP 3:

- `parent_proposal_id` and `expected_candidate_head` are set when the edited subject belongs
  to a result that has a pending candidate from the same app. Otherwise they are null.
- `delegation_ref` = the capture ID.
- `evidence` = the evidence spans the corrected statements inherit (CP-5).
- `view` = the page, and `form` = the marker graph plus the generator version.

## CP-5 · What an edit may be (MVP 3)

Steps run in this order. Classification comes before mapping, because a data model term's
statements live in the release's data model graphs, which no extraction result owns (found
while building, 2026-10-21).

1. **Scratch run.** Load the release's assertion graphs and data model graphs (not provenance or
   source graphs), as one graph named by the marker, into a scratch store. Run the updates.
   Diff the marker graph. Refuse a change to any other graph,
   `LOAD`/`CLEAR`/`DROP`/`ADD`/`MOVE`/`COPY`/`SERVICE`, and blank nodes in the result.
   An empty diff is `no_change`.
2. **Classification.** This replaces M3-14's "predicate is a data model term" test, as ADR-0025 §5
   asks. A changed triple is **modelling** if its subject is a term declared in the
   release's data model graphs, or its predicate is one of `rdfs:subClassOf`,
   `rdfs:subPropertyOf`, `rdfs:domain`, `rdfs:range` or `owl:*`, or it is an `rdf:type`
   whose object is a class or property kind. Otherwise it is an **instance correction**,
   even when its predicate is a data model property (`fco:participatingActor`). A capture that
   mixes both kinds is `mixed_edit`.
3. **Mapping.**
   - *Modelling.* A deleted triple maps to the data model graph that holds it. An added triple maps
     to the data model graph that declares its subject. Several or none: `ambiguous_target`.
   - *Instance correction.* A deleted triple maps to the one result whose assertion graph holds
     it. An added triple maps to the one result whose assertion graph has its subject as a
     subject. Several or none: `ambiguous_target`. All triples must map to one result lineage
     (ADR-0025 §3 allows this limit).
4. **Corrected statements (instance correction).** Statements are recorded with
   `urn:dmw:entity:<local>` placeholders, while published graphs hold minted IRIs. The
   corrected list is in the recorded form, mapped back with D's own identifier functions.
   It is built statement by statement:
   - remove deleted triples from the statement that holds them;
   - an added triple with the same subject and predicate as a triple deleted in the same
     capture takes that triple's place, and so inherits the statement's evidence and note;
   - a statement left with no triples is dropped;
   - an added triple with nothing to replace is `needs_evidence`, routed to DMW's own
     correction surface (provisional: generic forms cannot yet point at a source span, Q-129);
   - a new IRI in the extraction entity namespace that the base does not mint is
     `unsupported_new_entity`.
   Order stays stable, so the result is deterministic.
5. **Routes.**
   - *Instance correction:* the corrected `InstanceDataSet` answer (CP-2), with document and
     data model version from the base result's facts.
   - *Modelling:* starts modelling mode's "Propose the model change", with the captured
     statements and the page as evidence and the historian as participant. No data result
     changes (M3-14).

## CP-6 · Conflicts and republication

- **Accepting** checks only that the candidate's base chain reaches the lineage's accepted
  head. Otherwise the answer is `409 correction_base_stale`. A curator may accept any
  version. Accepting an older one supersedes the newer pending ones, with a reason, in the
  same action ([knowledge-data.md K-9b](knowledge-data.md), accepted by Johannes
  2026-10-21).
- **Rebase.** With disjoint triples, a curator action records a rebased candidate over the
  current head. That candidate needs a fresh decision; a machine may prepare it but never
  approve it. With the same subject and predicate there is no rebase: the conflict shows B,
  P and C.
- **Republication** changes nothing in pending envelopes and candidates (they live in D's
  records, outside QLever's replacement scope). They are marked stale when their base is no
  longer the published version.
- **Publication acknowledgement.** The pending marker is removed only after acceptance plus
  a matching receipt. A failed export leaves "accepted, not yet published".

These need changes in `data/knowledge/services/` (lane X), proposed in CP-9.

## CP-7 · Write protection of published graphs

- **Two tokens at the store gateway (`stack/store.py`).** The publisher token is used by
  DMW's exporter and `install.py` directly on port 10216. The app token is the one the
  ResearchSpace proxy injects.
- **What the app token may do.** It reads. It writes only to graphs outside DMW's published
  prefixes (`DMW_PROTECTED_GRAPH_PREFIXES`, by default `iri_base` + `/`).
- **What it may not do.** `GRAPH ?var`, graph management (`LOAD`/`CLEAR`/`DROP`/`ADD`/`MOVE`/
  `COPY`) on `ALL`/`NAMED`/`DEFAULT` or a protected graph, and Graph Store writes to protected
  graphs are all refused with `403`.
- **What stays possible.** ResearchSpace keeps writing its own configuration, which it needs
  at start-up.
- **Ungraphed templates.** These reach only QLever's default graph, never a named graph
  (RS-4; checked again live).

## CP-8 · Owners and folders

| Piece | Folder | Owner |
|---|---|---|
| RS gateway process and its compose service | `tools/researchspace-config/stack/gateway.py`, `compose.researchspace.yml` | lane R |
| Store write policy | `tools/researchspace-config/stack/store.py` | lane R |
| Capture route and composition | `server/src/dmw/api/routes/companion_apps/`, `server/src/dmw/api/companion_proposals.py` | lane R |
| Envelope, admission records, scratch translation, classification | `server/src/dmw/data/knowledge/companion_admissions/` | lane R (was lane K) |
| App service token | `[accounts.companion_identity.apps]` `service_token_sha256`, module A | lane R |
| Workflow "Correct knowledge data" | `server/seed/library/` | lane X (draft from lane R) |
| Stale-base check on acceptance, rebase action, pending markers | `server/src/dmw/data/knowledge/services/` | lane X (proposal from lane R) |
| Form generation with the marker graph | `tools/researchspace-config/dmw_researchspace/generate.py` | lane R (M3-6) |

## CP-9 · Proposals to lane X

1. **Library Workflow** `correct-knowledge-data.json`: no agent step; one `review_output`
   step over an `instance_data` output, `required`, answered by a person.
2. **Acceptance precondition** in `Extractions.decide`: the CP-6 head checks, with
   `correction_base_stale`.
3. **Read** "the accepted head of the lineage of result X": D's lineage already exists
   through `entity_root`.

## CP-10 · Acceptance (from build-plan M3-7b and ADR-0025 §7)

- **Attribution:** two fictional historians each save a correction in real ResearchSpace,
  including one deletion and one A→B→A. Each becomes a proposal naming the right DMW user,
  base and explicit quads.
- **Idempotency:** a gateway retry gives one answer, and a different body under the same
  capture ID gives `409`. The proposal's `payload_digest` and `updates_digest` are
  `sha256-jcs:` (content D-4).
- **Refusals:**
  - a forged actor field in the browser body is ignored;
  - a direct call without the service token gets `401`;
  - a disabled historian or a non-member gets `403`;
  - a raw update to a published graph through ResearchSpace gets `403`.
- **Republication:** with a proposal pending, the envelope survives. A stale acceptance
  fails, and a disjoint rebase gets a fresh decision.
- **Modelling:** a label change on an RGO class opens a modelling Thread, and no data
  result changes (M3-14).

## CP-11 · Generated pages and forms (M3-6, Q-129, ADR-0025 §5)

`dmw_researchspace.generate` makes one page per class and one read-only page per data model
term. Forms come only from the project's **reviewed SHACL shapes** in the release (named
shapes graphs). An ontology alone never makes a writable form. No type list is configured.

- **Form per class.** A class gets a form when a `sh:NodeShape` targets it
  (`sh:targetClass`). Each property shape is classified:
  - *Editable:* a predicate path (`sh:path <p>`) with `sh:datatype` becomes a text field; one
    with `sh:class` or `sh:nodeKind sh:IRI` becomes a link field over that class's
    instances; `sh:in` becomes a choice. Cardinality comes from `sh:minCount` and
    `sh:maxCount`, labels and help from `sh:name`/`rdfs:label` and `sh:description`.
  - *Still editable:* constraints the server validates (for example `sh:pattern`) do not
    stop a field from being editable.
  - *Read-only, with the reason:* complex paths, and `sh:node`, `sh:qualifiedValueShape`,
    `sh:or`/`sh:and`/`sh:xone`/`sh:not` and `sh:sparql`.
- **Reusable patterns.** An FCO factoid, a participation and a source each get the form
  of their own class's shape. A role correction on a participation is an edit on the
  participation's own form, linked from the factoid. New pattern nodes are not created
  generically (CP-5 `unsupported_new_entity`).
- **Persistence.** Every form uses `{"type": "sparql", "targetGraphIri": <dataset version
  IRI>}`. The save is intercepted by the gateway (CP-1). The IRI is the publication marker
  (CP-2).
- **No reviewed shape.** The class's page shows a "Correct in DMW" link to the subject's
  DMW IRI and no form. Data model term pages keep their read-only page and a "Propose a model
  change in DMW" link (Q-121).
- **Coverage manifest** `coverage.json`, per class: shape and shapes graph, editable paths
  (kind, datatype, class or values, cardinality), read-only paths with reasons, the route
  (`dmw-companion-proposal/1` or DMW), the generator version and the publication.

**State on 2026-10-21.** The RG project has no reviewed shapes on FCO/RGO: the old "RG core
shapes" left `main` in M3-12, phase 3. Real FCO/RGO forms therefore wait for reviewed
shapes of the factoid, participation and source patterns. That is the RG project's
modelling work (owner: lane X and the RG modellers, for example through the library Workflow
"Draft shapes"), not this generator's. Fixture shapes test the generator.

## CP-12 · A captured data model edit (M3-14, Q-121)

A capture classified `modelling` (CP-5) changes no data result. The API composition
delivers it through public ports, keyed by the capture ID so a retry adds nothing:

1. **The module.** The quads' graph is a release data model graph, which is an item-version IRI
   (ID-3). D's IRI resolver gives the ontology module item and the commit the editor saw.
   The quads of more than one module are `mixed_edit` (MVP 3).
2. **The modelling Thread.** Module C starts a Thread in the publication's project, hosted
   by the historian and titled after the term. It has no Workflow: provisional, until the
   library has one for this (lane X). Its first message holds the evidence: the page, the
   base publication, and the added and removed statements as Turtle.
3. **The change set.** Module B's `propose_change_set` opens a change set with one
   `PatchRdfItem` (`based_on` = the commit from step 1, added and removed Turtle). The
   historian is its author, and its `ChangeSetOrigin` is that message entry. Its checks run
   as for any change set: term alignment, shapes and competency questions (R-1 to R-3
   unchanged). An unaligned label fails the AL checks until it is aligned.
4. **The admission** becomes `routed_to_modelling`, with the change set ID. A refusal by
   module B (the term changed since the publication, or the module is not in the project)
   is a delivery failure with B's error code. It is not retried automatically.
5. **Crash safety.** Module B's `propose_change_set` takes a project- and caller-scoped
   `client_key` (c13f2462): a repeat with the same key returns the change set the first call
   opened.
   - The admission stores the key `companion:{app_id}:{capture_id}` before it becomes
     `modelling_opening`.
   - The first call and every recovery use that key, with the same project, historian and
     payload. Recovery retries automatically, records the returned change set ID and marks
     the admission routed.
   - An admission recorded without a key (before this change) stays on the manual path: it
     becomes a delivery failure `possible_duplicate`, so no unkeyed call is ever repeated.

The historian needs `propose_change` in the project, checked again at delivery. No
approval or merge right is granted.

## As built (2026-10-21)

Built provisionally, awaiting acceptance where it decides who may submit (an active,
linked account with `propose_change` in the publication's project). Commits:
`674fa552` (gateway, store policy), `477e1331` (DMW's ResearchSpace fork, no token proxy),
`4cfa4d39` (forms) and the M3-7/M3-14 server commit that carries this section.

- **Gateway and store (CP-1, CP-3, CP-7).**
  - `rs-gateway` (12 MiB) is the only browser entry.
  - QLever's gateway tells the publisher token from the app token, which ResearchSpace
    sends through the fork's bearer-token repository.
  - Live on the pinned stack: an app write to a DMW graph gets 403, an app write to its own
    graph 200, `GRAPH ?g` deletes 403, and a write without a token 401. ResearchSpace loads
    its 73,366 configuration quads, and the SSO historian reads pages and text search.
- **Module D (CP-4, CP-5).** `data/knowledge/companion_admissions/`:
  - the capture and envelope types and the scratch update behind the store port;
  - classification before mapping, and corrected statements in the recorded form;
  - idempotent admission with an explicit state machine (`recorded`, `delivered`,
    `delivery_failed`, `modelling_opening`, `routed_to_modelling`).
- **Composition (CP-2).**
  - `api/companion_proposals.py` and `POST /api/companion-apps/{app_id}/captures`.
  - Module A authenticates the app by the SHA-256 of its service token and resolves the
    person.
  - Corrections are delivered through lane X's library Workflow "Correct knowledge data"
    (step `correct`, input bound to `@fork_point`, `3e36fb2a`): a fork at the base result
    and the historian's answer.
  - Agent results fork at their completed turn. The fork requests the human step
    explicitly.
  - An outbox sweep delivers recorded admissions.
- **Modelling (CP-12).** A historian-hosted Thread with the evidence, then a module B
  change set with one `PatchRdfItem`, authored by the historian, with origin = that Thread
  entry. Keyed `modelling_opening` admissions retry automatically; legacy unkeyed ones
  require a manual duplicate check.
- **Tests.** `tests/data/knowledge/companion_admissions/`, `tests/api/routes/test_companion_captures.py`,
  `tests/data/knowledge/companion_admissions/test_modelling_delivery.py`, `tests/accounts/test_companion_identity.py`,
  `tools/researchspace-config/tests/` (gateway, store policy, identity, forms).

**Findings and departures.**
- **AL checks.** A label change on an existing data model class passes the real term-alignment
  checks: they concern new terms. M3-14's "fails AL checks until aligned" holds only for a
  new term. A capture that adds a new class plus its label is `mixed_edit`. ResearchSpace
  has no form that creates classes (data model pages are read-only), so new terms go through
  DMW's modelling surface. Which module receives a new term is the RG modellers' decision.
- **Module B idempotency** came with c13f2462; CP-12 step 5 now retries automatically.
- **Real FCO/RGO forms** wait for reviewed RG shapes (CP-11).
- **Live round trip (M3-9, 2026-10-25):** run twice from a fresh stack, with real
  ResearchSpace, Hydra and a DMW server, on fixture shapes. Real saves through rs-gateway
  become proposals and modelling change sets. The facts and the gaps found are in
  [build-plan.md, As built: M3-9](../mvp3/build-plan.md): superseded values stay visible
  through the union, a release carries no shapes, labels are read at start, and there is
  no read of a lineage's proposals. The opt-in `test_real_researchspace.py` now signs in
  through DMW.

## As built: correction of a carried revision (2026-10-25)

Built provisionally, awaiting acceptance: this extends the review-provenance contract
(demo-correction owner decision, 2026-10-25). A companion correction forks with an
explicit `correction_base`: the published result key (including `/r<n>`) and its frozen
instance-data output. `@fork_point` then shows that revision's document, data model and
evidence, rather than the original Thread output. The inherited Thread history and
bindings remain historical; the frozen review input defines what is corrected.

Agent-produced results fork at the original turn's completed boundary, including when
the published member is carried forward. The human review records the published result
key as `reviewed_output`; entity-root resolution and provenance follow that exact key.
Acceptance therefore checks the carried head of the existing lineage (CP-6), rather than
its older original result. Delivery and retries keep their existing keys.

The new fork field is optional and omitted when absent. Old logs and ordinary forks keep
their existing interpretation; no stored records are migrated. Server regressions cover
published corrections on A and carried B, including moved evidence, lineage acceptance,
idempotent retries, ordinary fork inputs, and old review records. ResearchSpace itself
is not exercised by these regressions.

## As built: semantic refusal on correction delivery (2026-10-25)

The correction adapter submits through C's checked human-output admission (ADR-0025).
Data model term and SHACL violations, changed data model/source versions, and quotes or offsets
that do not match the frozen source are refused as `output_invalid`, with checker
findings. The review remains unanswered. The proposal remains durable and reports
`delivery_failed`, `delivered: false`, and delivery failure `output_invalid`; no
extraction is created for that answer. It is not retried by the delivery sweep.
When B's checks stop for a transient reason (`time_limit_exceeded`, `engine_failed`),
the proposal stays `recorded` and the sweep delivers it later. Any other reason a check
could not run is an `output_invalid` delivery failure, so no proposal is retried forever.

Valid corrections, including corrections of a published carried revision, are
delivered and can be accepted in the existing lineage. The review base and the answer
carry every document version of the base result, so a result anchored in several
selected documents (W-15) is corrected on all of them. The checked output is kept
with the human entry. As for agent submissions, retaining B's full check report is
after-demo work (threads.md, "Checks on human structured answers").
