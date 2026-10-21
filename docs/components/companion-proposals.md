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

Steps run in this order. Classification comes before mapping, because a model term's
statements live in the release's model graphs, which no extraction result owns (found
while building, 2026-10-21).

1. **Scratch run.** Load the release's assertion graphs and model graphs (not provenance or
   source graphs), as one graph named by the marker, into a scratch store. Run the updates.
   Diff the marker graph. Refuse a change to any other graph,
   `LOAD`/`CLEAR`/`DROP`/`ADD`/`MOVE`/`COPY`/`SERVICE`, and blank nodes in the result.
   An empty diff is `no_change`.
2. **Classification.** This replaces M3-14's "predicate is a model term" test, as ADR-0025 §5
   asks. A changed triple is **modelling** if its subject is a term declared in the
   release's model graphs, or its predicate is one of `rdfs:subClassOf`,
   `rdfs:subPropertyOf`, `rdfs:domain`, `rdfs:range` or `owl:*`, or it is an `rdf:type`
   whose object is a class or property kind. Otherwise it is an **instance correction**,
   even when its predicate is a model property (`fco:participatingActor`). A capture that
   mixes both kinds is `mixed_edit`.
3. **Mapping.**
   - *Modelling.* A deleted triple maps to the model graph that holds it. An added triple maps
     to the model graph that declares its subject. Several or none: `ambiguous_target`.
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
     model version from the base result's facts.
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
| Envelope, admission records, scratch translation, classification | `server/src/dmw/data/knowledge/connected_apps/` | lane R (was lane K) |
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
  capture ID gives `409`.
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

`dmw_researchspace.generate` makes one page per class and one read-only page per model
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
  DMW IRI and no form. Model term pages keep their read-only page and a "Propose a model
  change in DMW" link (Q-121).
- **Coverage manifest** `coverage.json`, per class: shape and shapes graph, editable paths
  (kind, datatype, class or values, cardinality), read-only paths with reasons, the route
  (`dmw-companion-proposal/1` or DMW), the generator version and the publication.

**State on 2026-10-21.** The RG project has no reviewed shapes on FCO/RGO: the old "RG core
shapes" left `main` in M3-12, phase 3. Real FCO/RGO forms therefore wait for reviewed
shapes of the factoid, participation and source patterns. That is the RG project's
modelling work (owner: lane X and the RG modellers, for example through the library Workflow
"Draft shapes"), not this generator's. Fixture shapes test the generator.
