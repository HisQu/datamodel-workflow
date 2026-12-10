# Process ontology: the design of its top level

This page gives the reasons for the top level of the DMW process ontology
(`server/src/dmw/content/process/graph/dmw-process.ttl`, prefix `dmwp:`), so a reader can defend
or attack each choice from here. The proof of each link to another vocabulary is in
[the alignment proofs](process-ontology-alignments.md); the decisions are listed at the end.

## The principle: reuse the upper level, add only what DMW needs

DMW does not have an upper ontology of its own. PROV-O gives the top (entity, activity, agent,
plan), P-Plan the plan and its steps, wfdesc the process description, SKOS the closed lists of
values. A DMW class gets a parent from these only when the parent's own definition fits every
instance and an OWL 2 RL reasoner derives nothing false from the link on the worked examples.
The proofs show both. A link that fails is dropped, as `dmwp:Role` ⊑ `prov:Role` was after 1.1.0.
**Decided (Q06):** one namespace per vocabulary: `dmwp:` describes processes, `dmwt:` holds what runs
and releases record, and a module is marked by `rdfs:isDefinedBy`; the core names no platform term.
A document a release carries is a `dmwp:Document` (`dmwt:DocumentVersion`, Q05).

```mermaid
flowchart BT
  Item --> E[prov:Entity]
  Data --> E
  ContentVersion --> E
  Module --> E
  ItemVersion --> Data
  Workflow & StepDefinition & Prompt & Tool & Skill & Artifact & OtherKinds[... 7 more kinds] --> ItemVersion
  Workflow --> PP[p-plan:Plan]
  StepDefinition --> PL[prov:Plan]
  WorkflowStep --> PS[p-plan:Step]
  Parameter --> PV[p-plan:Variable]
  Tool & BuiltInTool --> ToolImplementation --> E
```

## The four top classes

- **`dmwp:Item`** is a process item across all its versions: its identity, module, lifecycle and
  curators. It is a `prov:Entity`, because those aspects stay fixed. "Item" answers what DMW
  versions: a Workflow, a step, a prompt, a tool. It is the thing a curator manages, not an
  upper-ontology "entity".
- **`dmwp:ItemVersion`** is one unchangeable version of an item, linked by `dmwp:versionOf`
  (⊑ `prov:specializationOf`, `dcterms:isVersionOf`): PROV's and OSLC Configuration Management's
  pattern for a version of a thing. Item and item version are disjoint.
- **`dmwp:ContentVersion`** is one saved state of a project's content. Modules pin libraries at
  a content version (`dmwp:dependsOn`).
- **`dmwp:Data`** is anything with an identity of its own that a step can take or give. Every
  item version is data, because a step can take a Workflow or a prompt as input (ADR-0032 D1,
  "Workflows and steps are data").

`dmwp:Module` (a project or a library) and `dmwp:ToolImplementation` (a stored or built-in tool)
are the other nodes under `prov:Entity`. `ToolImplementation` replaces `wfdesc:ProcessImplementation`,
which only the wfdesc 1.0 snapshot defines, not the published 0.1.1, and names it as a close class (`rdfs:seeAlso`).

