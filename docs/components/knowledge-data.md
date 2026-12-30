# C-D2 · Knowledge data: extraction results, provenance, datasets and export

Status: draft for M6, built · Owner: module D (`dmw.data.knowledge`) · Container: DMW server ·
Language: Python 3.13

The data side of module D (architecture §4.2). The check side is [checks.md](checks.md).
Johannes: provenance in the data model and a FAIR process are what must never fail
([what must never happen](../sources/johannes-intent-2026-10-19.md#what-must-never-happen-same-day-verbatim));
provenance comes from recorded facts only ([from v1, point 4](../sources/johannes-intent-2026-10-19.md#from-v1-keep-drop-change-same-day-verbatim)).

## Responsibility

Turn the Thread outputs that are data into knowledge data that names its exact sources,
attach provenance built only from recorded facts, let curators accept it, freeze accepted
data into immutable dataset versions, and hand those versions to other systems.

## Satisfies

FR-DATA-3 (provenance from recorded facts, with the core ontology), FR-DATA-4 (export to
QLever and NRESE), the forward part of FR-DATA-5 (and the seam for the backward part),
FR-DATA-6 for its constraint (nothing hardcoded for FactGrid), FR-MODEL-7 (annotation
output becomes data); NFR-2 (identifier, metadata and licence per dataset), NFR-3 (no
statement without a provenance link), NFR-4 (a dataset version exports byte-identically),
NFR-5, NFR-10 (limits), NFR-12 (Oxigraph and every target behind a port), NFR-16.

## Owns

| Record | Collection | Notes |
|---|---|---|
| Extraction result | `data_extractions` | recorded facts of one Thread output, its curation state, graph digests, and its curation decisions (append-only: accept or reject, by whom, when, why), each written in the same write as the state it moves |
| Dataset | `data_datasets` | title, description, licence, keywords; the metadata of the next version |
| Dataset version | `data_dataset_versions` | immutable: number, metadata snapshot, exact members, mapping, package digest |
| Export | `data_exports` | one push of a dataset version to a target, with its state and receipt |

Plus the Oxigraph store on disk (`data.knowledge.store_directory`): one named graph pair per
extraction result. Not owned: the Thread log (module C), item and document versions
(module B), who may curate (module A).

## Concepts

| Term | Meaning |
|---|---|
| **Extraction result** | Knowledge data from one Thread output that is data. In the MVP: an annotation set (W-6) of one document version against one label list version. Identified by the Thread entry that holds the output. |
| **Assertion graph** | The named graph with the extracted statements of one extraction result. |
| **Provenance graph** | The named graph with the PROV-O account of how that result came about. |
| **Curation** | A curator accepts a result into the knowledge data, or rejects it (Q-15: "merge it, for example into the extracted data"). Until then it is a proposal. |
| **Dataset** | A named, licensed collection of accepted results, released in versions. |
| **Dataset version** | An immutable release: exact members, metadata, provenance mapping and IRI base, and the digest of its export package. |
| **Export package** | The canonical N-Quads (or TriG) of a dataset version: every member's two graphs plus the version's metadata graph. |
| **Target** | A configured system that receives packages: a SPARQL 1.1 Graph Store, or a directory for file hand-off. |

## Decisions

### K-1 · Which Thread outputs are data, and what stays a proposal

- **Data:** the final annotation set of a completed agent turn (`turn_finished` with outcome
  `completed` and an `output_entry` whose output is an `AnnotationSet`), and the confirmed
  or edited annotation set of a human `review_output` step (`human_input` with `result`).
  Earlier `step_output` entries of the same turn were replaced by the agent and are not
  data (W-6).
- **Not data:** agent answers (text), change sets (they are content in module B and go
  through review there), failed or cancelled turns.
- Every extraction result starts as a **proposal** (`proposed`). Only `accepted` results
  can enter a dataset. Rejected results stay, with the decision, and are never deleted.
- Recording is idempotent by the output entry: recording the same entry twice returns the
  existing result. The key is the entry's `ThreadEntryRef` in the Thread that owns it, so
  a fork's review of a parent's output links to the parent's result.

The two kinds of annotation Q-43 expects are built apart, each with one review:
- **Content annotations** (what a document contains) go to project content. An annotation
  step whose output goes to content proposes a `dmw-annotation-set/1` artifact as a change
  set in module B, reviewed and merged there. D doesn't record them, and neither does a
  human review of them (`threads/knowledge_recording/facts.py`, `goes_to_content` and
  `reviews_content_annotations`).
- **Extraction results** (provenance annotations and instance data that map to the data
  model) are recorded here in D. Provenance annotation results are accepted by a curator
  of their label list. Instance-data results require `review_change` on the project's
  `knowledge_data` curation scope ([K-9a](#k-9--instance-data-a-second-kind-of-extraction-result-m3-4-q-113-q-118)).
  Content annotation artifacts use B's ordinary change-set review. These are the required
  authorities; confirm runtime enforcement separately before claiming it as built.

So no annotation is reviewed twice (Q-43, Q-75).

### K-2 · How a Thread output reaches module D

Module C may call D; D never calls C (architecture §4.3). Module C's knowledge handoff
(`dmw.threads.knowledge_recording`) listens to `ThreadEntryAppended`. For an entry from K-1
it folds the log into D's `ExtractionFacts` (the facts of T-14) and calls
`knowledge.extractions.record(facts)`. A failure appends a `problem` entry to the Thread
naming the output entry (NFR-5); `POST /threads/{t}/entries/{n}/knowledge-data` records it
again on request, with the same idempotency. `GET /threads/{t}/knowledge-data/unrecorded` lists
the Run's failed recordings D still has no record of, found by their problem entries' key; the
Run's problem card offers the POST for each (PRV-181).

`ExtractionFacts` holds only recorded facts, never model text about provenance:

| Group | Fields |
|---|---|
| Identity | project, owning Thread, output entry number, the entry's time |
| Data | document `VersionRef`, label list `VersionRef`, the annotations as recorded (segment `SegmentRef`, start, end, quote, label, note) |
| Labels | per label used: its key and the ontology term IRIs the label list version links (read from module B at that version) |
| Agent generation | turn, request and result entries, step key; Workflow, step and prompt versions; content and corpus versions, subject; every reference read by selectors and tools; input digest; route kind and name, requested model; agent name, version and model actually used; host, connector, the participant who asked, the authors of covered messages; requested, started and finished times; DMW server version |
| Human generation | the human input and step request entries, step version and key, the reviewer, the time, the reviewed output entry |

The note in an annotation is extracted data (the agent's or reviewer's words about the
span). It is written into the assertion graph, never into the provenance graph.

### K-3 · Graphs: Web Annotation, the core ontology, and PROV-O

Per extraction result two named graphs, both built by pure functions of
`(facts, mapping, IRI base)`: the same input always gives the same quads, and they use no
blank nodes, so the serialisation is canonical without a blank-node algorithm.

**Assertion graph** `<…/extractions/{thread}/{entry}>`, per annotation *k* (1-based, in the
recorded order):

```turtle
<…/annotations/k> a oa:Annotation, prov:Entity ;   # core: assertion_class
    oa:motivatedBy oa:classifying ;
    oa:hasBody <label IRI>, <each linked ontology term> ;
    oa:hasTarget <…/annotations/k/target> ;
    prov:wasDerivedFrom <…/annotations/k/target> ;      # core: source_property
    rdfs:comment "note" .                               # only when not empty
<…/annotations/k/target> a oa:SpecificResource, prov:Entity ;  # core: fragment_class
    oa:hasSource <segment version IRI> ;
    oa:hasSelector <…/target/position>, <…/target/quote> .
<…/target/position> a oa:TextPositionSelector ; oa:start 12 ; oa:end 30 .
<…/target/quote> a oa:TextQuoteSelector ; oa:exact "quoted text" .
```

Offsets are half-open code points into the document text, as in content D-4 and v1
(`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/provenance/assertion_evidence.py`).
A label's IRI is `<label list version IRI>/labels/<key>`.

**Provenance graph** `<…/extractions/{thread}/{entry}/provenance>`:

- the assertion graph is a `prov:Entity`, `prov:wasGeneratedBy` the activity,
  `prov:wasDerivedFrom` the document and label list versions, `prov:generatedAtTime` the
  output entry's time, `dcterms:source` the output entry, and `prov:has_provenance` this graph;
- an **agent turn** is a `prov:Activity` (`dcterms:type dmwt:AgentTurn`) that `prov:used`
  every version and reference it read (Thread entries included), the Workflow, step and
  prompt versions and the input entries; a read citation without a version form (a DMW
  vocabulary release, a person's memory) stays in the Thread log only and never stops the
  recording (built provisionally, awaiting acceptance, 1 Dec 2026); `prov:wasAssociatedWith` the software agent (route kind, route name and
  the model actually used; the requested model is a separate `dmwt:requestedModel`) and
  the host, with qualified associations naming the step version as `prov:hadPlan`; the
  software agent `prov:actedOnBehalfOf` the host; times as `prov:startedAtTime` and
  `prov:endedAtTime`; `prov:wasInformedBy` nothing (no inferred links);
- a **human review** is a `prov:Activity` (`dcterms:type dmwt:HumanReview`) associated with
  the reviewer, `prov:used` the reviewed output, and the result `prov:wasRevisionOf` the
  reviewed result's assertion graph;
- either activity is `dcterms:isPartOf` its **step run**, a `p-plan:Activity` that
  `p-plan:correspondsToStep` the placed workflow step and is `dcterms:isPartOf` the Thread,
  the **run**. dmw-terms declares both as activity types (`dmwt:StepRun`, `dmwt:Run`), with
  the words of neighbouring fields (workflow run, DAG run, task instance, step execution…) as
  `skos:altLabel`, and no run class. A stored result's graphs never state them, so each
  keeps its provenance digest; the run graph below does.

**Run and merge graphs (ADR-0013 extension, 9 Dec 2026; accepted by Johannes 9 Dec
18:07).** Two more named graphs, computed on read and never stored. Each is a pure
function of recorded facts, one mapping version for both (`dmw-run-provenance@6`,
`dmwt:provenanceMapping` on each graph) and the IRI base
(`data/knowledge/graphs/run_provenance.py`, `merge_provenance.py`):

- `<…/threads/{thread}/provenance>`: the Thread is the run, a `prov:Activity` with
  `dcterms:type dmwt:Run`. Each step run of its path (agent, tool or person) has
  `dcterms:type dmwt:StepRun`, `p-plan:correspondsToStep` its placement, and
  `prov:hadPlan` the Workflow version in its qualified associations; it ran for the host at
  its request, and the run names everyone who hosted it. A fork is a run of its own, hosted
  by whoever forked; the parent's step runs stay the parent's. `dmwp:ranDefinition`
  names the step version it ran. A step run `prov:used` the versions it named and its inputs:
  an entry DMW issued, or `…/steps/{key}/runs/{entry}/inputs/{name}` for a value the start
  gave. It `prov:generated` its output entries, each `p-plan:correspondsToVariable` its
  output. For an agent step, `dmwt:usedLlm` states the LLM that ran. From `@4` (built
  provisionally, awaiting acceptance, 10 Dec 2026) each thing a step run read says what it
  is, in the IRIs the other graphs use: every item version `dmwp:versionOf` its item
  (`<…/items/{id}>`), so a used version is tied to its item without a content version's
  graph; the content, corpus and source versions its request names are
  `<…/collections/{id}/versions/{commit}>` (up to `@3` they were written as
  `<…/items/{collection}/versions/{commit}>` and joined no merge or result graph), the
  content version a `dmwp:ContentVersion`, the corpus version a `dmwp:Corpus`; the subject and
  a segment's document are a `dmwp:Document`, each segment a `dmwp:Segment` that
  `dcterms:isPartOf` it; and an input value no entry holds has the `dcterms:type`
  `dmwt:SelectorValue`, computed by a binding's selector, or `dmwt:GivenValue`, given by the
  run. A reference whose collection the run bound (including via a settings or host change) or
  its requests name is written as a collection version (`collections/…`), never as an item
  version with a false `dmwp:versionOf`; any other `<id>@<object id>` is read as an item
  version. From `@5` (built provisionally, awaiting acceptance, 10 Dec 2026) step run
  `prov:startedAtTime` and `prov:endedAtTime` use the server's clock (`at` of the request
  and finish entries, removing the connector's clock times from run graphs), each DMW tool
  call an agent made is a `prov:Activity` (`<…/threads/{thread}/tool-calls/{entry}>`,
  `dcterms:type dmwt:ToolCall`, `dcterms:isPartOf` the step run, `dcterms:source` its
  entry, `schema:name`, `prov:startedAtTime`, `schema:actionStatus`, `schema:error` with the
  problem code on failure, and `prov:used` each read reference — names and IDs only), a tool
  step's built-in tool is `prov:used` as `<…/builtin-tools/{name}/{version}>`
  (`dmwp:BuiltInTool`), `dmwt:serverVersion` is stated on agent and tool step runs (offered
  tools are left out, having no existing term without a new class), each generated output is
  `prov:wasDerivedFrom` the input values its step run used, and each output recorded as an
  extraction result (`data_output_at`) types its extraction IRI (`<…/extractions/{t}/{n}>`)
  as `dmwp:ExtractedStatements` `prov:wasDerivedFrom` that output entry (touching no stored
  extraction graph or digest). A workspace file's
  metadata is one Web Annotation per key (`file_metadata.py`), stated by the run or the step
  that gave it. A tool turn's placement comes from the run's outline. The facts come from
  the Thread's path (`threads/knowledge_recording/run_facts.py`).
- `<…/change-sets/{id}/provenance>`, once merged: the merge (`dmwp:Merge`, keeping
  `dcterms:type dmwt:Merge` as the older form)
  `prov:used` the change set, the base, the merged head and the check report of that head.
  It `prov:generated` the merge commit's content version, and the curator is associated in
  the role `dmwt:CuratorRole`. Each check result states its `dmwp:checkOutcome`, a closed list
  that maps the check engine's statuses; `dmwp:CheckNotChecked` is a question without an answer to
  compare, or a check the run left out (`process:run`). No `prov:wasRevisionOf` is stated, because the
  target head the merge built on is not recorded.
  The merge `prov:wasInformedBy` each curator's approval of the merged head made before it
  (`@2`; built provisionally, awaiting acceptance, 10 Dec 2026):
  `<…/change-sets/{id}/approvals/{review decision}>`, a `prov:Activity` and `dmwp:Approval`
  (keeping `dcterms:type dmwt:Approval` as the older form) that `prov:used` that head,
  `prov:endedAtTime` its time, and its curator
  associated in `dmwt:CuratorRole`. These are the approvals the merge rule counted
  (reviews.md R-2): an approval of an earlier head never counts. Up to `@2` a curator who
  approved twice appeared once, by their first approval, as in the merge record's
  `merge_approvers`; from `@3` each approval appears, since each counted its own coverage
  (a curator may approve again after gaining curation of more items). Who approved the version that was
  merged:

  ```sparql
  SELECT ?head ?curator WHERE {
    ?merge dcterms:type dmwt:Merge ; prov:used ?head ; prov:wasInformedBy ?approval .
    ?approval dcterms:type dmwt:Approval ; prov:used ?head ; prov:endedAtTime ?approvedAt ;
              prov:qualifiedAssociation [ prov:hadRole dmwt:CuratorRole ; prov:agent ?curator ] .
  } ORDER BY ?approvedAt
  ```

  Each approval, and the merge itself, `dmwp:coversVersion` the version at the merged head
  (`<…/items/{id}/versions/{blob}>`) of each changed item its review decision recorded
  covering (`@6` adopts `dmwp:Merge`, `dmwp:Approval` and `dmwp:coversVersion`, council C1,
  superseding the provisional `dmwt:coversVersion` introduced at `@3`). An approval of the merged head that covers other items
  is therefore no cover for this one, and an item the head removed has no version to name.
  Merging is the merging person's own approval of what they cover (R-2): as its curator, as
  their own routine work where the project's rules allow it, or by the installation's
  standing for a system change; the merge decision does not tell these apart. An item only
  the merge covers was admitted without a separate approval. The coverage is what each
  decision recorded; what of it counted under the project's rules, such as an author's own
  approval of an executable change, is not stated. The facts were recorded before, so an
  `@2` graph is the `@3` graph without these triples and without a curator's second
  approval of the same head.
  From `@4`, each version at the merged head of an item the change set changed
  `dmwp:touchedIn` that head and `dmwp:versionOf` its item, and the new content version
  `dmwp:selects` it (audit Q12: selection in a context, no current version): the merge
  refuses an item both sides changed, so the merge commit holds exactly that version. The
  other versions a content version selects are its process graph's to state.

- `<…/curation-decisions/{id}/provenance>` (also served at `<…/curation-decisions/{id}>`
  when RDF is requested): for a curator's acceptance (`CurationDecisionKind.ACCEPT`), the
  standalone acceptance graph (`dmw-acceptance@2`, `packages.py:acceptance_quads`) adds
  `rdf:type dmwp:Acceptance` (council C1) beside `acceptance_triples` so a result's acceptance
  is available as RDF before any dataset release, leaving `acceptance_triples` (frozen dataset
  releases and nanopublication trusty URIs) and stored records or digests unchanged. Access needs `read_project`
  on the result's project; a non-acceptance decision has no acceptance graph.

These computed graphs are served by the resolver (`/id/…`, N-Quads or TriG by `Accept`). Extraction
graphs keep the step version as `prov:hadPlan`. The run graph reads P-Plan's plan as the
Workflow version (review B7).

**Runs in standard terms (V6, decided 28 Oct; built only as far as the provenance graph above).** A Thread is one `prov:Activity`
that follows its Workflow version (`prov:hadPlan`). Each step run, attempt, agent turn,
tool call and person's answer is an activity of its own, with what it used and generated and
who did it; a step run `p-plan:correspondsToStep` its `dmwp:WorkflowStep`, and wfprov
makes each part of the Thread. Status in an export is schema.org action status; the run is
shared as a Workflow Run RO-Crate. The DMW process ontology (`dmw-process` 1.0.0,
[process-governance.md PG-1](process-governance.md#pg-1--an-explicit-meta-model-the-dmw-process-ontology))
adds no run classes. The step version that an agent turn names as `prov:hadPlan` today is a
`dmwp:StepDefinition`, a `prov:Plan`
([decisions](../decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct)).

Approval is never inferred from generation (v1: "Activities describe the actual recorded
action, never approval inferred from generation",
`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/provenance/recorded_events.py`).
Curation decisions are recorded later and so live in the dataset version's graph (K-5),
which keeps both extraction graphs immutable.

**Mapping.** The terms (`assertion_class`, `source_property`, `fragment_class`)
come from a versioned mapping file. The shipped `dmw-standard-provenance@1` uses
`prov:Entity`, `prov:wasDerivedFrom` and `prov:Entity`, with no project core ontology.
The optional `core_ontology` identifies a project's pinned ontology; without one, the
export makes no `dcterms:conformsTo` claim about a research ontology.

`data.knowledge.provenance_mapping_file` remains an installation default override.
`data.knowledge.project_provenance_mapping_files` maps project IDs to project-owned
TOML files; a project override applies to new results and releases of that project only.
Paths are relative to the server's working directory. Configure an override before
recording results, then restart. This project setting is built provisionally, awaiting
acceptance; a future project-content setting can replace the administrative file binding.
See [distribution.md](../distribution.md) for the loading sequence.

**Historical encoding (BND01).** D's `services/encoding.py:resolve_encoding` owns the context
for recorded graphs, accepted statements and missing-store rebuilds. Existing records
retain graph digests, not a reference to versioned mapping/IRI configuration in module B.
The current configuration is usable only when reconstruction matches the entire recorded
`GraphDigests`: assertion and provenance digests, mapping version and quad count.
Otherwise these reconstruction paths return `configuration_invalid`; they never guess
historical terms or rewrite records. For example, a result recorded under A reads unchanged
after a restart with A; a restart with different B refuses that result if its context is
unresolved, while newly recorded results use B. No stored format or migration changes here.

RG supplies `server/seed/rg/provenance-mapping.toml`: `dmw-provenance@3`, FCO 0.8.0
from Daniel Motz's stack, branch `core` of `HisQu/Ontology-Development`, commit
`946e76d4e2723184f05eb52eecf8fa79cfe29f19`. It uses `fco:ExtractedContent`,
`fco:hasSource` and `fco:Fragment`. FCO 0.8.0 widened `fco:hasSource`'s domain from
`fco:Factoid` to `fco:ExtractedContent`, so an annotation's link to its span no longer
makes it a factoid (OMF-1). The terms are OMQ-2 (c), built provisionally 2026-10-27,
awaiting Johannes. This is RG project data, not a platform default. DMW's own extendable terms vocabulary (`dmwt:`) and process ontology (`dmwp:`) remain
independent; projects extend them in their own namespaces.

Dataset versions store the full mapping and IRI base, not a lookup of today's default.
`dmw-provenance@1` (old core `d9cb1be6`, version IRI
`https://hisqu.de/ontology/0.1.0`, terms `rg:Assertion`, `rg:hasSource`, `rg:Fragment`)
and `dmw-provenance@2` (FCO 0.7.0 at `d084bada`, `prov:wasDerivedFrom`) remain readable. Their exports use the recorded mapping and keep
their bytes and digests when the installation or project default changes. Existing
release records need no migration. The old terms stay readable through the versions those records name; the RG model has no bridge module (removed 2026-10-21, [phase 3](../demo/rg/ontology-move-phase-3.md)).
Nothing names FactGrid (FR-DATA-6).

### K-4 · Identifiers (proposal for Q-34)

One configured base, `data.identifiers.iri_base` (default `http://127.0.0.1:8000/id` for
development; chosen once per installation, because published IRIs must not change). Every
IRI is a pure function of an ID or reference, so it is stable, and the server resolves
every form:

| What | IRI |
|---|---|
| Project | `{base}/projects/{project}` |
| Extraction result (assertion graph) | `{base}/extractions/{thread}/{entry}` |
| Its provenance graph · annotation *k* · its target | `…/provenance` · `…/annotations/{k}` · `…/annotations/{k}/target` |
| Dataset · version (also its metadata graph) | `{base}/datasets/{dataset}` · `…/versions/{n}` |
| Curation decision | `{base}/curation-decisions/{decision}` |
| Item version · segment · label | `{base}/items/{item}/versions/{blob}` · `…/segments/{path}` · `…/labels/{key}` |
| Collection version | `{base}/collections/{collection}/versions/{commit}` |
| Thread · entry · turn | `{base}/threads/{thread}` · `…/entries/{n}` · `…/turns/{turn}` |
| A step's run · a person's answer (W-13) | `{base}/threads/{thread}/steps/{flattened key}/runs/{request entry}` · `{base}/threads/{thread}/answers/{entry}` |
| Workflow step | `{base}/items/{item}/versions/{blob}/steps/{key}` (the process graph's `dmwp:WorkflowStep`) |
| User · connector | `{base}/users/{user}` · `{base}/connectors/{connector}` |
| Software agent · LLM route | `{base}/software-agents/{agent or api_key}/{route name}/{LLM or default}` · `{base}/routes/{agent or api_key}/{route name}/{LLM or default}` |
| DMW terms | `https://w3id.org/hisqu/dmw/terms#{name}` (`dmwt:`, dmw-terms 1.1.0-dev, [identifiers.md ID-6](identifiers.md#id-6--moving-dmwt-to-dmwterms)); IRIs `{base}/terms#{name}` from before W-13 still resolve |

A run's activities are the kernel's (`InstanceIris`), so a run export and these graphs name
them alike: an agent turn and a person's answer are each part of their step's run, a
`p-plan:Activity` that is part of the Thread and `p-plan:correspondsToStep` its workflow step
where the recorded Workflow version places it itself (W-13, V6). A turn names the LLM route
it ran with (`dmwp:runsWith`), typed `dmwp:AgentRoute` or `dmwp:ApiKeyRoute`.

The server resolves every form at `/id`, whatever the base: behind w3id.org, a redirect
sends `{base}/…` there. The full layout, with vocabularies, sub-namespaces and named graphs,
is in [identifiers.md](identifiers.md).

IDs are global UUIDv7s and references carry their own versions, so no IRI repeats the
project. Path segments that are not DMW IDs are percent-encoded. `GET` on an IRI answers a
JSON description (kind, canonical reference, the API path that reads it); for extraction
results and dataset versions it also answers `application/n-quads` and `application/trig`.
A description that shows more than the IRI itself (a result's state, a dataset's title)
needs `read_project` in its project; the other forms restate the IRI as its canonical
reference, and reading the content behind it goes through the API path with its own
checks. A result or dataset the caller may not read is not found. Users are named by ID
only, as Git authors are (content D-3); no names or e-mail addresses enter the graphs.

### K-5 · Datasets and versions

- A **dataset** has a title, a description, a licence (required: an SPDX identifier such as
  `CC-BY-4.0` or an absolute IRI; NFR-2) and keywords. Editing it changes only later
  versions.
- A **version** is created with an explicit member list and `expected_latest_version`
  (optimistic concurrency, `dataset_version_conflict` otherwise). Members must be accepted
  results of the dataset's project. The version freezes the metadata, the members with
  their graph digests, the curation decisions that accepted them, the mapping and the IRI
  base, and stores the digest and quad count of its N-Quads package. It never changes;
  there is no update route. Since D4 (2026-10-26) the members are first checked as one
  release, and the version stores the check report ("As built: release checks" below).
- The version's **metadata graph** `<{base}/datasets/{d}/versions/{n}>`: `dcat:Dataset`,
  `dcterms:title`, `dcterms:description`, `dcterms:license`, `dcat:keyword`,
  `dcterms:issued`, `dcterms:creator` (the user), `dcterms:isVersionOf` the dataset,
  `dcat:version`, `prov:wasRevisionOf` the previous version, `dcterms:conformsTo` the
  mapping and the core ontology version IRI, `dcterms:hasPart` each member's graphs, and
  each curation decision as a `prov:Activity` (`dcterms:type dmwt:Acceptance`) that
  `prov:used` the member and `prov:wasAssociatedWith` the curator at its time.
- **Package**: every quad of the members' graphs and the metadata graph, as canonical
  N-Quads: one line per quad, lines sorted by code point, `\n` line ends, UTF-8, no blank
  nodes, literals in the RDF 1.1 canonical form. TriG groups the same quads by graph in the
  same order. Reading a version's package always yields the bytes its digest names; a
  mismatch is `stored_data_invalid`, never served.
- The package is built from the recorded facts, not read back from Oxigraph: Oxigraph
  canonicalises typed literals (a probe on 2026-10-19 stored `"7"^^xsd:nonNegativeInteger`
  as `xsd:integer` and `.120Z` as `.12Z`), so reading back would not be byte-stable.
- The dataset's **catalogue** `<{base}/datasets/{d}/catalogue>` (ontology audit F38,
  `graphs/catalogue.py`, mapping `dmw-dataset-catalogue@1`): DCAT 3's version relations,
  computed from the versions' records on each read and never part of a package or its
  digest. The dataset `dcat:hasVersion` each version; each version is a `dcat:Dataset` with
  `dcat:version` and `dcat:previousVersion` its direct predecessor (DCAT 3 declares both
  relations equivalent to PAV's); its N-Quads package is its `dcat:Distribution`
  `<…/versions/{n}/package>`, reached at the version's IRI, with the stored package digest
  as `spdx:checksum`; its nanopublication export (below) is a second distribution
  `<…/versions/{n}/nanopublications>`, TriG, with that file's digest as checksum and
  `dcterms:hasPart` its root index. No `dcat:hasCurrentVersion` (audit Q12). Served at
  `GET /datasets/{d}/catalogue` and as the RDF of the dataset's IRI (`services/publications.py`).
- **Nanopublications** (the owner's choice of 10 Dec 2026, investigation option (a);
  `graphs/nanopublications.py`, `graphs/trusty_uris.py`, profile `dmw-nanopublications@1`):
  an additional export of a version's accepted results, computed on read; results, their
  digests and the packages stay as they are. One unsigned nanopublication per accepted
  member with statements, named `<{base}/datasets/{d}/nanopubs/RA…>` with a trusty URI
  (module RA) and the graphs `…/Head`, `…/assertion`, `…/provenance`, `…/pubinfo`. The
  assertion graph holds the result's assertion triples as written, with DMW's entity IRIs and
  source references; the provenance graph holds its provenance, the assertion's
  `prov:wasDerivedFrom` the original result, and the frozen acceptance as a PROV activity of
  the curator. The publication information is fixed before hashing: `dcterms:created` the
  event of the first version of the dataset that held the result, `dcterms:creator` the
  project, `dcterms:license` that version's recorded licence, `dmwt:provenanceMapping` the
  profile, and `npx:supersedes` the issued nanopublication of the nearest accepted
  predecessor along the recorded lineage (proposals between are passed over; nothing an
  earlier version did not issue is named). A later version reuses an issued nanopublication,
  so one release exports the same bytes every time. A result is issued only with an
  acceptance frozen in its release; its graphs must still have the frozen digests
  (`stored_data_invalid` otherwise). An `npx:NanopubIndex` lists exactly the issued members;
  above 1,000 the root lists subindexes of 1,000. A member without statements is left out
  and counted (`DMW-Left-Out-Without-Statements`); a version with none to issue is
  `dataset_member_invalid`. Served as one canonical TriG file at
  `GET /datasets/{d}/versions/{n}/nanopublications` and at that IRI. Not built: signing, a
  publisher key, publishing to the nanopublication network, and nanopublications of refused
  proposals or of decisions.

### K-6 · Storage: Oxigraph on disk behind a port

Port `KnowledgeGraphStore`: `replace_graphs(quads by graph)`, `missing_graphs`, `select`
(a read-only SELECT or ASK query over named graphs, bounded; `SERVICE` is refused by
module D's one SPARQL guard, `data/sparql_guard.py`). One
call is one SPARQL update (`DROP`, `CREATE`, `INSERT DATA`), which Oxigraph applies as one
transaction. The adapter is pyoxigraph's on-disk
`Store`, owned by one dedicated thread, because its objects may not change threads
(checks.md, threading model). Every extraction result's two graphs are written when it is
recorded; the store is the queryable copy of the knowledge data. The facts in MongoDB are
the record: a missing graph is written again from them (`ensure_in_store`), so the store can
be deleted and rebuilt. The project's read-only SPARQL route queries only the graphs of
that project's results.

### K-7 · Forward export: one exporter port, two adapters

Port `DatasetExporter`: `export(package) → receipt`. Targets are installation
configuration (`[[data.exports.targets]]`, id, title, kind and kind's settings):

| Kind | Does | Works with |
|---|---|---|
| `graph_store` | `PUT {endpoint}?graph=<IRI>` per named graph, N-Triples body, optional `Authorization: Bearer` | NRESE (`/dataset/data`), QLever (`/` with `ACCESS_TOKEN` and `PERSIST_UPDATES`), Oxigraph server (`/store`), Fuseki |
| `directory` | writes `<dataset>-v<n>.nq` and `.trig` into the target directory | QLever's index build (`qlever index` reads N-Quads), any file hand-off |

- A `PUT` replaces a graph, so a repeated or retried export leaves the same state
  (NRESE's API: "Writing the same content twice leaves the same graph"; QLever's
  [update docs](https://docs.qlever.dev/update/): `PUT` "Replace all triples in a graph").
- The file download (`GET …/versions/{n}/package?format=nquads|trig`) needs no target
  and no record: it is a read of the immutable version.
- An **export record**: `requested → running → succeeded | failed`. The receipt lists each
  graph with its digest and the target's status code, so the backward direction can tell
  later what the target received. A record left `running` by a stopped server becomes
  `failed` with `export_interrupted` at startup: the target may hold some graphs, and
  exporting again overwrites them.
- Bearer tokens are configuration secrets: never logged, never in records or problems.
- ResearchSpace reads its data from QLever or NRESE, so it needs no adapter of its own for
  the forward direction. FactGrid gets nothing special (FR-DATA-6). Since K-13 the screen
  offers ResearchSpace only; publishing to it pushes through its store's target and then
  applies its configuration.

### K-8 · The backward direction: designed, not built (FR-DATA-5)

A later `DatasetImporter` port reads graphs back (`GET {endpoint}?graph=<IRI>`) for the
graphs an export receipt names. A pure diff against the exported version's quads finds
changed graphs; each changed graph becomes a new extraction result with
`generation: imported` (target, export record, time, the importing user), linked by
`prov:wasRevisionOf` to the exported result, in state `proposed`. Curators accept or
reject it like any other result, so nothing from a target enters the data unreviewed.
Statements a target added outside DMW's graphs are listed, never merged. Nothing in M6
blocks this: results are keyed by origin, receipts keep per-graph digests, and the
generation union has room for a third kind.

*As built (spec sweep, 29 Oct).* One narrower path back is built: a supported ResearchSpace
save becomes a proposed correction against a published version and is answered in a
correction Workflow ([companion-proposals.md](companion-proposals.md), ADR-0025;
`server/src/dmw/data/knowledge/companion_admissions/service.py`). It refuses new entities and
additions without inherited evidence. The general `DatasetImporter` above (ADR-0014) is not
built, so QLever and NRESE graphs are not read back. No live ResearchSpace round trip has been
verified.

### K-9 · Instance data: a second kind of extraction result (M3-4, Q-113, Q-118)

An extraction step may ask for **instance data** instead of annotations: an ABox about the
subject document, written against the model version the Thread is pinned to
(`output.kind = instance_data`, tool `submit_instance_data`). It is built provisionally for
the decision rights below, awaiting acceptance.

- **Submission.** `statements`: each is a Turtle fragment and 1 to 10 evidence spans
  (`segment_path`, `quote`, `occurrence`; the server finds the code-point span as for
  annotations, W-6). Individuals are `entity:<local name>`, with `entity:` bound by the server
  to `urn:dmw:entity:`; blank nodes are refused. Nothing is recorded unless **all** of it is
  valid, and every problem is listed with its statement index (`output_invalid`).
- **ABox only.** Every subject is an `entity:` individual; every predicate is a property of
  the bound model (or `rdfs:label`, `rdfs:comment`); every `rdf:type` names a class of the
  bound model. Declaring or changing a class, property, shape or W3C-vocabulary term is
  refused, and so is a term the model lacks: gaps go to a later build-out run (W-5).
- **Shapes gate.** When the terms pass, the shapes of the model version (and its pinned
  libraries) run on the instance graph. A violation refuses the submission, so the agent
  fixes it in the same paid turn. A result is therefore never recorded with a violation.
- **Questions over a Run's result** (Johannes, 30 Nov: which questions are answered on real
  extractions). A check step (`run_checks` on instance data) also asks the model version's
  competency questions, its libraries' included, over the result. Each is asked without its
  expected answer and its test data, which belong to the version's own examples, and reads
  `answered`, `unanswered` or `not_runnable` (`kernel/checks.py` `question_answer`). None
  of them gates: the report's status stays the acceptance gate's. A submission's and an
  acceptance's check ask none. Built by the orchestrator's brief of 30 Nov, provisionally.
- **Graph.** The assertion graph holds the ABox itself (`<individual> a <class> …`), so a
  viewer needs no DMW vocabulary. Each statement *k* is an `oa:Annotation` and the
  mapping's assertion class, with one target per evidence span (position and quote selectors
  on the segment version, as in K-3) and one `rdf:Statement` per triple
  (`…/statements/k/triples/j`, `dcterms:isPartOf` the statement). Every triple therefore
  traces to an exact span (NFR-3) and no blank node is used. The provenance graph is that of
  K-3, with the model version in the place of the label list.
- **Stable IRIs, no matching (Q-118).** `entity:ada` becomes
  `{base}/extractions/{thread}/{entry}/entities/ada`, under the **lineage root**: the first
  result of a chain of revisions. A participant's edit of the result (a `review_output`
  step) keeps the IRIs by recording `entity_root` in its facts. Nothing unifies individuals
  across entries or vitae; interpretation is a later layer (Q-118).
- **K-9a · Working state and merging (accepted by Johannes, 2026-10-21).** These rules
  replace the provisional ones ("curators of the producing step", "newest proposal only").
  The UX and the design must match
  ([verbatim](../sources/johannes-intent-2026-10-21.md#who-accepts-instance-data-and-deciding-within-a-chain-afternoon-verbatim)).
  - *Working state.* In their own Thread, the person who runs an extraction reviews and
    confirms the result in its `review_output` step. That confirmed result is their working
    state. It is recorded as a `proposed` result, and no one else is needed for it. The
    result page calls it "working state of <person>" until it is merged.
  - *Merging.* Accepting an instance-data result merges it into the project's shared
    knowledge data. That needs `review_change` on the curation scope `knowledge_data` of the
    project (module D's scope: module A's assignment of kind `knowledge_data`, kind-wide or
    for the project; scoping per dataset can follow). Curators of the producing step no
    longer decide. Annotation results keep their rule: curators of the label list.
  - *Inbox.* Every proposed instance-data result appears in the Reviews inbox of the people
    who may merge it, in a "Knowledge data" section of "Waiting for me", next to change sets
    (Q-124). The person whose working state it is sees it under "My proposals". No second
    inbox.
- **K-9b · Deciding within a chain (accepted, 2026-10-21).** A lineage is the first result
  and every revision whose `entity_root` names it (`model/lineages.py`). Records carry an
  indexed `lineage` key. Its accepted head is the result accepted last
  (`extractions.lineage_head(source)`).
  - *One project.* A lineage holds one project's results. Reading, deciding, releasing and
    erasing ask for it with the project, so a base or root another project recorded is never
    followed, shown or closed. New facts that name one are refused as a missing result
    (`services/result_projects.py`). For a review, module C takes a base or root without a
    record only where its log holds the entry as the same project's; a carried revision needs
    its record. A carry-forward, which module D makes from a recorded result, keeps that
    result's root also where the root has no record.
  - *Any version.* A curator may accept any proposed result of the lineage. The only refusal
    is a **stale base**, `409 correction_base_stale`. Follow the candidate's
    `reviewed_output` back through proposed results. While the lineage has an accepted head,
    the first accepted result reached must be that head. Otherwise the candidate was made
    against an outdated version and needs a rebase (companion-proposals.md CP-6).
  - *Newer proposals are shown.* The result page lists the lineage's other pending
    proposals: "There is a newer proposal (by <person>, <time>)".
  - *Closing in the same action.* Accepting X supersedes, in the same request, every
    proposed result of the lineage with a later output entry time ("An earlier proposal, X,
    was merged instead"). It also supersedes every proposed result in X's own base chain
    ("Included in X, which was merged"). Each gets a `supersede` decision (curator, time,
    reason, `superseded_by` X), and the state machine gains `proposed → superseded`. Older
    pending proposals outside X's chain stay pending. Their base is now stale, so they need a
    rebase. Rejecting is always possible.
  - *Known limit.* The check and the writes are separate operations, so two curators acting
    in one lineage at the same moment can both pass. The writes are conditional per result,
    so no result gets two decisions. Serialising acceptance within a lineage remains work
    after the demo; release membership validation does not resolve this race.
- **Review.** `GET /knowledge-data/extractions/{t}/{n}` returns `instance_statements` (the
  triples with the stable IRIs and the evidence). The web app's extraction page lists them:
  what each says, the passage that says it, the triples on request. The fuller ABox view
  (abox-view.md) reuses this body.

**As built: review of a carried revision (2026-10-25).** Built provisionally, awaiting
acceptance: the demo-correction owner decision extends `HumanGeneration.reviewed_output`
from an output-entry reference to a result key, including `/r<n>`. Existing entry
references remain valid and serialize unchanged. A correction fork freezes the published
revision's output and key in its optional `correction_base`; its human review uses that
key for entity-root resolution, `prov:used`, `prov:wasRevisionOf` and K-9b's base-chain
check. The original Thread history is retained. Ordinary forks omit the new field and
keep their existing behavior. No migration or rewriting of old review records is needed
([companion-proposals.md](companion-proposals.md#as-built-correction-of-a-carried-revision-2026-10-25)).

### K-10 · Releases for a viewer: model graphs, source graphs and the export guard (M3-5, Q-126)

A dataset version holds, besides its members' graphs and its metadata graph, the graphs a
viewer such as ResearchSpace needs to show the data in context. There is **no union copy**:
QLever's default graph is the union of its named graphs (RS-2).

- **Model graphs.** One per ontology module version of the project content versions the
  members were written against (the instance data's model; for annotations the turn's content
  version), named by the module's item-version IRI (ID-3). Since D4: of the one model version
  the release was checked against. Blank nodes become IRIs
  `…/versions/{blob}/blank-nodes/{label}` (RDF 1.1 skolemisation, canonical labels from
  content D-9), so no blank-node algorithm is needed to serialise the package.
- **Source graphs.** One per document version of the members, named by the document's
  item-version IRI. It carries the **full text** of the document and, for every segment, its
  type, ordinal, offsets and text, each segment `dcterms:isPartOf` its parent and the
  parent `dcterms:hasPart` it (Q-126: the text is referenced directly in the graph; moving it
  out later stays possible). Segment IRIs are those the statements' evidence names.
- **Stable IRIs.** Individuals keep their IRIs along a lineage (K-9, Q-118). A revision's
  assertion graph is `prov:wasRevisionOf` the graph it revises (K-3); a dataset version is
  `prov:wasRevisionOf` the previous one (K-5).
- **Rebuildable.** The release records `context`: the exact content versions and document
  versions, and the sorted graph names. Module B's versions never change, so the graphs
  rebuild byte for byte through the `ReleaseSources` port and the package digest covers them.
  A release made before M3-5 has an empty `context` and keeps its bytes and digest. Without
  the port (a test, no project content) a release has no such graphs.
- **Export guard (K-7).** After each `PUT`, DMW reads the graph back and records a by-value
  digest in the receipt (`read_back`; typed literals are compared by value, because targets
  store numbers and times in their own lexical form, `graphs/comparison.py`). Before the next
  push to the same target, the graphs the last successful export wrote are read again. If one
  differs, the push is refused as `export_target_changed` (409) with nothing written, and the
  error lists the graphs. `captured` names graphs whose change the backward direction (K-8,
  M3-7) has captured, so they may be overwritten; nothing in the API passes it yet. A target
  that cannot be read back (a directory) has no guard.

### K-11 · Results across a source update (M3-3)

- **Dependents (D-1).** Every accepted annotation or instance-data result contributes one
  dependent per evidence span on the changed document versions. Its identifier is
  `<result key>~<k>`, where k counts from zero in canonical order: annotations in order,
  or statements in order then each statement's evidence in order. Its anchor is the
  span's SegmentRef and its quote is the recorded quote. Other documents contribute none.
- **Decisions (D-2).** Apply decisions by result and change set. Every touched span must
  have `carry_forward` before one revision is proposed. Any `withdraw` withdraws the
  result. Any `re_review`, `re_run` or `keep_historical` changes nothing in D; B retains
  the decisions. A pending decision also prevents carry-forward. Spans on documents
  outside the change set keep their anchors.
- **Identity (D-3).** Facts carry `revision`, default zero and omitted when zero. The
  result key is `<thread>#<entry>` for zero and `<thread>#<entry>/r<n>` for the next free
  positive n of that output. `facts.source` still names the original Thread output.
  Records, API source fields, lineage and dataset members use the result key. Revision
  graphs are `{base}/extractions/{thread}/{entry}/revisions/{n}`, with `/provenance` for
  their provenance. Annotation and statement IRIs lie under that graph. Individuals
  retain the lineage root's IRIs (`entity_root`, Q-118 (b)). Revision-zero records,
  graphs and existing release packages retain their bytes.
- **Carry-forward (D-4).** Generation `carried_forward` records `revises` (result key),
  `change_set_id`, `impact` (`unchanged` or `moved`), `curator`, `at` and `note`. A new
  revision is proposed, with the new document version and re-anchored evidence. The API
  composition adapter reads B's old and new segment offsets; D imports no B service.
  Unchanged evidence keeps its position relative to the segment start; moved evidence
  uses B's `new_span`. Offsets remain half-open code points into the document. The
  provenance states `prov:wasRevisionOf` the old graph and a `dmwt:CarryForward`
  activity, associated with the curator through a qualified association with role
  curator, using the old result and new document, with the change set ID as a literal.
  `revises` is the lineage base, so K-9b's stale-base and supersede rules apply.
- **Withdrawal (D-5).** Built provisionally, awaiting acceptance (Q-78 (b), Q-115): the
  explicit state machine allows `accepted → withdrawn`, with a required note and curator.
  A withdrawn result is no longer a lineage head and enters no new dataset version.
  Earlier versions retain their members and digests. Extraction pages and lists show
  the `withdrawn` badge in English and German.

**As built.** `api/knowledge_impact.py` implements B's dependent-source port and is
registered after B and D exist. `model/result_keys.py` owns revision identity;
`model/source_updates.py` builds re-anchored facts as a pure function. The extraction
service records the new proposal; graph builders and the `/id` resolver support its
revision. Extraction API routes use `?revision=n`, preserving revision-zero paths.

**As built M3-9-C6 (2026-10-25).** Bulk carry-forward skips a whole result when an
affected span is changed/removed or has a conflicting decision. Every bulk-recorded
carry-forward decision therefore has its completed revision. Manual per-span decisions
remain staged until all affected spans carry forward. Revision identity is the original
result plus corpus change set; a retry's timestamp, note or curator does not create
another revision. The first revision's provenance is retained.

### K-12 · Releasing from the Ontology page (F2, 2026-10-26)

Johannes: "Ok then this is missleading, and i would also not add a tab for that, i would
expect that to be covered by the Ontology page and have a button there that says like
export7or release or something"
([his words](../sources/johannes-intent-2026-10-26-frontend.md#releases-on-the-ontology-page-the-sections-name-and-the-setup-card-f2-to-f4);
[decision F2](../decisions-frontend.md#f2--releasing-and-exporting-move-to-the-ontology-page)).
A release is a dataset version (K-5); only the place and the steps change.

- **No create-dataset step.** Daten loses "Neuer Datensatz" and its dataset list; Daten is
  the extraction results waiting for a curator. A project's datasets are its **release
  series**. The first release creates the project's dataset; every later one is its next
  version. A project that already has several datasets (made before F2) continues the one
  changed most recently; the others stay listed and readable.
- **The button.** "Veröffentlichen…" / "Release…" at the top right of the Data model page and
  in the project settings' Export section, for members who may `make_release` (F17). It
  opens the Thread view in preparation (WA-11) for the library Workflow "Release the
  knowledge data", beside the page; no modal. The Workflow is also run from the Workflows
  page and the Threads page like any other (Johannes, 27 Oct: "we will make release a thread
  step … reachable from the datamodel page, the projects page and as the workflow itself
  from the workflows or thread pages",
  [his words](../sources/johannes-intent-2026-10-26.md#answers-to-the-morning-decisions-27-oct-morning)).
  Its steps are the dialog's three, as person steps whose view is that part's form
  (`release_part` responses; each answers with the whole `release_request`, its own part
  filled):
  1. **What.** The data model version, the newest preselected, any merged one selectable;
     the release is checked against it (D4). The accepted results, the newest accepted
     revision of each lineage preselected (the picker of K-5).
  2. **Metadata.** Title, licence (required, NFR-2) and description, taken from the last
     release. Keywords carry over unchanged; no field shows them.
  3. **Where.** ResearchSpace (K-13), checked by default when the installation has one
     and the project publishes to it; otherwise unavailable, with the reason and, for
     project administrators, the way to the project setting. QLever and NRESE are not on
     screen: the store behind ResearchSpace is system design (K-13).
  Then **Review the release** (`review_output`, confirm only), and the built-in steps
  `builtin:release_dataset@1` (checks, then freezes) and `builtin:export_release@1`
  (ResearchSpace, if asked). Both run as the person who confirmed, after module A answers
  `make_release` again; a refused release fails its step with the check report. The
  release, with its **file download** (N-Quads, TriG), is on the Releases page.
- **Server.** `POST /projects/{p}/releases` takes the metadata, the members, the model
  version (`model_version`, a commit on the project content's `main`; empty: the newest)
  and `expected_latest_version` (0 for the first release). It checks the members first; a
  release that fails its checks creates neither dataset nor version. The dataset record is
  written only after the version passes, so a refused first release leaves nothing behind.
  It returns the release. It replaces the routes that created an empty dataset, changed its
  metadata and added a version (`POST /projects/{p}/datasets`, `PATCH /datasets/{d}`,
  `POST /datasets/{d}/versions`), which are gone, with the service operations only they used.
- **ADR-0026 slice 3b, as built (27 Oct).** The built-in steps call the service entry points
  of the same names; each is idempotent by ADR-0026's key (release: dataset, expected latest
  version, members; export: release and target), so the server runs either again after a
  stop. `check_release` runs inside `release_dataset`; it is no step of its own yet. The
  release routes stay for API clients until ADR-0026-Q8 is settled; the web app no longer
  calls `POST /projects/{p}/releases`.
- **Where, on the server, as built (library-fixes, 2 Nov).** An answer to **Where** that asks
  for ResearchSpace where it is unavailable is refused with module D's reason
  (`researchspace_not_configured`, `researchspace_not_enabled`), and the step keeps waiting,
  so no release is made only for its publication to fail (O1 of the library proof). The one
  precondition is D's `ResearchSpaceService.require_publishing`, which `export_release` asks
  again.
- **Sidebar.** The Ontology sidebar lists **Releases** below the model versions, newest
  first: number, title, time and the ResearchSpace state. Each links to the release page
  `/ontology/releases/{d}#version-{n}`, which shows the metadata, each version's checks,
  its download and its ResearchSpace state, with "In ResearchSpace veröffentlichen" for a
  checked version that is not live there. The export-target picker and its route
  (`GET /knowledge-data/export-targets`) are gone. `POST …/exports` still pushes a version to a
  named target: the companion-capture tests and the MVP 3 round trip use it; moving them onto
  the ResearchSpace publication and removing it is proposed to their owner.
- **Download.** Decided (Johannes, 26 Oct, late evening): the file download stays beside
  ResearchSpace. It is D4's labelled download (`package_response`; an unchecked version's file
  name ends in `-unchecked`).

### K-13 · One ResearchSpace per installation, published per project (F5, 2026-10-26)

Johannes: "Yes ofc not more than one!"; "i would hope the DMW can handle all the
Researchspace connections seemless, it owns it as a frontend/export to plattform anyways"
([his words](../sources/johannes-intent-2026-10-26-frontend.md#answers-on-names-researchspace-the-workspace-write-back-permissions-and-the-backup-f1-to-f10);
[decision F5](../decisions-frontend.md#f5--a-researchspace-for-the-project-started-from-its-settings)).
Before, an export only wrote the graphs; someone then regenerated ResearchSpace's
configuration and restarted it by hand (`docs/demo/mvp3/README.md`, `scripts/demo/generate.py`).

- **Installation.** `[data.researchspace]` names the one ResearchSpace: the `graph_store`
  export target of the store it reads (`export_target`; empty: the installation has no
  ResearchSpace), the generator's settings and the runtime adapter. Which store that is
  (QLever today, NRESE perhaps later) is system design, not a user choice.
- **Project rule.** Each project switches publishing on or off with its rule
  `publish_to_researchspace` (off by default). Owner decision (26 Oct): module A records it
  like every project rule, with a reason and gated by `manage_project_settings` (accounts.md
  ST-1), and the project settings show it in their Rules section. Module D reads it through
  the port `PublishingRules` and re-applies ResearchSpace's configuration when module A's
  event `ProjectRulesChanged` names it; module D stores no copy. `GET
  /projects/{p}/knowledge-data/researchspace` says whether the installation has a
  ResearchSpace, whether the rule is on and which release is live.
- **Administration.** Administration → ResearchSpace shows the connection and how it runs.
  Installation administrators own the connection (F10); today it is the server's
  configuration, so the page shows it rather than editing it.
- **Own graphs and pages.** A project's releases are its own named graphs (K-10). Its
  pages, forms and search are generated into its own folder, scoped to its live release,
  with its own search page and form IRIs (`dmw/projects/{key}/…`). The installed
  configuration is the composition of every live project's folder. Two projects that would
  install different pages for the same resource (a shared class or term IRI) are refused
  by name, not overwritten (open point below).
- **Publishing.** `POST /datasets/{d}/versions/{n}/researchspace` (`make_release`, F17; the
  project must publish to ResearchSpace) runs one **publication**, recorded in
  `data_researchspace_publications` with a state machine (States and lifecycle):
  1. *exporting:* the version is pushed to the export target (K-7, with its guard and
     receipt);
  2. *configuring:* DMW regenerates that project's configuration from the version (its
     package, its model graphs, the installation's label settings and any separately
     supplied shapes, M3-9-G2) and composes the installation's configuration;
  3. *applying:* `ResearchSpaceRuntime.apply_configuration` makes ResearchSpace use it;
  4. *published*, or *failed* with the step's problem. The version becomes the project's
     **live** release. A server stopped mid-way fails it as `researchspace_interrupted`;
     publishing again repeats every step (all are overwrites).
  Publications run one at a time per installation. Switching a project off composes and
  applies the configuration without it; its graphs stay in the store (no published data is
  deleted).
- **Ports.** Generating stays in the reviewed tool `tools/researchspace-config`; DMW calls
  it through `ResearchSpaceConfigurator` (`generate(project, input) → folder`,
  `compose(folders) → configuration`). Its first adapter runs the tool's commands.
  The tool is bound per installation (`data.researchspace.tool_command`, which `just
  configure-local` writes for a checkout); the platform ships none, so without it the
  installation has no ResearchSpace.
  Applying is one narrow port, the seam the F9 supervisor implements later:

  | Port | Operation | Meaning |
  |---|---|---|
  | `ResearchSpaceRuntime` | `apply_configuration(configuration)` | install the composed configuration graphs and make ResearchSpace reload; return once it answers or the wait ends |
  | | `status()` | `running`, `stopped`, `unreachable` or `not_configured`, for the setting and the dialog |

  The first adapter, `ComposeResearchSpaceRuntime`, sends the composed configuration graphs
  (`install/graphs.json`, one N-Triples file per graph, written by the tool's `compose`) to
  the store through the ResearchSpace export target, with its configured endpoint and token,
  and deletes the graphs the app no longer has. Then it does what `just rs-restart` does
  today (`docker compose -f compose.researchspace.yml restart researchspace`) and waits for
  ResearchSpace's address to answer. The tool names no endpoint and holds no token. Who
  starts and keeps the containers running is F9 (an ADR, separate); nothing here starts or
  stops a stack.
- **Developer PCs only** (ADR-0030, proposed): the first adapter is configured as
  `kind = "developer_compose"`, and the configuration is refused when ResearchSpace is set up
  and the server listens beyond loopback (`server.host`), as an installation's does. An
  installation publishes to ResearchSpace once the supervisor implements the port.
- **Host needs of the first adapter**: the server process runs the
  `docker` CLI against the Docker engine of the ResearchSpace stack, which is
  administrator-equivalent access to that host; it runs the tool through `uv` with the
  tool's own environment (`tool_command`); and it writes the folder the stack mounts
  (`installed_directory`). Engine access is root-equivalent, hence the rule above.
- **Open.** Pages for resources two projects share; per-project label predicates and UI
  languages (installation-wide for now); setting the ResearchSpace connection on the
  administrators' screen (F10: installation administrators own it; today it is the
  configuration file).

## States and lifecycle

```mermaid
stateDiagram-v2
  [*] --> proposed: recorded from a Thread output
  proposed --> accepted: accept (curator of the label list)
  proposed --> rejected: reject (curator, with reason)
```

```mermaid
stateDiagram-v2
  [*] --> requested
  requested --> running: start
  running --> succeeded: every graph written
  running --> failed: a target error, or the server stopped
  requested --> failed: target unknown or disabled
```

A ResearchSpace publication (K-13):

```mermaid
stateDiagram-v2
  [*] --> requested
  requested --> exporting: export
  exporting --> configuring: graphs written
  configuring --> applying: configuration composed
  applying --> published: ResearchSpace uses it
  requested --> failed: no ResearchSpace, or the project does not publish
  exporting --> failed
  configuring --> failed
  applying --> failed: or the server stopped
```

Dataset versions have no states: a version exists and never changes.

## Provided interface

Python: `dmw.data` exports `DataModule` (with `knowledge: KnowledgeData`), `ExtractionFacts`
and its parts, and the types in their signatures. Errors are `DmwError`; not found is
`resource_not_found` with `resource_kind` `extraction`, `dataset`, `dataset_version`,
`export` or `export_target`.

| Service · operation | Input → output | Errors | Idempotent |
|---|---|---|---|
| `extractions.record` | `ExtractionFacts` → `ExtractionView` | `output_invalid` | by output entry |
| `extractions.decide` | result, accept or reject, comment, curator → `ExtractionView` | `illegal_state_transition`, `invalid_value` | no |
| `extractions.list` · `view` | project, state filter · result | not found | yes |
| `datasets.list` · `view` · `versions_of` | project · dataset | not found | yes |
| `datasets.freeze` | dataset record, members, expected latest, model version, actor → version with its check report; `Releases` is its one caller | `dataset_version_conflict`, `dataset_member_invalid`, `dataset_checks_failed`, `content_limit_exceeded` | no |
| `datasets.package` | version, format → bytes | `stored_data_invalid` | yes |
| `publications.catalogue` · `nanopublications` | dataset, format → its catalogue graph (K-5) · version → its nanopublication export, TriG, with counts | not found, `stored_data_invalid` · `dataset_member_invalid` | yes |
| `exports.push` | version, target, actor → export record | not found, `dataset_version_unchecked`, `export_target_changed`, `export_target_failed` | no (but repeatable) |
| `releases.release` · `list_of` | project, metadata, members, model version, expected latest, actor → version (K-12) · project → releases with their ResearchSpace state | as `freeze` | no · yes |
| `researchspace.view` · `rule_changed` | project → availability, rule, live release · project: re-apply when module A changed the rule (K-13) | none | yes |
| `researchspace.publish` | version, actor → publication record (K-13) | `researchspace_not_configured`, `researchspace_not_enabled`, `dataset_version_unchecked`, `export_target_changed`, `researchspace_projects_conflict`, `researchspace_unavailable` | no (but repeatable) |
| `queries.select` | project, SPARQL → solutions | `invalid_value`, `content_limit_exceeded` | yes |
| `identifiers` | pure IRI forms and their parser | `invalid_identifier` | yes |

HTTP (`dmw.api.routes.data`), behind module A's session:

| Route | Needs |
|---|---|
| `GET /projects/{p}/knowledge-data/extractions` · `GET /knowledge-data/extractions/{t}/{n}` · `GET /projects/{p}/datasets` · `GET /datasets/{d}` · `…/catalogue` · `…/versions/{n}` · `…/nanopublications` · `…/package` · `…/exports` · `POST /projects/{p}/knowledge-data/sparql` · `GET {base path}/…` | `read_project` |
| `POST /knowledge-data/extractions/{t}/{n}/decisions` | `review_change` on the label list item (its curator, FR-ACCESS-3; Q-75) |
| `POST …/versions/{n}/exports` | `propose_change` (Q-76) |
| `POST /projects/{p}/releases` · `POST …/versions/{n}/researchspace` | `make_release`: the roles the project's rule `release_roles` names, by default project administrators (F17, built provisionally, awaiting acceptance; accounts.md ST-1); after the switch to groups as permission sets, the group permission "Make and publish releases" (accounts.md GS-2) |
| `GET /projects/{p}/releases` (each release with its newest publication and whether it is live) · `GET /projects/{p}/knowledge-data/researchspace` · `GET /knowledge-data/researchspace` | `read_project` (the last: any signed-in user) |
| `POST /threads/{t}/entries/{n}/knowledge-data` | `propose_change` in the Thread's project |
| `GET /threads/{t}/knowledge-data/unrecorded` | reading the Run (`readable_run`) |

New error codes: `dataset_version_conflict` (409), `dataset_member_invalid` (422),
`dataset_checks_failed` (422, the release's check report in `details.checks`),
`dataset_version_unchecked` (409, an export of a version without a passing check report),
`export_target_failed` (502), `export_interrupted` (500, recorded only),
`stored_data_invalid` (500); since K-13 `researchspace_not_configured` (409),
`researchspace_not_enabled` (409), `researchspace_projects_conflict` (409, the shared
resources in `details.resources`), `researchspace_configuration_failed` (422, recorded: the
generator refused the release, its words in `details.tool`), `researchspace_unavailable`
(502, recorded) and
`researchspace_interrupted` (500, recorded only).

`dataset_member_invalid` for refused members has a fixed message and lists each problem in
`details.problems`, in one of two shapes. Clients word them in their own language.

| Shape | Meaning |
|---|---|
| `{extraction, reason}` | The member is no result of the project (`reason`: `not_found`) or is not accepted (`reason`: its curation state, such as `proposed`). |
| `{lineage, reason, members, accepted_head}` | Several members are revisions of one lineage (`reason`: `multiple_revisions`): the selected `members`, and the lineage's current `accepted_head` or `null`. |

## Required interfaces (ports)

| Port | Provider | Smallest interface |
|---|---|---|
| Label list versions | module B | `process_items.open_label_list(VersionRef)` |
| `DocumentCollection` | kernel | the four collections above |
| `KnowledgeGraphStore` | here | Oxigraph on disk, one thread |
| `DatasetExporter` | here | one adapter per target kind |
| `PublishingRules` | module A (K-13) | `publishes`, `publishing_projects`; adapter in `api/researchspace_rules.py` |
| `ResearchSpaceConfigurator` | here (K-13) | `generate`, `compose`; adapter: the tool's commands |
| `ResearchSpaceRuntime` | here (K-13); F9's supervisor later | `apply_configuration`, `status`; adapter: Compose |
| `Clock` | kernel | |

## Invariants

1. Every statement in an assertion graph belongs to an annotation whose target names one
   exact segment version and code-point span (NFR-3).
2. Every assertion graph has a provenance graph with its generating activity, the versions
   used, and the agent or person responsible; built only from recorded facts.
3. The same facts, mapping and IRI base give the same quads, byte for byte.
4. A dataset version never changes; its package always has the digest it was created with.
5. Only accepted results of the dataset's project are members.
6. An IRI, once issued, names the same thing forever and resolves on its server.
7. No secret, no user name and no e-mail address enters a graph, a record or a log line.
8. Only a version whose members passed their checks together, against one model version,
   leaves DMW through an export (D4).

## Configuration

Section `[data.knowledge]`: `store_directory`, `provenance_mapping_file`, `project_provenance_mapping_files`,
`maximum_listed_extractions`, `maximum_members_per_version`, `maximum_package_quads`,
`maximum_query_solutions`. `[data.identifiers]`: `iri_base`. `[data.exports]`:
`request_timeout_seconds`, and `targets` (empty by default; the file download is always
available). `[data.researchspace]` (K-13): `export_target` (empty: no ResearchSpace),
`dmw_origin`, `label_predicates`, `ui_languages`, `configuration_directory`,
`tool_command`, `timeout_seconds`, `separately_supplied_shapes`, and `[data.researchspace.runtime]`
(`compose_file`, `service`, `ready_url`, `ready_timeout_seconds`).

## Testing

Pure: graph building is deterministic and complete (every annotation has a target with a
segment source; every graph has its provenance); IRIs round-trip through the parser;
packages are byte-stable for one version; the curation and export machines. Services with
in-memory records: a version is immutable and rejects non-accepted members; decisions
need the label list's curator (route tests). Adapters: the Graph Store push against a
local stand-in endpoint, the Oxigraph store on a temporary directory.

## Open points

Q-34 (proposal in K-4), Q-43 (K-1 builds option (b) as the least committal step), new:
Q-75 (who accepts extraction results), Q-76 (an action for datasets and exports), Q-77
(the DMW terms namespace), Q-78 (withdrawing an accepted result), Q-79 (running the exchange
against real QLever and NRESE).

## As built in M6

- **Real targets (Q-79, 2026-10-20):** opt-in acceptance in
  `server/tests/data/knowledge/test_real_exchange.py`, using the production release
  builder and exporter port. Disposable QLever and NRESE setup, exact builds,
  restart/replacement checks and protocol limits are in the
  [exchange evidence](../demo/2026-10-21/exchange.md). `just qlever-up` / `qlever-down`
  and `just nrese-build`, `nrese-up` / `nrese-down` run outside `just check`.

- **Server:** `dmw.data.knowledge` with `model/` (facts, curation, datasets, exports, IDs),
  `graphs/` (RDF values and the canonical writer, vocabulary, the mapping and its shipped
  `provenance-mapping.toml`, IRIs, the assertion, provenance and package builders),
  `store/` (port and the Oxigraph adapter), `exporters/` (port, Graph Store, directory),
  `records/` (MongoDB) and `services/`; `KnowledgeData` in `knowledge/module.py`. Module C's
  side is `dmw.threads.knowledge_recording` (the fold from the log in `facts.py`, the event
  subscriber in `service.py`). Routes: `dmw.api.routes.data`.
- **Curation decisions** live inside the extraction record, appended by the same write
  that moves its state, so a decision and its state never part. There is no separate
  collection.
- **Native threads:** the check engine's thread owner became `dmw.data.native_workers`
  (`NativeThreads`, one per component), shared by the check engine and the knowledge store.
- **Reference text types** (`VersionRefText` and the others) moved to
  `dmw.kernel.reference_texts`, used by modules B, C and D alike.
- **Times** in module D are kept to milliseconds, as MongoDB stores them, so a record reads
  back exactly as written and its graphs rebuild byte for byte.
- **Web app:** a Data section (`/data`, `/data/datasets/<id>`,
  `/data/extractions/<thread>/<entry>`): datasets and extraction results by state; per
  result its statements and, for the picked one, its provenance (source segment and span,
  Thread entry, versions, model, agent, host, curator); accept and reject for curators;
  versions with exact members; the export dialog (download N-Quads or TriG, push to a
  target, earlier exports). EN and DE.
- **End to end (2026-10-19, fictional data):** a fake connector ran the annotation step on
  the invented register entry through the MCP endpoint; the output became a proposed result;
  accepting it was refused until the administrator curated the label list; version 1 of a
  CC-BY-4.0 dataset had 117 quads, downloaded twice and through its IRI as identical bytes;
  it was pushed to a pyoxigraph stand-in for a Graph Store (NRESE and QLever were not
  installed, Q-79) and written as files for a QLever index; the downloaded file, loaded
  into a fresh store, answered a SPARQL query joining each quote to its segment version,
  model, Thread entry and curator.

## As built in M3-4 (2026-10-21)

Instance data, K-9. Server: `content/services/instance_data.py` (the term and shapes gate,
module B), `threads/services/output_checks/instance_data_submission.py` and `span_anchoring.py` (evidence),
the MCP tool `submit_instance_data`, `ValueKind.INSTANCE_DATA`, `InstanceDataOutput` in step
definitions, `data/knowledge/graphs/instance_assertions.py` and `ntriples.py` (graph),
`ExtractionFacts.instance_data`. The kernel `Literal` gained an optional language tag, which
only instance data uses. Departures from the plan: the evidence pattern is DMW's own
(Web Annotation targets, K-3), because M3-12 wrote no FCO factoid pattern down; mapping an
extraction to FCO's `Factoid`/source pattern is a later mapping version. Tests:
`tests/content/project/test_instance_data_check.py`, `tests/data/knowledge/test_instance_data_graphs.py`,
`tests/api/routes/data/test_instance_data_routes.py` (MongoDB; Thread, MCP, record, route, IRI).

## As built in M3-5 (2026-10-21)

K-10. Server: `graphs/release_graphs.py` (the two builders, pure), `graphs/comparison.py` (by-value
digest), `services/release_sources.py` (the port and its late attachment), `DatasetRelease.context`,
`GraphReceipt.read_back`, `DatasetExporter.read_back`, the guard in `services/exports.py`, the
error `export_target_changed`; `api/release_sources.py` is module B's adapter, attached in
`api/application.py`. Tests: `tests/data/knowledge/test_release_graphs.py` (pure),
`test_release_context_and_guard.py` (MongoDB, Graph Store stand-in with `GET`, fake module B),
and the opt-in `test_real_exchange.py`, extended: five graphs, the document text found by SPARQL,
read-back equal to the digest of what was sent. Departure: the HTTP export route does not take
`captured` yet (the capture is M3-7). Releases built provisionally for who may export: unchanged
(`propose_change`, Q-76).

## Carry-over

None. v1's symbolic PROV-O (`legacy/dmw/datamodel-workflow-refactor/src/datamodel_workflow/provenance/`)
is evidence for K-3 (deterministic identities, Web Annotation targets with position
selectors, no approval inferred from generation); no code is carried.


### As built: K-9a, K-9b

Module D registers the `knowledge_data` curation scope in `data/curation_kinds.py`.
`model/lineages.py` follows proposed bases and selects the newer and included proposals
closed by a merge. `model/curation.py` records explicit supersede decisions without adding
null fields to older decisions. `services/extractions.py` writes each decision conditionally
and reports results already decided by someone else.

The data routes expose lineage, working-state ownership and closed sources. The Reviews
inbox composes module D proposals in `api/routes/data/knowledge_inbox.py`. The frontend
uses `LineageNotice`, `MergeActions` and `KnowledgeDataSection`, with English and German
texts and the shared member-name display.

Tests: `test_lineages.py`, `test_superseding.py`, `test_instance_data_routes.py`,
`test_extraction_workflow.py`, and `LineageNotice.test.ts` cover the merge rules,
serialization, permissions, inbox, newer-proposal notice and merge confirmation.

### As built: release lineage validation (2026-10-25)

Module D's `services/datasets.py` enforces ADR-0025's one-revision-per-lineage rule
when creating a version. `dataset_member_invalid` reports one `multiple_revisions`
problem per conflicting lineage, with its selected `members` and current
`accepted_head`, even when that head is not selected. This includes carried revisions
of annotations whose original result has no indexed lineage. An older accepted revision
alone is valid: the curator chooses which state to release. Existing datasets and frozen
versions are unchanged; their package reads do not revalidate current membership.

The web version form still defaults to accepted heads. Selecting another revision
replaces the selection from that lineage. A refusal lists each of `details.problems` in
English or German (both shapes are under "New error codes" above), including the
conflicting members and current head. English and German text explains the selection rule.
Tests in `test_lineages.py`, `acceptedResults.test.ts` and `NewVersionForm.test.ts`
cover conflicting lineages, carried results, head and older-state releases, unchanged
earlier package bytes, manual selection, and server error display. Concurrent acceptance
within a lineage remains the separate K-9b limit above, to address after the demo.

### As built: release checks (D4, 2026-10-26)

Johannes accepted D4 ([decisions](../decisions-pending-2026-10-26.md#d4--a-release-checks-the-whole-not-only-each-part),
[answer](../sources/johannes-intent-2026-10-26.md)): a release checks the whole, not only each
part. In his words of 20 Oct: "SHACL and RDF rules are the semantic layer … They are the main
gate … we can't just omit SHACL for ABox acceptance".

**Behaviour change.** Before, SHACL ran once, when each instance-data result was submitted
(K-9), against the model version its Thread was pinned to. A release froze accepted results,
possibly made against different model versions, without checking them together, and the
consistency check never ran on what was published. Now `datasets.create_version` (since K-12, `freeze`) checks the
release first (`services/release_checks.py`), through module B's existing checker
(`InstanceDataService`, behind the `ReleaseSources` port; no second checker):

1. **One model version.** Every member is checked against the project's newest merged model
   version (the head of `main`) when the checks start: the release's content version, a
   snapshot that a merge during the checks does not change. The report and the web app show
   its reference. Its ontology modules are the release's model graphs (K-10), so the published
   model is the one checked.
2. **Each member's terms** pass the gate every submission passes (`check_terms`): its
   statements use only the model's terms for its own `entity:` individuals. A member made
   against an older version is checked again, never upgraded silently. An annotation result
   states nothing of the model, so it is `no_instance_data`.
3. **The whole, in one run** (`check_published`): the version's shapes (and its pinned
   libraries') and the consistency and unsatisfiable-classes checks, on the model plus every
   member's instance data merged as it is published, with the members' stable IRIs (K-9,
   Q-118). So a shape that reads IRIs (`sh:pattern`, `sh:targetNode`) judges the frozen RDF,
   not the working-state `urn:dmw:entity:` names, and a shape whose target's data comes from
   another member sees it (Sol review, two rounds, 2026-10-26). Each consistency result names
   the rule set that ran (checks.md): today the `OWL 2 RL subset` of eight rules with a false
   head over the `reasonable` closure, so a pass says only that these rules found nothing.
4. **Back to the members.** Each listed shapes violation becomes a reason of every member
   whose published triples it involves: a member that holds one of its involved triples (the
   reason names that statement), or that names its focus node. A violation no member names
   stays in the merged shapes report only. Each member carries its terms outcome and its
   shapes outcome apart. The engine lists at most `maximum_findings_per_check` findings per
   check: when a failed shapes check lists fewer than it found, a member no listed violation
   involves gets the shapes outcome `not_determined` (status `not_determined`), never a pass
   and never an assumed failure, and the report's `attribution_complete` is false; the
   release's status counts every finding. The web app shows each check's findings as "5 shown
   · 100 listed · 400 in total", says when members were named from a partial listing, and says
   apart when the byte budget left texts out (`shortened`). (Sol review, round 3: 400 failing
   members read 100 fail, 300 pass before.)

A release passes if every member passes (or has no instance data) and the merged shapes and
consistency checks pass. Otherwise nothing is created: `dataset_checks_failed` (422) carries
the whole report in `details.checks`. A check that could not run (`cannot_run`, such as a time
limit) refuses the release too; a transient one may pass when tried again. A passing release
stores its report as `DatasetVersion.checks`: the content version, the status, each member's
status, reasons and the model version it was made against, the merged shapes report and the
merged consistency report with its rule sets. `GET …/versions/{n}` serves it; the dataset's
version list carries `checks_status` and `checked_against`.

**Report size.** A version may have up to 10,000 members and is one MongoDB document, and a
refusal sends the report whole, while the checkers quote data of any length and a model may
hold many checks. Three settings bound it, each with one owner in module D's configuration
(Johannes's decision on the Sol review's proposal, round 3):

| Setting | Default | Bounds |
|---|---|---|
| `data.checks.maximum_checks_per_run` | 1000 | the checks one engine run may hold (checks.md) |
| `data.knowledge.maximum_check_report_text_bytes` | 256 KiB | every listed text together: summaries, findings, reasons, as the JSON they become (U+0001 takes six bytes) |
| `data.knowledge.maximum_check_report_bytes` | 4 MiB | the whole report, as the record store that keeps it counts it (`KnowledgeRecords.report_size`; MongoDB's BSON encoding in the MVP) |

In this order (`release_report_budget.py`, `ReleaseChecks.of`):

1. **Before any check runs**, the member entries at their largest and the most checks a run
   may hold must fit 4 MiB; otherwise the release is refused at once.
2. **The run** holds at most 1,000 checks; one asking for more runs none.
3. **The skeleton** (statuses, counts, IDs, rule sets and the member entries) counts first.
   If it cannot fit, the release is refused.
4. **The texts** fill what is left, at most 256 KiB. The summaries come first and are kept
   for every check; if together they would take more than half, each is cut to an equal
   share. A text over 2,000 characters ends in "[shortened from N characters]". An involved
   triple over that is left out, and its finding says "[N involved triples left out …]".
   Then the shapes findings, the consistency findings and the members' reasons fill the
   rest, until the next does not fit; `shortened` says so.
5. **The whole** is measured by the record store (`ReportLimits.report_size`); text space is
   taken back until it fits.

Every refusal is one compact `cannot_run` result of kind `run`, which names what was requested
and what was omitted (`too_many_checks` from the engine, `report_too_large` from the report),
and the release's status is `cannot_run`: never a pass, never a silently shorter run. Ten
thousand members with the most checks fit: 2.6 MB as stored (measured). (Before: summaries and
result entries had no collective bound; 64,000 passing shapes made a 16.9 MB report, and 2,000
summaries of U+0001 24 MB.)

**Export.** `exports.push` refuses a version without a passing report as
`dataset_version_unchecked` (409), with nothing written and no export record. The package
download and the version's IRI stay available, as reads of an immutable version, but are
labelled by the one function that builds both responses (`api/routes/data/package_responses.py`):
`DMW-Release-Checks: pass` or `unchecked`, and an unchecked package's file name ends in
`-unchecked`, in either RDF format. The web app's export dialog marks such downloads
"(unchecked)". The package bytes cannot carry the label: an old version's digest fixes them.

**Existing versions.** No migration. A version made before D4 has no `checks` and keeps its
bytes, digest and reads; it can no longer be pushed to a target. To publish its results,
create a new version of them, which runs the checks. A version made without module B (a test,
an installation without project content) likewise has no report.

**Web app.** The dataset page shows each version's release checks on request: the snapshot,
each member with its status and reasons, the merged shapes results, the merged consistency
results with the rule set's name and rules, and the engine; a note when the report was
shortened. A version made before D4 says it was not checked as a whole and cannot be sent to a
target, and the export dialog disables sending it. A refused new version shows the same
report under the error. English and German.

**Throughput.** A release is one run of the check engine for its shapes and consistency
checks, plus a terms check per member that runs no engine.

**Not built.** Choosing an older model version for a release: a release always checks against
the newest. A fuller reasoner than the OWL 2 RL subset: see checks.md "Open points".

Tests: `tests/content/releases/test_release_checks.py` (module B's real checker and engine,
module D on MongoDB: a member failing the newer version's shapes is refused with which and
why; two members consistent alone but contradictory merged are refused with the `cax-dw`
finding; a passing release stores its report and checks an older member again; a shape that
reads IRIs judges the published IRIs; a `sh:targetNode` whose required data comes from another
member passes, and the same property truly missing is refused and names the member);
`test_release_check_values.py` (the byte budget, in JSON bytes, with `x`, U+0001 and `ä`; cut
summaries); `tests/data/knowledge/test_datasets_and_exports.py` (a version without a report
keeps its bytes and reads but is not exported); `test_knowledge_data_routes.py` (the report
through HTTP; both package routes in both formats say `pass`, or `unchecked` with the file
name, and a pre-D4 version is not exported); `releaseCheckDecoders.test.ts`.

### As built: the two lenses and acceptance as a step (documents-and-lenses, 2026-10-28)

From the F84 design pass §9 (D-02, H-21) and ADR-0026 slice 3a. The slice is built
provisionally, awaiting acceptance of its shape; ADR-0026 itself is accepted.

**Reads by document and by term.** `Extractions.of_document` lists every result on any version
of a document, a batch's included, newest first, up to `maximum_listed_extractions`: an
anchored prefix match on `facts.document` and `facts.documents`, with an index on each, so no
stored field and no backfill. `Extractions.uses_of_term` lists the instance-data results whose
individuals are typed with a term or whose statements have it as predicate, by one query over
the store's assertion graphs (K-6), each with its record's state. Routes:
`GET /projects/{p}/knowledge-data/documents/{d}/extractions` (annotation results carry their
spans) and `GET /projects/{p}/knowledge-data/term-uses?iri=`.

**One step decides a result.** A result is accepted or rejected only by answering its
acceptance step, "Accept the knowledge data" (response kind `decide_results`; the part
`choice` is `accept` or `reject`, a reject with a reason). The first step asked for a result
claims it: `acceptance_subject` on the record, one conditional write; any other Thread, a fork
included, is refused. Each decision keeps the key of the Thread answer that made it
(`answer_key`), so an answer repeated after a stop decides once. Module A answers who curates
a result through one rule (`principal_curates`), the same for the routes and the step.

- The library's extraction Workflows ("Extraction: extract instance data", "Extraction mode:
  extract knowledge", "Correct knowledge data") end with the step, bound to their review's
  result.
- A result no Workflow's step decides (an older Workflow version, a carried revision, a
  recording through the API) gets a run of the Workflow whose `purpose` is `accept_results`,
  given the result's key, started by the curator who opens its review:
  `POST /knowledge-data/extractions/{t}/{e}/review` answers with its Thread and step. An
  agent's output that a review step of its own Workflow reviews gets none: the reviewed
  result is accepted after that review, in its Thread (ADR-0026 D2 and the gap at :52). Of a
  proposed result no step claimed, only a curator learns that (409, reason
  `waits_for_its_review`); anyone else gets 403.
- In a fork, a request's reviewed output is the result of the Thread that entry belongs to.
  An answer keeps its key across retries, so a decision D already made is recorded once.
- **Decided together** (#100, #180; built provisionally, awaiting acceptance; Johannes, 13 Nov
  19:58: an explicit decision of a curator on selected, checked results; an uncertain one
  stays unresolved). A curator gives one answer to chosen results of a batch, each waiting at
  its acceptance step: `GET` and `POST /batches/{b}/acceptances`. Each step takes it as its
  own answer, with the key the result's own screen uses, and D marks each decision written
  with the same optional `bulk: {bulk_id, size}` (the orchestrator's decision of 19 Nov, on
  Johannes's delegation; he may reverse). One rule (`bulk_refusal`) leaves out a result that
  is decided, holds an `unresolved` statement or would close another proposal of its lineage;
  D asks it again at its lineage read before the write, so a decision together closes
  nothing. Its checks must pass, a rejection's too (`checks_refusal`). A result left out
  stays open, with why; one its own screen or another decision decided first counts as
  decided already, not as this decision's. The mark's `bulk_id` binds the request's key to
  the batch and the chosen steps. Only a result's own acceptance step takes the answer.
  The browser holds the set until the first write.
- **Removed:** `POST /knowledge-data/extractions/{t}/{e}/decisions`, the free curation route
  (ADR-0026 Q8, Johannes: no deprecated route beside the steps).
- A decided result with no subject (decided before this) stays history: nothing opens for it.

**Web app.** A document's page shows its text once, part by part (O-1; layout built provisionally,
awaiting the orchestrator's decision): the spans of one annotation set on it (module B's content
sets or D's annotation results, v1's span view), and beside each part the statements accepted on
that version, each once (`DocumentParts`, `PartStatements`, `StatementSummary`). A statement and
its words highlight each other; accepted first, proposals and closed results behind one toggle. A term's
usage on the Data model ends with "In the data", by state. The Instances list page is gone: the
review inbox lists what waits; its old address opens the inbox. A result keeps its page at
`/data-model/instances/<thread>/<entry>` (NFR-16) and shows in its one view (`ResultView`:
`ABoxView` with its state, passages, provenance tab and term links for instance data;
`AnnotationSetView` and the result's provenance for annotations). Every place a waiting result
shows offers "Open its review"; the step's view is the answer form (`AcceptResultStep`, the
former curation block).

**A project's presentation of a document (F84 K-07, D-15, P-07; F94, PC-2; document-view.md
package 4).** Documents reads every document in DMW's own reader, from its accepted statements
and the project's view item ([document-view.md](document-view.md)); it frames no page and
starts nothing. The purpose `present_documents` stays in DMW's process vocabulary, which
recorded Workflows name, but nothing starts a Workflow by it any more: the start route and
RG's "Render the regests" (its step, its tool and Daniel's viewer the seed carried) left at the
cutover of 25 Nov 2026. A page a tool rendered (`html_page`) opens from the output entry of its
Run, under the page route's own sandboxing policy. The Regests prototype page and route are
gone; its address opens Documents.

**Provisional choices.** A merged content annotation set shows as accepted, a proposed one as
proposed (B has no other states). The lenses open a result beside the page, asking the split
question as F75 does. After a merge the step does not list the proposals that could not be
closed (`skipped`); the result's lineage notice still names the closed ones.

Tests: `tests/data/knowledge/test_document_and_term_reads.py`,
`test_acceptance_subjects.py`; `tests/content/project/test_document_annotations.py`;
`tests/threads/knowledge_recording/test_result_acceptance.py` (a run opened for a result, found
again, answered once by a curator only; another Thread's step is read-only);
`tests/api/routes/data/test_knowledge_data_routes.py` and `test_instance_data_routes.py` (the
route is gone; a curator decides through the review route and the step's answer);
`addedItems.test.ts`, `humanStepResponse.test.ts`.

### As built: one page per document (regest-pages, 2026-10-28)

Built provisionally, awaiting acceptance of the slice. From the F84 design pass (D-07, D-15,
H-11, K-08) and the package brief; the design pass set the design, so no separate sign-off.

**The contract: one document's accepted statements.** `accepted_instance_data@2` (module B,
`selectors.py`) is the accepted instance data of the Thread's subject document version: the
accepted heads of the document's lineages recorded on exactly that version, their assertion
graphs (K-9) statement by statement: each statement an `oa:Annotation` with its targets there
(position and quote selectors, document-relative) and its reified triples, as canonical
N-Triples. Module C renders it from the Thread's subject (`selector_values.py`) and records
the document and the results read; module D answers it
(`Extractions.accepted_instance_data(project, document)`). A step that reads it binds a
subject. *Departure from the brief's shape:* a version of the existing selector rendering an
existing value kind, not a new one, because a value kind needs a base type in DMW's process
vocabulary, which is released (1.0.0) and only Johannes releases. Two shapes were compared:
(A) one deep value with the document's segments and statements as JSON, which needs that new
base type; (B) RDF text as `@1` already gives, with the text from `subject_text@1`. B was
built.

**By reference, statement by statement** (batch15-fixes-pages, the demo's D3 F1; built
provisionally, awaiting acceptance of the slice). The first render on the demo failed: RG's
entry 10300058 had 38 accepted statements, about 8 KB each with their targets and reified
triples, so the value outgrew what the server sends inline
(`threads.tools.maximum_inline_input_bytes`, 256 KiB), and it grows with every acceptance.
So `@1` and `@2` both render `text_units`, always by reference, as a source scope does:
module C freezes the answer as one unit of kind `statement` per statement, named
`<result>/statements/<number>` (`SourceInputs.freeze_accepted`), and module D gives each
body again when the running tool's connector reads it (`Extractions.accepted_statement`),
checked against the frozen SHA-256. A statement is the graph's self-contained unit (every quad
belongs to a statement, `statement_quads`), so a unit stays far under its 1 MiB bound however
many statements a result has, and the units' union is exactly the accepted graph
(`AcceptedInstanceData.n_triples`). The inline bound and every other input stay as they were.
Connectors read the units under the feature `statement_units/1` (connector.md, "As built:
statement units"); since 3 Nov, as any scope's units, in a file set (`tool_runs/2`).

**One page per document, on request.** *Removed at the document view's cutover (25 Nov 2026,
document-view.md package 4): the start route, `DocumentPresentations` and RG's Workflow, tool
and carried viewer; what follows records what was built.* Documents shows a document's regest
live from its accepted data (F94); it frames no page. The presentation Workflow ("Render the regests" in RG)
is an export of the hosted HTML page, run on request: `POST
/projects/{p}/document-presentations` with the document version starts a run of the Workflow
(module C, `DocumentPresentations`), at the latest model version, in the corpus version whose
latest holds that document version, bound to the one hosted source of the project whose
`main` holds every path the Workflow's `source_version` inputs read. A kept page names its
Thread's subject; `GET …/html-pages?document=` lists the pages about any version of a
document. *Open:* the web app has no control that calls the route since F94; a normal start
from the Workflows list binds no hosted source, so it cannot run this Workflow yet.

**Not rendered on acceptance** (PC-2, Johannes 28 Oct: "Yes take the recommendation"). An
acceptance starts nothing. Until batch 17 each acceptance started a run per document (key
`present-<result>`), delivered through `threads_presentations_due`; that path is removed, and
the storage setup clears records left in that collection.

**RG's projection** (`render-regests.py`). The real accepted result the design was made
against (RG 10300058; Thread `01a181be-2acc-77d3-bed5-73bd9605e430`, result `#41`; 15
statements, 45 triples) has none of Daniel's structure: no fragments, factoids, mentions or
source text. The agent types events, states, entities and clauses directly, with
participations. So the tool adds only: the vita with its head and regests, each a fragment
with its text (`c4o:hasContent`, from `subject_text@1`, found in the entry's text in order);
and each statement put on the fragment that holds most of its spans, offsets counted in that
fragment's text: an event or state it types becomes an `fco:Factoid` asserting it, a legal
clause a reading (`oa:hasBody`), an individual of one of the viewer's own entity kinds an
`fco:EntityAttestation` with an `fco:ExplicitMention` whose wording is the quoted span; a
statement that types nothing (it adds participants, say) adds its spans to the node it is
about. A span whose quote the fragment does not say is not drawn. Entities show by the agent's
own names (`entity:<local name>`). The page has no vita choice (one entry a page), entity bars
on, the detail level as its one control. A statement's, reading's or entity's card posts the
statement's IRI; the app opens its result beside, if it is one of the document's results (a
statement's IRI lies below its result's, K-4).

**The viewer's source on a fresh installation** (D-15). HisQu/Ontology-Development is
private, and DMW's GitHub App is not registered yet, so RG's seed carries
`src/viewer/regest_viewer.py` of `4afd98e0` unchanged, pinned by SHA-256 in `seed.json`
`hosted_sources`, as Daniel's ontology files are carried; the seeding loader makes it the
project's hosted source "Ontology-Development" (one commit, fixed metadata) and pushes it
through DMW's own Git host. Decided by the orchestrator on 28 Oct as pinning, not a fork;
shown to Johannes under `reuse-components`. Once the GitHub App exists, the hosted-source
import can fetch it instead.

**Not built.** P-10: RG's ontology pin is not moved (modules-and-pins). The review inbox
lists instance-data proposals only (S6).

Tests: `tests/seeding/test_hosted_sources.py`; `tests/data/knowledge/test_document_and_term_reads.py`
(one document's accepted data); `tests/threads/services/tool_turns/test_html_page_turns.py`;
`tests/seed/test_rg_seed.py` (the cutover's retirement).

### As built: reading rounds (reading-verdicts, 2026-12-09)

Built provisionally, awaiting acceptance. For a validation study (Johannes, 9 Dec 15:57,
`docs/sources/johannes-intent-2026-12-09.md`): several annotators judge the same frozen
statements, each blind to the others until the study's lead closes the round.

- **Owner.** Module D, beside the results: `domain/reading_rounds.py` (rules),
  `services/reading_rounds.py`, `persistence/reading_rounds_mongo.py`. Verdicts never move a
  result's curation state and enter no graph. The pattern is change-set review marks'
  (CU-5), not their type: a verdict names its statement's digest, and a changed statement is a
  new item, unjudged.
- **A round** names exact results, or a vita assembled from its parts' results (as the regest
  view assembles it), two project label lists (error types, slot types), the error types whose
  refusal needs a comment, each document's readers and whether it is blind (default yes; the
  round's own choice, not a project rule). It moves open → closed once, and open or closed →
  deleted (`reading_round` state machine): a named lead closes it, who holds the right to run
  reading rounds deletes it.
- **Who takes part (issue #288, Johannes, 18 Dec; 19 Dec: "we want to be able to flexibly
  assign leaders and readers mid round multiple and no restrictions").** A round names its
  leads, first the one who opened it, and each document names its own readers (by default
  every annotator named at opening; none is fine), so several readers of one document give its
  agreement. Leads and readers change at any time while the round exists, open or closed
  (`PUT …/people`); a person may lead and read at once, in a blind round too, and then sees
  every verdict while judging (the page says so). A reader taken off a document keeps what they
  gave in the round's record; they no longer open that document, and in the export their rows
  carry `reader_state` = `removed` and they have no empty cells, so each document's grid holds
  only its readers now.
- **The documents of an open round (PRV-184, C-B3).** Whoever holds the right to run reading
  rounds changes them, leading the round or not, as they name its people; a named lead without
  the right does not. It shows them no verdict, no count and not whether a document was judged.
  - *Numbers.* A document never leaves a round's record: verdicts, readings, sent items and
    reruns name it by its number there. So nothing is renumbered.
  - *Adding* (`POST …/documents`) puts documents after the ones there, checked as at opening.
    One that names no readers is read by everyone who reads in the round then. The same document
    with the same results is refused (`reading_document_in_round`), also while nobody reads it.
    A closed round takes none.
  - *Taking out* takes every reader off a document, through `PUT …/people`; *putting back* gives
    it to everyone who reads in the round then. Nothing more is stored: a document nobody reads
    is out of the reading, whichever way it came to that, and what was given on it stays, as for
    any reader taken off. The verdicts of who reads it again count again. A reader added later
    gets the documents somebody reads. While nobody reads any document, as in a round opened
    before its readers have accounts, none is out, and the first reader added gets them all.
  - *Someone taken off a document* they gave a verdict or a reading on is told so when they open
    it or save there (`reading_document_no_longer_yours`). To anyone else it is not found.
  - *Changes that meet.* Every change to a stored round but a rerun is one write
    (`ReadingRoundRecords.change`), which holds only if the round's state, leads and documents
    are still what it was made from; else it is made once more from what is there, then refused.
    So a change of readers never drops a document added meanwhile. A page sends the readers as it
    shows them, so it takes no further change until it shows the last one. Two people who edit the
    readers from two open pages are not told of each other: the later one stands.
- **Who reads and manages what (22 Dec: a round's verdicts are read by its named leads).**
  Module A decides who manages: whoever holds the right to run reading rounds (`review_change`
  on the project's knowledge data) opens rounds and manages every round of the project
  (`by_right`: listed and found, its people changed, deleted while nobody judged). The right
  reads no verdict itself: a holder who neither leads nor reads a round gets `sees` = `none`,
  no progress counts, no document, and no close, export or rerun (`seen_by`); the page offers
  "Lead it yourself". The named leads, with or without the right, read every verdict, open every
  document, close, export and rerun. A round with no lead has none of that until a holder names
  one; no lead is added by itself. A reader opens only their documents, and reads only their
  own verdicts while a blind round is open, everyone's after, a holder who reads too; a lead
  judges only the documents they read. Anyone else: not found. A new lead or reader needs
  `comment` (Readers have it); A's `AccessLists.people_who_may` refuses others
  (`round_person_not_allowed`, naming the account ID).
- **What each is told of a round (PRV-185).** The server sends a caller what they may see of it, in
  the round's read and in the project's list alike (`RoundView`, by `told_items`; the route copies
  it, and the page hides nothing). *Documents:* a reader's own, each under its number in the
  round; all of them to a lead and to who manages the round. *People:* a reader is told of
  themselves alone, blind or not: not who leads nor who else reads. A lead and who
  manages it are told who leads and who reads what. *How far the reading is* (units, "result
  erased", units judged) goes with opening the document: a lead sees each reader's count, anyone
  else their own. On a document, the others' verdicts and comments, where they may be read, stand
  under the reader's number in the round ("Reader 3", `reader_numbers`), the same to everyone; how
  long someone read is only in the export.
- **Deleting (issue #292, Johannes, 18 Dec).** Who holds the right deletes a round that holds no verdict and
  no comment (`DELETE …/reading-rounds/{id}`); one that does is refused
  (`reading_round_judged`) and is closed instead. A deleted round is gone from every list and
  read; its record stays with who deleted it and when.
- **Stored data:** rounds stored before 18 Dec named one `lead` and the round's `annotators`;
  they read as today's shape, and module D's start rewrites them (`upgrade_stored`, logged
  "Reading rounds: nothing to upgrade" once done; then the upcast can go). `data_reading_rounds`, `data_reading_verdicts` (one per round,
  annotator, document and statement) and `data_document_readings` (missing items and seconds
  shown, per round, annotator and document). Annotators are stored by account ID only.
- **Export:** CSV, one table per request (`?table=statements|missing_items`): a row per
  statement and reader of its document (an unjudged statement has an empty verdict) or per missing item,
  each with the seconds the document was shown. Agreement is computed outside DMW. The seconds
  count only while the document's own tab is the one worked in: time a reader spends in another
  tab, such as the guideline opened beside it, is not in them.
- **What the extraction was given (PRV-183).** A document's read names its results' instruction
  files (`instructions`, exact versions), and the page links each, opening beside the document.
  They follow from what is recorded of the turn that made the result: the skills its request in
  the Run's log names, the Markdown files those bundle, resolved at the result's content version,
  and the Markdown files the request says its prompt was filled from. What the agent's own tool
  calls read is not listed: a search records every hit as read. Where the Run
  holds no such request, as when it is gone, the result's step version still names its skills. A reviewed or carried
  result leads back to the agent's. This says what the agent was given, never which rule it
  applied, which nothing records. A file the caller may not read is left out, and a reader needs
  no access to the Run (`api/composition/result_instructions.py`).
- **Erased results.** Erasure stays the owner's right and a round never blocks it. A document
  whose result was erased shows "result erased" on the round page and no longer opens; its
  stored verdicts stay in the export with `document_state` = `result erased`.
- **Web app:** the person's rounds are listed on the Documents start page, the open ones first
  and the closed ones folded away (`ExpandableSection`, "n closed rounds"); a round's page lists
  a reader's documents, or for a lead every document with each reader's progress, Close and the
  two downloads; for a holder the leads and readers to change and, while nobody judged, Delete; a document opens in the regest
  view with the verdict control in each statement's card (`statementParts`) and a box for what
  no statement covers. A statement the view shows by a value on another card, with no card of
  its own, gets its control on that card under its name: every counted unit has one (C-B29).

**Opening a round (a curator of the project's knowledge data).** "Open a reading round" on the
Documents start page, or from ticked Runs. A script signs in for a token and posts the round:

```bash
DMW=https://dmw.example.invalid/api   # the installation's API
read -rp "Email: " EMAIL; read -rsp "Password: " PASSWORD; echo
TOKEN=$(curl -s "$DMW/accounts/sessions" -H 'Content-Type: application/json' \
  -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\",\"transport\":\"bearer\"}" | jq -r .session_token)
unset PASSWORD
curl -s "$DMW/projects/<project id>/knowledge-data/reading-rounds" \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' -d @round.json
```

`round.json` names the annotators by account ID, each document by its result key (a vita by
its document and its parts' result keys, `"assembled": true`) with its own `"readers"` if they
differ from the annotators, and the two label lists by version:

```json
{
  "title": "Main round",
  "annotators": ["<account id>", "<account id>"],
  "documents": [
    {"sources": ["<thread>#<entry>"]},
    {"document": "<vita document>@<version>", "sources": ["<thread>#<entry>", "<thread>#<entry>"], "assembled": true}
  ],
  "error_types": "<label list item>@<version>",
  "comment_required_for": ["other"],
  "slot_types": "<label list item>@<version>",
  "blind": true
}
```
