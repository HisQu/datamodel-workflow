# Process ontology: alignment proofs

This document justifies every link from the DMW process ontology
(`server/src/dmw/content/process/graph/dmw-process.ttl`, namespace
`dmwp: <https://w3id.org/hisqu/dmw/process#>`) to a term of another vocabulary. It covers
each `rdfs:subClassOf` and `rdfs:subPropertyOf` axiom whose object is not a DMW term, each
class disjointness, each `skos:closeMatch` mapping and each class only close to another
vocabulary's (`rdfs:seeAlso`). It describes the file as of 10 Dec 2026 (first written at commit
`bcdba3d3b`). A check lists the axioms in the file and the entries here and fails on any
difference (see [Keeping this document complete](#keeping-this-document-complete)).

Why the top level is built as it is, and why some classes have no parent, is in
[the design note](process-ontology-design.md).

## Method

Each link `dmwp:X ⊑ S` gets four parts.

1. **Standard.** S's definition, quoted from the standard's own published file.
2. **Claim.** Every instance of `dmwp:X` meets that definition, argued from `dmwp:X`'s own
   definition in the ontology.
3. **Entailment.** What an OWL 2 RL reasoner derives from the link, and whether that is true of
   the examples.
4. **Not equivalent.** An instance of S that is no `dmwp:X`, so the link is a subclass or
   subproperty link and not an equivalence.

A link is *qualified* when it holds, but only under a stated reading or with a known gap that a
consumer of the data should know about. No link is refuted.

**Examples.** The entailments are checked on the two worked examples of the ontology's seed
project (`server/seed/dmw-process-ontology/items/few-shot-examples/`): a Workflow with its steps,
tools, prompt and bindings (`instance.json`), and the provenance of one run (`run.json`). Together
they have 423 triples. The closure is computed with the `owlrl` reasoner (OWL 2 RL semantics)
over the ontology, the examples, and the files of PROV-O, P-Plan, wfdesc (1.0.0-SNAPSHOT, a superset of the published 0.1.1), EP-Plan, SKOS,
DCMI Metadata Terms, DCAT 3, the Web Annotation vocabulary, ADMS and schema.org. The closure has
no instance of `owl:Nothing`.

**Sources.** Quotes are taken from these files, saved on 8 and 9 Dec 2026:

| Vocabulary | File and version |
|---|---|
| PROV-O | `prov-o.ttl`, W3C Recommendation 2013-04-30 |
| P-Plan | `p-plan.owl`, version 1.3 |
| wfdesc | `wfdesc.owl` 0.1.1, the file the namespace IRI serves, which defines every wfdesc term the ontology uses. `wfdesc.owl` 1.0.0-SNAPSHOT from github.com/wf4ever/ro only for the close match of `dmwp:ToolImplementation`. |
| EP-Plan | `ep-plan.ttl`, version 1.0 (w3id.org/ep-plan) |
| SKOS | `core.rdf`; SKOS Reference and SKOS Primer, W3C, 18 Aug 2009 |
| schema.org | `schemaorg.ttl`, the current release, retrieved 9 Dec 2026 |
| Web Annotation | `oa.ttl`; Web Annotation Data Model, W3C Recommendation 23 Feb 2017 |
| DCAT | DCAT 3, W3C Recommendation 22 Aug 2024, and its `dcat.ttl` |
| ADMS | ADMS vocabulary, W3C, issued 2023-04-05 |
| Bioschemas | FormalParameter type page, 1.0-RELEASE |
| DCMI | `dublin_core_terms.ttl`, DCMI Metadata Terms |
| OSLC | OSLC Configuration Management 1.0, vocabulary (`config.ttl`) and specification |
| CWL | Common Workflow Language v1.2, Workflow description |
| PKO | Procedural Knowledge Ontology 2.0.0, `pko.ttl` |
| RO-Crate | JSON-LD contexts of RO-Crate 1.1, 1.2 and 1.3 |

Every quote below was found word for word in one of these files, apart from typography (curly
quotes, line breaks) and the case of a quote's first letter.

## Summary

| Vocabulary | Links | Qualified |
|---|---|---|
| PROV-O | 9 | 0 |
| PAV | 1 | 0 |
| P-Plan | 3 | 1 |
| PKO | 2 | 0 |
| EP-Plan | 1 | 0 |
| wfdesc | 6 | 1 |
| SKOS | 11 | 0 |
| schema.org | 9 | 5 |
| Web Annotation | 2 | 1 |
| DCAT | 2 | 0 |
| ADMS | 1 | 0 |
| Bioschemas | 1 | 1 |
| Dublin Core | 5 | 0 |
| OSLC | 1 | 0 |
| **Total** | **54** (41 subclass, 13 subproperty) | **9** |

There are also 83 disjointness pairs, 4 close matches and 9 close terms (`rdfs:seeAlso`).

The examples' closure here is the OWL 2 RL closure of this file and the two examples alone, as
DMW's checks build it, for the links added on 10 Dec 2026 (`dmwp:hasVersion`, `dmwp:hasPart`,
`dmwp:isPartOf`, `dmwp:hasStep`, `dmwp:ItemVersion` ⊑ `oslc_config:VersionResource`); it has no
instance of `owl:Nothing`.

## PROV-O

### `dmwp:Item` ⊑ `prov:Entity`

- **Standard.** "An entity is a physical, digital, conceptual, or other kind of thing with some
  fixed aspects; entities may be real or imaginary."
- **Claim.** An item is "a process item across all its versions: its identity, module, lifecycle
  and curators". It is a digital thing, and its identity, module and curators stay fixed across its
  versions.
- **Entailment.** The 9 items of the examples are entities. True.
- **Not equivalent.** Every item version and the content version are entities, and none is an item.

### `dmwp:Data` ⊑ `prov:Entity`

- **Standard.** As above.
- **Claim.** Data is "anything with an identity of its own that a step takes or gives". That
  identity is its fixed aspect, and steps use and generate it, which is how PROV uses entities.
- **Entailment.** 9 instances in the examples, all item versions, because an item version is data
  a step can take or give. True.
- **Not equivalent.** Items and content versions are entities but not data.

### `dmwp:ContentVersion` ⊑ `prov:Entity`

- **Standard.** As above.
- **Claim.** A content version is "one saved state of a project's content". A saved state does not
  change, so all its aspects are fixed.
- **Entailment.** 1 instance. True.
- **Not equivalent.** Items.

### `dmwp:Module` ⊑ `prov:Entity`

- **Standard.** As above.
- **Claim.** A module is "the process items of one project, as a unit other projects may depend
  on". It is a digital thing. Its identity and its kind (project or library) stay fixed while its
  items change, and another module depends on it at an exact content version (`dmwp:dependsOn`).
  It is not a `prov:Agent`: PROV-O defines an agent as something that "bears some form of
  responsibility for an activity taking place", and in DMW the people of a project act, not the
  project. It is not a `prov:Collection` either, for the reason a content version is none: the graph
  states no members, since each item names its module with `dmwp:inModule`.
- **Entailment.** The 1 module of the examples, the project that holds the Workflow's 9 items, is
  an entity. True. So both ends of `dmwp:dependsOn`, a module and a content version, are entities.
- **Not equivalent.** Items, item versions and content versions are entities and no modules.

### `dmwp:ToolImplementation` ⊑ `prov:Entity`

- **Standard.** As above.
- **Claim.** A tool implementation is "code that a tool step runs or an agent calls as a tool, with
  its declared inputs and outputs". Code is a digital thing, and its fixed aspects are its
  interface and its identity: a stored tool's version, a built-in tool's name and version.
- **Entailment.** The 2 tool versions of the examples are entities, as they already were as item
  versions. True.
- **Not equivalent.** Items, content versions and data that is no code.

### `dmwp:StepDefinition` ⊑ `prov:Plan`

- **Standard.** "A plan is an entity that represents a set of actions or steps intended by one or
  more agents to achieve some goals."
- **Claim.** A step definition says "what one unit of work does, with which prompt, tool or
  person". Those are the actions an agent intends when it carries the step out.
- **Entailment.** The 2 step definitions of the examples are plans. The run's association names
  the agent step definition as its `prov:hadPlan`, which records which definition version the run
  followed. True.
- **Not equivalent.** The 2 Workflow versions are plans too (through `p-plan:Plan`), and neither is
  a step definition.

### `dmwp:versionOf` ⊑ `prov:specializationOf`

- **Standard.** "An entity that is a specialization of another shares all aspects of the latter,
  and additionally presents more specific aspects of the same thing as the latter. In particular,
  the lifetime of the entity being specialized contains that of any specialization."
- **Claim.** A version shares its item's identity, module and curators and adds fixed content. It
  exists only while its item does.
- **Entailment.** 9 uses. True.
- **Not equivalent.** PROV also uses specialization for an entity in a context or a period, which
  is no version.

### `dmwp:ReviewDecision` ⊑ `prov:Activity`

- **Standard.** "An activity is something that occurs over a period of time and acts upon or with
  entities; it may include consuming, processing, transforming, modifying, relocating, using, or
  generating entities."
- **Claim.** A review decision (an approval of a change set's head, the merge of that head, or the
  acceptance of a knowledge-data result) occurs at a recorded time (`prov:endedAtTime`), is
  carried out by an associated curator, and uses the head, item versions or result it decides on
  (and for a merge, generates the new content version).
- **Entailment.** Every `dmwp:Approval`, `dmwp:Merge` and `dmwp:Acceptance` is a `prov:Activity`.
  True.
- **Not equivalent.** Workflow runs, step runs and agent turns are activities and no review
  decisions.

### `dmwp:coversVersion` ⊑ `prov:used`

- **Standard.** "Usage is the beginning of utilizing an entity by an activity. Before usage, the
  activity had not begun to utilize this entity and could not have been affected by the entity."
- **Claim.** A curator's approval or merge of a change set's head reviews and decides on each
  changed item version at that head that it covers, so the decision utilizes that item version.
- **Entailment.** Every `dmwp:coversVersion` link entails `prov:used` between the review decision
  (`prov:Activity`) and the item version (`dmwp:ItemVersion` ⊑ `prov:Entity`). True.
- **Not equivalent.** An agent turn uses a document or prompt, and a merge uses the base content
  version and check reports; none of those is `dmwp:coversVersion`.

### Removed link: `dmwp:Role` and `prov:Role`

The ontology no longer states `dmwp:Role ⊑ prov:Role`. PROV-O defines a role as "the function
of an entity or agent with respect to an activity". A DMW role is a project-dependent input slot
of a library Workflow, which the project's bindings fill. It exists before and without any
activity, and an item fills it rather than functioning in it. The link was false, so it was
dropped. It is listed here because earlier releases stated it.

## PAV

### `dmwp:hasVersion` ⊑ `pav:hasVersion`

- **Standard.** "This resource has a more specific, versioned resource. This property is intended
  for relating a non-versioned or abstract resource to several versioned resources, e.g.
  snapshots." (PAV 2.3.1)
- **Claim.** `dmwp:hasVersion` is the inverse of `dmwp:versionOf`: it links an item, which no
  version is, to each of its unchangeable versions.
- **Entailment.** 9 uses, one for each `dmwp:versionOf`. True. PAV states no current version here:
  which version a context uses is what its content version selects.
- **Not equivalent.** A web page and its dated snapshots, PAV's own example, are no item and
  versions.

## P-Plan

`dmwp:hasStep` is the inverse of `p-plan:isStepOfPlan` (`owl:inverseOf`) and a subproperty of
`dmwp:hasPart` (and therefore `dcterms:hasPart`): P-Plan defines a plan as "composed of smaller
steps", so a step is logically a part of its plan, and the dependency chain
(`dmwp:hasPart` ∘ `dmwp:usesDirectly`) lifts what a step uses to its plan. It has no domain, no
range and is not below `wfdesc:hasSubProcess`, because the exact inverse of a P-Plan property holds
for every P-Plan plan and step and a narrower domain or `wfdesc:hasSubProcess` would make another
vocabulary's plans DMW Workflows or wfdesc workflows (`dmwp:hasPart` has no domain or range). PKO
2.0.0 also declares `p-plan:isStepOfPlan owl:inverseOf pko:hasStep`, so in any merged graph with PKO
2.0.0 the two properties have the same extension; DMW links them with `rdfs:seeAlso` rather than
reusing `pko:hasStep` or asserting `owl:equivalentProperty`, because `pko:hasStep` declares the
union domain `p-plan:MultiStep` ⊔ `pko:Procedure`, which leaves OWL 2 RL and narrows external P-Plan
plans. 4 entailed uses, one for each `p-plan:isStepOfPlan`.

### `dmwp:Workflow` ⊑ `p-plan:Plan`

- **Standard.** "A p-plan:Plan is a specific type of prov:Plan. It is composed of smaller steps
  that use and produce Variables."
- **Claim.** A Workflow version is "a plan of keyed workflow steps, their wiring, inputs and
  exports". Its steps' inputs and outputs are parameters, which are P-Plan variables (below).
- **Entailment.** 2 instances. True.
- **Not equivalent.** The P-Plan plans of other systems.

### `dmwp:WorkflowStep` ⊑ `p-plan:Step`

- **Standard.** "A p-plan:Step represents the planned execution activity".
- **Claim.** A workflow step is "the placement of a step definition or sub-workflow under one key
  in one Workflow version", that is, one planned activity of that plan. An execution points to it
  with `p-plan:correspondsToStep`.
- **Entailment.** 4 instances, each `p-plan:isStepOfPlan` its Workflow version. True.
- **Not equivalent.** The steps of other P-Plan plans.

### `dmwp:Parameter` ⊑ `p-plan:Variable` (qualified)

- **Standard.** "A p-plan:Variable represents a description of the input of the planned Activity
  (p-plan:Step)".
- **Claim.** A parameter is "a declared input or output of a step definition, tool, workflow step
  or Workflow". It describes an input or output that every placement of its definition, tool or
  Workflow has.
- **Qualification.** P-Plan ties a variable to a step with `p-plan:isInputVarOf` and
  `p-plan:hasInputVar`, which have `p-plan:Step` as range or domain. A parameter of a step
  definition describes the inputs of the definition's placements, not of the definition. So DMW
  links definitions to their parameters with `dmwp:hasSlot` and `wfdesc:hasInput`, never with the
  P-Plan properties. Otherwise every step definition would be inferred a `p-plan:Step`, which the
  disjointness of item versions and steps forbids (see [Disjointness](#disjointness)). The P-Plan
  properties are used only on workflow steps.
- **Entailment.** 21 instances. True.
- **Not equivalent.** The variables of other plans.

## PKO

### `dmwp:Merge` ⊑ `pko:ChangeOfStatus`

- **Standard.** PKO 2.0.0 (`pko.ttl`): "This class represents a change from one Status to another
  Status." Scope note: "this class represents a change from one Status to another Status, e.g., a
  change of status of procedures or procedure executions." (`pko:ChangeOfStatus` ⊑ `prov:Activity`.)
- **Claim.** Every change set merge moves its change set from open to merged and admits its
  changed item versions (and any lifecycle changes they carry) into the new content version.
- **Entailment.** Every `dmwp:Merge` is a `pko:ChangeOfStatus` (and `prov:Activity`). PKO states
  no disjointness or restrictions on `pko:ChangeOfStatus`. True.
- **Not equivalent.** Status transitions of PKO procedures or executions, and `dmwp:Acceptance`.

### `dmwp:Acceptance` ⊑ `pko:ChangeOfStatus`

- **Standard.** As above.
- **Claim.** Every result acceptance moves a knowledge-data result from proposed to accepted in
  the project's knowledge data.
- **Entailment.** Every `dmwp:Acceptance` is a `pko:ChangeOfStatus` (and `prov:Activity`). True.
- **Not equivalent.** Status transitions of PKO procedures, and `dmwp:Merge`. (`dmwp:Approval` is
  *not* a subclass of `pko:ChangeOfStatus`, because approving a change set's head does not by
  itself change the change set's or item's status; it is linked to `pko:wasConfirmedBy` via
  `rdfs:seeAlso` below.)

## EP-Plan

### `dmwp:OutcomeCondition` ⊑ `ep-plan:Constraint`

- **Standard.** "A restriction placed on a particular step or a plan that is evaluated against an
  execution trace."
- **Claim.** An outcome condition is stated on a Workflow version, which is a plan. It is "a
  condition on the recorded output of one of its workflow steps", and whether a run meets it is
  "decided from its own recorded outputs", that is, evaluated against the run's trace.
- **Entailment.** No outcome condition is in the examples. EP-Plan makes `ep-plan:Constraint`
  disjoint with the union of `ep-plan:CommunicationSpecification`, `ep-plan:Policy`,
  `ep-plan:ResponsibleAgent` and `ep-plan:Step`. No outcome condition is one of those, so the link
  cannot make a graph inconsistent.
- **Not equivalent.** EP-Plan constraints on steps that are no outcomes, such as limits on who may
  act.

## wfdesc

### `dmwp:Workflow` ⊑ `wfdesc:Workflow` (qualified)

- **Standard.** "A wfdesc:Workflow is a directed graph in which the nodes are wfdesc:Process
  instances and the edges (wfdesc:DataLink instances) represent data dependencies between the
  constituent wfdesc:Process descriptions."
- **Claim.** A Workflow version's steps are wfdesc processes (below). The wiring between its steps
  is stated as `wfdesc:DataLink`s with `wfdesc:hasSource` and `wfdesc:hasSink`.
- **Qualification.** Where a Workflow input goes is stated with `dmwp:destination`, a string of the
  form `<step key>.<input>`, which the ontology calls "an address, not a data link". So the edges
  from a Workflow's own inputs to its steps are not in the wfdesc graph.
- **Entailment.** 2 instances, with 4 data links. True.
- **Not equivalent.** Taverna or Galaxy workflows.

### `dmwp:StepDefinition` ⊑ `wfdesc:Process`

- **Standard.** "A wfdesc:Process is used to describe a class of actions that when enacted give rise
  to processes. A process can have 0 or more wfdesc:Parameter instances associated using
  wfdesc:hasInput and wfdesc:hasOutput, signifying what kind of parameters the process will
  require and return."
- **Claim.** A step definition is reusable, so it describes the class of all its executions, with
  declared inputs and outputs.
- **Entailment.** 2 instances. True.
- **Not equivalent.** Workflow steps and tool versions are wfdesc processes too.

### `dmwp:WorkflowStep` ⊑ `wfdesc:Process`

- **Standard.** As above.
- **Claim.** In wfdesc the nodes of a workflow are processes, and a placement is such a node. It
  describes the class of executions of that one position. The split between placement and
  definition is P-Plan's, not wfdesc's.
- **Entailment.** 4 instances. True.
- **Not equivalent.** Step definitions.

### `dmwp:Parameter` ⊑ `wfdesc:Parameter`

- **Standard.** "This class represent a parameter of a wfdesc:Process. A wfdesc:Parameter must be a
  wfdesc:Input, a wfdesc:Output, or a wfdesc:Configuration."
- **Claim.** A parameter is a declared input or output of a definition, tool, workflow step or
  Workflow, all of which are wfdesc processes.
- **Entailment.** 21 instances. Each is also a `wfdesc:Input` or `wfdesc:Output` through the ranges
  of `wfdesc:hasInput` and `wfdesc:hasOutput`. True.
- **Not equivalent.** wfdesc configurations.

### Removed links: tools and `wfdesc:ProcessImplementation`

Up to 9 Dec 2026 the ontology stated `dmwp:Tool` and `dmwp:BuiltInTool` ⊑
`wfdesc:ProcessImplementation`. That class is defined only in wfdesc 1.0.0-SNAPSHOT on GitHub. The
file the wfdesc namespace serves, 0.1.1, does not define it, so a reader who follows the IRI finds
nothing. Both tool kinds are now `dmwp:ToolImplementation` (proved under PROV-O above), which names
the snapshot's class as a close class (`rdfs:seeAlso`, see [Close matches](#close-matches)).

### `dmwp:hasSlot` ⊑ `wfdesc:hasInput`

- **Standard.** "This object property is used to specify the wfdesc:Input parameter of a given
  wfdesc:Process."
- **Claim.** A slot is "an input that a Workflow must wire" of a step definition, and a step
  definition is a wfdesc process.
- **Entailment.** 4 uses. True.
- **Not equivalent.** Inputs that are no slots, such as binding inputs and tool inputs (4 more
  `wfdesc:hasInput` uses in the examples).

### `dmwp:exports` ⊑ `wfdesc:hasOutput`

- **Standard.** "This object property is used to specify the wfdesc:Output parameter of a given
  wfdesc:Process."
- **Claim.** An export is "an output it passes on to whoever runs or places it" of a Workflow
  version, and a Workflow is a wfdesc process (`wfdesc:Workflow ⊑ wfdesc:Process`).
- **Entailment.** 2 uses. True.
- **Not equivalent.** Step and tool outputs (5 more `wfdesc:hasOutput` uses).

## SKOS

The standard, for all eleven links. SKOS `core.rdf` defines `skos:Concept` as "An idea or notion; a
unit of thought." The SKOS Reference, section 3.1, adds: "A SKOS concept can be viewed as an idea
or notion; a unit of thought. However, what constitutes a unit of thought is subjective, and this
definition is meant to be suggestive, rather than restrictive." The SKOS Primer, section 4.7,
allows the pattern: "Users can create their own properties and classes and attach them to the
standard SKOS vocabulary elements by using the rdfs:subPropertyOf and rdfs:subClassOf properties".

SKOS has no axiom that an instance of such a subclass could break. Its only class axioms make
`skos:Concept` disjoint with `skos:ConceptScheme` and `skos:Collection`, and no DMW value is either.
Each closed list is one class whose values are named individuals of it, and also a
`skos:ConceptScheme` its values are `skos:inScheme` of; no scheme is a value, so SKOS's
disjointness of concepts and schemes holds.

Entailment, for all eleven. The closure types each named value as a `skos:Concept`, and each is one
idea. The examples use 8 values as objects: active, deprecated, draft, no AI model, item selector,
isolated session, automatic start, main step. None is the subject of a statement in the examples.

Not equivalent, for all eleven: a value of any other list, and the concepts of any thesaurus.

### `dmwp:AttachmentState` ⊑ `skos:Concept`

- **Claim.** Each of its 2 values (accepted, proposed) is one idea that search filters by: whether
  attached data is part of the project's data.

### `dmwp:CheckOutcome` ⊑ `skos:Concept`

- **Claim.** Each of its 4 values (passed, failed, could not run, not checked) is one idea of how a
  check came out.

### `dmwp:ImportMode` ⊑ `skos:Concept`

- **Claim.** Each of its 2 values (replace all, add or update) is one idea of how an import applies.

### `dmwp:LifecycleState` ⊑ `skos:Concept`

- **Claim.** Each of its 5 values (draft, active, deprecated, retired, withdrawn) is one idea of
  where an item stands. ADMS's status vocabulary has the same kind of idea, and its values are
  SKOS concepts too.

### `dmwp:ModelUse` ⊑ `skos:Concept`

- **Claim.** Each of its 2 values (no AI model, embedding model) is one idea of what kind of AI
  model a tool calls itself.

### `dmwp:ResponseKind` ⊑ `skos:Concept`

- **Claim.** Each of its 10 values names one kind of request a person step makes. The 4 values of
  its subclass `dmwp:ReviewResponseKind` are included.

### `dmwp:SelectorKind` ⊑ `skos:Concept`

- **Claim.** Each of its 13 values names one kind of thing a selector reads to fill a placeholder
  or tool input, such as an item, a label list or the corpus documents.

### `dmwp:SessionMode` ⊑ `skos:Concept`

- **Claim.** Each of its 2 values (run session, isolated session) is one idea of which agent session
  a step uses.

### `dmwp:StartMode` ⊑ `skos:Concept`

- **Claim.** Each of its 2 values (automatic, on request) is one idea of how a step starts.

### `dmwp:StepRole` ⊑ `skos:Concept`

- **Claim.** Each of its 2 values (main step, input step) is one idea that the Workflow view groups
  steps by.

### `dmwp:WorkArea` ⊑ `skos:Concept`

- **Claim.** Each of its 5 values (corpus, ontology, knowledge data, memories, process) is a category
  of work. A Workflow names its work area with `dcat:theme`, which DCAT 3 defines as "A main
  category of the resource". DCAT's usage note asks that themes be "organized in a
  skos:ConceptScheme, skos:Collection, owl:Ontology or similar". The DMW ontology is an
  `owl:Ontology`, so the values meet that note without a concept scheme. DCAT 3 gives `dcat:theme`
  no range in RDF, so nothing further is entailed.

## schema.org

schema.org states no `rdfs:domain` or `rdfs:range`. Its `schema:domainIncludes` and
`schema:rangeIncludes` say which types a property is expected on, and an RDFS or OWL reasoner
derives nothing from them. schema.org states no disjointness either. So no schema.org link can
make a graph inconsistent, and a reasoner never refutes one. Each link stands or falls by the
definition alone, and an unmet expectation shows no error.

### `dmwp:Item` ⊑ `schema:CreativeWork`

- **Standard.** "The most generic kind of creative work, including books, movies, photographs,
  software programs, etc."
- **Claim.** An item (a Workflow, prompt, skill, tool or label list) is an authored work across its
  versions. schema.org treats a work and its editions both as creative works: `schema:workExample`
  is an "Example/instance/realization/derivation of the concept of this creative work. E.g. the
  paperback edition, first edition, or e-book." An item is that concept, and its versions are its
  editions. OSLC Configuration Management draws the same line: "A version resource MUST be related
  to its concept resource using the dcterms:isVersionOf property."
- **Entailment.** The 9 items are creative works. Items and item versions stay disjoint in DMW;
  schema.org states no disjointness, so both being creative works is consistent. With this link,
  every subject of `dmwp:lifecycle` is a creative work, as `schema:creativeWorkStatus` expects.
- **Not equivalent.** Books and films.

### `dmwp:ItemVersion` ⊑ `schema:CreativeWork`

- **Standard.** As above.
- **Claim.** An item version is a fixed, authored work: a Workflow, step definition, prompt, tool,
  skill, set of bindings or artifact. Those made by a run, such as an annotation set, are datasets,
  and schema.org makes `schema:Dataset` a subclass of `schema:CreativeWork`. A version is an edition
  of its item's work, in the sense of `schema:workExample` above.
- **Entailment.** The 9 item versions are creative works. True.
- **Not equivalent.** Any book, and the items themselves.

### `dmwp:Tool` ⊑ `schema:SoftwareSourceCode`

- **Standard.** "Computer programming source code. Example: Full (compile ready) solutions, code
  snippet samples, scripts, templates."
- **Claim.** A tool is "one version of a reviewed script that a workflow system runs". DMW's tool runner has
  exactly two runtimes, a Python script (`.py`) and a JavaScript module (`.mjs`), so every tool is
  source code and never a binary.
- **Entailment.** 2 instances, one Python and one Node script. True.
- **Not equivalent.** Built-in tools are server code but no `dmwp:Tool`, and code samples on the web
  are no tools either.

### `dmwp:WorkspaceFile` ⊑ `schema:MediaObject` (qualified)

- **Standard.** "A media object, such as an image, video, audio, or text object embedded in a web
  page or a downloadable dataset i.e. DataDownload."
- **Claim.** A workspace file is "a file in a run's workspace on the host's PC, named by its path and
  digest". Its bytes are what a step reads or gives, which is schema.org's `schema:contentUrl`:
  "Actual bytes of the media object".
- **Qualification.** The definition's examples are web media, and a workspace file stays on the
  host's PC. The link follows RO-Crate, whose contexts (1.1, 1.2 and 1.3) map `File` to
  `http://schema.org/MediaObject` for every file in a crate, published or not. The class's
  `rdfs:comment` says so.
- **Entailment.** No instance in the examples.
- **Not equivalent.** An image on a web page.

### `dmwp:LifecycleState` ⊑ `schema:DefinedTerm` (qualified)

- **Standard.** "A word, name, acronym, phrase, etc. with a formal definition. Often used in the
  context of category or subject classification, glossaries or dictionaries, product or creative
  work types, etc. Use the name property for the term being defined, use termCode if the term has
  an alpha-numeric code allocated, use description to provide the definition of the term."
- **Claim.** Each value is a name with a formal definition (`obo:IAO_0000115`). schema.org treats
  lifecycle values as defined terms: `schema:creativeWorkStatus` has `schema:rangeIncludes
  schema:DefinedTerm`, and its own comment says "Example terms include Incomplete, Draft, Published,
  Obsolete."
- **Qualification.** `schema:DefinedTerm` asks for the name in `schema:name` and the definition in
  `schema:description`. The 5 values carry `rdfs:label` and `obo:IAO_0000115` only, so a schema.org
  consumer sees terms with no name and no definition.
- **Entailment.** The 5 values are defined terms. True.
- **Not equivalent.** The entries of a glossary.

### `dmwp:AttachmentState` ⊑ `schema:DefinedTerm` (qualified)

- **Standard.** As above.
- **Claim.** As for lifecycle states, for the 2 values.
- **Qualification.** The same missing `schema:name` and `schema:description`. Also, no schema.org
  property takes an attachment state, and DMW's search reads the state without writing it into
  the process graph, so the link entails nothing any data uses.
- **Entailment.** The 2 values are defined terms. True.
- **Not equivalent.** As above.

### `dmwp:CheckOutcome` ⊑ `schema:DefinedTerm` (qualified)

- **Standard.** As above.
- **Claim.** As for lifecycle states, for the 4 values.
- **Qualification.** The same missing `schema:name` and `schema:description`, and no schema.org
  property takes a check outcome; `dmwp:checkOutcome` is DMW's own.
- **Entailment.** No use in the examples; the 4 values are defined terms. True.
- **Not equivalent.** As above.

### `dmwp:CapabilityRequirement` ⊑ `schema:PropertyValue` (qualified)

- **Standard.** "A property-value pair, e.g. representing a feature of a product or place. Use the
  'name' property for the name of the property."
- **Claim.** A requirement pairs a capability key, in `schema:propertyID`, with a value, either in
  `schema:value` or as a lower bound in `schema:minValue`. schema.org lists `schema:PropertyValue`
  among the expected types of all three properties, and `schema:propertyID` allows "a
  site-specific, non-prefixed string", as the capability keys are.
- **Qualification.** A property-value pair asserts nothing by itself. The thing that has the
  feature is named with `schema:additionalProperty`: "A property-value pair representing an
  additional characteristic of the entity". A requirement says what a step needs of its LLM, not
  what the step has, so it is linked with `dmwp:requiresCapability` and never with
  `schema:additionalProperty`. The class's scope note says so.
- **Entailment.** 2 instances: one with value true, one with a minimum of 128,000 tokens. True.
- **Not equivalent.** A product's weight.

### `dmwp:lifecycle` ⊑ `schema:creativeWorkStatus`

- **Standard.** "The status of a creative work in terms of its stage in a lifecycle. Example terms
  include Incomplete, Draft, Published, Obsolete. Some organizations define a set of terms for the
  stages of their publication lifecycle."
- **Claim.** A lifecycle state is the status of an item across its versions. An item version is
  immutable, while the item's state changes from one content version to the next: in the examples,
  a deprecated tool still has its unchanged version. So the status belongs to the item, and the item
  is a creative work (above).
- **Entailment.** 9 uses, with the values active (7), draft (1) and deprecated (1). True.
- **Not equivalent.** The status "Published" of a web article.
- **Note.** schema.org also allows text values. DMW's values are terms, so the ontology declares
  `schema:creativeWorkStatus` an object property, as OWL 2 DL needs. Merged with schema.org data that
  gives a status as text, a graph leaves OWL 2 DL; it stays consistent under OWL 2 RL.

## Web Annotation

The standard, for both links. The vocabulary says only "The class for Web Annotations." The Data
Model, section 1, says: "An annotation is considered to be a set of connected resources, typically
including a body and target, and conveys that the body is related to the target." It adds that the
exact nature of the relationship "changes according to the intention of the annotation", and that
the body is most often about the target. Section 3.1 says: "There MUST be 1 or more target
relationships associated with an Annotation."

### `dmwp:Annotation` ⊑ `oa:Annotation` (qualified)

- **Claim.** A DMW annotation is "one annotation of a document span, with its label and evidence".
  The span is its target and the label its body. The label is about the span, as in the model's
  tagging motivation ("associate a tag with the Target") and identifying motivation ("associate the
  IRI that identifies a city with a mention of the city"). That a step only proposes it does not
  stop it being an annotation.
- **Qualification.** The ontology does not say which properties carry the span and the label in
  Web Annotation terms; it declares no `oa:hasBody`. A graph that types a node only as
  `dmwp:Annotation` holds an `oa:Annotation` with no target, which breaks the rule of section 3.1.
  Open-world OWL does not report this. An export must write the span as `oa:hasTarget` and the label
  as `oa:hasBody`.
- **Entailment.** No annotation is in the examples.
- **Not equivalent.** Memories, and any highlight on the web.

### `dmwp:Memory` ⊑ `oa:Annotation`

- **Claim.** A memory is "a note with one to five exact run passages it rests on". The note is the
  body. The run entries it rests on are its targets, and there is always at least one, as section
  3.1 requires. "Rests on" is a relation of the body to the target, which is all section 1 asks;
  "about" is only the most frequent case.
- **Earlier finding, resolved.** A draft of this proof found that memories recorded their passages
  only with `prov:wasDerivedFrom`, so a memory would be an annotation without a target. The ontology
  now states that "the run entries a memory rests on are its targets (oa:hasTarget)", and its usage
  example writes a memory with `oa:hasTarget` on a run entry. No export writes memories as RDF yet.
- **Entailment.** No memory is in the examples.
- **Not equivalent.** DMW annotations.

## DCAT

### `dmwp:hasVersion` ⊑ `dcat:hasVersion`

- **Standard.** "This resource has a more specific, versioned resource [PAV]." DCAT 3 makes the
  property equivalent to `pav:hasVersion`.
- **Claim.** As for `dmwp:hasVersion` ⊑ `pav:hasVersion`.
- **Entailment.** 9 uses. True.
- **Not equivalent.** A dataset and its versions.

### `dmwp:Release` ⊑ `dcat:Dataset`

- **Standard.** DCAT 3, section 6.6: "A collection of data, published or curated by a single agent,
  and available for access or download in one or more representations."
- **Claim.** A release is "one published version of a knowledge dataset, made from accepted
  results", made and published by one project's curators. DCAT 3 treats each version as a resource
  of its own: `dcat:hasVersion` means "This resource has a more specific, versioned resource". So one
  dataset per release is DCAT's own pattern.
- **Entailment.** No release is in the examples. A release would also be a `dcat:Resource`, which is
  true.
- **Not equivalent.** Any dataset in a data portal, and DMW's corpus versions, which are published
  but are no knowledge datasets.

## ADMS

### `dmwp:lifecycle` ⊑ `adms:status`

- **Standard.** "The status of the Asset in the context of a particular workflow process." Its range
  is `skos:Concept`. DCAT 3 uses it for the life-cycle status of a resource, and PKO links a
  procedure to its status with it.
- **Claim.** An item's lifecycle state is its status in DMW's review and release process, and every
  lifecycle state is a SKOS concept (above).
- **Entailment.** 9 uses. Each value is a `skos:Concept`, so the range holds. True.
- **Not equivalent.** The statuses of DCAT datasets and of PKO procedures.

## Bioschemas

### `dmwp:Parameter` ⊑ `bioschemas:FormalParameter` (qualified)

- **Standard.** FormalParameter 1.0-RELEASE: "A FormalParameter is an identified variable used to
  stand for the actual value(s) that are consumed/produced by a set of steps".
- **Claim.** A parameter is identified (by its IRI, and by its key within its parent) and stands for
  the values that the placements of its definition, tool or Workflow take or give. This is the same
  claim as for `p-plan:Variable` and `wfdesc:Parameter`.
- **Qualification.** The term has two IRIs. DMW uses `https://bioschemas.org/terms/FormalParameter`,
  as the RO-Crate 1.3 context does. RO-Crate 1.1 and 1.2 map it to
  `https://bioschemas.org/FormalParameter`. In RDF these are different terms, so DMW's parameters and
  those in crates made with RO-Crate 1.1 or 1.2 do not meet in a query. The class's `rdfs:comment`
  says so.
- **Entailment.** 21 instances. True.
- **Not equivalent.** The formal parameters of a Galaxy or CWL workflow in an RO-Crate.

## Dublin Core

DCMI's properties have no domain. `dcterms:identifier` has range `rdfs:Literal`, and the other
four are meant for non-literal values, so DMW's declarations as object and datatype properties
match them.

### `dmwp:reliesOn` ⊑ `dcterms:requires`

- **Standard.** "A related resource that is required by the described resource to support its
  function, delivery, or coherence."
- **Claim.** `dmwp:reliesOn` is the transitive closure of `dmwp:usesDirectly`, whose direct kinds
  are `dmwp:pins`, `dmwp:usesImplementation`, `dmwp:dependsOn` and `dmwp:bindsFiller`; the link
  must hold for each. A pin names "an exact item version it needs to run": using a definition,
  binding a definition, using a prompt, using agent instructions and using a tool name what a run
  executes, which is required to support its function. An input source fixed to a version
  (`dmwp:bindsVersion`) and a declared input's default (`dmwp:usesDefaultValue`) name what a run
  reads in an input's place. The step a maintained artifact is built with (`dmwp:builtWith`) is
  what its rebuild runs, and a fixed proposal target (`dmwp:proposesSuccessorOf`) is the version a
  run's proposal follows; both are required for the item to do its job. Using a skill and offering
  a talk step name versions a step offers and a given run may never use. They are covered by
  "function, delivery, or coherence": offering them is part of the step's function, and a Workflow
  whose pins do not resolve is incoherent. A built-in tool a step runs (`dmwp:usesBuiltInTool`) is
  required as a stored tool is. A floating input source (`dmwp:bindsItem`) needs the item it reads
  at the run's content version. A module that pins a library's content version (`dmwp:dependsOn`)
  needs it for its function: its bindings fill that library's roles, and its Workflows place that
  library's items at that version. What a resource needs through what it needs is still required
  for its function, so the closure is too; DCMI leaves transitivity open.
- **Entailment.** No asserted use. 20 uses are entailed, among them a Workflow's step
  definitions and, through them, their prompt and tool, and each becomes `dcterms:requires`. True.
- **Not equivalent.** A capability an agent step needs of its LLM route
  (`dmwp:requiresCapability`) is required too, but it is no resource DMW stores or pins.

### `dmwp:key` ⊑ `dcterms:identifier`

- **Standard.** "An unambiguous reference to the resource within a given context." The description
  adds that "Recommended practice is to identify the resource by means of a string conforming to an
  identification system", which is advice, not a condition.
- **Claim.** A key is "the name that identifies a workflow step, input, output, binding or role
  within its parent". The parent is the given context, and the key is unique there: the key is
  the last segment of the node's IRI under its parent, and DMW rejects a Workflow that uses one step
  key twice. The scope note says the parent is the context in which it identifies.
- **Entailment.** 28 uses under 20 parents, with no key repeated within a parent. Keys such as
  "scan" and "letters" recur across parents (5 times each) and are unambiguous within each. True.
- **Not equivalent.** A DOI or an ISBN.

### `dmwp:hasPart` ⊑ `dcterms:hasPart`

- **Standard.** "A related resource that is included either physically or logically in the
  described resource."
- **Claim.** Each direct part property below `dmwp:hasPart` names something its subject's
  description holds and that has no existence of its own outside it: a Workflow version's workflow
  steps, exports and outcome conditions, a step definition's wired inputs and input sources, an input's
  type alternatives, a workflow step's definition bindings and a work board's columns, each with an IRI
  under its whole's. A part of a part is included in the whole too, so `dmwp:hasPart` is
  transitive, which DCMI leaves open.
- **Entailment.** 42 uses, among them each Workflow version's type alternatives of its exports,
  through the exports, and each definition's input sources (`dmwp:binds`). True.
- **Not equivalent.** A book's chapters.

### `dmwp:isPartOf` ⊑ `dcterms:isPartOf`

- **Standard.** "A related resource in which the described resource is physically or logically
  included."
- **Claim.** The inverse of `dmwp:hasPart`, so as above. Its one direct property of its own is
  `dmwp:inModule`: a module is "the process items of one project, as a unit other projects may
  depend on", so every item is logically included in its module.
- **Entailment.** 42 uses, 9 of them from `dmwp:inModule`. True.
- **Not equivalent.** In the run example, a step run is part of its run, an agent turn part of its
  step run, and an extraction part of its project (3 uses), and none is a part of a process
  description.

### `dmwp:versionOf` ⊑ `dcterms:isVersionOf`

- **Standard.** "A related resource of which the described resource is a version, edition, or
  adaptation." The description adds: "Changes in version imply substantive changes in content rather
  than differences in format."
- **Claim.** An item version is a version of its item. Each new version comes from a merged change
  to the item's content. The format is fixed (canonical JSON with one digest per version), so two
  versions never differ in format alone. OSLC Configuration Management uses the same property for
  the same relation (quoted under `dmwp:Item` above).
- **Entailment.** 9 uses. True.
- **Not equivalent.** An edition of a book.

## OSLC

### `dmwp:ItemVersion` ⊑ `oslc_config:VersionResource`

- **Standard.** "This type is used as a marker for any version resource." The Versioned Resources
  specification relates a version resource to its concept resource with `dcterms:isVersionOf`.
- **Claim.** An item version is "one unchangeable version of an item", related to its item with
  `dmwp:versionOf` ⊑ `dcterms:isVersionOf`. The class is a marker without axioms, so the link
  states that and no part of OSLC's configuration protocol.
- **Entailment.** 9 item versions become version resources. True.
- **Not equivalent.** The versions of any other tool's resources. Until 10 Dec 2026 this was a
  close match.

## Disjointness

Each pair is disjoint because the two definitions name kinds that exclude each other, not only
because no example has both. The closure has no instance of `owl:Nothing`, and no example node is
an instance of both sides of any pair.

### Definitions are not placements

- `dmwp:ItemVersion` ⊥ `p-plan:Step`

A version is a reusable, unchangeable description; a P-Plan step is a position in one plan. If a
step definition were a step, one definition placed in two Workflows would be one step shared by two
plans, which P-Plan does not mean. Any property with domain `p-plan:Step` on an item version makes
the graph inconsistent, so a definition modelled as a placement is caught. In the examples: 4 steps,
9 versions, none both.

### An item is not one of its versions

- `dmwp:Item` ⊥ `dmwp:ItemVersion`

An item is the identity across versions; a version is one fixed state. Each item is also the class
of its versions (OWL 2 punning): the item's IRI as an individual is an item, and the individuals of
the class it names are versions. In the examples: 9 items, 9 versions, none both.

### The four kinds of step definition

- `dmwp:AgentStepDefinition` ⊥ `dmwp:HumanStepDefinition`
- `dmwp:AgentStepDefinition` ⊥ `dmwp:TalkStepDefinition`
- `dmwp:AgentStepDefinition` ⊥ `dmwp:ToolStepDefinition`
- `dmwp:HumanStepDefinition` ⊥ `dmwp:TalkStepDefinition`
- `dmwp:HumanStepDefinition` ⊥ `dmwp:ToolStepDefinition`
- `dmwp:TalkStepDefinition` ⊥ `dmwp:ToolStepDefinition`

The kinds differ in who carries out the step. An agent step is carried out by an AI agent under its
own pinned prompt. A person step is carried out by a person who answers with a declared kind of
response. A talk step sends a review's changes and a person's request to the agent of an earlier,
reviewed agent step, in that step's own session, and is never placed in a Workflow. A tool step runs
a tool with its inputs. A step that mixes them is a Workflow of several steps, which is how DMW
models it.

### The kinds of item version

- `dmwp:AnnotationSet` ⊥ `dmwp:WorkBoard`
- `dmwp:Bindings` ⊥ `dmwp:CompetencyQuestion`
- `dmwp:Bindings` ⊥ `dmwp:CuratedFile`
- `dmwp:Bindings` ⊥ `dmwp:DerivationRule`
- `dmwp:Bindings` ⊥ `dmwp:FewShotExample`
- `dmwp:Bindings` ⊥ `dmwp:LabelList`
- `dmwp:Bindings` ⊥ `dmwp:OntologyModule`
- `dmwp:Bindings` ⊥ `dmwp:Prompt`
- `dmwp:Bindings` ⊥ `dmwp:ShapesGraph`
- `dmwp:Bindings` ⊥ `dmwp:Skill`
- `dmwp:Bindings` ⊥ `dmwp:StepDefinition`
- `dmwp:Bindings` ⊥ `dmwp:Tool`
- `dmwp:Bindings` ⊥ `dmwp:Workflow`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:CuratedFile`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:DerivationRule`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:FewShotExample`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:LabelList`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:OntologyModule`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:Prompt`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:ShapesGraph`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:Skill`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:StepDefinition`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:Tool`
- `dmwp:CompetencyQuestion` ⊥ `dmwp:Workflow`
- `dmwp:CuratedFile` ⊥ `dmwp:DerivationRule`
- `dmwp:CuratedFile` ⊥ `dmwp:FewShotExample`
- `dmwp:CuratedFile` ⊥ `dmwp:LabelList`
- `dmwp:CuratedFile` ⊥ `dmwp:OntologyModule`
- `dmwp:CuratedFile` ⊥ `dmwp:Prompt`
- `dmwp:CuratedFile` ⊥ `dmwp:ShapesGraph`
- `dmwp:CuratedFile` ⊥ `dmwp:Skill`
- `dmwp:CuratedFile` ⊥ `dmwp:StepDefinition`
- `dmwp:CuratedFile` ⊥ `dmwp:Tool`
- `dmwp:CuratedFile` ⊥ `dmwp:Workflow`
- `dmwp:DerivationRule` ⊥ `dmwp:FewShotExample`
- `dmwp:DerivationRule` ⊥ `dmwp:LabelList`
- `dmwp:DerivationRule` ⊥ `dmwp:OntologyModule`
- `dmwp:DerivationRule` ⊥ `dmwp:Prompt`
- `dmwp:DerivationRule` ⊥ `dmwp:ShapesGraph`
- `dmwp:DerivationRule` ⊥ `dmwp:Skill`
- `dmwp:DerivationRule` ⊥ `dmwp:StepDefinition`
- `dmwp:DerivationRule` ⊥ `dmwp:Tool`
- `dmwp:DerivationRule` ⊥ `dmwp:Workflow`
- `dmwp:FewShotExample` ⊥ `dmwp:LabelList`
- `dmwp:FewShotExample` ⊥ `dmwp:OntologyModule`
- `dmwp:FewShotExample` ⊥ `dmwp:Prompt`
- `dmwp:FewShotExample` ⊥ `dmwp:ShapesGraph`
- `dmwp:FewShotExample` ⊥ `dmwp:Skill`
- `dmwp:FewShotExample` ⊥ `dmwp:StepDefinition`
- `dmwp:FewShotExample` ⊥ `dmwp:Tool`
- `dmwp:FewShotExample` ⊥ `dmwp:Workflow`
- `dmwp:LabelList` ⊥ `dmwp:OntologyModule`
- `dmwp:LabelList` ⊥ `dmwp:Prompt`
- `dmwp:LabelList` ⊥ `dmwp:ShapesGraph`
- `dmwp:LabelList` ⊥ `dmwp:Skill`
- `dmwp:LabelList` ⊥ `dmwp:StepDefinition`
- `dmwp:LabelList` ⊥ `dmwp:Tool`
- `dmwp:LabelList` ⊥ `dmwp:Workflow`
- `dmwp:OntologyModule` ⊥ `dmwp:Prompt`
- `dmwp:OntologyModule` ⊥ `dmwp:ShapesGraph`
- `dmwp:OntologyModule` ⊥ `dmwp:Skill`
- `dmwp:OntologyModule` ⊥ `dmwp:StepDefinition`
- `dmwp:OntologyModule` ⊥ `dmwp:Tool`
- `dmwp:OntologyModule` ⊥ `dmwp:Workflow`
- `dmwp:Prompt` ⊥ `dmwp:ShapesGraph`
- `dmwp:Prompt` ⊥ `dmwp:Skill`
- `dmwp:Prompt` ⊥ `dmwp:StepDefinition`
- `dmwp:Prompt` ⊥ `dmwp:Tool`
- `dmwp:Prompt` ⊥ `dmwp:Workflow`
- `dmwp:ShapesGraph` ⊥ `dmwp:Skill`
- `dmwp:ShapesGraph` ⊥ `dmwp:StepDefinition`
- `dmwp:ShapesGraph` ⊥ `dmwp:Tool`
- `dmwp:ShapesGraph` ⊥ `dmwp:Workflow`
- `dmwp:Skill` ⊥ `dmwp:StepDefinition`
- `dmwp:Skill` ⊥ `dmwp:Tool`
- `dmwp:Skill` ⊥ `dmwp:Workflow`
- `dmwp:StepDefinition` ⊥ `dmwp:Tool`
- `dmwp:StepDefinition` ⊥ `dmwp:Workflow`
- `dmwp:Tool` ⊥ `dmwp:Workflow`

A version is a version of one item, and an item is of one kind: a Workflow, a step definition, a
prompt, a tool and so on. DMW writes one kind for each version, from its item's stored kind, and an
item that is a more specific kind of another is of the same kind (ADR-0038 D2). DMW stores four
kinds as artifacts, told apart by the artifact's schema, of which each artifact has one: a curated
file, and bindings, annotation sets and work boards, which have a format of their own and so are
kinds of their own, no curated files (audit Q03, 10 Dec 2026). Only kinds of the same module are
stated disjoint, because the core never names a platform term: `dmwp:CapabilityOverrides` and the
platform's kinds stored as artifacts, `dmwp:AnnotationSet` and `dmwp:WorkBoard`, have no axiom with a
core kind. The axioms make a pin of the wrong kind a contradiction: a step whose prompt names a tool version makes that version both a
`dmwp:Prompt`, by the range of `dmwp:usesPrompt`, and a `dmwp:Tool`, and the consistency check reports
it. The closure of the seed, the library and the fictional test versions has no such clash.

### The two kinds of LLM route

- `dmwp:AgentRoute` ⊥ `dmwp:ApiKeyRoute`

A route runs either through an agent the person is logged into on a PC, or through a provider's API
with a key and one named LLM, never both.

### Documents and segments

- `dmwp:Document` ⊥ `dmwp:Segment`

A segment is a part of a document, never a document of its own; splitting a document gives
segments, not documents.

### The three kinds of review decision

- `dmwp:Acceptance` ⊥ `dmwp:Approval`
- `dmwp:Acceptance` ⊥ `dmwp:Merge`
- `dmwp:Approval` ⊥ `dmwp:Merge`

Approving a change set's head, merging that head into a new content version, and accepting a
knowledge-data result are three distinct curator acts recorded as separate activities.

### The three kinds of outcome condition

- `dmwp:ChangeSetMergedCondition` ⊥ `dmwp:CheckPassesCondition`
- `dmwp:ChangeSetMergedCondition` ⊥ `dmwp:ChoiceMadeCondition`
- `dmwp:CheckPassesCondition` ⊥ `dmwp:ChoiceMadeCondition`

A merged change set, a passing check and a made choice are different facts that a condition reads.
A Workflow that needs two of them states two conditions.

## Close matches

`skos:closeMatch` is SKOS's own object property, and only a lifecycle value has one, to a PKO
`pko:ProcedureStatus` value. A term that is only close to another vocabulary's term names it
with `rdfs:seeAlso` and an `rdfs:comment` or `skos:scopeNote` that says how the two differ; the
first six rows are those, the last four the close matches. Each says why the terms are close, and
why the link is not exact.

Two earlier close matches (`dmwp:Accepted` to `pko:Accepted`, and `dmwp:Proposed` to `pko:Pending`)
were removed on 10 Dec 2026: in PKO 2.0.0 (`pko.ttl`), both PKO individuals are instances of
`pko:EvaluationRequestStatus` ("the Status of an Evaluation Request, e.g., the evaluation of a
request to modify a procedure is pending"), whereas DMW's two values are `dmwp:AttachmentState`s
for data attached to a document, not statuses of a procedure-modification request.

| DMW term | Close match | Why close | Why not exact |
|---|---|---|---|
| `dmwp:AbstractStep` | `cwl:Operation` | CWL: "This record describes an abstract operation. It is a potential step of a workflow that has not yet been bound to a concrete implementation." A DMW abstract step is "a workflow step with no definition of its own", which a nesting Workflow binds to an exact version. | A CWL operation is a process, a sibling of command-line tools and workflows; an abstract step is a placement in one Workflow. CWL types an operation by its input and output signature, DMW by the classes of definition that may fill the step. |
| `dmwp:ChangeSet` | `oslc_config:ChangeSet` | OSLC: "A change set configuration represents a set of changes (including additions and removals) to some other configuration." A DMW change set is "proposed changes to items at an exact head". | An OSLC change set is itself a configuration. A DMW change set is a proposal its curators review before it merges, and it is not a configuration. |
| `dmwp:ContentVersion` | `oslc_config:Baseline` | OSLC: "An immutable configuration with immutable selections of immutable resources, with immutable contributions that are themselves baselines." A content version is "the exact version of each of its items at that point". | OSLC builds a baseline from a stream and from contributions that are baselines. DMW has neither: a library a project pins is a `dmwp:dependsOn` link, not a contribution. |
| `dmwp:Module` | `oslc_config:Component` | OSLC: "A unit of organization consisting of a set of versioned resources. Components are the units of configurability, and form reusable assets or building blocks." A module is "the process items of one project, as a unit other projects may depend on". | A module holds process items only and is one project or library. An OSLC component may hold any versioned resources. |
| `dmwp:ToolImplementation` | `wfdesc:ProcessImplementation` | wfdesc 1.0.0-SNAPSHOT: "The implementation that is invoked when running the wfdesc:Process, like a wf4ever:Script or wf4ever:WebService." A tool implementation is "code that a tool step runs or an agent calls as a tool". | The class exists only in an unreleased snapshot; the published wfdesc (0.1.1) does not define it. An agent may call a tool it is offered or not, so a tool is not always what runs when a process runs. |
| `dmwp:hasStep` | `pko:hasStep` | Both are declared `owl:inverseOf p-plan:isStepOfPlan`, so in any merged graph with PKO 2.0.0 they have the same extension. | `pko:hasStep` declares the union domain `p-plan:MultiStep` ⊔ `pko:Procedure`, which leaves OWL 2 RL and narrows external P-Plan plans; `dmwp:hasStep` keeps no domain and no range. |
| `dmwp:ReviewDecision` | `pko:ChangeOfStatus` | Two of its three subclasses (`dmwp:Merge`, `dmwp:Acceptance`) are status transitions and subclass `pko:ChangeOfStatus`. | `dmwp:Approval` records a curator's confirmation without changing status on its own, so the parent class is not a subclass of `pko:ChangeOfStatus`. |
| `dmwp:ReviewDecision` | `pko:wasConfirmedBy` | Both express curator confirmation in procedural governance. | `pko:wasConfirmedBy` is an object property from an activity to a confirming agent; DMW models review decisions as PROV activities so each carries its time, head and covered versions. |
| `dmwp:Approval` | `pko:wasConfirmedBy` | Both record that an agent confirmed procedural work. | `pko:wasConfirmedBy` is a property on the confirmed activity; `dmwp:Approval` is a PROV activity of its own with `prov:endedAtTime`, `prov:used` (head) and `dmwp:coversVersion` (covered item versions). |
| `dmwp:Draft` | `pko:Draft` | Both are a procedure's or item's status before general use. PKO's class: "This class represents the Status of the Procedure (e.g.,draft, validated)." | PKO gives its values no definitions, so equality cannot be shown. DMW's draft is defined more narrowly: merged, hidden from pickers, and pinned only by other drafts. PKO's values are statuses of procedures, DMW's of items of any kind. |
| `dmwp:Active` | `pko:Approved` | Both are the sole released-for-use status in their lifecycle list (PKO's `ProcedureStatus` has `Draft`, `Validation`, `Approval`, `Approved`, `Deprecated`, `Archived`). | PKO names the approval gate rather than active usability; DMW's `dmwp:Active` means the item is released and new work may pin it, while approval itself is recorded as a provenance activity. |
| `dmwp:Deprecated` | `pko:Deprecated` | Both mean the procedure or item should no longer be used for new work. | As for draft. DMW's deprecated item still runs and names a reason and a replacement or none. |
| `dmwp:Retired` | `pko:Archived` | Both mean the procedure or item is out of use but kept. | As for draft. DMW's retired item lets running work finish. |

## Keeping this document complete

A script lists every alignment axiom (`rdfs:subClassOf` or `rdfs:subPropertyOf` from a DMW term to
a non-DMW term), every `owl:disjointWith` pair, every `skos:closeMatch` and every `rdfs:seeAlso`
of a class in the ontology file. It
then reads this document by three stable patterns and fails on any axiom without an entry, or any
entry without an axiom:

- an alignment is a level-3 heading of the form ``### `dmwp:X` ⊑ `prefix:Y` ``, with an optional
  "(qualified)" after it;
- a disjointness pair is a list item of the form ``- `A` ⊥ `B` `` under
  [Disjointness](#disjointness), with the two terms in alphabetical order;
- a close match or a close class is a table row that starts with ``| `dmwp:X` | `prefix:Y` | ``.

A change to the ontology's alignments therefore needs a change to this document in the same commit.
