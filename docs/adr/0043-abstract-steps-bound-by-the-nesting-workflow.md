# ADR-0043: A Workflow may leave steps abstract; the Workflow that nests it binds them, and one typed fit rule checks the result

- Status: Proposed. To be built provisionally, awaiting acceptance (workflow design proposal §0.1).
- Date: 2026-11-02
- Deciders: Johannes
- Requirements: FR-WF-1 (one generic step), FR-WF-2, FR-WF-4, FR-WF-7 (derived Workflows), FR-MODEL-7,
  FR-MODEL-9; NFR-13, NFR-16.
- Informed by: Johannes's decision 1A of [workflow-design-proposal.md](../workflow-design-proposal.md)
  §13, taken on 2 Nov at about 19:23: "I take all recommendations"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923),
  line 1919). Option 1A read: "a pinned skeleton with typed definition slots, exact definition
  bindings and parent input bindings; DMW resolves those to the existing runner's fixed steps."
- Covers engine changes **E1** (static skeleton specialisation, parent-to-child input binding)
  and **E6** (one typed fit rule for wiring, nested outcome validation) of the proposal §10.2.
- Amends: [processes.md](../components/processes.md) P-13 (sub-workflows), P-14 (the view);
  [workflows.md](../components/workflows.md) W-7, W-12 and invariant 4; ADR-0032 D7's
  follow-up for Workflow wiring (its Consequences). Keeps ADR-0032 D11 unchanged.

## Context

His intent:

- "The annotation step and the modellingstep were to be setup based on the same underlying
  schema, they worked fundamentally the same in v1. that was one of the requirements to see how
  modular subworkflows can be instatiated for an overall workflow" (WI-3.1,
  `sources/johannes-intent-2026-10-27-frontend.md:1902`).
- "one thing we need to make sure is, that wehn building processes in the DMW itself, it euses
  and builds on stuff already there" (WI-3.4, `sources/johannes-intent-2026-10-20.md:317`).
- On the proposal, 2 Nov: "We want to reuse as much as we can right?" and "how does that tie in
  or change the underlying MDWs process Vocavulary and Ontology?"
  (`sources/johannes-intent-2026-10-27-frontend.md:1915`, `:1921`).

What exists (`dmw-workflow/2`, P-13):

- A `WorkflowStep` places a pinned step (`StepUse`) or a pinned sub-workflow (`SubWorkflowUse`,
  `server/src/dmw/content/process/workflows.py:89`). A `SubWorkflowUse` has only `key`,
  `workflow` and `role`. Its steps "take their inputs from their own selectors and bindings".
- Flattening replaces each sub-workflow by its steps, with keys `<outer>.<inner>`, as a pure
  function of the pinned versions (`flattening.py:98`). Nothing new is stored.
- A Workflow's `declared_inputs` name a destination `<flat step key>.<input>`, also inside
  sub-workflows. An outer Workflow's default for such a destination wins over the nested one
  (`declarations/fitting.py:368`, `workflow_defaults_at`). So a parent can already set a
  *value* inside a child, such as two different `count`s for two uses of one sub-workflow.
- What a parent cannot do:
  1. **Wire** a child's input to one of its own earlier steps. Modelling mode's `intent` step
     cannot feed the nested Draft the questions (§0.4, step 3), nor its reviewed annotations.
  2. **Choose** which step runs at a place inside a child. So annotation, question drafting,
     modelling and extraction each copy the produce → check → review chain.
- Wiring is checked by value-kind overlap (`workflow_rules.py:225`, `isdisjoint`), while
  ADR-0032 D7 says every type an output may produce must fit the input. Outcome conditions may
  name only direct steps (`workflows.py:164`).

Proposal EV-7 (H4) confirmed this: "A genuinely parameterised skeleton cannot be supplied by
seed JSON alone."

## Options

Two whole shapes were compared (architect skill), plus two that were rejected early.