- **Review decisions (`dmwp:ReviewDecision` ⊑ `prov:Activity`)** make the governance chain
  first-class in computed provenance graphs: `dmwp:Approval` (a curator's approval of a change
  set's head, `rdfs:seeAlso pko:wasConfirmedBy`), `dmwp:Merge` (⊑ `pko:ChangeOfStatus`), and
  `dmwp:Acceptance` (⊑ `pko:ChangeOfStatus`), pairwise disjoint, with `dmwp:coversVersion`
  (⊑ `prov:used`, domain `dmwp:ReviewDecision`, range `dmwp:ItemVersion`) naming each changed
  version a decision covered. The older SKOS concepts (`dmwt:Approval`, `dmwt:Merge`,
  `dmwt:Acceptance`) stay as the `dcterms:type` values already written.

## Why `Data` is an engineering type, and the OntoClean objection

`Data` exists for the type system. A data type is a class whose subclass chain reaches
`dmwp:Data`. Each data type has exactly one most specific base type, a class typed
`dmwp:BaseType` whose values DMW's runtime holds (23 today). Projects add their own data types by
subclassing in their ontology modules (ADR-0032 D1, ADR-0029).

**Objection (OntoClean).** If `Data` means "what a step takes or gives", it is a role. Being data
then depends on being used. A role is anti-rigid, and OntoClean forbids an anti-rigid class to
subsume a rigid one, such as `Document` or `ItemVersion`.

**Answer.** `Data` means what a step *can* take or give. A document can be an input whether or not
a run ever reads it. Nothing becomes data by being used, and nothing stops being data when a run
ends. So `Data` is rigid, and its subclasses may be rigid kinds (the definition says so since
10 Dec 2026). The objection would hold against a class of *inputs*: that is `dmwp:Parameter`.

**Decided (Q03).** `Data` keeps its 21 direct subclasses, each a base type the runtime treats on
its own: no middle class is added now, as no competency question reads one (the rule below).
`ItemVersion` stays the one umbrella for every versioned process resource. The narrow `Artifact`
is renamed later by what it is, a curated file with no format of its own; its stored kind stays.

## Items are classes of their versions (ADR-0038, punning)

Each item IRI is also an `owl:Class`, and each version is `rdf:type` its item. An item that is a
more specific kind of another is `rdfs:subClassOf` it. So under OWL 2 RL, `?v a <general item>`
finds the versions of every kind of it. This is OWL 2 punning: the same IRI names an individual
(the item, with its curators and lifecycle) and a class (its versions). The two readings never
share axioms, so the file stays in OWL 2 DL. `dmwp:BaseType` uses the same punning: its
instances are classes. WINGS' component classes, EDAM and OBO type things by class the same way.
**Decided (Q04, Council C5):** this stays; each item class gets the kind class of its versions as its upper
bound, with a note on Direct versus RDF-based semantics, and `dmwpc:VersionPunningAgreement`
(`dmw-process-cardinalities.ttl`) requires `rdf:type <item>` on described versions and requires
every `rdf:type <item>` to agree with `dmwp:versionOf <item>` (permitting super-items entailed
along `rdfs:subClassOf*`).

## Why some classes have no parent

`Binding` (input source), `DefinitionBinding`, `Role`, `TypeAlternative`, `BoardColumn`, `LlmRoute`
and `BaseType` have no parent; each scope note says why. The general reason is P-Plan's own
design: only the plan is a `prov:Entity`. Its parts,
`p-plan:Step` and `p-plan:Variable`, have no PROV parent, and neither do wfdesc's process,
parameter and data link. A binding, a type alternative, a board column and a definition binding
are parts of an item version's description; the version is the entity. A role belongs to a
library, not to one step, so it is no `p-plan:Variable`. An LLM route is neither the agent that
acted nor an entity the run used, and no reused standard names an execution environment.
`BaseType` is a metaclass: a subclass of `owl:Class` would leave OWL 2 DL.

## One property per general question

A reasoner answers a general question only if one property states it:

| Question | Property | Its kinds |
|---|---|---|
| What does this use, itself or through its own parts? | `dmwp:usesDirectly` (⊑ `dmwp:reliesOn`) | `pins`, `usesImplementation`, `dependsOn`, `bindsFiller`; a chain lifts what a part uses to its whole |
| What does this rely on in the end? | `dmwp:reliesOn` (transitive, ⊑ `dcterms:requires`) | `usesDirectly` |
| Which exact versions does this need to run? | `dmwp:pins` (⊑ `dmwp:usesDirectly`) | `usesDefinition`, `usesPrompt`, `usesAgentInstructions`, `usesTool`, `usesSkill`, `offersTalk`, `bindsDefinition`, `bindsVersion`, `usesDefaultValue`, `builtWith`, `proposesSuccessorOf` |
| Which tools does this use, stored or built in? | `dmwp:usesImplementation` (range `dmwp:ToolImplementation`) | `usesTool`, `usesBuiltInTool` |
| What is this a version of? | `dmwp:versionOf` (⊑ `prov:specializationOf`) | none |
| What is this part of, at any depth? | `dmwp:isPartOf` (transitive, ⊑ `dcterms:isPartOf`), inverse `dmwp:hasPart` | `inModule`; read backwards `hasStep`, `hasSlot`, `exports`, `binds`, `hasDefinitionBinding`, `typeAlternative`, `outcomeCondition`, `hasColumn`, `offersOption` |
| Which slot does a binding or Workflow input fill, and with what? | `dmwp:bindsSlot`, `dmwp:bindsFiller` (⊑ `dmwp:usesDirectly`) | `bindsRole`, `bindsAbstractStep`, `fillsInput`; `bindsDefinition`, `bindsVersion`, `bindsItem` |
| What are its inputs and outputs? | `wfdesc:hasInput`, `wfdesc:hasOutput` | `hasSlot`, `exports` |

`usesImplementation` is not `wfdesc:hasImplementation`. That property's domain, `wfdesc:Process`,
would make every skill that bundles a tool a process description, and an agent step only offers
its tools. It is not under `pins`: a built-in tool has no version item.

The pins have one owner: the run's own reading of a definition (`definition_references.py`).
`pin_triples.py` maps each reference field to its pin property (a default as the data types read
it). A test holds the two equal and fails when a shape or question lists a subset of the pins
instead of asking `dmwp:pins`. A fixed input source pins its version with `bindsVersion`; a
floating one names an item with `bindsItem`, no pin. The `binds…` family has two parents, not one
(K3): `bindsSlot` for the place a binding fills, a reference, and `bindsFiller` for what fills it,
a need. Shapes ask `dmwp:usesDirectly` over the closure (PS-6, PS-7, PS-11), not the wrapper
paths from a Workflow through its steps and bindings.

`dmwp:contentDigest` and `dmwp:inModule` do a second job: DMW's process shapes, and a project's
own shapes, take their subjects as the process definitions they judge. So the ontology modules,
shapes graphs, questions, examples and derivation rules the graph also describes (Q08) carry
neither. Their digest is `dmwp:fileDigest`, defined by what it hashes (the stored content without
header and name), not by which kinds carry it; one digest property would change what stored
shapes judge. Their module needs no sibling of `inModule`: `dmwp:isPartOf` already answers "which
module holds it" (CQ-17, CQ-25), so the writer states it directly for these items, the one place
where a general relation is written rather than inferred.

A Workflow input's link to the step input it fills (`dmwp:fillsInput`) is a slot link, below
`dmwp:bindsSlot`, so one question finds every slot a binding or Workflow input fills (CQ-23). A
person step's options are its parts (`dmwp:offersOption` ⊑ `dmwp:hasPart`), so a shape can check an
expected choice against them. A tool step's link to the output it proposes
(`dmwp:proposesParameter`) has no parent: it is neither a part, a need nor a slot.

A chain is added only where its owner and its target fit one sentence. There is one:
(`dmwp:hasPart` ∘ `dmwp:usesDirectly`) ⊑ `dmwp:usesDirectly`, "a whole uses directly what one of
its parts uses directly". A part is a node of the same item version, so the chain never crosses to
another version; `dmwp:reliesOn` does that. `pins` and `versionOf` are never transitive.

Each item is the class of its versions (ADR-0038) and a subclass of its kind's class, which the
writer states from the item's kind, not a version's narrower class (F22). The OWL 2 RL closure then
gives a version known only as a member of its item that item's kind. An artifact item is a
subclass of `dmwp:ItemVersion` only: its versions' schemas may differ, and an artifact may be a
kind of one of another schema, while a curated file and bindings are disjoint (Q03), so each
artifact version states its own kind. Under the Direct Semantics
an item and its class are two views of one IRI and share nothing; DMW reasons with the RL rules
(RDF-based semantics), where the class statements hold of the item's versions only.

The core's kinds of item version are pairwise disjoint (the core names no platform kind). A pin
of the wrong kind is then a contradiction the consistency check reports, so the shapes need no
`sh:class`. The axioms are pairwise because the file's one group of blank nodes is the list of its one property
chain.

## When a class or a property is added

- **A middle class** (between a top class and its leaves) is added only when a competency
  question, a shape or the type system reads it. Example: `dmwp:CorpusEntry` exists because an
  input typed with it takes a document or a segment. A grouping that nothing reads is not added.
- **A parent from another vocabulary** is added only with a proof in the alignment document, by
  its method: definition, claim, entailment on the examples, and why it is no equivalence.
- **A general property** is added when two or more properties answer the same question.
- **A renamed class** keeps no old name in the ontology. Its old IRI goes into
  `content/process/graph/renamed_classes.py`. Stored versions, history included, keep and parse
  the IRI as written, so a replay writes each back byte for byte; the type model reads it as
  the new class, so the version still fits, and the search filter takes it. The process
  ontology upgrade rewrites current items that name it (type references, queries, shapes,
  modules, prose), with release 2's terms. Its release 2 judgements apply only to items that
  name a release 2 term. Renamed on 10 Dec (audit Q03, Q10): Artifact to `CuratedFile`,
  ExtractionResult to `ExtractedStatements`, RecordedResult to `ResultReference`, DerivedData
  to `HostDerivedData`, DerivedRecords to `CorpusDerivedRecords`; `Bindings`, `AnnotationSet`
  and `WorkBoard` became kinds of item version of their own.
- **Restrictions on data** go into SHACL (`dmw-process-shapes.ttl`), never into OWL. The file
  stays in the overlap of OWL 2 RL and OWL 2 DL: no functional properties, unions or owl:Class
  ranges, and no blank nodes but a property chain's list.

## Still open (10 Dec 2026)

- K6 and K7: resolving `owl:imports` and importing reused terms instead of declaring them in the
  file (package `ontology-imports`).
- Later packages, decided on 10 Dec: Q07, impact answered from the cached graph; Q09, rules a
  graph can express published as shapes. The graph's scope (Q08) is with `graph-and-shapes`.
- New modelling that `graph-and-shapes` proposed (F16, its `ontology-proposals.md`), each
  waiting for a package after the paper with its own competency question and reader:
  - P6, run permissions: which built-in tools and skill servers an agent step may call, and how
    a step may use a skill.
  - P7, the model a tool runs: the model node (ML Schema's `mls:Model`), its id, revision,
    location and embedding dimension.
  - P8, items a source scope names: `dmwp:bindsItem` from the scope, and the kind of items it
    reads.
  - P9, a label list's labels as SKOS concepts of a scheme, each linked to the ontology term it
    stands for.
  - P10, maintained items: which tool step keeps a role's item up to date, from which output.
  - P12, the items a competency question names: its test data and the questions folded into
    it.

## Records

- [ADR-0013](../adr/0013-provenance-graphs-from-recorded-facts.md), [ADR-0021](../adr/0021-the-process-library-is-a-governed-data-model.md), [ADR-0029](../adr/0029-the-process-data-model-is-its-own-project.md),
  [ADR-0032](../adr/0032-typed-inputs-and-outputs.md) (`Data`, `BaseType`: D1), [ADR-0037](../adr/0037-the-dmw-library-is-part-of-dmw.md),
  [ADR-0038](../adr/0038-items-are-kinds-of-items.md) (punning), [ADR-0043](../adr/0043-abstract-steps-bound-by-the-nesting-workflow.md).
- [Alignment proofs](process-ontology-alignments.md), [processes.md](processes.md),
  [process-governance.md](process-governance.md), [ontology-releases.md](ontology-releases.md).
