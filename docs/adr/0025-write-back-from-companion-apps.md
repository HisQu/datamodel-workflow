# ADR-0025: Companion edits as proposals against published revisions

- Status: accepted by Johannes 2026-10-21 ([verbatim](../sources/johannes-intent-2026-10-21.md#adr-0024-and-adr-0025-same-morning-verbatim))
- Date: 2026-10-21
- Decider: Johannes
- Requirements: FR-DATA-5, FR-VERSION-3 to FR-VERSION-6, NFR-3, NFR-16;
  Q-116, Q-121, Q-124, Q-127, Q-129.
- Proposes an amendment to: [ADR-0014](0014-exchange-through-graph-store-and-files.md)
  and [knowledge-data K-8](../components/knowledge-data.md#k-8--the-backward-direction-designed-not-built-fr-data-5).
- Preserves: [ADR-0003](0003-built-in-versioning-and-collaboration.md), DMW's authority
  and review boundary; [ADR-0024](0024-identity-for-companion-apps.md), human identity.

## 1. Context and evidence

Johannes requires ResearchSpace to integrate as a normal DMW process, with DMW as the
source of truth and no provenance exception ([Q-116/Q-121](../sources/johannes-intent-2026-10-20.md#mvp-3-decisions-q-113-to-q-121-same-day-verbatim)).
Q-124 adds a prepared curator inbox, pre-merge work, send-back/comments, attributable
small fixes and squashable, expandable provenance. Q-127 removes the need for a
detection-only stand-in now that R4/R5 have returned
([2026-10-21 statements](../sources/johannes-intent-2026-10-21.md#verbatim)).

[R5's principal finding](../research/2026-10-21-r4-r5/r5-authoritative-graph-editing-research.md#principal-finding)
is to capture a proposal against an identified publication, then validate, review and
commit in the authority. This is a synthesis, not a comparative trial. R5's source
numbers below refer to that report. Its patch/provenance specifications are strong
evidence about semantics; they do not prove a ready-made ResearchSpace integration.

The [local trial RS-4](../research/researchspace-trial.md#rs-4--how-an-edit-is-stored-key-input-for-k-8)
did observe ResearchSpace v4.1.0 writing into shared `g/data`, without a transaction
across form updates or complete per-edit provenance. On QLever the old published value
survived; on Blazegraph it was deleted. A receipt-graph read alone misses new values.
A net diff cannot recover intermediate edits, evidence or actors. A form-record user
IRI/time is not the missing action log.

## 2. Options and proposed decision

| Pattern from R5 §1 | DMW fit | Decision |
|---|---|---|
| Shared store plus later diff | Detects net drift against a preserved baseline, but loses action boundaries and A→B→A changes. | Keep as an integrity alarm only. Never infer a human author from it. |
| Explicit patch/change request | Carries additions, deletions and base; fits DMW's proposal process. | Use a typed proposal envelope, with materialized changes and preconditions. |
| Edit/provenance records as data | Carries evidence and scholarly context; does not itself authorize replacement. | Combine with the patch and DMW review. |
| DMW editor, companion displays | Preserves one authority; context must survive the handoff. | Use for unsupported edits. It is not evidence that ResearchSpace editing is complete. |

**ResearchSpace submits an immutable proposal to DMW before confirming a saved
correction. It never updates DMW's published release graphs.** DMW durably records
the proposal, associates it with a Workflow human answer, runs checks and queues review.
The response means “proposal recorded”, not “accepted” or “published”.

Use a small ResearchSpace persistence extension/adapter calling a DMW proposal API.
It obtains the editor from ResearchSpace's validated OIDC server session and sends an
authenticated server-side actor attestation bound to the registered app, project,
proposal ID and payload digest. A service credential authenticates the submitting
application; it cannot choose an arbitrary human from request fields. A verifies the
binding, attestation and current account/membership before admitting the human answer.
Use short-lived, audience-bound delegation and replay protection; keep credentials out
of form templates, RDF and logs. This is a proposed integration, not an existing RS-4
feature. Pin and test its actual persistence hook with real ResearchSpace.

Generic forms use this adapter, including deletes. Do not run ordinary in-place CRUD
first and capture it afterward. Setting `targetGraphIri` alone merely moves mutable
state; it does not supply the required durable proposal or actor binding. If the pinned
form component cannot support the adapter, implement the persistence extension before
claiming M3-7b complete. A contextual “Correct in DMW” route remains useful, but cannot
stand in for the required real ResearchSpace round trip (Q-127).

Published graph namespaces are writable only by DMW's publisher. ResearchSpace may
write its own configuration and provisional display data. Its persistence path must
reject attempts to update released model/data/provenance graphs; test raw update and
Graph Store bypasses, not just hidden UI controls. QLever's token proxy is retained
(Q-128), but a shared store token is **not** editor identity or per-graph authorization.
If store permissions are insufficient, enforce graph/write separation at the gateway
or repository boundary. This is required integration work, not a claimed current proxy
capability. Default unaudited forms/raw write tools must not bypass the proposal path.

## 3. Proposal envelope and storage

Proposed schema ID: `dmw-companion-proposal/1`. An envelope contains typed RDF terms
and explicit quad sets, not arbitrary SPARQL to execute against the current store.
RDF Patch could later encode the delta; it does not replace this envelope (R5 S2–S5).
DMW's published packages already exclude blank nodes (K-5). Preserve existing entity
IRIs; mint DMW IRIs for supported new pattern nodes before capture. Reject unresolved
blank nodes and ambiguous inverse mappings rather than guess identity.

| Fields | Meaning and authority |
|---|---|
| `schema`, `proposal_id`, `app_id`, `payload_digest` | Versioned contract and retry key; unique `(app_id, proposal_id)`. Same key and bytes returns the prior acknowledgement; different bytes is a conflict. |
| `parent_proposal_id`, `expected_candidate_head` | Present when editing an existing pending candidate; preserves successive edits and detects concurrent changes to that candidate independently of the published base. |
| `project_id`, `dataset_id`, `publication_version`, `publication_digest`, `export_record_id`, `target_id` | Exact immutable dataset package and target publication the editor saw; DMW verifies the receipt belongs to these IDs. |
| `base_results[]` | Each affected result ID/revision, assertion graph IRI and digest; includes lineage and entity IRIs. No inference of a base from “latest”. |
| `deletions[]`, `additions[]`, `preconditions[]` | Full quads including graph scope; expected old values and relevant field/subgraph state. DMW validates targets against the base and maps the proposal to its authoritative result. |
| `human_binding`, `submitted_by`, `delegation_ref` | Issuer-qualified app subject and mapped DMW account, submitting service/software version, trusted attestation reference. Server-verified fields; never a posted display name. |
| `captured_at`, `received_at` | App-reported capture time and DMW receipt time, distinguished by authority. No invented “exact edit time” for legacy drift. |
| `workflow_ref`, `step_ref`, `thread_id`, `answer_ref` | Exact Workflow/step versions and their human answer. Assigned or verified by DMW; one capture maps to one answer, even after retry. |
| `view`, `form`, `field_paths`, `selection` | Stable view/entity link, form ID/version/digest, changed paths and only review-relevant context; no session URL/token or unrelated filter history. |
| `evidence[]`, `rationale`, `edit_kind` | Source document/segment versions, quote/selectors, citations and reason; data correction, evidence, modelling, identity or interpretation intent. DMW verifies local references/spans. |
| `model_versions`, `shape_versions`, `mapping_version`, `generator_version` | Rules and projection that gave the field meaning; exact DMW version references/digests. |

DMW appends checks, proposal-head revisions, superseding links, review decisions,
accepted result/change-set IDs, commit IDs where applicable, and publication receipts
to a linked history. These are **not** mutable claims supplied by the companion.
Changing a proposal produces a new immutable revision and payload digest; it never
rewrites the original. Edits spanning several results are grouped, with explicit
dependencies and atomic review where required. MVP 3 can limit a data correction to
one result lineage rather than invent partial cross-result commits.

Module C owns the Thread/step answer. Module D owns knowledge-data revisions, checks
and publication records. Module B owns ontology/item change sets and their review.
Module A owns account/subject bindings. The API composes their public ports; modules
do not import one another's internals. Keep an admission/outbox record durably with
the envelope, then idempotently deliver its Workflow answer. A crash after capture
must be recoverable without a second answer. Do not assume a transaction spanning
MongoDB, Git, ResearchSpace and QLever.

## 4. Workflow, review, provenance and publication

For an instance correction, the library Workflow **Correct knowledge data** opens on
the named base result. The captured edit is the human step answer (`review_output`),
attributed to the editor. The candidate is a new module D result revision with
`generation: corrected`, stable entity IRIs and `prov:wasRevisionOf` the base result.
Validation uses pinned rules/evidence; it also records revalidation under current rules
when needed. A valid form is not historical truth (R5 S13).

The curator inbox shows the base/proposed/current statements, evidence, author, surface,
checks and review scope. It prepares work for the curator instead of requiring their
connector to make the proposal. The proposer can inspect their candidate before merge;
other users see the published state unless explicitly opening that candidate.

- **Data:** proposed D results use D's curation decision and revised-result lineage.
  Add send-back/comment and candidate-head checks through the Workflow/review surface;
  do not pretend they are already module B Git change sets. Existing K-8 only describes
  accept/reject, so send-back and inbox integration are part of M3-7's proposed scope.
- **Model:** open a modelling Thread, then a module B proposal branch/change set with
  the captured edit as evidence. R-1/R-2's exact-head approvals and scope coverage,
  R-3's consistency/acknowledgement rules, term alignment and checks apply unchanged.
- **Small curator fix:** record a new candidate revision with the curator as its author.
  Re-run affected checks; prior-head approvals no longer count. Record acceptance
  separately. No new exemption from existing curator or four-eyes policy is created.

The inbox combines these subjects; it does not combine their storage or grant new
permissions. Apply the existing check/acknowledgement policy and current review
authority at the commit boundary; this adapter grants no exemption or stricter merge
policy of its own.
Only accepted result revisions enter a new dataset version, with at most one revision
per lineage. Superseded accepted versions remain byte-identical. A modelling change is
not silently accepted because its originating data proposal was accepted.

Map recorded events to PROV-O: the proposal/candidate is a `prov:Entity`, generated by
an edit `prov:Activity` associated with the human and submitting software in separate
roles; it `prov:used` the publication, evidence and form/rule versions. Candidate and
accepted revisions use `prov:wasRevisionOf`; a separate review activity names the
curator, decision, reason and reviewed head. Do not infer approval from authorship or
map an administrative acceptance to CRMinf scholarly belief (R5 S7–S12).

For **Q-124**, publish compact final provenance linked to an immutable, access-controlled
full PROV bundle/event history by stable IRI, format version and digest. Use PROV-O
named graphs in TriG, with DMW's versioned vocabulary for event order, deltas and review
fields. Hash their blank-node-free canonical N-Quads using K-5's existing rules. The bundle
retains every human edit, revision delta, parent, check, send-back, fix and decision,
including ordering and accepted-head mapping. Expansion must reconstruct the same
change graph and verify its digest. A summary or list of authors alone is not reversible
compression. Published summaries contain opaque actor references only.

This is a proposed bundle contract, not an existing universal squash standard. Preserve
ADR-0003's merge commits and full proposal history. A Git squash policy needs explicit
reconciliation with that accepted ADR; compacting published provenance need not change
Git merge semantics. No full-history deletion is authorized here.

```mermaid
sequenceDiagram
  actor H as Historian
  participant R as ResearchSpace
  participant A as DMW accounts and proposal API
  participant W as Workflow and candidate store
  actor C as Curator inbox
  participant P as DMW publisher and QLever
  H->>R: Open publication vN and evidence
  H->>R: Correct a supported field
  R->>A: Envelope with base vN, delta and trusted actor binding
  A->>A: Verify actor, permissions, base and retry key
  A->>W: Persist capture and deliver one human answer
  W-->>R: Proposal ID and candidate head recorded
  R-->>H: Pending review
  W->>W: Validate candidate and prepare review
  W->>C: Base, proposed, current, evidence and checks
  alt Current base changed
    C->>W: Request resolution or record rebase
    W->>W: New head, checks and renewed review
  else Base still current
    C->>W: Review exact candidate head
  end
  C->>W: Accept with current authority and checks
  W->>P: New immutable accepted dataset version
  P->>P: Guarded export, retain pending proposals separately
  P-->>R: Publication receipt linked to proposal
  R-->>H: Accepted correction now published
```

## 5. Allowed edits and generic forms (Q-121, Q-129; R5 §6)

The boundary depends on the **meaning of a change**, not simply the RDF predicate's
namespace. Using `fco:participatingActor` on a participation is instance data. Changing
that property's domain is modelling. M3-14's current “predicate is a model term” test
would misclassify ordinary corrections; propose its replacement to that lane's owner.

| Edit | Companion surface | DMW route |
|---|---|---|
| Supported literal/label or role/link correction on an existing instance, within the released pattern | Generic proposal form with old value and evidence | Correct knowledge data; checks, curator review, new D result revision. |
| Evidence/citation addition | Evidence form with exact target | Review evidence linkage separately from the asserted historical conclusion. |
| Source transcription correction | Contextual request on the pinned source span | Source/corpus correction Workflow; never overwrite the frozen source via a data patch. |
| New participation/factoid node needed for a supported correction | Reusable pattern form, DMW-minted IRI and complete evidence | ABox proposal in the same result lineage. General new extraction and entity resolution remain separate Workflows. |
| Entity merge/split, identity/deletion with dependants | Capture structured intent and affected IRIs | Explicit identity/impact Workflow and review; MVP 3 routes here without executing a generic destructive save. |
| New interpretation or competing claim | Attributed request/assertion, preserving alternatives | Interpretation Workflow; never silently replace stated factoids or equate all disagreement with an error. |
| Classes/properties, domains/ranges, axioms, shapes, extraction/projection rules, new model gaps | Model pages stay read-only with a contextual proposal action | Modelling Workflow, term alignment, change set and any migration/impact review. |

**Recommendation: generic generation by default, with explicit capability coverage.**
Generate a page for every discovered class; generate writable proposal forms for data
patterns with an unambiguous supported edit contract. Prefer versioned SHACL shapes for
field paths, datatypes, value classes, cardinalities and enumerations, with ontology
labels/help as presentation metadata. Use a shared renderer and reusable pattern
descriptions rather than one handwritten form per class.

SHACL explicitly permits UI building from shapes, but specifies validation rather than
a complete user interface ([SHACL abstract](https://www.w3.org/TR/shacl/), accessed
2026-10-21; R5 S13). R5 S23/P7 show ontology/shape-driven forms in metaphactory and
HERITRACE. They do **not** establish automatic SHACL forms in pinned ResearchSpace.
The [current DMW generator](../../tools/researchspace-config/README.md) only supports
configured editable types and direct datatype properties with that class as domain.
It is not yet the proposed shape/pattern compiler or persistence adapter.

An ontology alone cannot determine required fields, evidence policy, inverse update
scope or which triples an interface owns. On the inspected FCO 0.7.0/RGO 0.5.0 pin,
the upstream stack supplies prose extraction rules rather than SHACL
([ontology move §1.2–1.3](../demo/rg/ontology-move.md#12-what-the-stack-models)).
Use the project's reviewed shapes from M3-12; do not claim upstream coverage. An
ontology-only fallback may show fields and request a modelling contract, but must not
invent constraints or perform ambiguous writes.

FCO is not a flat “person plus date” record:

- A factoid asserts an event/state and refers to its source. Actors connect through
  participation nodes with roles. A generic renderer can handle the composite when its
  shape/pattern defines those nodes, joins, ownership and evidence requirements.
- Mentions and quote/position selectors, fragment-local attestations, evidence sets and
  identity assertions are different layers. Editing an attestation's label cannot
  silently rename a canonical person or merge their identity.
- Stated content, inferred assertions, added knowledge and conditional possible-world
  claims have different semantics. Shapes and labels cannot decide which the historian
  meant or whether the source supports it. Current possible-world encoding is unresolved
  on the inspected pin; route that need to modelling/interpretation.
- A flattened date or label view needs a versioned inverse mapping to its source
  factoid/fragment. If several source nodes could supply it, ask for the intended claim
  through the contextual route instead of changing all of them.

These are implications of the pinned patterns, not measured form usability results.
Custom UI can remain necessary for long nested patterns, uncertainty, alternative
readings, complex SHACL/SPARQL constraints and identity decisions. Unsupported shape
features remain server-validated; do not omit them silently and advertise a complete
editable form. Show a coverage manifest per class/pattern: editable paths, read-only
paths and reasons, shape/mapping/generator versions and the DMW proposal route.

For MVP 3, verify reusable forms on **real released FCO/RGO data**: a factoid with its
event/state, participation/role correction and source-span evidence, plus a supported
literal correction. This verifies patterns, not a hardcoded universal type whitelist.
Retain fictional fixtures for tests; they cannot substitute for the actual integration.
Enable further classes automatically where the same reviewed shape features suffice.

## 6. Conflicts, retries and republication

Compare **B** (captured immutable base), **P** (proposed result) and **C** (current
accepted result), plus shape/mapping versions. Also check the candidate head at decision
time. Never replace B with current HEAD and call that a three-way merge (R5 S32).

- If B is still current and preconditions hold, validate P and review that exact head.
- If only independent fields changed, prepare a rebased candidate over C, preserving
  the original envelope and recording the rebase. Validate it and require a fresh
  decision; a machine may prepare it, not approve it.
- If the same field, evidence, identity or mapped subgraph changed, mark a conflict and
  show B/P/C. A missing entity or obsolete shape/mapping also requires explicit resolution.
  “Already the same value” still needs a recorded superseding/duplicate decision.
- Preserve explicit deletions and their old quads. Remove only the identified assertion;
  deleting a display value does not authorize deleting every factoid that supports it.
- Acceptance uses conditional writes on current result/candidate head and dataset latest
  version. A race produces a conflict and no silent overwrite. Model reviews retain
  their existing exact-head/merge checks. An undo is a new reviewed revision.

Pending envelopes and candidates live in DMW outside QLever replacement scope. An
optional ResearchSpace overlay is per proposal/user context and labelled pending; it is
not part of the canonical union graph. On republication, update the publication pointer,
mark stale proposals, and re-render overlays without deleting their records. Remove a
pending marker only after a terminal decision and, for acceptance, a matching publication
receipt. A failed export leaves “accepted, not yet published”, not a false success.

Retain M3-5's export guard for unexpected mutable-target drift. A bare digest check then
PUT has a race; serialize authorized publisher/capture operations per target and enforce
the single-writer boundary. With the new path, durable pending proposals alone need
not block an unrelated release; they survive and become stale if necessary. Unexpected
unaudited graph drift still blocks export until reconciled. A curator can investigate
or resubmit a new witnessed correction, but DMW must not invent the original editor.

## 7. What M3-7 builds and proves

- **M3-7a:** the real correction Workflow and immutable envelope/admission record;
  human-answer authorship; corrected result revisions, lineage and evidence checks;
  base/proposed/current diff; curator inbox linkage, send-back/comments and attributable
  fixes; version/head preconditions and one accepted revision per lineage.
- **M3-7b:** the actual ResearchSpace persistence adapter and trusted human binding from
  M3-8; no direct release-graph mutations; idempotent submission/recovery; publication
  acknowledgement; pending-state preservation and drift guard. M3-6 generates forms
  for this adapter. M3-14 owns the modelling handoff using §5's corrected classification.
- **Proof on pinned real ResearchSpace/QLever:** two fictional historians create separate
  proposals, including a deletion and A→B→A; each capture survives and names the right
  DMW user. Retry/crash does not duplicate a step answer. A spoofed actor, raw write to
  published graphs and disabled/nonmember submitter fail. Unsupported/model edits reach
  the proper Workflow without changing canonical data.
- **Review/publication proof:** republish while a proposal is pending; its envelope and
  history survive. Test disjoint rebase, same-field conflict, deleted entity and changed
  shape/mapping; stale decisions fail. Send back, fix and accept on the current head;
  the next release contains the accepted revision and old package digests remain equal.
  Restart and failed export preserve “accepted, not published”.
- **Q-124 proof:** compact final provenance expands to the original ordered change graph
  with the same digest and all actors/decisions. This is required before claiming
  squashable provenance works, even if the MVP UI initially only links the full history.

No integration is implemented or run by this docs-only ADR. The previous one-day M3-7b
estimate predates the capture/security boundary and must be re-estimated. Accepting this
proposal requires coordinated K-8/ADR-0014 and inbox contracts, the M3-14 classifier
correction, and agreement on the expandable bundle format. Until accepted, any build of
it is **built provisionally, awaiting acceptance**. No new choice of who may approve or
merge is made by a ResearchSpace form, app claim or this shared-inbox design.
