# Process ontology: the design of its top level

This page gives the reasons for the top level of the DMW process ontology
(`server/src/dmw/content/process/graph/dmw-process.ttl`, prefix `dmwp:`). Each choice is stated
with its reason, so a reader can defend or attack it from here. The proof of each link to another
vocabulary is in [the alignment proofs](process-ontology-alignments.md). The decisions are
ADR-0013, ADR-0021, ADR-0029, ADR-0032, ADR-0037, ADR-0038 and ADR-0043 (links at the end).

## The principle: reuse the upper level, add only what DMW needs

DMW does not have an upper ontology of its own. PROV-O gives the top (entity, activity, agent,
plan), P-Plan the plan and its steps, wfdesc the process description and its implementation,
SKOS the closed lists of values. A DMW class gets a parent from these only when two things hold.
The parent's own definition fits every instance, and an OWL 2 RL reasoner derives nothing false
from the link on the worked examples. The proof document shows both for each link. A link that
fails is dropped: up to 1.1.0, `dmwp:Role` was a `prov:Role`, and it no longer is.

```mermaid
flowchart BT
  Item --> E[prov:Entity]
  Data --> E
  ContentVersion --> E
  Module --> E
  ItemVersion --> Data
  Workflow --> ItemVersion
  StepDefinition --> ItemVersion
  Prompt & Tool & Skill & Artifact & OtherKinds[... 7 more kinds] --> ItemVersion
  Workflow --> PP[p-plan:Plan]
  StepDefinition --> PL[prov:Plan]
  WorkflowStep --> PS[p-plan:Step]
  Parameter --> PV[p-plan:Variable]
  Tool & BuiltInTool --> PI[wfdesc:ProcessImplementation]
```

## The four top classes

- **`dmwp:Item`** is a process item across all its versions: its identity, module, lifecycle and
  curators. It is a `prov:Entity`, because those aspects stay fixed. "Item" answers what DMW
  versions: a Workflow, a step, a prompt, a tool. It is not `owl:Thing` and not an upper-ontology
  "entity". It is the thing a curator manages.
- **`dmwp:ItemVersion`** is one unchangeable version of an item. It points to its item with
  `dmwp:versionOf`, a sub-property of `prov:specializationOf` and `dcterms:isVersionOf`. This is
  PROV's own pattern for a version of a thing, and OSLC Configuration Management's. Item and item
  version are disjoint.
- **`dmwp:ContentVersion`** is one saved state of a project's content. Modules pin libraries at
  a content version (`dmwp:dependsOn`).
- **`dmwp:Data`** is anything with an identity of its own that a step can take or give. Every
  item version is data, because a step can take a Workflow or a prompt as input (ADR-0032 D1,
  "Workflows and steps are data").

`dmwp:Module` (a project or a library) is the fifth node under `prov:Entity`.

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
ends. So `Data` is rigid, and its subclasses may be rigid kinds. The definition said "takes or
gives" until 10 Dec 2026; it now says "can take or give", and its scope note gives this reason.
The objection would hold against a class of *inputs*. That job is `dmwp:Parameter`, a P-Plan
variable, and it is kept apart.

**Known cost.** `Data` has 21 direct subclasses and no middle layer. They are flat because each is
a base type the runtime treats on its own. A middle class comes only by the rule below.

## Items are classes of their versions (ADR-0038, punning)

Each item IRI is also an `owl:Class`, and each version is `rdf:type` its item. An item that is a
more specific kind of another is `rdfs:subClassOf` it. So under OWL 2 RL, `?v a <general item>`
finds the versions of every kind of it. This is OWL 2 punning: the same IRI names an individual
(the item, with its curators and lifecycle) and a class (its versions). The two readings never
share axioms, so the file stays in OWL 2 DL. `dmwp:BaseType` uses the same punning: its
instances are classes. Precedents are WINGS' component classes, EDAM and OBO, which also type
things by class. Wikidata's instance-of and subclass-of between items follow the same pattern.

## Why some classes have no parent

