# C-B4b · Process governance: the process library as a governed data model

Status: accepted 2026-10-20 ([ADR-0021](../adr/0021-the-process-library-is-a-governed-data-model.md)); lanes A and B built 2026-10-20, see [As built, lane A](#as-built-lane-a-2026-10-20) and [lane B](#as-built-lane-b-2026-10-20) · Owners: module B (vocabulary, process graph, lifecycle,
bindings, libraries), module D (check engine, unchanged; Run RO-Crates later), module B also Workflow RO-Crates (built provisionally, awaiting acceptance),
module A (curation rules, library access) · Decision record:
[ADR-0021](../adr/0021-the-process-library-is-a-governed-data-model.md) · Extends
[processes.md](processes.md), [skills.md](skills.md) and
[content.md D-13](content.md#d-13--checks-on-change-sets); changes to them are only
proposed, in [Proposed changes to other specs](#proposed-changes-to-other-specs)

Johannes ([2026-10-20](../sources/johannes-intent-2026-10-20.md#the-process-library-as-its-own-data-model-same-day-verbatim)):
"its kinda like with the ontology for consistency and good data modelling, the same kind
of primitives and thoughts apply also to the datamodel workflow and all the data in it
itself, its kinda like its own data model if we think about it. Can you make sure we
govern and have the process in a way structured that we can reliably scale it"

This document treats DMW's own process items the way DMW treats an ontology: an explicit
model with its own ontology, a graph per version, shapes and competency questions that run as
checks, modules with a dependency direction, a deprecation lifecycle, written conventions,
and curators per module.

## Responsibility

Make the process library a data model that stays consistent as it grows: describe every
process item and relation in one ontology, derive a process graph for every content
version, check every change against reviewed shapes and questions, let projects reuse
library items by binding roles instead of copying, and retire items without breaking runs.

## Satisfies

FR-WF-1, FR-WF-2, FR-MODEL-2 and FR-MODEL-4 (applied to processes), FR-VERSION-1, 3, 4, 5,
FR-ACCESS-3, FR-DATA-3; NFR-4, NFR-12, NFR-13, NFR-16. Johannes on processes as data and
reuse first ([campaign](../demo/rg/campaign.md#task-0-teach-the-process-engineer-to-reuse-first)).

## Concepts

| Term | Meaning |
|---|---|
| **Process item** | An item of kind `workflow`, `step`, `prompt`, `tool`, `skill`, `artifact`, `label_list` or `bindings` (new, PG-5). |
| **DMW process ontology** | The OWL ontology (`dmw-process` 1.0.0, prefix `dmwp:`, IRI `https://w3id.org/hisqu/dmw/process`) that names process item kinds, their relations and the data types steps pass (PG-1). Called the process vocabulary until V18. |
| **Process graph** | The RDF description of every process item at one content version, and of the ontology modules, shapes graphs, competency questions, few-shot examples and derivation rules beside them, in that ontology. Derived, never stored as truth (PG-2). |
| **Process shapes** | SHACL shapes items whose target is the process graph (PG-3). |
| **Process competency question** | A competency question item whose SPARQL runs on the process graph (PG-4). |
| **Library** | A project whose process items other projects reuse. Its items bind data by role (PG-5). |
| **Role** | A named data slot a library item reads, such as `corpus_description`. A project binds each role to one of its own items (PG-5). |
| **Library pin** | A project's exact dependency on a library version (`CollectionVersionRef`), like `owl:imports` of a version IRI (PG-5). |
| **Lifecycle** | An item's state: `draft`, `active`, `deprecated` or `retired` (PG-6). |

```mermaid
flowchart LR
  subgraph L[Library project]
    LW[Workflows, steps, prompts,<br/>tools, skills] -->|bind by role| R((roles))
    LS[process shapes<br/>and questions]
  end
  subgraph P[Project]
    B[bindings item] -->|pins| LV[library version]
    B -->|role → item| D[corpus description,<br/>label list, guideline …]
    PS[own shapes<br/>and questions]
  end
  LV -.-> L
  subgraph G[Derived per content version]
    PG[process graph<br/>dmw-process 1.0.0]
  end
  P --> PG
  L --> PG
  PG --> CE[check engine:<br/>shapes, questions]
  LS --> CE
  PS --> CE
```

## Decisions

<a id="pg-1--an-explicit-meta-model-the-dmw-process-vocabulary"></a>

### PG-1 · An explicit meta-model: the DMW process ontology

The meta-model is a small OWL ontology, the **DMW process ontology** (German
"DMW-Prozessontologie"; IRI `https://w3id.org/hisqu/dmw/process`, release `dmw-process`
1.0.0). It reuses established vocabularies wherever one fits; DMW adds terms only where none
does. Its names, data types and alignments follow Johannes's vocabulary-rework decisions V1
to V18 and the review's VR-1 to VR-10
([decisions](../decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct);
[his words](../sources/johannes-intent-2026-10-27-frontend.md)). Every term has an English
and German label, a definition (`obo:IAO_0000115`) and a usage example (`obo:IAO_0000112`),
in the house style of FCO and FCX (V4). The file is in the overlap of OWL 2 RL and OWL 2 DL;
restrictions on instance data live in SHACL, not in OWL axioms (VR-7).

**Two modules, one namespace** (package ontology-modules, 9 Dec 2026; built provisionally,
awaiting acceptance). Johannes, 8 Dec: "everything implementation based needs to be integrated
and built on top afterwards". The **core** says what a reader outside DMW needs to describe,
change and audit a process: items and versions, the process schema, pins, typed inputs and
outputs, roles and bindings, governance. The **platform module** says how DMW's own software
runs, shows and stores workflows: entry points, start modes, selector kinds, agent sessions
and LLM routes, built-in tools and the AI models tools use, tool data types, memories, the work board and search facets. Each `dmwp:` term
names its module with `rdfs:isDefinedBy`: `https://w3id.org/hisqu/dmw/process` or
`https://w3id.org/hisqu/dmw/process/platform`. The type system is core: `dmwp:BaseType`, which
core data classes are base types, and the literal types the ontology lists (`dmwp:literalType`),
so the core alone says which classes and datatypes may type an input (ESWC review round 3, B2).
The platform module may add statements about core terms (which are abstract) and types its own
data classes as base types; no axiom of a core term names a platform term, no core term is typed
with a platform class (VS-30), and no equivalence or inverse ties a platform term to a core term. Term IRIs did not change, so stored data, shapes, competency questions
and the server's reading of the file are as before.

- *Why one namespace.* Moving the platform terms to `dmwt:` would change their IRIs, a major
  release with an upgrade. PROV-O's extensions (PROV-Dictionary, PROV-Links) keep `prov:` terms
  in documents of their own, and schema.org's pending area keeps `schema:` terms with
  `schema:isPartOf`; both show that a namespace can span several documents.
- *Why one file.* The edit file stays the single source, as ODK keeps one edit file and
  generates its release files. A release writes the whole ontology at the namespace document,
  so every term's IRI resolves to a document that holds it, and the core
  (`https://w3id.org/hisqu/dmw/process/core`, the part others reuse) and the platform module
  beside it, as PROV serves its namespace document and each module ([ontology-releases OR-2](ontology-releases.md#or-2--the-artefacts-after-obo-and-odk)).
- *The guard.* `server/tests/seed/test_dmw_process_ontology_modules.py`: every term is in
  exactly one module, the core's axioms name no platform term, the main artefact holds every
  term under one header, and the released core alone is consistent. The few-shot examples keep their results on the core and platform module together.

**Reused vocabularies:**

| Vocabulary | URL | What DMW reuses |
|---|---|---|
| PROV-O | <https://www.w3.org/TR/prov-o/> | `owl:imports`ed. Every item version is a `prov:Entity` (through `dmwp:Data`); `derived_from` is `prov:wasDerivedFrom`, with no DMW subproperty; a step definition is a `prov:Plan`; a curator is a `prov:Agent`; the properties written on a run (`dmwp:ranDefinition`, `dmwp:runsWith`) have the domain `prov:Activity`. Runs are PROV activities (V6): a Thread follows its Workflow (`prov:hadPlan`), and each step execution, attempt, agent turn, tool call and person's answer is an activity of its own. Today's turns as in [knowledge-data K-3](knowledge-data.md#k-3--graphs-web-annotation-the-core-ontology-and-prov-o). |
| P-Plan | <https://www.opmw.org/model/p-plan/> (namespace `http://purl.org/net/p-plan#`) | `owl:imports`ed. A Workflow version is a `p-plan:Plan`; each workflow step in it is a `p-plan:Step` (`p-plan:isStepOfPlan`, order by `p-plan:isPrecededBy`, as P-Plan 1.3 spells it). P-Plan's variable properties (`p-plan:hasInputVar`, `p-plan:isOutputVarOf`) are only on workflow steps, their domain. A step definition is not a `p-plan:Step`: `dmwp:ItemVersion` is disjoint with it, so a reasoner reports the mix-up (VR-4). A run's step execution `p-plan:correspondsToStep` its workflow step (V6). |
| wfdesc / wfprov (Research Object) | <https://w3id.org/ro/2016-01-28/wfdesc> (namespace `http://purl.org/wf4ever/wfdesc#`); wfprov `http://purl.org/wf4ever/wfprov#` | `wfdesc:Workflow`, `wfdesc:Process` (a workflow step), `wfdesc:Parameter`, `wfdesc:hasInput`/`wfdesc:hasOutput` for every input and output, `wfdesc:DataLink` with `wfdesc:hasSource`/`wfdesc:hasSink` for wiring. Tools are `dmwp:ToolImplementation`, close to `wfdesc:ProcessImplementation` (`rdfs:seeAlso`), which the published wfdesc 0.1.1 lacks. wfprov puts a run's activities into the Thread (V6, GW-11). |
| Bioschemas ComputationalWorkflow, schema.org | <https://bioschemas.org/profiles/ComputationalWorkflow/1.0-RELEASE>, <https://schema.org/> | `schema:name`, `schema:description` on every item version; `schema:CreativeWork` for every item version; `schema:SoftwareSourceCode` and `schema:runtimePlatform` for tools; `bioschemas:FormalParameter` (`https://bioschemas.org/terms/`, as the RO-Crate 1.3 context resolves it) for every input and output definition, with `schema:valueRequired`, `schema:defaultValue` (an `rdf:JSON` literal) and `schema:multipleValues`; `schema:creativeWorkStatus` for the lifecycle; `schema:DefinedTerm` for its states. Run status in an export is schema.org action status (V6). |
| PAV, DCAT, Web Annotation | <https://pav-ontology.github.io/pav/>, <https://www.w3.org/TR/vocab-dcat-3/>, <https://www.w3.org/TR/annotation-vocab/> | `pav:previousVersion` in the change context (PG-2, VR-5); `dcat:Dataset` for a release; `oa:Annotation` for annotations and memories. |
| RO-Crate 1.3, Workflow RO-Crate 1.1, Workflow Run RO-Crate (Provenance Run Crate 0.6) | <https://w3id.org/ro/crate/1.3>, <https://w3id.org/workflowhub/workflow-ro-crate/1.1>, <https://w3id.org/ro/wfrun/provenance/0.6> | Packaging, not the graph: a Workflow version with its pinned closure as a Workflow RO-Crate (`HowTo` with `HowToStep`s); a Thread's run as a Workflow Run RO-Crate (V6, GW-11). No local run classes. |
| OWL 2, Dublin Core | <https://www.w3.org/TR/owl2-syntax/#Annotation_Properties>, <https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/isReplacedBy/> | `owl:deprecated`, `dcterms:isReplacedBy` (supersedes), `dcterms:isVersionOf`, `dcterms:requires`, `dcterms:isPartOf`, `dcterms:identifier`. |

**What DMW adds** (`dmwp:`). Classes:

| Class | For | Under |
|---|---|---|
| `dmwp:Item` | an item across its versions (`{base}/items/{id}`); disjoint with `dmwp:ItemVersion` | `prov:Entity` |
| `dmwp:ItemVersion` | one version of an item | `dmwp:Data`, `schema:CreativeWork` |
| `dmwp:Workflow` | a Workflow version | `dmwp:ItemVersion`, `p-plan:Plan`, `wfdesc:Workflow` |
| `dmwp:WorkflowStep` | one keyed step of one Workflow version | `p-plan:Step`, `wfdesc:Process` |
| `dmwp:StepDefinition` (abstract), with `dmwp:AgentStepDefinition`, `dmwp:HumanStepDefinition`, `dmwp:ToolStepDefinition` | a step version, reusable in many Workflows. A tool step definition is "a step that runs a tool with its specified inputs" (AR-09) | `dmwp:ItemVersion`, `prov:Plan` |
| `dmwp:Prompt`, `dmwp:Skill`, `dmwp:CuratedFile`, `dmwp:LabelList`, `dmwp:OntologyModule`, `dmwp:ShapesGraph`, `dmwp:CompetencyQuestion`, `dmwp:FewShotExample`, `dmwp:CapabilityOverrides` | those versions; data items steps bind and propose | `dmwp:ItemVersion` |
| `dmwp:Tool` | a tool version | `dmwp:ItemVersion`, `schema:SoftwareSourceCode`, `dmwp:ToolImplementation` |
| `dmwp:Bindings` | a project's bindings item (PG-5) | `dmwp:ItemVersion` |
| `dmwp:AnnotationSet` | "a set of annotations proposed or accepted together" (AR-09): an artifact of schema `dmw-annotation-set/1`; review status is the review record's, not the class's | `dmwp:ItemVersion` |
| `dmwp:ContentVersion` | "the versions of a project's items at one saved content state" (AR-09): a commit, a pinned library version, a change-set head | `prov:Entity` |
| `dmwp:Role` | the project data role in which a step execution uses a project item, a PROV qualified usage; not a permission such as curator (V3) | none: not a `prov:Role`, which PROV-O defines as the function of an entity or agent in an activity (since 1.2.0-dev) |
| `dmwp:Binding` | what fills one placeholder or input: selector kind and version, its targets | none |
| `dmwp:Parameter` | an input or output definition: a slot, tool input, output part, export, or declared input or output (V1). What fills it (a `Binding`, a data link) is not one | `p-plan:Variable`, `bioschemas:FormalParameter`, `wfdesc:Parameter` |
| `dmwp:Data` (abstract) and its subclasses | what a step reads and gives, by entity class (V2): `Annotation`, `ExtractionResult`, `TextUnit`, `RankedReference`, `TermCard`, `OntologySlice`, `CheckReport`, `DerivedData`, `WorkspaceFile`, `CorpusImport`, `SourceVersion`, `ChangeSet`, `CorpusEntry` (`Document`, `Segment`), `Corpus`, `Memory`, `ReleaseRequest`, `Release`, `HtmlPage`, and every item version | `prov:Entity` |
| `dmwp:LlmRoute` | the LLM and connection a run of an agent step runs with (V4; F106): who carries the step out, not data it reads. A run `dmwp:runsWith` it; the Thread's settings choose it. Its kinds are `dmwp:AgentRoute` and `dmwp:ApiKeyRoute` | none |
| `dmwp:CapabilityRequirement`, `dmwp:requiresCapability` | what an agent step definition needs of its LLM (CAP-5; F106): a capability key in `schema:propertyID`, with `schema:value` or `schema:minValue`. The keys are configuration, not terms | `schema:PropertyValue` |
| `dmwp:Memory` | a kept memory; not a skill, its origin recorded in PROV (V7) | `dmwp:Data`, `oa:Annotation` |
| `dmwp:BaseType` | the entity classes the runtime checks and passes; plain values are not among them (ADR-0032's revision) | none |
| `dmwp:Library`, `dmwp:Project` (⊑ `dmwp:Module`) | the collections items live in | none |
| `dmwp:LifecycleState` with `Draft`, `Active`, `Deprecated`, `Retired`, `Withdrawn` | an item's state (PG-6) | `skos:Concept`, `schema:DefinedTerm` |

Memory is a distinct type; its storage and lifecycle stay those of
[memory.md](memory.md) (module C).

Each term's label and definition, in English and German, are the file's (V23, below); this
table does not repeat them.

**The export states only each node's most specific DMW class; readers reason** (VR-7). The
classes the ontology puts a node under, the aligned standard classes included, follow from
its `rdfs:subClassOf` axioms by OWL 2 RL. The process checks reason before they read
(PG-3). An export for outside consumers materialises the closure once from the ontology,
never from a list in code; no such export is built yet (GW-11). A direct standard type stays where it names the thing itself,
such as `wfdesc:DataLink` for wiring.

**Code refers to the file, never repeats it (V5).** The server reads every term through
`DMWP.term(name)`, which refuses a name the file does not declare; the release name comes
from the file's `owl:versionInfo`. The web app reads the namespace and the terms from
`frontend/src/api/generated/processVocabulary.ts`, generated from
`schema/process-vocabulary.schema.json`, which the server exports from the file.
`just check-one-owner`'s `process-vocabulary` rule refuses the ontology's IRI, a namespace
alias or a copied alignment anywhere else.

**The ontology moves with DMW** (Johannes, 28 Oct; V22). A change to the process model
changes the ontology in the same commit. `just check-process-model` fails when they drift
apart. It checks that each value of every enum and `kind` union in the process item formats
has a `dmwp:` term, through the mapping the graph writer uses. It also checks that every
term has a meaning in code. Today's gaps are listed beside the check, each with a reason,
and the list only shrinks.

**Relations**, with cardinalities (per version of the subject):

| Relation | From → to | Cardinality | Aligned with |
|---|---|---|---|
| `dmwp:reliesOn` (transitive) | a process resource → anything it needs, at any depth | none: transitive, never counted | ⊑ `dcterms:requires` |
| ↳ `dmwp:usesDirectly` | a process resource → what it or one of its own parts names and needs; a chain lifts a part's uses to its whole | inferred | |
| `dmwp:pins` | definition → exact version (`VersionRef`) | as below | ⊑ `dmwp:usesDirectly` |
| ↳ `dmwp:usesDefinition` | workflow step → step definition or sub-workflow version | exactly 1 | |
| ↳ `dmwp:usesPrompt` | agent step definition → prompt | exactly 1 | |
| ↳ `dmwp:usesTool` | tool step definition → tool: at most 1; agent step definition → tool (`item_tools`): 0..n; skill → tool (bundled): 0..n | | |
| ↳ `dmwp:usesSkill` | step definition → skill | 0..n | |
| ↳ `dmwp:bindsVersion` | input source → the exact version a selector fixes | 0..n | |
| ↳ `dmwp:usesDefaultValue` | step definition or Workflow → the item version a declared input takes by default, where the input takes an item | 0..n | |
| ↳ `dmwp:builtWith` | maintained artifact → the step definition its rebuild runs (ADR-0044) | 0..1 | |
| ↳ `dmwp:proposesSuccessorOf` | tool step definition → the exact version its proposal follows | 0..1 | |
| `dmwp:usesImplementation` | step definition or skill → `dmwp:ToolImplementation`, stored or built in | 0..n | above `dmwp:usesTool`, `dmwp:usesBuiltInTool`; ⊑ `dmwp:usesDirectly` |
| `dmwp:hasPart`, its inverse `dmwp:isPartOf` (both transitive) | a whole a process description holds → its parts, at any depth | none: a count over it counts parts of parts, so the shapes count the direct part properties | ⊑ `dcterms:hasPart`, `dcterms:isPartOf` |
| ↳ `dmwp:hasStep` | plan → step, the inverse of `p-plan:isStepOfPlan`; no domain or range, so it narrows no other vocabulary's plans | inferred, 0..n | |
| `dmwp:hasSlot` | step definition → `Parameter`, one per placeholder slot | 0..n | ⊑ `wfdesc:hasInput`, `dmwp:hasPart` |
| `wfdesc:hasInput`, `wfdesc:hasOutput` (reused) | step definition, tool or Workflow → `Parameter` | 0..n | |
| `dmwp:exports` | Workflow → `Parameter` | 0..n | ⊑ `wfdesc:hasOutput`, `dmwp:hasPart` |
| `dmwp:binds` | step definition, skill or bindings item → `Binding` | exactly 1 per placeholder or input that a selector fills | ⊑ `dmwp:hasPart` |
| ↳ target | `dmwp:bindsItem` (a floating item), `dmwp:bindsVersion` (a fixed version, a pin; several where the selector reads several), both `dmwp:bindsFiller` (⊑ `dmwp:usesDirectly`), or `dmwp:bindsRole` (PG-5), a `dmwp:bindsSlot` | at least 1; a project's role binding names exactly one item (AR-02) | |
| `dmwp:bindsWorkflow` | bindings → a library Workflow the project runs | 0..n | |
| `dmwp:proposes` | step definition → item kind or data class (`allowed_item_kinds`, `propose.as.kind`, `destination: content_change_set`, corpus imports) | 0..n | |
| `dmwp:holds` | `Parameter` → item class a change set may hold | 0..n | |
| derived from | item version → item version or Thread entry | 0..n | `prov:wasDerivedFrom` (reused; no DMW subproperty, VR-5) |
| supersedes | item → item | 0..1, from a deprecated item | `dcterms:isReplacedBy` (reused) |
| `dmwp:lifecycle` | item → state (PG-6) | exactly 1 | ⊑ `adms:status` (as DCAT 3 and PKO), `schema:creativeWorkStatus`; `owl:deprecated true` mirrored |
| `dmwp:hasCurator` | item → `prov:Agent` (PG-8, PS-12) | 0..n | |
| `dmwp:inModule` | process item → module | exactly 1 | ⊑ `dmwp:isPartOf`; the items of ontology modules, shapes graphs, questions, examples and derivation rules state `dmwp:isPartOf` their module instead (Q08) |
| `dmwp:offersOption` | person step definition → `dmwp:ChoiceOption` (key `dmwp:key`, label `schema:name`) | 0..n | ⊑ `dmwp:hasPart` (F23) |
| `dmwp:fillsInput` | Workflow input → the placed step's input it fills | exactly 1 per Workflow input whose pins resolve; the shape checks at most 1 (a pin that does not resolve is the definition check's) | ⊑ `dmwp:bindsSlot`; the link form of `dmwp:destination` (F26) |
| `dmwp:proposesParameter` | tool step definition → the output it proposes | 0..1 | the link form of `dmwp:proposesOutput` (F26) |
| `dmwp:versionOf` | item version → item | exactly 1 | ⊑ `dcterms:isVersionOf`, `prov:specializationOf`; its inverse `dmwp:hasVersion` ⊑ `pav:hasVersion`, `dcat:hasVersion`. No version is an item's current one: a content version selects which one a context uses |
| `dmwp:dependsOn` | module → `ContentVersion` of a library | 0..n | ⊑ `dmwp:usesDirectly`; like `owl:imports` of a version IRI |
| `dmwp:touchedIn` | item version → `ContentVersion` (change context, PG-2) | 0..n | |

**Recorded values** on a `Parameter`: `dmwp:key`, `dmwp:valueType` (each data type it accepts
or may give: an entity class reaching `dmwp:Data`, or a literal type the ontology lists with
`dmwp:literalType`; ADR-0032's revision), `schema:valueRequired`, `schema:defaultValue` (an
`rdf:JSON` literal), `schema:multipleValues`, `dmwp:segmentType` and, for a Workflow input,
`dmwp:destination`. On a tool: `schema:runtimePlatform` and `dmwp:hasModelUse` (the kind of AI
model it calls itself, a `dmwp:ModelUse` term). On a binding a selector fills:
`dmwp:hasSelectorKind` (a `dmwp:SelectorKind` term, one per kind in `selectors.py`) and
`dmwp:selectorVersion`; a role binding and a skill's bundled artifact have neither. Since
1.2.0-dev the text properties `dmwp:modelUse` and `dmwp:selectorKind` are deprecated and no
longer written (Johannes, 8 Dec); they stay declared, because stored items written under 1.0.0
name them. On an item version:
`dmwp:contentDigest` (`sha256-jcs:` of the content without ID, name and lifecycle, content
D-4, for exact copies); for ontology modules, shapes graphs, questions, examples and derivation
rules `dmwp:fileDigest` instead, the digest of the stored content without its header and name
(Q08). On an item:
`dmwp:lifecycleReason`, `dmwp:noReplacement`. A step definition's `dmwp:proposesOutput`
names the output part a tool step proposes. A tool's pinned dependencies and limits are
definition checks in code (PS-9), not recorded values.

**The ontology grounds everything DMW does (V22, decided 28 Oct; being built in this
package).** It covers how the system works: the data types, step kinds, tools, Workflows and
controls, and the Thread's generated input fields rest on it. One owner: the runtime
declarations stay the source, and the process graph is their complete, lossless
projection. That includes each parameter's label, description, bounds and pattern, a
choice list as `sh:in`, each type alternative with its own multiplicity, the start
controls of a workflow step (automatic or on request; main or input), and the built-in
Workflows, steps and tools. A round-trip test proves it: the declarations read back from
the graph equal the declarations. A term enters the ontology only when what it describes
is built, so the ontology never describes something that does not work: `Cookbook`,
`usesCookbook` (the skill bundle of SK-2) and `mentionsIri` (PS-4's scanner) enter with
their builds ([his words](../sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6)).

**Labels: standard terms first (V23, decided 28 Oct; being built in this package).** Each
term is aligned to the standard that covers it, and its label is that standard's own term
where one exists, such as "shapes graph" from SHACL; only where none exists does it get a
plain label naming what it is in DMW, such as "input source" for `dmwp:Binding`, after
CWL's `source` on a step input. Definitions stay plain. Labels and definitions, in English
and German, are served from the data model, never copied into the web app's i18n files.

**Source of truth: one file in the repository, published as the DMW project's ontology
module.** The process ontology is `server/src/dmw/content/process/graph/dmw-process.ttl`,
release 1.0.0 (`owl:versionIRI …/process/1.0.0`, `owl:versionInfo "1.0.0"`), under CC BY
4.0, publisher hisqu.de, creator Johannes (VR-8). The server reads it. Each release is to
write the same bytes into the DMW project as its ontology module, so the DMW project's Data
model page shows it and its own checks run there
([F73](../decisions-frontend.md#f73--the-dmw-project-is-realized-its-own-data-model-the-process-vocabulary),
VR-10, V16); that is a later package, not built here. The target is
[ADR-0029 Amendment 1](../adr/0029-the-process-data-model-is-its-own-project.md#amendment-1-28-oct-the-vocabulary-lives-in-the-dmw-project-a-project-may-replace-it-compatibly)
(F73, M-3, M-4; **built provisionally, awaiting acceptance**): a project may pin a
compatible replacement, recognised by the DMW process ontology's IRI. The recognition is
built; the DMW project's own module is not.

**Releases (V21, V14).** 1.0.0 is the first release: no prior version, no deprecated terms,
aliases or equivalences (V15). After it, changes come in small semantic-version steps: a
patch for fixes, a minor release for additions, a major one only for a real breaking change.
Deprecation applies from the first published release on: from then a deprecated term stays,
with `owl:deprecated true`, `dcterms:isReplacedBy` and an editorial note. Only Johannes
releases the process ontology; there is no release from the app for now, and a proper
release path comes later (V14).

Reasons for the one file:

1. It describes the item formats the server parses (`dmw-step/2`, `dmw-tool/1` …). Those
   formats are code. An ontology term without parsing code behind it means nothing, so
   both must change in one commit and one release.
2. It follows the provenance mapping's precedent (`provenance-mapping.toml` ships next to
   the code, ADR-0013): the graph is a pure function of items, ontology release and IRI
   base.
3. A project item could drift from the code, or differ between projects, which would make
   library shapes mean different things in different projects. A project may still replace
   the inherited ontology with its own version, within M-3's limits (it keeps every term the
   software writes, adds no `dmwp:` term, stays consistent and passes the process shapes);
   its process checks then read that pinned version (M-4). Both wait for the DMW project's
   module (F73).

What teams change is not the meta-model but the rules on top of it: shapes and competency
questions are reviewed items (PG-3, PG-4). What the writer promises, the cardinalities and
value forms the ontology does not state as OWL axioms, is the seed shapes item "DMW process
ontology cardinalities" (`server/seed/library/items/shapes/dmw-process-cardinalities.ttl`).
It tests the exporter: a graph built from valid items always conforms, so a violation is an
exporter defect. It asks completeness only of the records the graph describes (item
versions with a `dmwp:contentDigest`, items with a `dmwp:inModule`), not of an older version
a step merely pins, and a binding may name every item its selector reads; whether a
reference resolves is the definition check's job (AR-02). The loader reads the file into
`DMWP`; a test checks both directions: every term the exporter writes is declared, and
every declared term is written or marked abstract (`dmwp:abstract`). No term is reserved
for unbuilt work (V22): a term enters with the code that writes it.

The namespace follows Q-77. Shapes items name `dmwp:` terms, so a per-installation
namespace would make library shapes non-portable between installations; this strengthens
Q-77's option (b).

**As built (1.0.0, 28 Oct; [ADR-0032](../adr/0032-typed-inputs-and-outputs.md) D6 and its
revision, built provisionally, awaiting acceptance).** The writer (`item_triples.py`,
`declaration_triples.py`, `process_graph.py` in `server/src/dmw/content/process/graph/`)
states each node's most specific DMW class only: `dmwp:AgentStepDefinition`,
`dmwp:WorkflowStep`, `dmwp:Parameter` and so on. A workflow step `dmwp:usesDefinition` its
step definition or sub-workflow version, and P-Plan's `p-plan:hasInputVar` and
`p-plan:isOutputVarOf` link it to the parameters that feed it. A step definition takes its
slots with `dmwp:hasSlot` and gives its outputs with `wfdesc:hasOutput` (VR-4). A step,
tool or Workflow version `wfdesc:hasInput` and `wfdesc:hasOutput` its declared or derived
inputs and outputs; a Workflow's exports are `dmwp:exports`. Each parameter has its
`dmwp:key` and the recorded values above: `dmwp:valueType` per data type,
`schema:valueRequired`, `schema:defaultValue` as `rdf:JSON`, `schema:multipleValues`,
`dmwp:holds`, `dmwp:segmentType` and `dmwp:destination` where they apply. A slot's parameter
has its key and whether it is required; the stored short names in tool and step files stay
as they are and are not written. Binding inputs are not `p-plan:hasInputVar`, so PG-3's
slot-wiring shapes see only slots. Item versions are derived from their sources by
`prov:wasDerivedFrom` only; tools carry `schema:runtimePlatform`; bindings name the library
Workflows a project runs with `dmwp:bindsWorkflow`; curators are `dmwp:hasCurator`. What
needs pins resolved is written with the content version (PG-2).

**Moving every project to 1.0.0 (V13, V15, V21; being built in this package).** No project
stays on the old terms and nothing reads or writes both. The server, web app, seeds and DMW
core move in one change. There is no separate migration machinery: the upgrade uses DMW's
own versioning
([V21](../decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct);
[his words](../sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6)).

- **New versions, not rewritten ones.** Each item that names an old term gets a new version
  through the normal versioning system. The system computes its fingerprint, the old
  version stays as history, and the change note says why ("process ontology 1.0.0").
- **One system change per project, through the change-set path.** The installation proposes
  and merges it (built provisionally, awaiting acceptance: it decides who may merge). The
  cascade moves inside the same change: a new version changes its fingerprint and so every
  pin to it, so the consumers are repinned, and so is the project's library pin. The seed
  load is the library's own system change.
- **A preflight first.** It names the items whose upgrade needs judgement, because a
  rewrite would change what they mean (AR-05: a project class extending an old text class,
  a query on the old terms). A project with findings is held until they are fixed: Thread
  starts and merges are refused, except the repair. That is an "Edit an item" Thread whose
  start names one of the named items (the web app's Edit), and a change set that edits only
  named items (built provisionally, awaiting acceptance).
- **The start hold is read from stored content.** A project whose latest content, or a
  library version it pins, is not current refuses Thread starts, before the start's run,
  after one that failed, or where none runs. In a current project, a change set opened on
  the earlier basis merges only once its own items are current. The merge hold keeps to the
  repair only in a project the upgrade has found held since this start, because a seed's
  history replay passes through such states on purpose (built provisionally, awaiting
  acceptance).
- **Finished Threads are not rewritten.** They have no next version. An installation whose
  Thread history the fictional seeds can't rebuild is reseeded with 1.0.0; the only live v2
  instance today is the demo, which is rebuilt from the seeds (V21 check).
- **The old-to-new map** lives under `server/src/dmw/content/upgrades/process_ontology_1/`
  (`term_map.py`), is read by nothing else, and is deleted with the upgrade. Which item
  files still name a term the ontology doesn't declare is answered by
  `content/upgrades/undeclared_process_terms.py`, which stays for later upgrades.

### PG-2 · The process graph is derived per content version

`process_graph(items, library versions, process ontology, iri base, curators) → N-Triples`
is a pure function in module B (`dmw.content.process.graph`). It uses no blank nodes, so the
output is canonical without a blank-node algorithm (as ADR-0013). IRIs follow
[knowledge-data K-4](knowledge-data.md#k-4--identifiers-proposal-for-q-34): an item version
is `{base}/items/{id}/versions/{blob}`; a workflow step is `…/versions/{blob}/steps/{key}`;
a parameter is `…/inputs/{name}`, `…/outputs/{name}` or `…/exports/{name}`; a binding is
`…/bindings/{name}`; a role is `{base}/projects/{library}/roles/{name}`.

- **Derived data, not a second truth.** Built on demand from the items at a commit and
  cached in memory by content version. Each item version's triples depend only on that
  version, so the cache is per blob and a new commit rebuilds only changed items. The
  ontology release is fixed for a server process, so a cache never outlives a release.
  Nothing is written to Git.
- **What it contains:** every process item at the content version, the pinned closure of
  library items (PG-5) with their module, each item's lifecycle, curators as user IRIs
  (`dmwp:hasCurator`; IDs only, as K-4), and the process ontology itself. The ontology
  modules, shapes graphs, competency questions, few-shot examples and derivation rules of each
  module are stated too, with their class, item, name and lifecycle (active: they keep no
  lifecycle field), so a pin or binding to one ends at a known kind (audit Q08). They carry
  neither `dmwp:contentDigest` nor `dmwp:inModule`: those two mark the process items the graph
  describes, which DMW's shapes and a project's own shapes judge, so a project's checks keep
  their results. Their digest is `dmwp:fileDigest` and their module `dmwp:isPartOf`, which the shapes do not take as
  those marks. Only readers see them (the route, its variants, a Workflow crate): the graph the process checks read
  leaves them out (`GraphUse.CHECKS`), as the library's recorded process shapes and a project's own may target
  `dmwp:Item` or `dmwp:ItemVersion` by class and would judge them too. A version an item pins
  that no tree holds, such as an older step, gives what its pinners follow (its pins and the
  roles and items it reads), without its digest or its item's state. The graph's own
  IRI and each library version a module `dmwp:dependsOn` are typed `dmwp:ContentVersion`
  (VR-5).
- **Change context:** for a change-set head, a small second graph names the item versions
  the change set touches (`dmwp:touchedIn` the head, a `dmwp:ContentVersion`) and, for each
  that replaces a version at the change set's base, that version (`pav:previousVersion`; an
  added item has none). Shapes use it to tell new problems from old ones (PS-7).
- **Reads:** `GET /content/collection-versions/{ref}/process-graph` (Turtle or N-Triples,
  `read_project`) and the MCP tool `read_process_graph`, so the process engineer and
  external tools see the same graph. A SPARQL endpoint is not needed: questions run as
  checks (PG-4).
- **Module boundary:** module B builds it, because B owns the items and builds check
  requests (D-13), and B may not import D. The blank-node-free N-Triples writer and the
  K-4 IRI functions move from `dmw.data.knowledge.graphs` to the kernel, so B and D share
  one implementation.

### PG-3 · Process shapes run on every change set that touches process items

**Wiring.** Shapes and competency-question items gain `graph: "model" | "process"`,
omitted when `model`, so existing files keep their bytes and pins. When a change set
touches a process item, a process shapes item or a process question, module B builds a
**second check request**: the process graph at the head and the process ontology as model, the
change context as data, every shapes and question item with `graph: process` from the
project and its pinned libraries, and the consistency checks, which run first on the
closure (F72, decided 28 Oct; the pipeline in [checks.md](checks.md)). The installation's load
of its library leaves this request out at every recorded version but the last and makes it there
whatever the change touches (ADR-0037, amendment 4). Its report joins the
same check run as a second section, so ontology shapes never see process triples and the
other way round. Severities as in [checks.md](checks.md): only `sh:Violation` fails a check;
a failed process check, an inconsistent process graph included, is an open finding that
needs the merging curator's acknowledgement (R-3, Q-40). A process shapes violation the
change set brings, which its base did not have, blocks the merge like the data model's
inconsistency (R-3, Q-40 revised 29 Oct); one the base already has does not.

**Reasoning (built here).** The graph states each node's most specific class only (PG-1),
so the library's process shapes items, "DMW process shapes" and "DMW process ontology
cardinalities", carry `# inference: owl_2_rl`: they run on the OWL 2 RL closure of the
graph with the process ontology, and a class target reaches every subclass's instances
([checks.md](checks.md), `inference`). A project's own `graph: process` shapes choose their
setting the same way. **Not built here:** reasoning first for every process check with
consistency on, in a profile the user configures, is the reasoning-first package's
([F72](../decisions-frontend.md#f72--reasoning-before-shapes-and-competency-questions)).

**One data model per content version (AR-04, M-4; being built in this package).** A content
version's pinned data-model closure has one owner
(`server/src/dmw/content/services/process/model_closure.py`), which the process checks, type
resolution, the Data model page and DMW's vocabularies as MCP tools read alike. Its core is
the DMW process ontology the closure uses. A module of the closure that types the
ontology's own IRI `owl:Ontology` is a version of it and becomes the core, as the DMW
project's module (F73) or a project's replacement (M-3) will; a module that only imports or
extends the ontology is not one. Where no module is, the core is the file shipped with the
server. Two modules with different versions of the ontology in one closure are a
stored-content error naming both modules and their libraries, so the change set that brings
the second is refused; nearness does not choose (M6-4 b). The core module is read as the
core only, never also as a domain module. The core must declare every `dmwp:` term the
running server writes, or the process check refuses it ("update your DMW basis", M-4).

The ontology's own reasoning, SHACL and competency questions run in DMW as items of the DMW
project, recorded like every run, once F73 is built (V16); the expert's `run-checks.py` is a
stand-in, not a gate.

**As built (dmw-project-module, 28 Oct; J-15 a, F73, V16; built provisionally, awaiting
acceptance).**
- An ontology module says which graph it extends, as a shapes item does: `graph: process` for
  a release or extension of the DMW process ontology, `model` (written as nothing) for the
  domain model. Only a `process` module can be the closure's core; a `model` module that is a
  version of the ontology is a draft under development, the model the project checks. Two
  `process` versions in one closure are still refused (M6-4 b).
- The closure names its views (`ClosureView`): `DOMAIN`, the version's own domain modules,
  for agents, selectors and term alignments; `WHOLE`, every module the version sees, own first,
  the core once, for the Data model page. Readers name a view, never graphs (K-12).
- The server ships each released ontology unchanged: the kernel's `released-ontologies.toml`
  names its file, version and SHA-256, and `kernel/released_ontologies.py` is the one reader of
  those files: the server's process ontology and DMW terms, and the seeds, all take their bytes
  from it, so a file whose digest differs is never read as the release. Seeds load a release by
  name (`released_modules`): the DMW library as its core, the project "DMW process ontology" as
  its draft. The DMW terms (`dmwt:`) are released the same way, with labels, definitions and
  examples in English and German.
- Between releases a shipped ontology changes with DMW, so it is marked as ODK marks its edit
  file (W-12, DR-B-01; accepted by Johannes on 29 Oct, `190c0e37f`): its `owl:versionInfo` names
  the coming release as a SemVer pre-release, such as `1.2.0-dev`, and it has no
  `owl:versionIRI`. The file owns its version; the record's entry keeps only the last
  release's version and SHA-256. Other bytes are read only when the file names a pre-release of
  a later version, as that pre-release. Records cite the exact bytes,
  `dmw-process 1.2.0-dev+<first 12 digits of the SHA-256>`. Johannes's release commit sets the
  version, the version IRI, the citation and the change notes in the file and its version and
  digest in the record (F29, V14). VS-16 accepts either form; the release Workflow publishes
  only a module with a version IRI.
- The model's checks read the domain model only: a `graph: process` module is the process
  checks' model, never the domain model's. A version whose own modules hold a version of the
  DMW terms checks that draft, without the release the server otherwise adds to every model
  request, so the release can't mask it (Sol r1).
- The project "DMW process ontology" holds the development checks: VS-01 to VS-19 but VS-15 as
  one shapes item, CQ-01 and CQ-04 to CQ-26 but CQ-12, and two fictional test graphs as
  few-shot examples. A shape about terms targets the terms, so each finding names its term
  and the Data model page marks it. They run as the project's model checks, on every change set and as the
  version's status on the Data model page; on 1.0.0 all pass. Adapted to DMW's checked graph,
  which holds the model and its examples together: CQ-05 and CQ-06 ask about DMW's ontology
  terms only, CQ-06 lets a standard term carry DMW's words only for V23's literal types and
  also reads the declarations of the vocabularies the project holds, VS-08 accepts the reason
  anywhere in the scope note, and VS-01 and VS-14 judge the rdfs:label values a file writes,
  so they run with the quality shapes on the graphs as written: SKOS, which the project
  holds, makes each skos:prefLabel, altLabel and hiddenLabel a kind of rdfs:label, and on
  the closure a term's display words would read as second labels (review R3-4). VS-15 and CQ-12 wait for
  PROV-O and P-Plan in the closure (X-03, modules-and-pins' M-5); CQ-02 and the shapes' failing
  fixtures wait for test data that must fail (X-05). CQ-03 is VS-02's German half, so the
  shape keeps it. `run-checks.py` is retired by these items.
- The version's status checks the process graph too, consistency first (F72), beside the
  model's checks. DMW reasons with `reasonable` (OWL 2 RL, Rust) now and moves to NRESE
(OWL 2 DL) when it is ready; Konclude is not used. The reasoner sits behind the
reasoning-first package's one seam, so a swap is configuration, not a rewrite
([V17](../decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct)).

**Ontology quality checks** (item "DMW ontology quality shapes" in the project "DMW process
ontology", SH-8). The quality checks an agent's audit and pitfall scripts ran outside DMW are
shapes now, beside VS-01 to VS-19, so they run on every change set and their findings are in
the check report. They read the graphs as written (`inference: none`) and cover terms, SKOS
concepts and schemes and the ontology headers. A warning never fails the check; today's four
are kept on purpose, and the test lists them with reasons, so a new one shows.

| ID | Rule | Source | Severity |
|---|---|---|---|
| VS-20 | One definition and one example per language, not two | OOPS! P08 | violation |
| VS-21 | Scope notes in English and German pairs, no third language | house rule | violation |
| VS-22 | Published text (labels, titles, descriptions, definitions, examples, comments, scope notes) names no design-record code; codes go in `skos:editorialNote` | house rule | violation |
| VS-23 | A local IRI used as a class is declared | OOPS! P34 | violation |
| VS-24 | Every property a term or ontology header uses is declared | OOPS! P35 | violation |
| VS-25 | No cycle in the class or property hierarchy | OOPS! P06 | violation |
| VS-26 | At most one domain and one range per property | OOPS! P19 | violation |
| VS-27 | Classes in UpperCamelCase, properties in lowerCamelCase | OOPS! P22 | violation |
| VS-28 | A current class is connected to the rest | OOPS! P04 | warning |
| VS-29 | A class with exactly one subclass | house rule | warning |
| VS-30 | No axiom of a core term names a term of a module on top of the core (the platform module): its type, parents, domain and range, an equivalence, identity, inverse or disjointness either way, or a member of a list it is defined by; an `owl:differentFrom` between a core and a module individual goes with the module | house rule | violation |

Not checked here: missing labels, definitions and examples, domains and ranges, same labels,
equivalences, functional properties and release metadata are VS-01 to VS-19 already (the rest
of P08, and P11, P12, P30 to P32, P41). The house style has no inverses or functional properties by design, and leaves
`rdfs:domain` out where a property is shared on purpose, so P05, P13, P25 to P29 and P09 don't
apply. P40 (namespace hijacking) needs PROV-O and P-Plan in DMW (SH-3).

**Split with definition checks.** What the runner needs to run an item stays a definition
check in code (W-12, P-2) and is refused at commit: formats, placeholders, interfaces,
pins that resolve, no cycles, depth. Shapes hold what a team wants: conventions, reuse,
lifecycle. No rule lives in both places.

**The first shapes** (PS-1 to PS-12, item "DMW process shapes" in the DMW library):

| ID | Rule | Severity |
|---|---|---|
| PS-1 | Every process item version has a `schema:name` and a one-sentence `schema:description` of at most 200 characters. Needs a `description` on prompts and artifacts (GW-3). | violation |
| PS-2 | A Workflow used as a sub-workflow exports at least one value; a top-level Workflow exports a value or has a step that proposes. Every step output is consumed by a later step, exported or proposed. | violation for a sub-workflow; warning for a top-level Workflow, which still runs and keeps its steps' outputs (DMW's orchestrator, 14 Dec), and for unused outputs |
| PS-3 | Pins resolve and form no cycle. | definition check (code), listed here for completeness |
| PS-4 | A library item binds data only by role, never by floating item ID; its prompt, skill and tool text names no IRI outside the W3C, SKOS, PROV and DMW vocabularies (needs `dmwp:mentionsIri`, which enters the ontology with its scanner, V22). | violation; warning for IRIs |
| PS-5 | Naming: Workflow and step names are sentence-case verb phrases of at most 60 characters; Workflow keys and tool names are `snake_case`; skill names follow Agent Skills; no project, corpus or version words in library names (a list in the conventions artifact). | warning |
| PS-6 | No orphans: an item no active or draft Workflow, step, skill, cookbook or binding reaches and no active or draft item is derived from, and that is not a top-level Workflow, the bindings, a run's reviewed annotations (`dmwp:AnnotationSet`) or an ended (deprecated, retired, withdrawn) item ([checks.md](checks.md#process-checks-what-counts-as-used-ps-6)). | warning |
| PS-7 | No new pins to a deprecated item (a touched item pins one); no pins at all to a retired one; an active item pins no draft. | violation (touched); warning (untouched, with the replacement) |
| PS-8 | A deprecated item has a reason, and a replacement or an explicit "no replacement". | violation |
| PS-9 | An executable item (tool) declares its runtime, has its dependencies pinned (PEP 723 with `exclude-newer`, or none for Node) and declares limits. Fixture tests (Q-82) are reported. | violation; info for tests |
| PS-10 | Exact copies: two active items of one kind with the same `dmwp:contentDigest`. Near duplicates are the "possible duplicate" check's job (campaign Task 0), which runs beside the shapes and is not repeated here. | warning |
| PS-11 | Dependency direction: a library item never pins or binds a project item; a project pins only its declared library versions. | violation |
| PS-12 | Every process item kind in the project has at least one curator (`dmwp:hasCurator`); a library has at least two tool curators (four eyes needs two). | warning |
| PS-13 | Every use of a step that proposes new terms (`dmwp:OntologyModule`, with a required input) feeds a required input from a step that reads the role `reference_vocabularies` (term candidates; [checks.md TA-5](checks.md#ta-5--term-candidates-are-a-required-input-ps-13)); imports of pinned upstream modules are left out. | violation (touched); warning (untouched) |
| PS-14 | An item that is a more specific kind of another (`kind_of`, [processes.md P-19](processes.md#p-19--an-item-is-a-more-specific-kind-of-another)) keeps the general item's contract: each required input and each output of the general item's version, by key. An input may become optional. No two items are kinds of each other. Built provisionally, awaiting acceptance (ADR-0038). | violation (either item touched); warning (untouched) |
| PS-15 | A Workflow has a main step: its view draws the main pipeline, so one whose steps all prepare inputs shows none when it runs on its own; a parent may still place it as an input ([processes.md P-13](processes.md), DR-D-11). | warning |
| PS-16 | A definition is no placement: no item version carries `p-plan:hasInputVar`, `p-plan:hasOutputVar`, `p-plan:isStepOfPlan` or `p-plan:isPrecededBy` (P-Plan 1.3's spelling). The ontology's disjointness of item versions and `p-plan:Step` catches this only with P-Plan's domain axioms loaded, which DMW's checks do not load (SH-3); the shape catches it without them, and CQ-01 checks only what the closure entails (ESWC review round 3, B1). | violation |

**Shapes are reviewed items.** The base shapes item lives in the DMW library and changes
through review there. A project adds its own `graph: process` shapes items (stricter
naming, more required fields). It cannot switch off a library shape; it proposes the
change to the library.

### PG-4 · Process competency questions

Competency-question items with `graph: process`, the same format, engine and expected
results as for the ontology ([content D-10](content.md#d-10--competency-questions)). A
question whose expected result is "no solutions" is a check that fails when an answer
appears. The first set:

| ID | Question | Expected |
|---|---|---|
| PCQ-1 | Which Workflows are affected if tool X changes? (`dmwp:reliesOn` a version of X or the built-in tool) | none; asked on demand and in review |
| PCQ-2 | Which steps can change the ontology? (`dmwp:proposes dmwp:OntologyModule`) | none |
| PCQ-3 | Which process items have no curator? | no solutions |
| PCQ-4 | Which active items pin a deprecated item, and what replaces it? | none (the migration list, PG-6) |
| PCQ-5 | Which roles do the project's pinned library Workflows need, and which are unbound? | no unbound roles |
| PCQ-6 | Which Workflows read artifact A, directly or through a role? | none |
| PCQ-7 | Which tools call an AI model (`dmwp:hasModelUse`), and which steps reach them? | none |
| PCQ-8 | Which skills apply to LLM M? (needs `applies_to`, SK-3) | none; second set |
| PCQ-10 | Which items are a more specific kind of another item, directly or through others (`rdfs:subClassOf` between items on the OWL 2 RL closure; P-19)? | none; asked on demand |

Questions with no expected result report their count, so the same machinery gives the
metrics of PG-8. **As built (H-01, 28 Oct):** they are `not_checked`, with their count: never
a pass, and no acknowledgement at a merge. PCQ-3 and PCQ-5 state what they must give and
pass on every seed. **As built (library-kinds, 10 Dec):** PCQ-1, -2, -4, -6, -7 and -10 are
tests, as the ontology's own questions are: each names the library's process test data
(`seed/library/items/few-shot-examples/process-test-data.json`, written by the process graph
writer from the fictional items in `seed/library/example-items`) and is asked over the model
and that data only (checks.md X-05), so its expected result holds in every project that pins
the library; the process request carries the test data its questions name, and the model
request leaves it out. PCQ-9 stays a report with no expected result: its count is the
re-review list of every process check run ("Re-review", below); the library seed test asks its
text over the same test data, where it lists a result of a withdrawn item. Since
ontology-relations (10 Dec) PCQ-1, -6 and -7 ask `dmwp:reliesOn` and PCQ-4 and -9
`dmwp:usesDirectly`, not paths through steps and bindings; their rows over the test data are
unchanged. The MCP tool `item_usages`
stays the fast path for single lookups; the questions are the reviewed, versioned form.

### PG-5 · Modules: a library of generic items, projects that bind them by role

**Modules and direction.** A process module is a project's process items. A **library** is
a project whose items other projects reuse. Projects depend on libraries, libraries may
depend on other libraries, and nothing depends on a project. The dependency graph has no
cycles. This is the ontology's rule (domain modules import the core, never the reverse)
applied to processes.

**Roles instead of copies.** Today a step reads data through a floating `{"item": "<id>"}`,
and an item ID is unique on a server, so a second project needs ID-remapped copies
(`seed/rg/derivation.toml`). The design:

1. **Role selector.** `ItemSelector` gains a variant `{"role": "<name>"}` (`[a-z][a-z0-9_]{0,62}`).
   A library item that reads data names a role, never an ID. Stored steps that use item IDs
   are unchanged. A Workflow's required roles are derived from its flattened steps.
2. **Bindings item** (`dmw-bindings/1`, `bindings/<shard>/<id>.json`, one per project):

   ```json
   {"format": "dmw-bindings/1", "item_id": "0192f1a0-…", "name": "RG bindings",
    "libraries": {"<library project id>": "<collection id>@<commit>"},
    "roles": {"corpus_description": "<item id>", "term_properties": "<item id>",
              "label_list": "<item id>", "guideline": "<item id>"}}
   ```

   Role targets float: they resolve at the Thread's bound content version like any data
   selector, and the turn records the exact version and the role (`references_read`). The
   item is reviewed by the project's process curators.
3. **Library pins.** A project runs library Workflows by `VersionRef`, as today. The pin of
   the library version is in the bindings item. Updating it is a change set in the project
   ("library bump"), whose review shows the library's diff between the two commits and the
   tool versions it brings.

**Engine changes:**

| Where | Change |
|---|---|
| `definition_values.ItemSelector` | add the role variant and its name rule; project items may use roles too |
| item kinds | `bindings` kind: format, path, checks (targets exist at the commit, library pins exist, each role's target kind matches what the binding selectors ask) |
| step preparation (module C) | resolve a role through the Thread's project bindings at its content version; a missing role is `role_unbound` (422) before any turn |
| reference scope (security M-3) | `require_in_project` becomes "in the project, or in a library version the project pins"; everything else stays `resource_not_found` |
| reviewed-only (P-5) | a library tool must be reachable from its library's `main` **and** from the pinned library commit |
| four eyes (R-2) | a library bump that brings new tool versions counts those tools as touched items, so a second tool curator of the project approves them |
| location index | unchanged: no copies, so IDs stay unique |
| seeds | `server/seed/library/` loads as a library project; RG keeps only its bindings and data; `derivation.toml` and `derive.py` are removed |
| web app | the Workflow picker lists library Workflows of pinned libraries; the bump review shows the library diff |
| module A | who may pin a library: whoever reads it, into a project its `pinning_projects` admits (JD-2, Q-98) |

**Copies stay for forks.** SK-1's copy with `derived_from` stays the way to take an item and
change it on purpose. Reuse unchanged is a pin, not a copy.

### PG-6 · The lifecycle is an explicit state machine

```mermaid
stateDiagram-v2
  [*] --> draft: create (draft)
  [*] --> active: create
  draft --> active: activate
  active --> deprecated: deprecate (reason, replacement or none)
  deprecated --> active: reinstate (reason)
  deprecated --> retired: retire (reason)
  draft --> retired: abandon (reason)
  retired --> deprecated: reinstate (reason)
  draft --> withdrawn: withdraw (reason)
  active --> withdrawn: withdraw (reason)
  deprecated --> withdrawn: withdraw (reason)
  retired --> withdrawn: withdraw (reason)
  withdrawn --> deprecated: reinstate (reason)
```

Two kinds of end (Q-99, decided (c) by Johannes, 2026-10-20: "Only if the stopped running
is with the intent of the user … The results could still be valid? We need to only sort for
bad apples"): **retire** is housekeeping (obsolete, merged into another item); **withdraw**
marks a bad apple (wrong or unsafe). Merging a result or a new item version never changes
an item's state; only an explicit lifecycle edit does.

- **Stored in the item**, as `owl:deprecated` is stored in the ontology: an optional
  `lifecycle` field (`{state, reason, replaced_by}`) in JSON items and a header line in
  prompts, skills and tools. Absent means `active`, so existing files keep their bytes. A
  transition is an edit in a change set, reviewed by the item's curators. Module B checks
  it against the previous version with the kernel `StateMachine`
  (`illegal_lifecycle_transition`).
- **The item's state** at a content version is the state in its latest version there. An
  old pinned version of a deprecated item is "deprecated" too, as an old use of a
  deprecated ontology term is.
- **Draft:** merged but not for general use. Runs in Threads that choose it; hidden from
  pickers by default; only drafts may pin drafts (PS-7). The campaign's work in progress
  fits here.
- **Deprecated:** still runs. The Thread and the Workflow view show a badge with the
  reason and the replacement, computed on view from the versions a turn recorded (nothing
  new is stored). PS-7 stops new pins.
- **Retired:** no new work starts with it: a new Thread, a fork, a new batch and the start
  of a planned batch are refused with `item_retired` (422). Work already running finishes
  on its pinned versions, and its results stay valid: a running Thread takes its next
  turns, and a batch started before the retirement runs its remaining items, as one job.
  Retiring is allowed while pinners exist; PS-7 flags them until migrated. Nothing is
  deleted; old Threads stay readable.
- **Withdrawn:** a bad apple, never run again. Reachable from every state in one change
  set, with a reason. Before every turn the runner checks what the step runs at the
  project's current `main`; a withdrawn item refuses the turn with `item_withdrawn` (422),
  recorded as the Thread's problem entry, so running Threads and batch items stop before
  their next turn (a turn already running finishes). A batch then pauses with
  `item_withdrawn`; the stopped item never counts towards a run of failures. PCQ-9 lists
  the results that came from the item for re-review; nothing is deleted. Reinstating goes
  back to deprecated.
- **Migration proposals,** on request: from a deprecated item with a replacement, DMW
  proposes one change set that repins every active pinner whose interface matches
  (`migration_edits`, pure, like save as Workflow). Pinners that need more are listed for
  the process engineer. A Thread continues on the migrated Workflow by forking (T-10).
- **Ontology analogy:** OBO's term-stability principle
  (<https://obofoundry.org/principles/fp-019-term-stability.html>): mark terms
  `owl:deprecated true`, point to a replacement ("term replaced by", IAO:0100001), never
  delete. The process graph mirrors `deprecated`, `retired` and `withdrawn` as `owl:deprecated true`
  and the replacement as `dcterms:isReplacedBy`. SK-3's cookbook-entry `retired` is a
  different thing: an entry's state in one cookbook, not the item's lifecycle.

### PG-6a · A project's copy replaces its library source there

A project derives a library Workflow to run its own version of it (ADR-0037 D2; deriving
within a Workflow moves the bindings to the copy). So, in that project, the library
Workflow an **active** own Workflow records in `derived_from` is not offered, whatever the
copy is named, as a same-named own Workflow already hides it (WN-5). One policy decides it
for every list and start chooser (`workflow_offers.offered_by_name`). Two bounds keep it
safe:

- **Only while the copy is active.** Once the copy is deprecated, retired, withdrawn or a
  draft, the source is offered again (unless a same-named own Workflow hides it, WN-5).
- **Only in that project, and only what is offered.** The library's own state does not
  change. Other projects still see the source. A Run already on the source, and a Workflow
  that pins it, keep running; a start that names it directly is not refused. Search over
  process items (`find_process_items`) still finds it, so an agent sees what exists.

Decided by the DMW orchestrator, 14 Dec 2026, provisionally, for the package
agent-builds-schema. Process ontology: the scope note of `dmwp:Workflow` (2.1.0-dev).

### PG-7 · Process modelling conventions are an artifact

The conventions are a Markdown artifact, "Process modelling conventions", in the DMW
library, bundled by the `dmw-authoring` skill and reviewed like any item. The process
engineer proposes it in the campaign from this outline; Johannes corrects it through
review.

- **New step or parameter?** Same task and output contract, only values differ: a
  parameter (same for every project) or a role (differs per project). Different output
  kind, purpose or reviewer: a new step.
- **Sub-workflow?** When two or more steps are reused together, or prepare one input of
  the main pipeline (P-13). Not to hide one step.
- **Skill or prompt?** A prompt says what this one turn must do. A skill says how to do a
  kind of task, reused across steps and loaded on demand. Text repeated in two prompts
  becomes a skill or an artifact.
- **Artifact, tool or agent step?** Reviewed reference data (guideline, table,
  conventions): an artifact bound by role. Deterministic work: a tool step. Judgement: an
  agent step.
- **Granularity:** one step is one turn with one output a person could check. Split where
  a review sits between; merge where an intermediate output is never reviewed or reused.
- **Naming and descriptions:** as PS-1 and PS-5; the description says what and for what,
  with no corpus words in library items.
- **Binding:** library items read data only by role; parameters hold only values equal
  for every project; reuse first, as the campaign's Task 0 says.
- **Lifecycle:** deprecate with a replacement; never edit an item into a different
  purpose: create a new item and deprecate the old one (OBO's rule for changed meaning).

**New ontology module or extend one?** Johannes asked for this guidance. It belongs in the
ontology modelling conventions artifact (today RG's "Modelling conventions for the RG",
`server/seed/rg/items/artifacts/modelling-conventions.md`), with a link both ways.
Proposal:

- **Extend** a module when the new terms specialise its classes, answer its competency
  questions and are reviewed by its curators.
- **New module** when the terms have their own competency questions, their own curators
  or review pace, could be reused without the rest, or come from another authority (an
  imported standard).
- Direction as for processes: domain modules depend on the core, never the reverse; no
  cycles. Core and provenance first (campaign principle).
- A module too large to review in one sitting is a sign to split, the same rule as
  Johannes's file-size rule for code.

### PG-8 · Governance at scale

**Roles.** Curators per item kind (module A, Q-29) and per module: a library has its own
curators, a project its own. Four eyes for executable items (R-2) holds in libraries and
on library bumps. Header-only changes use ADR-0028's classifier; no independent exemption
is defined here.

**Curation rules like CODEOWNERS.** GitHub's model
(<https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners>):
patterns map to owners, the last match wins, owners are requested automatically, and the
rules are read from the target branch. DMW proposal: a `dmw-curation-rules/1` artifact in
the project mapping patterns (kind, name glob, "in the closure of Workflow W", module) to
curators. It is read at `main`, never at the change set's head, so a change set cannot
choose its own reviewers. Module A evaluates it with item facts the API hands over. Q-29's
additive curator semantics are decided; the pattern-artifact proposal itself remains
unaccepted.

**Review load.**

- Machines first: definition checks, process shapes, questions and the duplicate check run
  before a person looks.
- Batching: one coherent change per change set; a migration repins every pinner in one
  change set; a library bump brings many library changes into one project review.
- Routing: the review list's `to_review` view (R-9) with curation rules, so nobody reviews
  outside their module.

**Metrics** (process health page, GW-10). Graph metrics are process questions without an
expected result; review metrics come from module B's records.

| Metric | From |
|---|---|
| Items by kind, state and module; library share of what a project runs (reuse ratio) | process graph |
| Pin fan-in per item (top 20), deprecated pins, unbound roles, orphans, items without curator | process graph |
| Process check pass rate on first head; acknowledged findings per merge | check runs, decisions |
| Review latency (opened to merged, median and 90th percentile), open change sets per curator | change sets, decisions |

**What must stay true at 10× the items and users:**

| Invariant | How |
|---|---|
| A change never alters what an existing run or Workflow version does | exact pins; data floats only through recorded bindings |
| Nobody is the bottleneck | curators per kind and module; routing by rules; machines check first |
| Checks stay cheap | per-item-version graph cache; about 30 triples per item, so 6,000 items stay under `maximum_input_triples` (200,000) |
| Reuse beats copying | roles and library pins; exact copies flagged (PS-10), near duplicates flagged |
| Removal never breaks history | deprecate and retire, never delete |
| One truth per fact | process ontology in the repo, items in Git, the graph derived |

## Provided interface

**Module B:** `process_graph(version) → RdfGraphSource`, `change_context(change_set)`,
`required_roles(workflow ref)`, `resolve_role(project, version, role)`,
`migration_edits(item, replacement, version)`; the `bindings` kind; the `graph` field on
shapes and questions; the `lifecycle` field; the second check request in D-13.
**HTTP:** `GET /content/collection-versions/{ref}/process-graph`;
`POST /content/items/{id}/migrations` (proposes the change set). **MCP:**
`read_process_graph`, `propose_migration`. **Errors:** `role_unbound` (422),
`item_retired` (422), `illegal_lifecycle_transition`, `library_not_pinned` (as
`resource_not_found` toward callers, M-3).

## Invariants

1. The process graph of a content version is a pure function of its items, its pinned
   library versions, the process ontology's release and the IRI base.
2. No library item pins or binds a project item.
3. No retired item version runs.
4. A library tool runs only if it is reachable from its library's `main` and from the
   library version the project pins.
5. Ontology checks never see process triples, and process checks never see model triples.

## Configuration

None of its own. The ontology's release is its file's `owl:versionInfo`, and the 200
characters live in the shapes item (see [As built, lane A](#as-built-lane-a-2026-10-20)).
Process checks use `[data.checks]` limits.

## Testing

Offline: the ontology coverage test (both directions); the exporter on every seed
Workflow (deterministic bytes, conforms to "DMW process ontology cardinalities"); each PS shape and
PCQ question on a passing and a failing fictional library; lifecycle transitions;
role resolution and `role_unbound`; the M-3 guard with and without a library pin; P-5 with
a library tool merged after the pinned commit (refused); `migration_edits`. End to end: a
second fictional project runs the library's annotate Workflow with its own bindings and
no copied items.

## Open points

Q-29, Q-77 and Q-99 are decided, and Q-98 (who may read and pin a library) is decided as
JD-2. Q-82 (tool tests) remains open. Curation-rule artifact design is a separate
proposal.

## Proposed changes to other specs

- **processes.md, Bindings:** the last bullet ("Another project") points here; roles
  replace the copies.
- **skills.md SK-1:** "promotion and sharing are one operation: copy" becomes "sharing
  unchanged is a library pin; copy is for forks". Its argument against cross-collection
  pins (permission boundary, another project's history) is met by explicit library pins,
  the M-3 guard and the bump review.
- **content.md D-8 and D-13:** the `bindings` kind; `graph` on shapes and questions; the
  second check request.
- **reviews.md R-2:** library bumps and four eyes.
- **knowledge-data.md K-3:** a later `dmw-provenance@2` mapping adds wfprov and P-Plan
  types to turns (GW-11).
- **The RG campaign:** follows this document once accepted.

## Build plan

The campaign does not wait. It authors its items under the conventions now, and the work
packages land as engine changes beside it, in two lanes with separate files.

| WP | What | Lane | Needs | Status (2026-10-20) |
|---|---|---|---|---|
| GW-0 | The process engineer proposes the "Process modelling conventions" artifact (PG-7) and links it from `dmw-authoring`; the curator audits against the PS list by hand until GW-4 | campaign | nothing; day 0 | campaign |
| GW-1 | `dmw-process.ttl` with loader and coverage test; N-Triples writer and K-4 IRIs move to the kernel | A | — | built |
| GW-2 | `process_graph` exporter, cache, route and MCP read | A | GW-1 | built; the MCP read by lane B |
| GW-3 | `graph` field on shapes and questions; second check request; check-run sections; `description` on prompts and artifacts | A | GW-2 | built |
| GW-4 | First shapes (PS-1 to PS-12) and questions (PCQ-1 to PCQ-7), **authored in the app by the campaign**, exported into `server/seed/library/` | campaign | GW-3 | base items written by lane A in `server/seed/library/`; the campaign revises them through review |
| GW-5 | Role selector and `bindings` item within one project; campaign task 1's steps bind by role | B | — | built (an artifact schema, see lane B) |
| GW-6 | Lifecycle field, transitions, `item_retired`, badges | A | GW-3 | built; the badge is on the item page only |
| GW-7 | Library projects: pins, M-3 guard, P-5, bump review; `derivation.toml` removed | B | GW-5, Q-98 | built, Q-98 decided (JD-2); the bump review's library diff is open |
| GW-8 | Migration proposals | A | GW-6 | open |
| GW-9 | Authoring provenance in the process graph (item version `prov:wasGeneratedBy` its merge, origin Thread) | A | GW-2 | open |
| GW-10 | Process health page; curation rules | A | GW-4, Q-29 | open |
| GW-11 | Workflow RO-Crate and Provenance Run Crate exports; `dmw-provenance@2` | A | GW-2 | open |

As built (GW-11, 2026-12-07, a draft): a reviewed Workflow version downloads as a Workflow RO-Crate 1.1 zip (`GET …/workflows/{workflow}/ro-crate`; B, `ontology_releases/workflow_crate.py`). Its main entity is `File`, `SoftwareSourceCode`, `ComputationalWorkflow` and `HowTo`, with `HowToStep`s, as the profile requires of a workflow that lists steps, so the `HowTo` typing above holds and `ComputationalWorkflow` joins it. It names no licence and no DOI. Its process graph is the whole content version's. The Provenance Run Crate and `dmw-provenance@2` are still open.

If GW-5 lands before the campaign's first task merges, its steps use roles. Otherwise
they use floating IDs, and one later change set per step switches them.

## As built (lane A, 2026-10-20)

Built after Johannes accepted ADR-0021 (2026-10-20, [verbatim](../sources/johannes-intent-2026-10-20.md#decisions-on-the-audit-and-the-docket-same-day-verbatim)):
Pydantic and the definition checks are the syntactic layer; the process ontology, shapes
and questions are the semantic gate, like SHACL for ABox acceptance and TBox shape changes.

**Vocabulary (PG-1, GW-1).** `server/src/dmw/content/process/graph/dmw-process.ttl`,
loaded by `vocabulary.py`.

- The namespace is one fixed constant, `https://w3id.org/hisqu/dmw/process#`, owned by
  `vocabulary.py`; loading fails if the file's `dmwp:` prefix differs (decided with the
  orchestrator, Q-77 answered "w3id"). A vocabulary is global like `prov:`;
  `data.identifiers.iri_base` names instances only.
- `DMWP.term(name)` refuses undeclared names when the importing module loads. A term enters
  with the code that writes it, so none carries `dmwp:reservedFor` (V22); superclasses carry
  `dmwp:abstract`. The coverage test checks both
  directions over the seed's graph and fictional items in every lifecycle state.
- Added beyond the table: `dmwp:ItemVersion` (the class shapes target), `versionOf`
  (version → item, so questions ask about any version), `key`, `required` (since 1.0.0
  `schema:valueRequired`), `proposesOutput`, `selectorKind`, `selectorVersion`, the
  proposable kinds `FewShotExample`, `CapabilityOverrides`, `CorpusImport` and
  `ExtractionResult` (annotations handed to knowledge data), `LifecycleState` with its
  states, `lifecycleReason`, `noReplacement`. `lifecycle`, `inModule` and `curatedBy` (since
  1.0.0 `hasCurator`) are on the `dmwp:Item`, the item's state at the content version. Not
  written: `dependenciesPinned`, `limitsDeclared` (PS-9 stays in code; 1.0.0 drops both
  terms), `schema:version` (the version is in the IRI).
- The canonical N-Triples writer moved to `dmw.kernel.rdf` and the instance IRIs both
  modules write to `dmw.kernel.instance_iris.InstanceIris`; `KnowledgeIris` extends it.

**Process graph (PG-2, GW-2).** `content/process/graph/item_triples.py` (per version, in
the version's own named graph, so cached per blob), `process_graph.py` (module, curators,
change context), `cache.py` (bounded in-memory tables: 20,000 item versions, 64 graphs by
content version and curators). Read: `GET /api/projects/{project_id}/content/process-graph`
with `?version=<commit>`, latest if none, `read_project`, canonical N-Triples (also
`text/turtle`), the process ontology not repeated in it. `?variant=inferred` gives only what
the OWL 2 RL closure of the version's process ontology (the process checks' model) adds about
the graph, by the check engine's derivation (checks.md DR-2), rebuilt on every read;
`?variant=full` gives both, sorted together; `asserted` is the default (the owner's question
of 10 Dec, like a release's base and full artefacts). The project-scoped path follows the
other content reads instead of `/content/collection-versions/{ref}/…`. The MCP tool
`read_process_graph` is not built. Curators come from module A through B's port
`ProjectCurators` (`AccountsProjectCurators` over `CuratorService.kind_curators`): kind-wide
assignments only.

**Checks (PG-3, PG-4, GW-3).** Shapes items carry `# graph: process` and questions
`"graph": "process"`; both are omitted for the model, so existing files keep their bytes.
A change set touching a process item, a shapes item or a question gets the second request
(the library's load decides otherwise for its recorded versions, PG-3's wiring) when the project
holds process checks: model = the process ontology, data = the process graph and
the change context, the consistency checks first (`content/project/check_requests.py`). The check
run stores it as `process_report` (MongoDB: nested, absent on older runs and where the change
touches nothing in the graph; a check left out is one `process:run` result, `not_checked`); the
API shows it as `checks.process`, a check step's `check_report` value as `process_results`. Open findings
count both reports; only the model's inconsistency blocks a merge.

**Split with definition checks.** No rule is in both layers. PS-3 and PS-9 (a tool's
runtime, pinned dependencies with `exclude-newer`, limits) stay in code: the runner needs
them and a commit is refused without them. Of PS-5, the snake_case of keys and tool names
and the Agent Skills name rule are format rules in code; the shapes hold sentence case and
length. No duplicate was found the other way. There is no `[content.process_graph]`
configuration: the ontology's release is its file's `owl:versionInfo`, and the 200
characters live in the shapes item, so each has one source.

**Base shapes and questions (GW-4).** `server/seed/library/` holds "DMW process shapes"
(PS-1, 2, 4 to 8, 10 to 12) and PCQ-1 to PCQ-7 as reviewed items. A SPARQL constraint takes
its severity from its shape, so each warning has a shape of its own. PS-4 and PS-11 wait
for library modules (lane B) and hold no finding until then; PS-5's library-words list
waits for the conventions artifact. Until GW-7 the library seed loads as a project of its
own: adding its items to the other seeds would stop their seeding (their items break PS-1),
and generic item IDs are unique per server.

**Lifecycle (PG-6, GW-6).** `content/process/lifecycle.py`: the state machine and
`ItemLifecycle {state, reason, replaced_by}` (`replaced_by` an item ID or `"none"`). Stored
as `lifecycle` in JSON items, a `[lifecycle]` table in tool headers, and the header lines
`lifecycle`, `lifecycle_reason`, `replaced_by` in prompts, skills and text artifacts; prompts
and artifacts gain an optional `description` line. Unset fields are left out of every dump
(Pydantic `exclude_if`), so every seed file keeps its bytes. An edit that is no transition
is refused at commit as a `definition_invalid` problem at `…lifecycle`, not as a code of
its own. Whether a deprecated item names its reason and replacement is PS-8.

- **Retire and withdraw (Q-99, decided (c), 2026-10-20).** `content/services/process_lifecycles.py`
  checks the lifecycle at the project's current `main`, not at a Thread's bound version, in
  two scopes. *New work* (`ThreadStarts.start` and `fork`, batch planning, and starting a
  planned batch) checks the Workflow, its sub-workflows and every step with what it pins,
  and refuses retired (`item_retired`) and withdrawn (`item_withdrawn`) items. *Running
  work* (the runner before every agent, tool or human step turn, and the child Threads of a
  batch already started, `start(continuing_job=True)`) refuses only withdrawn items. The
  refusal is the Thread's problem entry; a batch item stopped that way fails with
  `item_withdrawn`, does not count towards `pause_after_consecutive_failures`, and pauses
  the batch with the new pause reason `item_withdrawn`.
- **Withdrawing needs a reason:** a commit that withdraws without one is refused as a
  `definition_invalid` problem at `…lifecycle`. Who may withdraw: the item's curators, as
  for every lifecycle edit (a reviewed change set). **Built provisionally, awaiting
  acceptance:** whether a project administrator may withdraw too, or merge a withdrawal
  without a second reviewer, is open.
- **Re-review:** PCQ-9 (`pcq-9-results-of-withdrawn-items.json`; PCQ-8 stays reserved for
  skills per model) lists, through the process graph, each item version made from a version
  of a withdrawn item (`prov:wasDerivedFrom`; the exporter now writes `dmwp:versionOf` for
  item-version sources) and each item that pins or reads one, with the withdrawn item and
  its reason. It has no expected result, so it never blocks; its count shows in every
  process check run, and its rows are read from the process graph. Results of Threads that
  ran a withdrawn version (turn records, merged change sets' origins) are not in the graph
  yet: they wait for authoring provenance (GW-9).
- **Deprecated items run.** No new pins is PS-7, which also flags pins of retired and
  withdrawn items. The web app shows the state, what it means, the reason and the
  replacement on the item page, and the batch view names the `item_withdrawn` pause; the
  Thread view's badge is not built.

**Web app (GW-6).** A lifecycle chip on the item page (`features/items/ItemLifecycleBadge.tsx`);
the review page's checks panel and a check step's report in the Thread show the process
section with the existing check list.

**Not built in lane A:** migration proposals (GW-8), the MCP read, authoring provenance,
the health page, RO-Crates.

## As built (lane B, 2026-10-20)

GW-5 and GW-7, with the campaign audit's A2, A3, A4 and proposal 7
([campaign-audit-2026-10-20.md](../demo/rg/campaign-audit-2026-10-20.md)).

**Roles (PG-5, GW-5).** `ItemSelector` has a third variant, `RoleItemSelector`
(`{"role": "<name>"}`, `[a-z][a-z0-9_]{0,62}`), in `content/process/definition_values.py`.
It works wherever an item selector does: a step's selectors, a skill's bundled artifact
(header `= artifact role:<name>`), and a tool step's `propose.as.item`. Resolution is in
module B (`content/services/item_resolution.py`, the base of `ProcessItemService`): a role
resolves through the project's bindings at the Thread's bound content version, then like a
floating ID. Step preparation calls the same `resolve_item` and `item_value` as before, so
module C is unchanged. An unbound role is `resource_not_found` with
`details.resource_kind: "role"`; a code of its own (`role_unbound`) would regenerate the
connector protocol and the web app's types, so it waits for the next protocol change.
The process graph writes `dmwp:bindsRole` to `{base}/roles/{name}`: one IRI per role name
across libraries, not per library as PG-2 says, because an item version's triples may not
depend on its module.

**Bindings.** Not a new item kind but a JSON artifact of schema `dmw-bindings/1`
(`content/process/bindings.py`), at most one per project:
`{"module": "project" | "library", "libraries": {"<project id>": "<collection id>@<commit>"},
"roles": {"<role>": "<item id>"}}`. Reasons: a new kind changes the OpenAPI enum, the web
app's generated types and curator assignments, while an artifact schema needs none of
them, the same way `dmw-term-properties/1` came in; artifact curators review it. `module`
is new: a library declares itself, so PS-4 and PS-11 apply to it, and its definition checks
know that a floating item ID in it names project data (below). The graph types the artifact
`dmwp:Bindings` (a kind of item version of its own since audit Q03), each role binding a `dmwp:Binding`
with `bindsRole` and `bindsItem`; PS-6 no longer reports bindings as orphans.

- **Definition checks:** each role names an item of the project. In a project, a skill's
  floating bundled artifact and a tool step's floating proposal target must exist, as
  before; in a library they are not looked up, and PS-4 reports them instead
  (`DefinitionContext.module`). This is what lets a library hold the history of generic
  items that once named a project's data by ID.
- **Library pins** are checked when proposed (`ProjectLibraryService.require_valid_pins`):
  another project's content, a commit it has, a project whose bindings say `library`, and
  no cycle back. Refusals are `definition_invalid` problems at
  `…content.libraries.<project id>`.

**Libraries (PG-5, GW-7).** `content/services/project_libraries.py`: the pinned closure of
a content version (libraries may pin libraries, nearest pin wins, depth 8), cached per
content version beside the process graph cache. Nearest-pin precedence applies to ordinary
library item lookup, not ontology import resolution. Ontology cycles and conflicting
versions are explicit consistency errors under M6-4 (accepted 28 October,
[decisions-frontend.md](../decisions-frontend.md)): surface the bug and its conflicting
pins; do not choose an ontology by nearest-pin precedence. Library item lookup remains a
separate policy. This is the accepted target. For versions of the DMW process ontology
itself it is built (the closure core above); for other ontologies' imports it is not claimed
here.

| Where | As built |
|---|---|
| Reference scope (M-3, JD-2) | **One rule per kind of reference (2026-10-27).** *References a caller or an agent names* pass `require_in_project`: an item, document or version of the project's own collections, or one that a library version its `main` pins holds, transitively: an item version in the pinned commit's tree or the first-parent history before it (P-5's `is_reviewed` at the pinned commit), or a library commit on that history (`project_libraries.may_reference`). The library's drafts and its versions after the pin stay `resource_not_found`, like everything else. Thread starts, forks, ad hoc steps, MCP references and a library item's own page use it. *References inside reviewed definitions* resolve as a run resolves them (Selector resolution, below); the Thread import accepts those the recorded Workflow's definitions pin in structured fields (`definition_references.structured_references`, which discovery uses too; prose and code are no pin) and that resolve at the bound content version (`process_items.run_versions`). What the recording's participant named, its Workflow, agent instructions and ad hoc steps, passes `may_reference` even when a definition also pins it, as on a live start; so does every other reference. **Changed behaviour:** a Thread start, fork or ad hoc step that names a library Workflow, step or instructions version outside the pinned history is refused; before, any version of a pinned library's repository passed. Workflow listings offer only pinned versions, and runs resolve their definitions' pins as before. |
| Selector resolution | Floating IDs and roles resolve in the project's content first, then in the pinned library versions, nearest first. Pinned references inside reviewed items resolve wherever their blob is: reviewed content chose them. References a caller or an agent names pass the reference scope above first. |
| Definition checks (2026-10-26) | Validating a draft, saving a change set and flattening a Workflow resolve pinned references as a run does (`project_libraries.searched_modules`, `definition_context.resolve_pinned`): the project's repository first, then the library versions it pins. So a library Workflow checks clean in a pinning project, and a project's own Workflow may pin library steps. Floating IDs and role targets in the checks still name the project's own items. |
| Bindings when saving | Edit planning tracks the bindings artifact through the commit (written, rewritten as another artifact, removed, re-created) and checks definitions against the bindings the tree will hold; a tree with two bindings artifacts is refused (`definition_invalid`). |
| Flattening scope | A Workflow flattens at an explicit content version: a Thread's bound version (its current bindings), never its owner's `main`. Thread outlines are cached per Workflow and content version. |
| Library search | Libraries are opened one at a time, nearest first, at most 64 per search. One that cannot be opened or read, or lies beyond that limit, is `dependency_unavailable` (`resource_kind: library`) for runs and a problem at the reference in definition checks; an absent item stays `resource_not_found`. |
| Workflow listing | `/projects/{id}/content/workflows` lists the pinned libraries' Workflows after the project's own; the service marks each with its library (`WorkflowListingEntry.library`), the API body does not yet. |
| Process graph and checks (A3) | The graph of a project version holds the pinned closure's items, `inModule` their library, typed `dmwp:Library`, and the project `dmwp:dependsOn` each pinned version; curators come from each module. The second check request runs the project's own process shapes and questions **and every pinned library's**, so a project that pins the DMW library is checked against PS-1 to PS-12 and PCQ-1 to PCQ-9 without copies. PCQ-5 asks only about a project's unbound roles: a library binds none. |
| P-5, reviewed only | Unchanged: `is_reviewed` reads the item's own collection, the library's. |
| MCP | `read_process_graph` (catalogue and registry): the Thread's bound version, the library closure included; whole up to 120,000 characters, or `about` one item ID. Steps that list process items get it, as they get `find_process_items`. |

**Who may pin a library (JD-2, Q-98; Johannes, 2026-10-26, [statement](../sources/johannes-intent-2026-10-26.md#docker-build-cache-jd-1-jd-2-jd-3-and-gta-access)).**

1. **Pinning takes reading.** Whoever can read a library may pin it into a project where
   they may propose changes. A library is a project; reading it takes membership of it, as
   for any project. Module A admits the pin (`ProjectSettingsService.require_pinnable`); the
   HTTP propose and commit routes and the MCP `propose_change_set` ask it through one
   admission (`require_pinnable_libraries`), so `permission_denied` reads the same everywhere.
2. **What is pinned is visible to the project.** Everything pinned into a project is
   visible to its members, including libraries reached through a pinned library. Only the
   libraries the edits pin directly are admitted, not their own pins. Members reach the
   pinned versions through the project: Workflow listing, Thread starts and runs, the
   process graph, imports, and an item's own page: `/content/items/{ref}` and its file admit
   a reader of any project whose `main` pins a library version holding that item version,
   in its tree or the first-parent history before it (`pins_item`, P-5's `is_reviewed` at
   the pinned commit). The library's drafts and later versions stay closed to them.
3. **A library may list the projects that pin it.** The library's project rule
   `pinning_projects` (accounts.md ST-1) is off by default: every project may pin it. On, only
   the listed projects may; a pin from any other project is `permission_denied` with
   `details.rule: pinning_projects` and the library's and project's IDs. The library's
   administrators change it with a reason, like every project rule.
4. **Only new and moved pins are admitted.** Edit planning compares the bindings the edits
   write with those of the commit it writes them on (`main` for a proposal, planned again
   if `main` moved; the change set's head for a commit), and asks the admission the caller
   gives it (`admit_pins`). A pin the edits keep at its version
   is not admitted again. So a project the list leaves out, or whose member lost read
   access, keeps its pin at its version: its Threads keep running and its role bindings
   stay editable. It cannot add the library again or move the pin to a newer version, and
   it may always remove the pin. Admission is at write time; a change set admitted before
   the list changed merges as proposed.

**Seeds.**

- **`server/seed/library/`** holds the generic items the RG campaign authored, exported with
  `dmw-seed-export` from a read-only copy of the campaign stack's data (A2, A4): every
  Workflow, step, prompt, tool and skill, and the artifacts "Process item formats" and
  "Process modelling conventions". Their data reads are roles (`corpus_description`,
  `annotation_guideline`, `label_list`, `abbreviation_table`, `term_properties`,
  `reference_vocabularies`, `ontology_conventions`); `ontology-lookup` bundles the
  project's ontology conventions by role, and the "Propose the model change" prompt no
  longer names the RG's. Library-internal references are exact pins. The conventions
  artifact has proposal 7 (descriptions in the field, a library candidate runs unchanged
  with another project's bindings). `seed.json` names `history/`.
- **History** (`dmw-change-set-history/1`, `seeding/change_set_history.py`): `dmw-seed-export
  --with-history` writes every merged change set that brought an earlier version of the
  exported items, restricted to the exported kinds and IDs, oldest merge first. A seed
  replays it before `items/`, whose definitions then replace what the history left. A
  library declares its module first (`Seed library: module`), so its history is checked as
  a library's. Change sets carry **revisions**: the heads the seed's saved runs read before
  the final one, listed through the existing item listing at each head, so the versions a
  run read mid-review exist on replay (the saved run exporter records them too).
  Change sets also carry **library pins** (`library_pins`, `seeding/library_pins.py`,
  2026-10-27): per library, the state its project pinned at the change set's base, named
  portably by the recorded library change set whose merge made it, or `null` for the
  library as its seed loads. A replay writes those pins into the project's bindings first,
  through the ordinary change-set path and its pin admission, so its checks and the Threads
  bound to its heads resolve library items as they did (a Thread resolves its Workflow at
  its bound version). The seed's first layer pins the latest libraries in its own change set,
  since its items pin them as their seeds load now and its checks read what the load leaves
  (#286); the loader pins them again after the saved runs.
  A change set without the field keeps the pins it finds: RG's histories of 21 to 26 Oct
  have none, because their stacks' project state included loader layers no history holds,
  and their recorded library would meet item versions it never checked. History files are
  numbered in replay order (`NN-<commit>.json`); the exporter numbers new ones.
- **`server/seed/rg/`** keeps only RG data and its bindings: `derivation.toml`, `derive.py`
  and the copies are gone. Its data is the campaign's final state, exported the same way,
  with RG's history in `rg-derived/history/`. `seed.json` names
  `libraries: [{"project": "DMW library", "seed": "../library"}]`: `dmw-seed-processes`
  loads the library first in the same session, then RG, then pins the library's latest
  version in RG's bindings (a library bump on later runs, and nothing when unchanged).
- **The six campaign runs** moved into `rg-derived/saved-runs/` and load with
  `just seed-rg` (the acceptance test): on a fresh server the library loads (9 history
  change sets), then RG (28), the pin, and all seven saved runs import, the three
  scrapped first proposals replayed as scrapped. `seed-rg` reads the component clone
  `../components/RG_data` by default now, the reviewed update the runs were recorded on.
- **PS-1 tidy:** every process item of every seed has a one-sentence description of at most
  200 characters, meaning kept: prompts and artifacts gained one, long Workflow and step
  descriptions were cut to their first claim. The repin scripts that generate artifacts
  write theirs. `tests/seed/test_library_seed.py` runs the library's shapes on every seed's
  process graph, a project's with the library it pins: no violations.

**Tests.** `tests/content/process/test_project_libraries.py` (role resolution, an unbound role, M-3
with and without a pin, pin validation, the bindings check, floating IDs in a library and a
project, the Workflow listing), the ontology coverage test with a library and bindings,
`tests/seed/test_rg_seed.py` (no generic item in RG; every version a saved run names is in
a seed), `tests/seed/test_library_seed.py`, and `read_process_graph`. Proposal 7's
acceptance test (a library Workflow run unchanged in a second, fictional project with its
own bindings) is the first test above at the content level; a run through a connector is a
follow-up.

**Not built in lane B:** the bump review's library diff and four eyes for tools a bump
brings (R-2); a library marker in the web app's Workflow picker and item pages; migration
proposals (GW-8); `role_unbound` as an error code of its own. Pins from a project's own items
into a library were added on 2026-10-26 (the "Definition checks" row above).

## As built: the DMW library is part of DMW (ADR-0037, 2026-10-27)

Accepted by Johannes on 27 Oct. This replaces the provisional F16 build, in which an
administrator loaded the library (`just seed-library`) and listed it in the installation
setting `new_project_libraries`.

- **It installs itself.** Module A has an installation account (kind `installation`, named
  "DMW", no password) and marks one project as the installation's own, "DMW"
  (accounts.md, "As built: the installation's account and its project"). At every start,
  the server loads the library seed this release ships (`server.dmw_library_seed_directory`,
  `server/seed/library`) into that project. The existing loader (`dmw.seeding`) does this,
  as the installation, through the API in process (`dmw.api.in_process`), so every
  change set and merge applies, and every check but the process graph's at earlier recorded
  versions (ADR-0037, amendment 4). The composition root hands the seed to the application;
  only `dmw.entry_point` imports seeding. The load runs in the background; a failure is
  logged and tried again at the next start. Where all that stops a change set's merge is
  checks the engine stopped (out of time, a failed engine), they run once more in the same load,
  and again at the next start (`run_stopped_checks_again`; checks.md, "Reuse of a report").
  Findings the load accepts or acknowledges anyway do not keep them from it: an unanswered
  question, a conflict the recorded merge acknowledged, a replayed version's failing process
  check. Nothing more is acknowledged for it.
- **Every project has it.** A new project starts pinning it, with a copy of each starter
  (`services/process/project_starts.py`, `start`), once this start's load has finished
  (`PublishedDmwLibrary`); one made while it loads gets it in the reconciliation after it.
  After each load, every project without the pin gets it: an empty one whose creator asked
  for it (`Project.starts_with_dmw_library`, kept by module A) starts the same way, and
  other empty ones, such as a seed's, are left empty (its own bindings pin the library); one
  with items that has started gets it as a newer version does (below). A
  project made empty starts when its creator says its load has ended
  (`POST /projects/{id}/start`, `start_with_own_content`; the seeder does at the end of a
  seed); until then no offer reaches it, so a seed that runs while the library loads or
  across a restart is not offered a pin it is about to write itself (D-11, 28 Oct). Both
  starts record the same `refs/dmw/start`, from which its versions count at 1.0.0 (I-7). A
  seed that names the DMW library first waits until this start has installed it
  (`GET /dmw-library`), so it builds on and pins the version the release ships. Module B's edit planning
  refuses an edit that drops it (`required_libraries`, `DEFINITION_INVALID`, rule
  `required_library`; content.md). Every project may pin it, whatever `pinning_projects`
  says (JD-2). A seed's project starts empty (`start_with_dmw_library: false`), because the
  seed brings its own bindings; seeds name the library as `"DMW library"` without a folder.
- **Updates apply with the release** (ADR-0037 Amendment 3, 2 Nov; built provisionally,
  awaiting acceptance). A project with items that pins an older version, or none, gets a
  change set from the installation, "Pin the DMW library", which replaces or adds the pin
  (`pin_edit`), and the installation merges it with its standing (`LibraryUpdates`). It is
  keyed by version, so a restart opens none twice. Where the project's rules keep system
  changes for its curators (MA-C1), it waits for them, the one offer; the offers left for
  other versions are scrapped as superseded. The project's own copies of library items stay
  its own, and the change set names those whose source changed. What a person changes is
  reviewed as before.
- **The core is read-only** (decided by Johannes 2026-10-27). The project "DMW" changes only
  through releases; people may only read it (accounts.md). Contributing to the core is a pull
  request to the DMW repository's `server/seed/library`; projects extend their own
  methodology in their own namespace (ADR-0037 D7).
- **Only the basics.** "Update the source" and "Render the regests", with their steps and
  tools, moved out with new item IDs: first to an RG library, since 29 Oct 2026 (F63) into
  the RG project's own items (`server/seed/rg/items`). The DMW
  library seed's `retired` list removes the old ones in one merged change set; older
  versions keep them. `tests/seed/test_library_seed.py` keeps "Edit an item", "Keep a
  memory", "Review memories" and "Ingest text documents" in every shipped version.
- **Starters** (`dmw-bindings/1`, optional `starters: {role: item}`, a library's only): for a
  role its items read, the library's own artifact a new project starts from. The copy is the
  project's own item, `derived_from` the library item version, bound to the role, and
  changes by change set like any item. A starter is no binding. The DMW library offers
  "Segmentation rules" for `segmentation_rules`, which "Ingest text documents" reads.
- **Removed:** `just seed-library`, `dmw-seed-processes --pin-into-new-projects`, the
  installation setting `new_project_libraries` (older records keep it, read and ignored), the
  route `POST /projects/{id}/content/new-project-libraries`, the creation flag
  `pin_new_project_libraries` and the import dialog's "Add the DMW library".
- **An existing installation** adopts the project that holds the library seed's bindings
  artifact, by its item ID: it records it as the DMW project, adds the installation as a
  project administrator and renames it "DMW". Commits, change sets and members stay.
- Tests: `tests/api/test_dmw_library.py` (a fresh start installs it and a member's new
  project pins it; no edit unpins it; an older installation adopts its library, whose members
  then only read it, and offers the newer version once to a project that pins an older one
  and to one with items that pins none; a project seed loads into a fresh installation; a
  project its creator asked to start starts after a restart, one made empty stays empty),
  `tests/seed/test_library_seed.py`.

## Carry-over

None. v1 had no process model of its own; its workflow is evidence of intent only
([v1-workflow-as-processes.md](v1-workflow-as-processes.md)).
