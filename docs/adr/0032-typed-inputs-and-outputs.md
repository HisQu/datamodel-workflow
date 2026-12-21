# ADR-0032: Steps and Workflows declare typed inputs and outputs in the process ontology

- Status: Accepted by Johannes, 2026-10-27, evening ("Yes :)"), with the card's wording "Shown
  as Document; only Annual report fits" (D8); [his words](../sources/johannes-intent-2026-10-26.md#answers-to-the-open-decisions-list-27-oct-evening).
  Before that, Johannes answered Q1, Q2 and Q4 with yes on 27 Oct, afternoon ([his words](../sources/johannes-intent-2026-10-26.md#adr-0032s-four-questions-transactions-github-the-connector-avatars-27-oct-afternoon)), agreed to Q3 and approved the type-tooling
  plan on 27 Oct, late afternoon ([his words](../sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon)). This revision writes those answers in,
  takes the type-tooling research's R1 to R9 as the design (D8, D9 and the R map below), and
  decides item subtypes with option B (D10), a Workflow or a Thread as an input (D11) and
  editing a Workflow in a Thread (D12). History: the first draft's closed set of kinds was
  rejected on 27 Oct, morning ([his words](../sources/johannes-intent-2026-10-26.md#accepting-the-adrs-the-safety-questions-memories-and-libgit2-27-oct-morning));
  the morning revision (D1, D6) and its build (P4, types-ontology) stand. W-7's option B is
  accepted on its own (see Consequences).
- Amended by [ADR-0043](0043-abstract-steps-bound-by-the-nesting-workflow.md) (D7's wiring check: one typed fit rule),
  and by [Amendment 3](#amendment-3-21-dec-module-b-owns-d8s-choice) (D8's choice moves to module B; awaiting his acceptance).
- Date: 2026-10-27
- Decider: Johannes
- Requirements: FR-WF-1, FR-WF-2, FR-WF-5, FR-WF-6, FR-THREAD-5 ([requirements](../requirements.md)).
- Decisions: [F28](../decisions-frontend.md#f28--starting-a-workflow-inputs-decide-what-can-start-and-the-form-follows-them)
  (the core), and F21 (pinned tool arguments), F31 (generated inputs), F32 (a model as an input),
  F33 (swap a step for one with the same input and output), F36, F37 (matching Workflows),
  F40 (port types), F61 (an input card's type).
- Research: types-tooling report, `.local/ux-review/types-tooling/report.md` (R1 to R9, 27 Oct,
  Sol): open types, parent views and model-aware skills in nine comparable tools.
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

On the four questions (27 Oct, afternoon): Q1 "yes, and we shoudl follow industry standard here
where possible and make design fleixble, modular for the components in use"; Q2 "yes, annual
report in my view is a type of document, so some sort of subclass of that, we can use the
underlying ontology to have those classes be the guidance, so if no specific view for some input
exists we can still wire the above class input for that when necessary until the respective
element gets designed. But we must make sure that DMW expanding skills know of the underlying
datamodel and also can design all the necessary tooling to integrate into the DMW"; Q4 "yes ofc,
the ontology is used exactly for this". On Q3 he first asked to discuss: "A workflow run is a
thread that's also something that can be taken as data but we must make sure that provenance is
clean and we don't allow mutating existing stuff". Then, late afternoon: "Ok agree we have edits
for workflows being an exception? I am unsure here how would actually a workflow be an item
thats edited in a thread, does that make sense? Should we model that? It would be the only
exception kind of" ([his words](../sources/johannes-intent-2026-10-26.md#his-answers-to-the-eight-decisions-27-oct-late-afternoon)).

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

- **D1 · Data types are open classes of the process ontology** (plain values are XML Schema
  datatypes since the [revision of 28 Oct](#revision-28-oct-data-types-and-values-v2-v15)).
  - A data type is a class whose `rdfs:subClassOf` chain reaches `dmwp:Data`. The classes come
    from the core ontology (`dmw-process.ttl`) and from every ontology module in the pinned
    closure: the project's own and its pinned libraries' (PG-5, ADR-0029 V-c). A class that does
    not reach `dmwp:Data`, such as a domain class `ex:Company`, is not a data type.
  - **Base types** are the core classes whose values the runtime can hold. Each data type has
    exactly one most specific base. Projects and libraries define new types by subclassing, in
    reviewed ontology modules like any other item; a new base is a code change, made with its
    core class by the module that owns its destination.
  - The bases, from what the runtime already holds (replaced by the revision's list):
    `Text` (with `Choice`), `Number` (with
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
- **D6 · In the process ontology,** an input or output is a `dmwp:Parameter` (under
  `p-plan:Variable`, `bioschemas:FormalParameter` and `wfdesc:Parameter`). A
  step definition, tool or Workflow version links it with `wfdesc:hasInput` or
  `wfdesc:hasOutput`; a step definition's slots use `dmwp:hasSlot` and a Workflow's exports
  `dmwp:exports`, subproperties of those. It names each accepted or produced type with
  `dmwp:valueType`, its cardinality with `schema:multipleValues`, requiredness with
  `schema:valueRequired`, its default with `schema:defaultValue` (an `rdf:JSON` literal), and
  `dmwp:holds` and `dmwp:segmentType` where they apply. Cardinality belongs to the use of a type,
  not to the class; `schema:multipleValues` is the term of PG-1's alignment and exports one to one
  to CWL arrays and Galaxy's `multiple`. The first draft's `dmwp:dataKind` goes. PG-3's shapes
  check wiring with the fit rule of D7. The names are those of the first release, 1.0.0
  (28 Oct): the earlier `dmwp:Port`, `dmwp:dataType`, `dmwp:required` and `dmwp:defaultValue`
  were renamed with no alias kept (V1, VR-5, V15, V21; see the revision below).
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

- **D8 · A type without a view of its own is shown with its nearest ancestor's (R2).** Johannes's
  Q2: "if no specific view for some input exists we can still wire the above class input".
  - The order is: the type's own view, else the most specific ancestor with a view, else its
    base's view. Module B gives each input's types with their lineage from the same pinned
    closure the input is fitted in (`TypeModel.lineage`: each class with every class it
    extends). The web app owns the views and the choice (`features/workflows/presentation/`);
    it walks no subclass chain of its own.
    *Amended by [Amendment 3](#amendment-3-21-dec-module-b-owns-d8s-choice) (awaiting his
    acceptance): module B owns the choice and the registry (`datatypes/presentations.py`) and
    serves each input's presentation; the web app owns the views and renders the one it is
    named.*
  - Views are registered by the class they were built for and by what they do: enter a value
    (`edit`), choose one (`pick`), show what fills an input (`inspect`).
  - Several nearest ancestors with a view, none extending another (multiple inheritance), take
    an explicit preference for the type, else the base's view; never the registry's order.
  - A view never widens an input. A plain `Document` does not fill an `ex:AnnualReport` input
    because the Document view can show one; what fits stays D7's. The card says so: "Shown as
    Document; only Annual report fits". A picker offers the item kinds module B says may fill
    the input.
  - An editor keeps what it does not edit, and the server checks the whole value when it is
    saved. A view saves by answering its step (ADR-0031 D2), never behind it.
- **D9 · One bounded read of a type as the pinned closure has it (R5).** Johannes's Q2: "DMW
  expanding skills know of the underlying datamodel".
  - `read_data_type` (MCP; the endpoint's `read_<noun>` names) returns a type's status, labels
    and definition, its ancestors, its base and how values of it are held, the step and
    Workflow ports it fills or that give it, each port with all its alternatives and its
    version (and a tool step's tool), and how to propose an extension. Lists are bounded and
    give their totals.
  - Module B builds it (`TypeContractService`) from the existing owners: the type model, D7's
    fit rules, the step and Workflow listings and the vocabulary index. The MCP endpoint only
    carries it. It reads the Thread's content version and the library versions that version
    pins, and names every module version it read.
  - `read_dmw_term` stays the read of DMW's core vocabularies alone; it reads no project or
    library module (mcp-endpoint.md, DMW vocabularies).
  - The core is in code (ADR-0029 V-c), so a Thread reads the server's core. A Thread does not
    record the core version it started with, so a server upgrade during a run changes it. A
    known limit, not solved here.
- **D10 · Every item kind that can be an input may declare a project subclass (option B).**
  P-18's `types` extends from Workflows and steps to every kind a step can take: prompts,
  tools, skills, artifacts, label lists and the RDF item kinds. Each type reaches the item's
  kind class (`ex:CorpusDescription ⊑ dmwp:Artifact`). A card then reads "Corpus description",
  not "Artifact" (F61). An item version's classes are its kind's class and its `types`; an
  input of a subtype is filled by a version that carries it, read from the version (D7).
  Until the formats carry the field, cards show the kind's class (option A, step-and-cards).
- **D11 · A Workflow or a Thread given as an input is an unchangeable, versioned value (Q3).** A
  step reads it as data: a Workflow version, or a Thread up to an exact entry. Nothing a step
  does changes it. Running it is not reading it: that needs an explicit step that starts a
  new run, with its own Thread and provenance naming the version it ran. That step kind is not
  built in the MVP. In the MVP, a Workflow's sub-workflows run as groups on its main line (W-7,
  flattening), the only way one Workflow runs another.
- **D12 · Editing a Workflow in a Thread is no exception.** His question: "how would actually a
  workflow be an item thats edited in a thread … Should we model that?" It is modelled already,
  as for every item. "Edit" opens an edit Thread (ADR-0031 D2). Its person step's view is the
  Workflow editor, and saving answers the step with a change set that proposes a new version;
  review follows. The old version never changes. A run, a Thread or a Workflow that pinned it
  keeps it until someone moves the pin. A Workflow is read, versioned and proposed like a
  prompt or an artifact; only running one is special, and that is D11's explicit step.

### The type-tooling plan (R1 to R9)

| R | What | Owner | Here |
|---|---|---|---|
| R1 | Open classes over a few runtime bases, cardinality on the port, one fit rule | B | D1, D2, D6, D7 |
| R2 | A type's view: its own, its nearest ancestor's, its base's; never widen an input | web app (views); B (lineage; the choice by Amendment 3, awaiting acceptance) | D8, built provisionally |
| R3 | Forms from schemas, shapes and port declarations, composed from existing controls | B (descriptors); web app (controls) | later; needs a descriptor format |
| R4 | Conversions and integrations as pinned typed tools, steps and Workflows, visible and recorded | B (definitions); C (runs); connector (item tools) | D7, D11; no silent coercion |
| R5 | One bounded read of a type from the pinned closure | B; MCP as transport | D9, built provisionally |
| R6 | Pinned, model-aware authoring skills that name the reads | B's skills owner, library curators | the `vocabulary-extension` skill, fixed by the library package |
| R7 | Agents draft types, schemas, wrappers and steps from the contract; review decides | B and library curators; code owners for new bases or views | D9's extension rules |
| R8 | Authoring, editing, review and effects stay Thread steps | C (log); B and D (state); A (permissions) | ADR-0026, ADR-0031, D12 |
| R9 | Native RDF and a cached subclass index; LinkML optional at authoring time | B | `TypeModel`, cached per pinned closure |

## Amendment 1 (28 Oct): types resolve against the pinned vocabulary

- Status: **built provisionally, awaiting acceptance**. Follows
  [ADR-0029 Amendment 1](0029-the-process-data-model-is-its-own-project.md#amendment-1-28-oct-the-vocabulary-lives-in-the-dmw-project-a-project-may-replace-it-compatibly).
- Types resolve against the vocabulary the project pins: its DMW basis or a compatible
  replacement. A replacement keeps every class and property the software writes (`dmwp:Parameter`,
  `dmwp:valueType`, `schema:valueRequired`, the runtime bases; 1.0.0 names, V15), so D1's fit rule and D6's shapes hold
  unchanged. Project classes still extend through the project's extension module. The Context
  bullet "projects and libraries extend it with reviewed ontology modules that only add" is true
  of extensions; replacements follow ADR-0029 Amendment 1.

## Amendment 2 (3 Nov): a part a prompt reads from the project is a step input (D4)

- Status: **accepted** by Johannes, 3 Nov, 09:37: "Please add thst adr to current deploy target"
  (`sources/johannes-intent-2026-10-27-frontend.md`, recorded at `64d0f33df`). Built in package
  `q1-run-parts`.
- **Why:** Johannes chose Q1 option A on 3 Nov, 09:06: a step's project-filled parts (its
  guideline, label list, corpus description) become step inputs that default to the project's
  role, so each can be changed for one Run. IM-THREAD already read it so on 29 Oct: "changeable
  per Run like any input".
- **What D4 gains:**
  - Each placeholder of an agent step whose selector reads one item (`item`, `label_list`)
    takes that item as an optional input, derived on read. The step's own reading is one kind
    of default, named `project_item` ("the project's ‹role›" on screen): the item the project's
    bindings assign to the role (PG-5), the item the step names, or its pinned version.
  - **The order for a part read through a role,** as Johannes set it on 3 Nov, 09:40: "Leave
    open could also be human input at that step, it depends. Defaults don't overrule project
    settings. Defaults can be that it is a project setting" (recorded with his 09:37 words):
    1. the value picked for this Run;
    2. the project's setting: the item its bindings assign to the role;
    3. a fixed default, the Workflow's, used only where the project assigns nothing to the
       role.
  - A part the step names by item or version, and every other input, keep D4's order: this
    run's value, the Workflow's default, the step's.
  - The order is written once, in `declarations/value_sources.py` (`item_read_default`). The
    "project's saved preset (later)" stays a separate, later idea.
- **Changing it for a Run** is a run value, recorded like any other: the turn freezes
  `input_values`, and `versions_used.placeholders[*].references_read` names the version read.
  The step and its Workflow stay the same. A step edit, which derives a Workflow (WI-12.5),
  remains the way to change the step itself.
- **A Workflow's default is optional,** as D4 already reads: a Workflow gives one only where it
  chooses to. His words on saving a Run as a Workflow (3 Nov, 09:37): "for the inputs it needs to
  be configurable if they are kept as defaults or stay open not just always become defaults". So
  saving a Run lets each filled input be kept as the new Workflow's default (the usual choice) or
  be left open. That is "Save Run as Workflow"'s to build (O4), not this amendment's.
- **No stored definition changes.** The inputs are derived, as D2's are. Steps, Workflows and
  their versions keep their bytes, and nothing is repinned.

## Amendment 3 (21 Dec): module B owns D8's choice

- Status: **built; proposed by the DMW orchestrator, awaiting Johannes's acceptance**. The ADR's
  own status is unchanged. Reason: architecture §4.4 (19 Dec), "the server decides; the web app
  words and shows". D8 put the choice in the web app, so the rule could not serve a second
  caller: item viewers chosen by an item's type (#287) need the same rule on the server.
- **What moves.** The registry (each view by the class it was built for and its operation),
  the preferences and the rule (own, nearest ancestor, base; a tie by preference, else the
  base's view) move to `content/process/datatypes/presentations.py`. Module B serves each
  accepted type's presentation (`presentations`, in the order of `accepts`) instead of its
  lineage, and an agent step's LLM requirements say how the route is picked (`route_pick`).
- **What stays.** The web app owns the views: one component per view name. It decides no view
  and keeps none of the rule. The card's wording (D8's "Shown as Document; only Annual report
  fits") is unchanged; it now reads the served target. What fits stays D7's.
- **No stored data or format changes.** The API body changes: `lineages` gives way to
  `presentations`; `TypeModel.lineage` stays for the type read (D9).
- Undo: serve the lineage again and restore the web registry and rule (one commit).

## Revision, 28 Oct: data, types and values (V2, V15)

**Built provisionally, awaiting acceptance.** Johannes agreed V2 on 27 Oct and decided V15 on
28 Oct ([V2 and V15](../decisions-frontend.md#vocabulary-rework-dmw-process-v1-to-v6-27-and-28-oct);
[his words on V15](../sources/johannes-intent-2026-10-27-frontend.md#no-deprecated-terms-replace-everything-in-dmw-now-v15)).
This revision writes them into D1 and D6 for the DMW process ontology (named so by V18; the
IRI `https://w3id.org/hisqu/dmw/process` stays), whose first release is `dmw-process` 1.0.0
(V21). It also takes in V21 to V23, decided on 28 Oct
([his words](../sources/johannes-intent-2026-10-27-frontend.md#the-astra-critique-answered-versions-coverage-labels-reasoner-release-daniels-ontologies-v21-to-v25-v17-v14-m-6)).
The ADR's status above is unchanged.

- **Four things are kept apart (V2):**
  1. *What kind of thing:* an entity class, open and defined in the ontology, as D1 says. It is
     a data type when its `rdfs:subClassOf` chain reaches `dmwp:Data`.
  2. *How a value is written:* plain text, numbers, whole numbers and yes/no are XML Schema
     datatypes, `xsd:string`, `xsd:decimal`, `xsd:integer` and `xsd:boolean`, not DMW classes.
     The ontology lists them with `dmwp:literalType` on the ontology itself; typing them
     `dmwp:BaseType` would redefine W3C terms. `xsd:integer` fits an `xsd:decimal` input,
     because XML Schema derives one from the other. A literal type takes no `segment_type`
     and no `holds`.
  3. *One or several:* on the parameter (`schema:multipleValues`, D6), never on the type.
  4. *Running once per value:* the run's business, a batch's, never the type's
     (ADR-0032-Q1).
- **A data type** is therefore an entity class reaching `dmwp:Data`, or a literal type the
  ontology lists (`server/src/dmw/content/process/datatypes/type_model.py`). D7's fit rule is
  unchanged.
- **`dmwp:valueKind` goes.** It repeated a slot's stored short name on its parameter. The
  stored short names in tool and step files stay as they are; code reads them as type
  references (`text` → `xsd:string`, `choice` → `xsd:string`, a number → `xsd:decimal`, an
  integer → `xsd:integer`, a boolean → `xsd:boolean`).
- **Choice is `xsd:string` with the step's options.** There is no choice class; the options
  stay on the step's input declaration, and the process graph states them as `sh:in` (V22).
- **The graph projects every declaration, losslessly (V22; being built in this package).**
  The declarations stay the one source. The process graph states each parameter's label,
  description, bounds, pattern and choices, each type alternative with its own
  multiplicity, and a workflow step's start controls; a round-trip test reads the
  declarations back from the graph. It answers the known gap in Consequences, that a
  parameter writes its cardinality once.
- **The bases** (`base_types.py`, `BaseType` and `REPRESENTATIONS`; a test ties them to the
  file in both directions): the four literal types, and the entity classes `Annotation`,
  `ExtractionResult`, `TextUnit`, `RankedReference`, `TermCard`, `CheckReport`, `DerivedData`,
  `WorkspaceFile`, `CorpusImport`, `ReleaseRequest`, `Release`, `HtmlPage`, `SourceVersion`,
  `ChangeSet`, `ItemVersion`, `CorpusEntry` (with `Document` and `Segment`), `Corpus`,
  `LlmRoute` (formerly `ModelRoute`, V4), `OntologySlice` and `Memory`.
  `OntologySlice` is a base of its own, held as text, no longer a subclass of a text class.
  `Memory` is a base, no longer reserved, under `oa:Annotation` (V7). This replaces D1's list.
- **No old names (V15, V21).** Nothing is published yet, so 1.0.0 keeps no `Text`, `Number`,
  `Integer`, `Boolean`, `Choice`, `ModelRoute`, `Port`, `dataType`, `required` or
  `defaultValue`, and no alias or equivalence for them. Each item that names one gets a new
  version through DMW's own versioning, in one system change set per project; the old
  version stays as history (process-governance.md PG-1, "Moving every project to 1.0.0").
  The old-to-new map is the upgrade's alone (`content/upgrades/process_ontology_1/`) and is
  deleted with it.
- **Labels (V23; being built in this package).** A type's label is the term of the standard
  that covers it where one exists, otherwise a plain DMW label; definitions stay plain. Cards
  show the labels and definitions the data model serves, not i18n copies.
- **Superseded:** D1's base list; the Synthesis's "`Choice ⊑ Text` and `Integer ⊑ Number`,
  scalars as DMW classes rather than XSD datatypes".
- **Not settled here:** a project class that extends a removed text class cannot be moved
  mechanically, and a memory value's producer and consumers must fit the `Memory` input
  (Astra critique AR-05, `.local/vocab-review/astra-critique.md`). The upgrade's preflight
  names such items, and their project is held until they are fixed (V21).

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
  model (Q2, yes), and every kind that can be an input may carry them (D10). Neither is built
  yet: `types` is checked against the project's own model, and only Workflows and steps have it.
- The three other fit checks (Workflow wiring, tool steps, tool turns) and the web app's port
  check move onto D7's rule in a follow-up; until then they keep their own rules. Those rules
  do not agree (BAD-S-01, 29 Oct): Workflow wiring accepts a part that shares any kind with the
  input (`content/process/workflow_rules.py`, `isdisjoint`), a tool step requires the slot's
  kinds to be a subset of the input's (`content/process/tool_step_checks.py`).
- Cost: core vocabulary terms, a type hierarchy read per pinned closure, a format change of the
  declarations (no stored file uses the first draft's format), and the API and web types.
- **Built provisionally, awaiting acceptance:** the vocabulary classes, the type hierarchy and
  fit rule, the declaration format and the mapping of the stored short names. The D6 shapes, the
  `graph: process` header for ontology modules (ADR-0029), and type references in the tool and
  slot formats follow after acceptance. Two known gaps follow with them: a port writes its
  cardinality once, so a port whose alternatives differ in cardinality or facets needs one node
  per alternative. The morning revision's second gap is closed (27 Oct, late afternoon): an
  item value fills an input of a project subtype by the classes of its version, which the
  server reads itself for a reference picked or typed in (`_fits_item`, `picked_reference`).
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

- **Built provisionally, awaiting acceptance (27 Oct, late afternoon):** D8 (the lineage and
  item kinds on each planned input, the web app's view registry and choice), D9
  (`read_data_type`) and the item fit by its version's classes. His acceptance case, an annual
  report shown with the Document view, is a test and a screenshot in English and German.
- Found while building D8's "an editor keeps what it does not edit": the Workflow editor
  dropped a Workflow's lifecycle, declared inputs and purpose when it saved. Fixed with D8.

## Questions for Johannes

Answered; kept for the record.

- **ADR-0032-Q1 · Cardinality.** May one value fill a "many" input as a list of one (as in
  Galaxy), while many values never fill a single input, so "for each" stays a batch's job?
  *Recommended: yes.* **Answered yes** (27 Oct, afternoon), following industry practice.
- **ADR-0032-Q2 · Library types.** May an item claim a type defined in a pinned library,
  including the DMW library's own namespace, with only the core `dmwp:` terms forbidden? P-18
  forbids every DMW namespace today. *Recommended: yes; otherwise a library step can't take the
  review Workflow a project provides.* **Answered yes** (27 Oct, afternoon), with the annual
  report as a Document subclass, parent views (D8) and model-aware skills (D9).
- **ADR-0032-Q3 · A Workflow as input.** In the MVP, a Workflow or step given as an input is
  data: the step reads its content, like any item. Running it is a later step-kind decision.
  *Recommended: data now.* **Agreed** (27 Oct, late afternoon): D11; his question on editing
  a Workflow in a Thread is D12.
- **ADR-0032-Q4 · Subtypes of documents and segments.** May a step declare a project subtype of
  `Document` or `Segment` before documents carry classes, with "no document carries this type
  yet" as the reason? *Recommended: yes.* **Answered yes** (27 Oct, afternoon).

## Synthesis

Designed with the architect skill: two independent candidates (Opus and Astra) both chose option
A. The base is Opus's (type references with facets, one type model per pinned closure, the
mapping of stored short names, `schema:multipleValues`). From Astra: several alternatives on an
output and the rule that each must fit, `Choice ⊑ Text` and `Integer ⊑ Number`, scalars as DMW
classes rather than XSD datatypes, and no `schema:additionalType` alignment for alternatives.
Rejected: Astra's separate stored-format layer for declarations (no stored file uses the first
draft's format) and the `graph: process` header as a prerequisite (classes that don't reach
`dmwp:Data` are ignored, so domain modules can't leak types).

The revision of 27 Oct, late afternoon, follows the types-tooling research (R1 to R9): CWL's
split of carrier and format, Galaxy's inherited display applications, Wikibase's fallback to a
value type's formatter, and ResearchSpace's and Page Forms' configured views. None of the tools
defines a nearest-ancestor view rule with a tie policy, so D8 states its own.