These classes have no parent: `Binding` (input source), `DefinitionBinding`, `Role`,
`TypeAlternative`, `BoardColumn`, `LlmRoute` and `BaseType`. Each one's scope note says why.
The general reason is P-Plan's own design. Only the plan is a `prov:Entity`. Its parts,
`p-plan:Step` and `p-plan:Variable`, have no PROV parent, and neither do wfdesc's process,
parameter and data link. A binding, a type alternative, a board column and a definition binding
are parts of an item version's description; the version is the entity. A role belongs to a
library, not to one step, so it is no `p-plan:Variable`. An LLM route is neither the agent that
acted nor an entity the run used, and no reused standard names an execution environment.
`BaseType` is a metaclass: a subclass of `owl:Class` would leave OWL 2 DL.
`Module` got `prov:Entity` on 10 Dec 2026, with its proof.

## One property per general question

A reasoner answers a general question only if one property states it:

| Question | Property | Its kinds |
|---|---|---|
| Which exact versions does this need to run? | `dmwp:pins` (⊑ `dcterms:requires`) | `usesDefinition`, `usesPrompt`, `usesAgentInstructions`, `usesTool`, `usesSkill`, `offersTalk`, `bindsDefinition` |
| Which tools does this use, stored or built in? | `dmwp:usesImplementation` (range `wfdesc:ProcessImplementation`) | `usesTool`, `usesBuiltInTool` |
| What is this a version of? | `dmwp:versionOf` (⊑ `prov:specializationOf`) | none |
| Which module is this in? | `dmwp:inModule` (⊑ `dcterms:isPartOf`) | none |
| What are its inputs and outputs? | `wfdesc:hasInput`, `wfdesc:hasOutput` | `hasSlot`, `exports` |

`usesImplementation` is not `wfdesc:hasImplementation`. That property's domain, `wfdesc:Process`,
would make every skill that bundles a tool a process description. It also names what runs when
the process runs, while an agent step only offers its tools. `usesImplementation` is not under
`pins`, because a built-in tool has no version item.

Open: the `binds…` family (an input source and what it reads) has no common parent. A floating
input source names an item, so `pins` does not reach it. A proposal is with the orchestrator
(K3).

## When a class or a property is added

- **A middle class** (between a top class and its leaves) is added only when a competency
  question, a shape or the type system reads it. Example: `dmwp:CorpusEntry` exists because an
  input typed with it takes a document or a segment. A grouping that nothing reads is not added:
  it costs readers and gives reasoners nothing.
- **A parent from another vocabulary** is added only with a proof in the alignment document, by
  its method: the standard's definition, the claim, the entailment on the examples, and an
  instance that shows the link is not an equivalence.
- **A general property** is added when two or more properties answer the same question.
- **Restrictions on data** go into SHACL (`dmw-process-shapes.ttl`), never into OWL. The file
  stays in the overlap of OWL 2 RL and OWL 2 DL: no functional properties, unions, owl:Class
  ranges or blank nodes.

## Still open (10 Dec 2026)

- K1: whether `dmwp:Artifact` and the other kinds of item version follow meaning or item formats.
  A decision is pending.
- K6 and K7: resolving `owl:imports` and importing reused terms instead of declaring them in the
  file (package `ontology-imports`).

## Records

- [ADR-0013](../adr/0013-provenance-graphs-from-recorded-facts.md) (provenance from facts),
  [ADR-0021](../adr/0021-the-process-library-is-a-governed-data-model.md) (a governed library),
  [ADR-0029](../adr/0029-the-process-data-model-is-its-own-project.md) (its own project).
- [ADR-0032](../adr/0032-typed-inputs-and-outputs.md) (`Data`, `BaseType`: D1, revision of 28 Oct),
  [ADR-0037](../adr/0037-the-dmw-library-is-part-of-dmw.md) (the library in DMW).
- [ADR-0038](../adr/0038-items-are-kinds-of-items.md) (items are classes of their versions),
  [ADR-0043](../adr/0043-abstract-steps-bound-by-the-nesting-workflow.md) (abstract steps).
- [Alignment proofs](process-ontology-alignments.md), [processes.md](processes.md),
  [process-governance.md](process-governance.md), [ontology-releases.md](ontology-releases.md).
