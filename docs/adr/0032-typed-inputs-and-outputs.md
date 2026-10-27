# ADR-0032: Steps and Workflows declare typed inputs and outputs in the process vocabulary

- Status: Proposed, to be revised (Johannes, 2026-10-27, morning): the fixed set of kinds is too
  strict. Data types are open and defined in DMW's own ontology and vocabulary; anything a step
  produces or takes can be a type, with single or multiple cardinality; Workflows and steps are
  items, so data types too
  ([his words](../sources/johannes-intent-2026-10-26.md#accepting-the-adrs-the-safety-questions-memories-and-libgit2-27-oct-morning)).
  Revised the same morning for his review: D1 and D6 are rewritten; D2 to D5 and D7 keep their
  decisions with the new type references. The first draft's D1 to D3 and D7 were built
  provisionally overnight (P4); this revision is built provisionally on top of them, awaiting
  acceptance. W-7's option B is accepted (see Consequences).
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-WF-5, FR-WF-6, FR-THREAD-5 ([requirements](../requirements.md)).
- Decisions: [F28](../decisions-frontend.md#f28--starting-a-workflow-inputs-decide-what-can-start-and-the-form-follows-them)
  (the core), and F21 (pinned tool arguments), F31 (generated inputs), F32 (a model as an input),
  F33 (swap a step for one with the same input and output), F36, F37 (matching Workflows),
  F40 (port types).
- Amends: [workflows.md](../components/workflows.md) W-4, W-6 and W-7; [processes.md](../components/processes.md)
  P-2 and P-18; [process-governance.md](../components/process-governance.md) PG-1 and PG-3, under
  [ADR-0021](0021-the-process-library-is-a-governed-data-model.md). Builds on
  [ADR-0029](0029-the-process-data-model-is-its-own-project.md) V-c (core in code, extension
  modules as reviewed data).

## Context

Johannes, 27 Oct: "we are failing to actually capture the use of the vocabulary we have and the
states and definitions of what inputs and outputs are … Each step of a workflow would in my
opinion have input and outputs clarified, what is required, what might be default if not set, and
what is the datatypes for an output"
([his words](../sources/johannes-intent-2026-10-27-frontend.md#edits-as-threads-the-split-bar-documents-the-beside-pane-segments-starting-a-workflow-f19-f22-f24-to-f28)).

On the first draft, which had one closed set of data kinds in code, he answered: "Fixed set of
kinds is a bit strict … anything that is a product can be a type or anything that can be an input
can be a type and types can be singles or multiples of cardinality, i would like this encoded in
the DMWs own ontology and vocabulary. Workflows or steps are also types of items they are data
too and be defined in the ontology … We need to be consequent on that."

What exists:

- An input slot is `{accepts: [ValueKind], required}`, and a tool declares the value kinds of
  its inputs and outputs (W-4, W-6, P-2). These short names (`text`, `annotations` …) are stored
  in tool and step files.
- Each value kind has a representation in code: a validator, an output destination, or a Thread
  binding that selectors read (W-5). Tool parameters have scalar types (P-2).
- P-18 already lets a Workflow or step claim project classes (`types`) that extend `dmwp:Workflow`
  or `dmwp:Step`, checked by a subclass walk over the project's ontology modules.
- ADR-0029 V-c: the core vocabulary stays in code; projects and libraries extend it with reviewed
  ontology modules that only add.
- The vocabulary already has `p-plan:Variable`, `wfdesc:Input`/`Output`, and PG-1 aligns
  Workflow inputs and outputs with schema.org `FormalParameter`.
- Four places decide "does this fit" by their own rule: the Workflow wiring check, the tool step
  check, the tool turn's output check and the start dialog's `fills` (overlap, subset,
  membership, membership with qualifiers).

## Options

1. **A · Open classes over a closed set of representations (recommended).** A data type is a
   class in the vocabulary. The runtime knows a small set of base types, each a way to hold,
   check and route a value. Every other type subclasses one of them. Projects add meaning by
   subclassing; they never add a representation. This is how CWL (`File` plus a `format` IRI
   checked by subclass reasoning) and Galaxy (a datatype hierarchy) work.
2. **B · Each type carries its own value shape** (SHACL or JSON Schema), and the runtime checks
   values generically. Fully open, but "fits" becomes shape subsumption, which no engine answers
   simply. It needs a SHACL engine at run time and exposes RDF mechanics to every caller.
3. **C · The closed set plus P-18 refinement** (the first draft). Johannes rejected it.
4. **D · A class per cardinality** (`DocumentSet`). It doubles every class, projects' included,
   and still needs "many of X". Rejected.

## Decision

Option A.

- **D1 · Data types are open classes of the process vocabulary.**
  - A data type is a class whose `rdfs:subClassOf` chain reaches `dmwp:Data`. The classes come
    from the core vocabulary (`dmw-process.ttl`) and from every ontology module in the pinned
    closure: the project's own and its pinned libraries' (PG-5, ADR-0029 V-c). A class that does
    not reach `dmwp:Data`, such as a domain class `ex:Company`, is not a data type.
  - **Base types** are the core classes whose values the runtime can hold. Each data type has
    exactly one most specific base. Projects and libraries define new types by subclassing, in
    reviewed ontology modules like any other item; a new base is a code change, made with its
    core class by the module that owns its destination.
  - The bases, from what the runtime already holds: `Text` (with `Choice`), `Number` (with
    `Integer`), `Boolean`, `Annotation`, `ExtractionResult`, `TextUnit`, `RankedReference`
    (search results), `TermCard`, `CheckReport`, `DerivedData`, `WorkspaceFile`, `CorpusImport`
    (imports), `SourceVersion`, `ChangeSet`, `ItemVersion`, `ReleaseRequest`, `Release` and
    `HtmlPage` (the release Workflow and the regest viewer, ADR-0026 slice 3b, F11), and the
    Thread bindings `CorpusEntry` (with `Document` and `Segment`), `Corpus` and `ModelRoute`.
    `Memory` (ADR-0031 D5) is reserved until the steps that propose it are built.
  - **Workflows and steps are data.** `dmwp:ItemVersion` is a `dmwp:Data`, and each item kind
    (Workflow, step, prompt …) is a subclass of it. P-18's `types` are subclasses of those. So an
    input of type `ex:ReviewWorkflow` takes a Workflow version whose `types` reach
    `ex:ReviewWorkflow`.
  - A segment type stays a facet of a `Segment` input, because segment types are corpus
    configuration, not classes. DMW adds no corpus-specific types.
- **D2 · Every step version declares its inputs and outputs** (unchanged in substance). An input
  is `{name, accepts, required, default?, label, description}`, an output `{name, produces}`.
  `accepts` and `produces` are one or more **type references**: `{type, many?, segment_type?,
  holds?}`, where `type` is a class IRI, `many` the cardinality, and `holds` names the item
  classes a change set may hold. Several references are alternatives. Old versions get
  declarations derived on read; their bytes and versions don't change.
- **D3 · Every Workflow version declares its exposed inputs and their destinations** (unchanged),
  with the same type references.
- **D4 · Defaults name their source** (unchanged): the step's default, the Workflow's, the
  project's saved preset (later), then this run's value.
- **D5 · Tools handed to an agent can carry pinned arguments** (unchanged).
- **D6 · In the vocabulary,** a port is a `dmwp:Port` (`p-plan:Variable`, `schema:FormalParameter`)
  with `wfdesc:Input` or `wfdesc:Output`. It names each accepted or produced class with
  `dmwp:dataType`, its cardinality with `schema:multipleValues`, requiredness with `dmwp:required`
  (a subproperty of `schema:valueRequired`), its default with `dmwp:defaultValue`, and
  `dmwp:holds` and `dmwp:segmentType` where they apply. Cardinality belongs to the use of a type,
  not to the class; `schema:multipleValues` is the term of PG-1's alignment and exports one to one
  to CWL arrays and Galaxy's `multiple`. The first draft's `dmwp:dataKind` goes. PG-3's shapes
  check wiring with the fit rule of D7.
- **D7 · One owner answers "what fits"** (unchanged owner, new rule). Module B's
  `declarations/fitting.py` holds the rule, over the type hierarchy of the pinned closure:
  - A value fills an input when one of its classes is a subclass of an accepted type, and the
    cardinality and facets fit. One value fills a "many" input as a list of one; many values
    never fill a single input (ADR-0032-Q1).
  - An output can feed an input only if each type it may produce fills the input.
  - An output gives a wanted type directly, or through a change set that may hold it (a
    proposal, which the picker says).
  - A value is checked by its base's representation; an item value by its classes.
  `compatible_processes` and `prepare` keep their contracts and read the hierarchy once per
  pinned closure.

## Consequences

- One type system serves steps, Workflows, items, memories, search results, releases and
  imports: each is a class under `dmwp:Data`, and one rule decides what fits (F28, F31, F33, F36,
  F37, F40, SB-14).
- A project can type an input "an annual report" (`ex:AnnualReport ⊑ dmwp:Document`) or "a review
  Workflow" without a code change. Until documents carry classes, a document input of a project
  subtype is filled by nothing, and the reason says so (ADR-0032-Q4).
- The stored short names in tool and step files stay as they are; code maps each to its type
  reference (`annotations` → `Annotation`, many). A later format version may let tools name
  project types directly.
- P-18 is amended: `types` may name classes from the pinned closure, not only the project's own
  model (ADR-0032-Q2).
- The three other fit checks (Workflow wiring, tool steps, tool turns) and the web app's port
  check move onto D7's rule in a follow-up; until then they keep their own rules, which agree for
  every stored short name.
- Cost: core vocabulary terms, a type hierarchy read per pinned closure, a format change of the
  declarations (no stored file uses the first draft's format), and the API and web types.
- **Built provisionally, awaiting acceptance:** the vocabulary classes, the type hierarchy and
  fit rule, the declaration format and the mapping of the stored short names. The D6 shapes, the
  `graph: process` header for ontology modules (ADR-0029), and type references in the tool and
  slot formats follow after acceptance. Two known gaps follow with them: a port writes its
  cardinality once, so a port whose alternatives differ in cardinality or facets needs one node
  per alternative; and an item input of a project subtype is filled by a version at hand, not
  yet by a version reference typed into a form, which needs the service to read the version's
  classes.
- **Built provisionally, awaiting acceptance (Johannes, 27 Oct, point 8):** D4's order
  extended by wiring. A default fills a wired input whose step gave nothing. An input a step
  that has not run will fill reads "Filled by ‹step› when it runs", and the step waits for
  it. What that step lacks is asked at the waiting step, through the chain. Tool parameters
  take run values ([workflows.md](../components/workflows.md#w-7--a-workflow-is-a-sequence-now-with-room-for-graphs)).
- **Accepted (Johannes, 27 Oct, after lunch; not awaiting acceptance):** W-7's rule that
  every required slot is bound is amended, option B. A required slot nothing binds is valid
  when the Workflow declares it as given by a person; undeclared holes are refused. DMW asks
  for it where it is needed: at its step, which does not start by itself until then, or
  recursively at a step waiting for it ([workflows.md](../components/workflows.md#w-7--a-workflow-is-a-sequence-now-with-room-for-graphs);
  [his words](../sources/johannes-intent-2026-10-27-frontend.md)).
  The rest of this ADR keeps its own status.

## Questions for Johannes

- **ADR-0032-Q1 · Cardinality.** May one value fill a "many" input as a list of one (as in
  Galaxy), while many values never fill a single input, so "for each" stays a batch's job?
  *Recommended: yes.*
- **ADR-0032-Q2 · Library types.** May an item claim a type defined in a pinned library,
  including the DMW library's own namespace, with only the core `dmwp:` terms forbidden? P-18
  forbids every DMW namespace today. *Recommended: yes; otherwise a library step can't take the
  review Workflow a project provides.*
- **ADR-0032-Q3 · A Workflow as input.** In the MVP, a Workflow or step given as an input is
  data: the step reads its content, like any item. Running it is a later step-kind decision.
  *Recommended: data now.*
- **ADR-0032-Q4 · Subtypes of documents and segments.** May a step declare a project subtype of
  `Document` or `Segment` before documents carry classes, with "no document carries this type
  yet" as the reason? *Recommended: yes.*

## Synthesis

Designed with the architect skill: two independent candidates (Opus and Astra) both chose option
A. The base is Opus's (type references with facets, one type model per pinned closure, the
mapping of stored short names, `schema:multipleValues`). From Astra: several alternatives on an
output and the rule that each must fit, `Choice ⊑ Text` and `Integer ⊑ Number`, scalars as DMW
classes rather than XSD datatypes, and no `schema:additionalType` alignment for alternatives.
Rejected: Astra's separate stored-format layer for declarations (no stored file uses the first
draft's format) and the `graph: process` header as a prerequisite (classes that don't reach
`dmwp:Data` are ignored, so domain modules can't leak types).