1. **A · Composition: abstract steps, bound at the nesting use (recommended).** A skeleton
   Workflow places *abstract steps*: a placement typed by the classes of definition it accepts,
   with no definition of its own. A Workflow that nests the skeleton binds each abstract step to
   an exact step or Workflow version in its `SubWorkflowUse`, and wires the child's open inputs
   from its own earlier steps. Flattening substitutes the bound versions, so the runner sees
   ordinary steps.
   - For: reuses the one nesting mechanism and the flattener; the skeleton stays a visible group
     in the graph (P-14); a specialisation adds its own steps before and after the skeleton use as
     ordinary steps (Annotation mode's `save_annotations`); Modelling mode can nest several
     specialisations (Annotation mode, Draft the questions, its own proposal) without a second
     mechanism. The same parent-to-child wiring serves plain sub-workflows, which need it anyway.
   - Against: one more key level (`develop.produce`); the skeleton alone cannot be type-checked
     across its abstract steps, only each binding of it.
2. **B · Inheritance: a Workflow specialises a skeleton.** A Workflow names
   `specialises: {workflow, definitions}` and adds its own steps before or after the
   skeleton's, like Snakemake's `use rule … with:` or a subclass overriding template methods.
   - For: flat keys stay short (`produce`); reads like WI-2.6's "derived and subclasses".
   - Against: a second composition mechanism beside `SubWorkflowUse`; inserting steps between
     the skeleton's needs insertion points, which is the runtime patch overlay P-16 rules out
     ("no patch overlay resolved at runtime"); a Workflow can specialise only one skeleton, so
     Modelling mode, which uses three, needs nesting anyway; the skeleton disappears from the
     graph. Rejected.
3. **C · Definitions as data inputs.** The skeleton declares an input of type
   `dmwp:AgentStepDefinition` (steps are data, ADR-0032 D1, D10), filled by a Workflow default,
   and runs what fills it. Rejected: a run value or override could fill it, which is running a
   Workflow-valued input (D11); readiness and `prepare` would treat code as data.
4. **1B · No engine change.** Complete separate sequences that share only leaf definitions. His
   decision took 1A; 1B remains the fallback if this ADR is not accepted.

## Decision

Option A.

### D1 · Abstract steps

A Workflow version may place an **abstract step**: a `WorkflowStep` with no definition, typed by
the classes of definition that may fill it.

```python
# content/process/workflows.py

DefinitionClasses = Annotated[tuple[TypeIri, ...], Field(min_length=1, max_length=10)]
"""Classes of the pinned closure, each reaching dmwp:StepDefinition or dmwp:Workflow.
`TypeIri` is the IRI text `ProjectTypes` already uses (`vocabulary_types.py:45`), made public."""

class AbstractStepUse(DefinitionModel):
    """A place in this Workflow whose definition the Workflow that nests it binds (E1)."""

    key: KeyName
    accepts: DefinitionClasses
    """A bound version must be of one of these classes: its kind's class or its P-18 types."""
    required: bool
    """An optional one may stay unbound: then it is absent (D4)."""
    role: WorkflowRole
    start: StepStart
    """Used when a step is bound; a bound Workflow's steps start as they say."""
    input_bindings: dict[KeyName, InputBinding]
    """The bound definition's inputs this Workflow wires, as a StepUse's."""
    label: ItemName
    description: DefinitionText
    """What the bound definition does here ("Produce the result"); in other languages under
    the Workflow's `translations`, as input labels are (P-21)."""

type WorkflowStep = StepUse | SubWorkflowUse | AbstractStepUse
"""Told apart by `step`, `workflow` or `accepts`."""
```

- A Workflow with a **required** abstract step is **abstract**: `WorkflowContent.is_abstract`.
  It never starts a Run. It is offered only as a part, never as an entry point, and `prepare`
  refuses it with a new `DisabledCode.ABSTRACT_WORKFLOW`.
- The skeleton's other placements, its exports and its wiring are ordinary. Later steps and
  exports may read an abstract step's parts by name.
- An abstract step can't be type-checked in the skeleton: its parts' types are known only once
  bound. Every Workflow that binds it is checked in full (D5).

### D2 · Binding at the nesting use

```python
class DefinitionBinding(DefinitionModel):
    definition: VersionRefText
    """The exact step or Workflow version that fills the abstract step (W-5)."""
    input_bindings: WiredInputs = None
    """Inputs of the bound definition that the abstract step leaves unwired, wired from
    this Workflow's steps before the use. `None`, left out of the file, for none."""

class SubWorkflowUse(DefinitionModel):
    key: KeyName
    workflow: VersionRefText
    role: WorkflowRole
    input_bindings: WiredInputs = None
    """The nested Workflow's stored declared inputs, by name, wired from this Workflow's
    steps before the use (D3). `None`, left out of the file, for none."""
    definitions: DefinitionBindings = None
    """The nested Workflow's abstract steps, by key, and what fills each. `None`, left out
    of the file, for none."""

WiredInputs = Annotated[dict[KeyName, InputBinding] | None, Field(min_length=1, exclude_if=is_unset)]
DefinitionBindings = Annotated[dict[KeyName, DefinitionBinding] | None, Field(min_length=1, exclude_if=is_unset)]
```

Rules (module B, `workflow_rules.py`, at the path where each is written):

- **B-1** `definitions` names only abstract steps the nested version places itself, and binds
  every required one. A key it does not place is refused.
- **B-2** A bound version resolves to a step or a Workflow version, and one of its classes is a
  subclass of an accepted class (D7's item fit, new `fitting.definition_fits`).
- **B-3** A bound Workflow is concrete: it has no unbound required abstract step. Bindings are
  not passed on: a use binds only the abstract steps of the Workflow it nests. A talk step is
  never bound (TA-2: talk is offered by a review, never placed).
- **B-4** A key of `DefinitionBinding.input_bindings` names an input slot of the bound step, or
  a stored declared input of the bound Workflow, that the abstract step's own `input_bindings`
  does not wire.
- **B-5** A key of `SubWorkflowUse.input_bindings` names a **stored** declared input of the
  nested version; derived inputs are not an interface. Its destination's input is not wired
  inside the nested Workflow.
- **B-6** Every `from_step` names an earlier step of the Workflow that holds the binding, or
  `@fork_point`, as today.

**A Workflow fills only what its parts leave open; it never rewires a part's own wiring.** That
keeps the skeleton's phase order and its review loop the skeleton's.

### D3 · Parent-to-child wiring

`SubWorkflowUse.input_bindings` also serves plain sub-workflows: Modelling mode and Competency
questions both wire Draft the questions' declared input `intent` from their own `intent` step.
A wired declared input is no longer exposed by the parent: `_sub_workflow_inputs`
(`declarations/workflow_declarations.py:171`) skips destinations a parent binding fills, so a
Run asks for the intent once. Values still come the existing way: a parent's declared input
with a default at a nested destination (`workflow_defaults_at`). E1 adds no constant binding.

### D4 · Flattening resolves the bindings

`flatten_workflow(reference, read, *, maximum_depth)` keeps its signature. `_flatten_into`
gains two arguments, both resolved at the parent's prefix:

- `bound: Mapping[KeyName, ResolvedBinding]`: this level's abstract steps → the bound version
  and the extra wiring from `DefinitionBinding.input_bindings`;
- `incoming: Mapping[str, FlatSource]`: absolute flat destinations (`<flat key>.<input>`) → a
  flat source `(flat key, part)` or the fork point, from parent wiring.

Per placement, in order:

1. **`StepUse`**: as today. Its flat bindings are its own plus every `incoming` entry for its
   flat key. An `incoming` entry for an input it already wires is `DEFINITION_INVALID`.
2. **`SubWorkflowUse`**: read the child. Each `input_bindings` entry becomes an `incoming`
   entry at `<flat key>.<the child declaration's destination>`. `definitions` become the
   child's `bound`. Recurse one level deeper, as today.
3. **`AbstractStepUse`**: look up `bound[key]`.
   - **Unbound and optional:** the placement is **absent**. It makes no flat step, no waiting
     card and no skip decision. A binding or export that reads it is dropped, and so is a
     binding that reads a dropped export. A consumer's required input left unwired by that is
     a problem of the binding Workflow (D5).
   - **Unbound and required:** `DEFINITION_INVALID` ("Abstract step 'produce' of
     ‹Develop a result› is not bound").
   - **Bound to a step version:** one `FlatStep` at the flat key, with the bound version and
     definition, the abstract step's `role` and `start`, and flat bindings from the abstract
     step's own `input_bindings`, the binding's extra wiring and `incoming`.
   - **Bound to a Workflow version:** as a `SubWorkflowUse` at the flat key with that version,
     the abstract step's `role`, and as its `input_bindings` the abstract step's own wiring plus
     the binding's extra wiring. It counts as a nesting level for `maximum_workflow_depth`.

Additive fields on the flat plan, which module C reads (`rule.shared-interface-changes`: the
E1 build tells module C's owner):

```python
@dataclass(frozen=True, slots=True)
class AbstractOrigin:
    workflow: VersionRef
    """The Workflow version that places the abstract step."""
    key: str
    """Its key there."""

@dataclass(frozen=True, slots=True)
class BindingSite:
    within: str
    """Flat key of the Workflow use whose file holds the binding; "" for the flattened one."""
    path: str
    """Where in that file, as `steps.3.definitions.produce.input_bindings.slice`."""

class FlatStep:  # existing fields unchanged
    abstract: AbstractOrigin | None = None
    """For a step that fills an abstract step: which one. The view and the graph use it."""
    binding_sites: Mapping[str, BindingSite] = MappingProxyType({})
    """For each input binding: where it is written, so problems point at their file (AU-6)."""
```

`FlatWorkflow.placement(step)` is unchanged: the innermost Workflow around a filled abstract
step is the skeleton, which places it. Validation of an uncommitted draft flattens it through
the same `_flatten_into` (a `flatten_draft(content, read, *, maximum_depth) -> FlatTree`, with
`FlatWorkflow` as a `FlatTree` plus its reference), so the draft and its Runs see one plan.

The plan stays a pure function of the pinned versions (P-13, invariant 6). The default
`maximum_workflow_depth` of 3 holds: Modelling mode → Annotation mode → Develop a result →
Select similar examples is three levels.

### D5 · One typed fit rule for wiring (E6)

- **Wiring.** `workflow_rules.py` stops comparing value kinds (`:225`). It checks every flat
  binding of the flattened draft with D7: the source step's output declaration for the part,
  offered as all the types it may produce, must be taken by the target's input declaration
  (`fitting.takes(fitting.offered_output(output.produces), input, types)`). An output that may
  give annotations or instance data does not feed an input that takes only annotations.
  Declarations come from `step_declarations` (derived for old steps), so every step has them.
- **Required inputs** are checked on the flat tree too: each is wired, a declared input of the
  flattened Workflow or of a Workflow around it, or defaulted (W-7 as amended, option B).
- **The review-chain rule** (`_review_branch_problems`) runs on the flat tree, so a review placed
  by an abstract step is in the chain.
- **Where problems are reported.** A problem at a binding of the draft's own file is reported
  there. A problem at a binding inside a nested version is reported at the draft's use that
  made the combination, with the inner path in the message, because each nested version passed
  its own validation alone.
- **Types for validation.** `DefinitionContext` gains `types: TypeModel`: the type model of the
  content version being validated (the read `prepare` uses, `process_contracts.type_model`). A
  library is validated with the core vocabulary's.
- **Nested outcomes.** An outcome condition may name a `SubWorkflowUse` key; `part` then names
  one of its exports. `ChoiceMade` gains an optional `part` for that case. The kind check uses
  declared types: `check_passes` reads a part that gives only `dmwp:CheckReport`,
  `change_set_merged` one that gives only `dmwp:ChangeSet`, `choice_made` an exported choice of a
  person step. Flattening resolves each condition to a flat step and part
  (`FlatWorkflow.resolved_outcomes`), which module C evaluates instead of the top-level key.
- **Not in E6:** the tool-step check (`tool_step_checks.py`, subset rule), the tool turn's
  output check and the web app's port check stay as they are. ADR-0032's Consequences keep
  them as a follow-up.
- **Old versions** keep their validity (invariant 5: checked at their commit). The new rule
  applies to new versions. The E1 build runs it over the current library and RG Workflows and
  fixes or lists, with reasons, each that would now fail (`ratchet-baselines`).

### D6 · Vocabulary and graph

Proposed names, for the core vocabulary owner's naming review (`dmw-process` 1.2.0, additive):

| Concept | Proposal's candidate | Recommended | Why |
|---|---|---|---|
| A placement with no definition | `DefinitionSlot` | `dmwp:AbstractStep` ⊑ `dmwp:WorkflowStep` | "Slot" is already DMW's word for a step's input (W-4; `dmwp:hasSlot`, "input slot", "Eingang"). The Wings workflow system (Gil et al., 2011) calls a template step typed by a component class an abstract component, specialised to a concrete one. |
| Which definitions may fill it | — | `dmwp:acceptsDefinition` (AbstractStep → `owl:Class`) | Beside `dmwp:valueType`, but for definitions, never data. |
| The binding at a use | — | `dmwp:DefinitionBinding`, from the sub-workflow's step by `dmwp:hasDefinitionBinding` | A node, so its own wiring has a subject for its `wfdesc:DataLink`s. |
| Which abstract step it fills | — | `dmwp:bindsAbstractStep` | |
| The bound definition | `bindsDefinition` | `dmwp:bindsDefinition` ⊑ `dmwp:pins` | Kept. `dmwp:usesDefinition` has the domain `dmwp:WorkflowStep`; reusing it would type the binding as a step. |

- German labels: "abstrakter Schritt", "Definitionsbindung". The scope note of
  `dmwp:AbstractStep` tells it apart from the annotation `dmwp:abstract`, which marks a class
  without direct instances.
- **Projection** (`graph/item_triples.py`, `_workflow`): an abstract step is a
  `dmwp:WorkflowStep, dmwp:AbstractStep` with `dmwp:acceptsDefinition`,
  `schema:valueRequired`, `dmwp:stepRole`, `dmwp:startMode` and its DataLinks; it has no
  `dmwp:usesDefinition`. A binding is `<use>/definitions/<key>` with `dmwp:bindsAbstractStep`
  (the child version's `<…>/steps/<key>`) and `dmwp:bindsDefinition`; its wiring and a use's
  parent wiring are `wfdesc:DataLink`s into `<…>/inputs/<name>`, as step inputs are.
- **Shapes:** an `AbstractStep` has at least one `acceptsDefinition` and no `usesDefinition`; a
  `DefinitionBinding` has exactly one `bindsAbstractStep` and one `bindsDefinition`, whose value
  is a step or Workflow version.
- **Round trip:** `graph/declaration_reader.py` reads both back losslessly (V22). The
  vocabulary changes in the same commit as the code (`ontology-moves-with-dmw`).

### D7 · What stays forbidden

- **No runtime execution of a Workflow-valued input.** ADR-0032 D11 stands unchanged.
- **Bindings live only in a Workflow version.** No Run value, run override, start request,
  selector, step output, agent answer or declared input can bind or change an abstract step.
  `definitions` is no input: it is not exposed, not in `prepare`, not in a start form. A start
  value named after an abstract step is refused as `unknown_input`
  (`services/process/workflow_preparation.py:322`); a start request has no field that could
  carry a binding.
- **Changing a binding is editing a Workflow:** a new version through an edit Run and review
  (ADR-0032 D12). An agent may propose one; it never applies one.
- **No dynamic dispatch, no inheritance patching:** flattening reads only pinned versions; no
  class registry is consulted at run time.
- **No automatic repin.** A new skeleton version changes no Workflow that pins the old one. Each
  specialisation is repinned explicitly, in one reviewed change set (W-5, P-16).

### D8 · The skeleton the acceptance case uses

This is the acceptance fixture, in fictional test data. The library's own skeleton is
proposal change set CS-1, reviewed in DMW.

```mermaid
flowchart LR
  subgraph S["Develop a result (abstract)"]
    E["examples · optional · accepts Workflow"] --> P["produce · accepts step or Workflow"]
    P --> K["check · accepts tool step or Workflow"]
    K --> R["review · accepts person step"]
  end
  subgraph A["Annotation mode"]
    U["develop: binds examples, produce, check, review"] --> SV[save_annotations]
  end
  subgraph Q["Draft the questions"]
    V["develop: binds produce, check, review; no examples"]
  end
  A -. nests .-> S
  Q -. nests .-> S
```

- Wiring inside it: `produce.examples ← examples.examples`; `check.candidate ← produce.result`;
  `review.input ← produce.result`; exports `result ← review.result`, `report ← check.report`,
  `comment ← review.comment`.
- The proposal's `context` and `postprocess` slots are not abstract steps. Context steps are
  ordinary steps before the skeleton use, wired in by D2. A producer with consolidation binds
  `produce` to a two-step Workflow (draft → consolidate). That keeps the skeleton to four
  placements and needs no fallback wiring. `revise` is the talk the review offers (TA-2).
- Start modes are the skeleton's: all `automatic`, as decision 5A asks (§0.3).

## Acceptance case

Fictional data, a disposable test database, one test file per rule. Each "refused" names the
path and the reason.

1. **One skeleton, two uses.** Annotation mode binds all four abstract steps; Draft the
   questions binds three and leaves `examples` unbound. Annotation mode flattens to
   `develop.examples.*`, `develop.produce` (the annotate step), `develop.check`,
   `develop.review`, `save_annotations`. Draft the questions has no `develop.examples` step,
   no waiting card and no skip entry in a Run.
2. **Different values per use.** Annotation mode's `count` is 5 and Modelling mode's is 3, set
   as declared-input defaults at nested destinations. One Run of Modelling mode prepares both.
3. **Parent wiring.** Modelling mode and Competency questions each wire Draft the questions'
   `intent` from their own `intent` step. A Run asks for the intent once; `prepare` lists no
   second intent input.
4. **Never rewire.** A use that wires `review.input` again, or an input the skeleton wires, is
   refused.
5. **Typed fit (E6).** Binding `produce` to an instance-data step while `check` takes only
   annotations is refused at `steps.N.definitions.produce`. An output that may give annotations
   or instance data, wired to an annotations-only input, is refused. Before E6 both pass.
6. **Definition classes.** Binding `review` to an agent step is refused (B-2); binding a talk
   step anywhere is refused (B-3).
7. **Forbidden at run time.** A start value named after an abstract step, holding a step or
   Workflow reference, is refused as `unknown_input`, and the Run's plan is the pinned one.
   "Develop a result" is not offered as an entry point, and starting it directly is refused
   (`abstract_workflow`).
8. **Versions.** A second skeleton version with a changed check wiring leaves Annotation mode,
   which pins the first, unchanged: same flat plan, and a Run started before keeps its plan.
9. **Nested outcomes.** Modelling mode declares `check_passes` on the nested `annotation`
   use's `report` export. It validates, and a Run's outcome reads the nested check's report.
10. **Graph.** The process graph holds `dmwp:AbstractStep`, `dmwp:DefinitionBinding` and
    `dmwp:bindsDefinition`; the declarations read back from it equal the files (round trip).
11. **Bytes.** Every existing Workflow file in the library and the RG seed parses and writes
    back byte for byte.

## Consequences

- Annotation, question drafting, modelling and the extraction unit share one visible
  orchestration. A change to it is one new skeleton version and explicit repins, not edits to
  five copied chains (WI-3.1, WI-3.4).
- The runner, the decision function T-7, readiness, sessions, talk (TA-2 reads flat bindings)
  and batches see ordinary flat steps and are unchanged, except the outcome evaluation (D5).
- Draft the questions nested in Modelling mode can read the intent and the reviewed
  annotations (D3), which today's format can't express.
- A review placed after a composite producer reviews a tool's output (consolidate), so TA-2
  offers no talk there. Carrying the producing turn through tool steps is E2's job, designed
  separately tonight; E1 does not depend on it for Annotation mode or Modelling mode's
  producer.
- **Build scope (E1 + E6, one package, module B with two small module C and web app parts):**
  - module B: `workflows.py`, `flattening.py`, `workflow_rules.py`, `declarations/fitting.py`
    (`definition_fits`), `declarations/workflow_declarations.py` (D3),
    `workflow_outcomes.py`, `definition_context.py`, `graph/item_triples.py`,
    `graph/declaration_reader.py`, `dmw-process.ttl` and its shapes;
  - module C: the outcome evaluation reads `resolved_outcomes`;
  - web app: the Workflow content types carry the new fields, and the editor keeps what it
    does not edit (ADR-0032 D8's rule; the earlier editor dropped fields on save). The graph
    model (P-14) resolves bound definitions like sub-workflows. No new screen.
  - Size, an estimate, not measured: about 500 lines of code and 350 of tests; one Opus lead,
    about 5 hours with its sol-loop.
- **After it:** proposal CS-1 moves tonight's five roots onto the skeleton as new versions, in
  DMW, as library content. Old versions keep running.
- The process assistant's authoring skill learns abstract steps and bindings (R6), so an
  agent can propose a specialisation.
- **Mechanical guard (proposal):** a `check-one-owner` rule that no code under
  `content/process/` outside `declarations/fitting.py` compares value-kind sets
  (`isdisjoint`, `issubset`) to decide a fit; `tool_step_checks.py` is its baseline entry.
- **Risk:** the stricter wiring rule may refuse some current library Workflows' next version.
  The build lists them before merging.

## Questions

None for Johannes. Decided here within the design lead's authority, provisional:

- Start modes are the skeleton's; a binding cannot override one. No section 0 Workflow needs an
  override; `DefinitionBinding` is an object, so a `start` can be added later without a format
  change.
- Abstract steps declare no port types of their own (no type parameters). Their contract is the
  wiring around them, checked in every binding. A typed `expects` can be added when a picker
  needs to filter by ports (WI-12.5).

For the core vocabulary owner: the names in D6.

## Synthesis

Drafted by the design lead (Opus) from the proposal's §3.2, §10.2 and §10.4, without separate
candidate runners. The brief allowed two shapes in one document. A is the proposal's 1A, made
concrete. From B: none of its mechanism; its point that specialisations should be findable
became D6's reverse lookup through `dmwp:bindsAbstractStep`. Taken from the proposal: the
four-placement subset of its six slots, its D11 boundary and its acceptance idea ("one skeleton
version is used by annotation and modelling with different producer/check/review pins and
counts"). Changed from the proposal: "slot" became "abstract step" (naming clash, D6);
`context` and `postprocess` are not abstract steps (D8); values keep the existing
declared-input defaults instead of a new parent value binding (D3).
