# ADR-0043: A Workflow may leave steps abstract; the Workflow that nests it binds them, and one typed fit rule checks the result

- Status: Accepted on 3 Nov 2026 at 09:06, with its four provisional decisions and the six D8 term names as
  built (`0b98f1c46`, later `1cedc9a3f`): "I take all the recommendations here"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md#his-answers-in-the-orchestrators-thread-3-nov-0028-to-0906)).
  Was: proposed, built provisionally (workflow design proposal §0.1).
- Date: 2026-11-02. Revised the same evening after two Sol reviews (r1 `9ddea1bd`: block, seven
  contract gaps; r2 `24362fc0`: one left, at the export boundary; all closed here), the
  proposal's §0.8 (O3) and a case from the Workflows lead (acceptance 16).
- Deciders: Johannes
- Requirements: FR-WF-1 (one generic step), FR-WF-2, FR-WF-4, FR-WF-7 (derived Workflows), FR-MODEL-7,
  FR-MODEL-9, FR-DATA-8; NFR-13, NFR-16.
- Informed by: Johannes's decision 1A of [workflow-design-proposal.md](../workflow-design-proposal.md)
  §13, taken on 2 Nov at about 19:23: "I take all recommendations"
  ([his words](../sources/johannes-intent-2026-10-27-frontend.md#the-combined-intent-spec-the-review-and-the-design-proposal-2-nov-1840-to-1923),
  line 1919). Option 1A read: "a pinned skeleton with typed definition slots, exact definition
  bindings and parent input bindings; DMW resolves those to the existing runner's fixed steps."
  Open item O3 of the proposal's §0.8, recommendation built provisionally: "keep the producer
  slot typed so a mapping tool can fill it later, and don't build it tonight."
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
  function of the pinned versions (`flattening.py:98`). Nothing new is stored. A binding is
  resolved against the Workflow that holds it (`_bound`, `flattening.py:221`).
- A Workflow's `declared_inputs` name a destination `<flat step key>.<input>`, also inside
  sub-workflows. An outer Workflow's default for such a destination wins over the nested one
  (`declarations/fitting.py:368`, `workflow_defaults_at`). So a parent can already set a
  *value* inside a child, such as two different `count`s for two uses of one sub-workflow.
- A step input is one of three targets (`declarations/step_declarations.py:178`,
  `input_target`): a **slot** takes a wire, a value or a default; a **parameter** takes a value
  or a default; a **binding** takes the Thread's context through selectors. Only a slot reads a
  wire (`declarations/input_sources.py:291`).
- What a parent cannot do:
  1. **Wire** a child's slot to one of its own earlier steps. Modelling mode's `intent` step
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
   an exact step or Workflow version in its `SubWorkflowUse`, and wires the child's open slots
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

### D1 · Abstract steps, and how they are typed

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
    """An optional one may stay unbound: then it is absent (D5)."""
    role: WorkflowRole
    start: StepStart
    """Used when a step is bound; a bound Workflow's steps start as they say."""
    input_bindings: dict[KeyName, InputBinding]
    """Slots of the bound definition this Workflow wires (D2, B-4)."""
    label: ItemName
    description: DefinitionText
    """What the bound definition does here ("Produce the result")."""

type WorkflowStep = StepUse | SubWorkflowUse | AbstractStepUse
"""Told apart by `step`, `workflow` or `accepts`."""
```

- **Translations:** `Translation` (`translations.py:30`) gains
  `abstract_steps: dict[KeyName, AbstractStepText] | None`, left out when unset, where
  `AbstractStepText` is `{label: ItemName, description: DefinitionText}`. Only a Workflow uses it.
- **Abstract Workflow:** a Workflow with a **required** abstract step of its own is abstract
  (`WorkflowContent.is_abstract`). It never starts a Run: `prepare` refuses it with a new
  `DisabledCode.ABSTRACT_WORKFLOW`. The listing entry (`WorkflowListingEntry`,
  `content/services/process/process_listing.py:89`) gains `abstract: bool`; entry points leave
  abstract Workflows out, and the library shows them under the Workflows that use them
  (`part_of`).
- **How an abstract step is typed.** Twice: by `accepts`, the definition classes (B-2), and by
  the types of every input that reads its parts and every slot it is wired into. Those are
  checked with ADR-0032 D7 in every Workflow that binds it (D6). So the skeleton's own wiring is the
  abstract step's typed contract. A port type of its own is not declared (Questions).
- **O3, a rule-based producer later.** An extraction unit's `produce` accepts
  `dmwp:StepDefinition` or `dmwp:Workflow`, not agent steps only, and its result is wired into a
  check that takes only `dmwp:ExtractionResult`. So an agent step that extracts and a tool step
  that maps by rules (v1's refactor `steps/kinds/map.py`, `map_recipe.yaml`) both fit, and
  anything that gives another type does not. Nothing is built for mapping (acceptance 12).

### D2 · Binding at the nesting use

```python
class DefinitionBinding(DefinitionModel):
    definition: VersionRefText
    """The exact step or Workflow version that fills the abstract step (W-5)."""
    input_bindings: WiredInputs = None
    """Slots of the bound definition that the abstract step leaves unwired, wired from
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

Rules (module B, `workflow_rules.py`, reported where each is written):

- **B-1** `definitions` names only abstract steps the nested version places itself, and binds
  every required one. A key it does not place is refused.
- **B-2** A bound version resolves to a step or a Workflow version, and one of its classes is a
  subclass of an accepted class (ADR-0032 D7's item fit, new `fitting.definition_fits(content, accepts,
  types) -> bool`).
- **B-3** A bound Workflow is concrete: it has no unbound required abstract step. Bindings are
  not passed on: a use binds only the abstract steps of the Workflow it nests. A talk step is
  never bound (TA-2: talk is offered by a review, never placed).
- **B-4 · Only slots are wired.** Every wired destination resolves to a step input whose
  `input_target` is `InputTarget.SLOT`. Parameters take values and defaults (declared inputs,
  as today); bindings take the Thread's context through selectors. A wire to either is refused.
- **B-5** A key of `SubWorkflowUse.input_bindings` names a **stored** declared input of the
  nested version; derived inputs are not an interface. A key of `DefinitionBinding.input_bindings`
  or of an abstract step's own `input_bindings` names a slot of the bound step, or a stored
  declared input of the bound Workflow.
- **B-6** Every `from_step` names an earlier step of the Workflow that holds the binding, or
  `@fork_point`, as today.
- **B-7 · Never rewire.** A Workflow fills only what its parts leave open. A destination that the
  part already wires, or that two bindings fill, is refused (D5 step 4). That keeps the
  skeleton's phase order and its review loop the skeleton's.

### D3 · Parent-to-child wiring

`SubWorkflowUse.input_bindings` also serves plain sub-workflows: Modelling mode and Competency
questions both wire Draft the questions' stored declared input `intent` from their own `intent`
step. A wired declared input is no longer exposed by the parent: `_sub_workflow_inputs`
(`declarations/workflow_declarations.py:171`) skips every destination a parent wire fills, so a
Run asks for the intent once. Values still come the existing way: a parent's declared input
with a default at a nested destination (`workflow_defaults_at`). E1 adds no constant binding.

### D4 · Two kinds of validation

`workflow_problems` (`workflow_rules.py:43`, called from `definition_rules.py:192` when a
version is saved) checks every Workflow in two layers:

1. **Structural, for every Workflow, abstract or not:** keys unique; every binding points back
   (B-6); abstract steps' `accepts` reach `dmwp:StepDefinition` or `dmwp:Workflow`; exports name
   a placement and, for a concrete placement, an existing part; outcome conditions name a
   concrete placement (this ADR's D7); each `SubWorkflowUse` passes B-1 to B-7; each `StepUse`'s
   own wires pass D6's fit rule, as today but with ADR-0032 D7.
2. **Flat, for a concrete Workflow only:** the draft is flattened (D5) and D6's checks run on
   the flat plan. An abstract Workflow skips this layer: a wire into or out of its abstract steps
   is checked in every Workflow that binds it, where the bound definitions are known.

Execution needs complete resolution: `prepare` refuses an abstract Workflow before flattening,
and flattening refuses an unbound required abstract step (D5).

### D5 · Flattening resolves the bindings

`flatten_workflow(reference, read, *, maximum_depth)` keeps its signature. Validation of an
unsaved draft uses the same walk through `flatten_draft(content, read, *, maximum_depth) ->
FlatTree`, where `FlatTree` is today's `FlatWorkflow` without its reference and `FlatWorkflow`
is a `FlatTree` plus its reference.

Types of the walk (module B, `flattening.py`):

```python
type FlatSource = tuple[str, str]
"""(flat key, part) of an earlier flat step, or (FORK_POINT_STEP, part)."""

@dataclass(frozen=True, slots=True)
class BindingSite:
    within: str
    """Flat key of the Workflow use whose file holds the binding; "" for the flattened one."""
    path: str
    """Where in that file: `steps.3.definitions.produce.input_bindings.slice`."""

@dataclass(frozen=True, slots=True)
class IncomingWire:
    source: FlatSource | Absent
    site: BindingSite

class Absent:
    """The marker for a part of an absent placement (an unbound optional abstract step)."""

@dataclass(frozen=True, slots=True)
class ResolvedBinding:
    definition: VersionRef
    wires: Mapping[str, IncomingWire]
    """The binding's own `input_bindings`, by the bound definition's input name, already
    resolved at the binding Workflow."""
```

The walk, `_flatten_into(workflow, …, prefix, bound, incoming, produced)`:

1. **Resolve every wire where it is written.** Each `InputBinding` is resolved to a
   `FlatSource` in the scope of the Workflow whose file holds it: with that Workflow's prefix
   and its own `produced` map, as `_bound` does today. A wire is never resolved in a child's
   scope. `@fork_point` stays `(FORK_POINT_STEP, part)` at every level.
2. **Carry incoming wires by absolute destination.** `incoming` is one map, absolute flat
   destination (`<flat key>.<input>`) → `IncomingWire`. It is passed down unchanged through
   every recursion; a level only adds to it.
3. **Map names to destinations.** A Workflow input name (in `SubWorkflowUse.input_bindings`, or
   in the wiring of an abstract step bound to a Workflow) becomes that Workflow's stored
   declaration's `destination`, prefixed with the use's flat key. A slot name of a bound step
   becomes `<flat key of the abstract step>.<slot>`.
4. **Refuse collisions.** Two incoming wires for one absolute destination, or an incoming wire
   for an input the target step wires itself, are `DEFINITION_INVALID`, naming both sites.
5. **Per placement, in order:**
   - **`StepUse`:** as today. Its flat bindings are its own wires plus every incoming wire whose
     destination is one of its slots (B-4).
   - **`SubWorkflowUse`:** read the child; add its `input_bindings` to `incoming` (steps 1 to
     3); its `definitions` become the child's `bound` (each `ResolvedBinding` resolved here);
     recurse one level deeper.
   - **`AbstractStepUse`, bound to a step version:** one `FlatStep` at the flat key, with the
     bound version and definition, the abstract step's `role` and `start`, and flat bindings
     from the abstract step's own wires, the binding's wires and `incoming`.
   - **`AbstractStepUse`, bound to a Workflow version:** treated as a `SubWorkflowUse` of that
     version at the flat key, whose wires are the abstract step's own plus the binding's, by the
     bound Workflow's declared input names (step 3). It is one more level of depth.
   - **`AbstractStepUse`, unbound and required:** `DEFINITION_INVALID` ("Abstract step
     'produce' of ‹Develop a result› is not bound").
   - **`AbstractStepUse`, unbound and optional:** the placement is **absent**. It makes no flat
     step, no waiting card and no skip decision; `produced[key]` is `Absent`.
6. **Absence propagates, and only optional things go.** A wire or export whose source is
   absent carries `Absent`. An absent wire into an **optional** slot is dropped. An absent wire
   into a **required** slot is `DEFINITION_INVALID` ("required input 'examples' of
   'develop.produce' reads 'develop.examples', which is absent"). An export of an absent part
   exports `Absent` inside the walk, so a parent that reads it follows the same rule. A stored
   declared input whose destination is in an absent placement, or nowhere in the plan, is
   `DEFINITION_INVALID`; so is its default, which goes with it. An outcome condition whose
   source is absent is `DEFINITION_INVALID`: a promised outcome is never removed silently.
   **At the public boundary:** after every parent read and outcome condition is resolved,
   absent exports are left out of the public `FlatTree.exports`, which stays
   `Mapping[str, FlatSource]`. So `workflow_declarations._exports`
   (`declarations/workflow_declarations.py:229`) and every other reader see only present parts,
   and the Workflow's output declarations list no absent export.
7. **Every incoming wire is consumed.** After the walk, an incoming wire no flat step took is
   `DEFINITION_INVALID`, naming its site.
8. **Depth.** Every expanded Workflow edge counts one level: a `SubWorkflowUse` and an abstract
   step bound to a Workflow. The default `maximum_workflow_depth` of 3 holds: Modelling mode →
   Annotation mode → Develop a result → Select similar examples is three.

The plan stays a pure function of the pinned versions (P-13, invariant 6).

Additive fields on the flat plan, which module C reads (`rule.shared-interface-changes`: the
E1 build tells module C's owner):

```python
@dataclass(frozen=True, slots=True)
class AbstractOrigin:
    workflow: VersionRef
    """The Workflow version that places the abstract step."""
    key: str
    """Its key there."""

class FlatStep:  # existing fields unchanged
    abstract: AbstractOrigin | None = None
    """For a step that fills an abstract step: which one. The view and the graph use it."""
    binding_sites: Mapping[str, BindingSite] = MappingProxyType({})
    """For each input binding: where it is written, so problems point at their file (AU-6)."""

class FlatTree:  # today's FlatWorkflow without `workflow`
    resolved_outcomes: tuple[ResolvedOutcome, ...] | None
    """This ADR's D7; replaces `outcome_conditions`."""
    exports: Mapping[str, FlatSource]
    """Unchanged type: an absent export is left out (D5 step 6), so `Absent` never leaves the
    walk."""
```

`FlatWorkflow.placement(step)` is unchanged: the innermost Workflow around a filled abstract
step is the skeleton, which places it.

### D6 · One typed fit rule, and what must be covered (E6)

- **Wiring fit.** Every flat binding of the flattened draft is checked with ADR-0032 D7: the source step's
  output declaration for the part, offered as all the types it may produce, must be taken by the
  target's input declaration (`fitting.takes(fitting.offered_output(output.produces), input,
  types)`). This replaces the value-kind overlap (`workflow_rules.py:225`). Declarations come
  from `step_declarations` (derived for old steps), so every step has them. A wire from
  `@fork_point` stays exempt from the static check (`workflow_rules.py:212`); the runtime
  boundary checks it, as today.
- **Coverage, by input target** (`input_target` and `fitting.default_of` stay the owners):
  - a required **slot** is wired, a **stored** declared input of the flattened Workflow or of a
    Workflow around its step, or defaulted (the step's default or a Workflow's at that
    destination): W-7 as amended (option B), now on the flat plan. Derived declarations do not
    count, so the check can't satisfy itself;
  - a **parameter** keeps today's rule: a value, a default or a stored declared input, checked
    when the Run is prepared;
  - a **binding** is not checked here: selectors read the Thread's context, and readiness
    checks it at the start, as today (RG's renderer reads subject and source this way,
    `server/seed/rg/items/steps/render-the-regests.json:7`).
- **The review-chain rule** (`_review_branch_problems`) runs on the flat plan, so a review
  placed by an abstract step is in the chain.
- **Where problems are reported.** At a binding of the draft's own file: there. At a binding
  inside a nested version: at the draft's use that made the combination, with the inner site
  (`BindingSite`) in the message, because each nested version passed its own validation alone.
- **Types for validation.** `DefinitionContext` gains `types: TypeModel`: the type model of the
  content version being validated (the read `prepare` uses, `process_contracts.type_model`). A
  library is validated with the core vocabulary's.
- **Old versions** keep their validity (invariant 5: checked at their commit). The rule applies
  to new versions. **Known migration case:** Modelling mode wires `slice.slice`
  (`dmwp:OntologySlice`, `steps/select-the-ontology-slice.json:6`, its own base,
  `dmw-process.ttl:767`) into the `slice` slots of plan and propose, which accept `text`
  (`steps/plan-the-model-change.json:26`, `steps/propose-the-model-change.json:38`). ADR-0032 D7 refuses
  that. Fix in content, not in the rule: new versions of the consuming steps declare `slice` as
  `dmwp:OntologySlice` in `declared_inputs`, before any new Modelling mode version. The E1
  build runs the rule over every current library and RG Workflow and lists each that would
  fail, with its fix (`ratchet-baselines` if one can't be fixed in the package).
- **Not in E6:** the tool-step check (`tool_step_checks.py`, subset rule), the tool turn's
  output check and the web app's port check stay as they are; ADR-0032's Consequences keep
  them as a follow-up.

### D7 · Nested outcomes

An outcome condition may name a `SubWorkflowUse` key; `part` then names one of its exports.
`ChoiceMade` gains an optional `part` (`KeyName | None`, left out when unset), required when
`step` names a sub-workflow use: the export holding the person's choice. Stored conditions keep
their `KeyName`s (`workflow_outcomes.py:26`, `:36`, `:45`). Flattening resolves them:

```python
@dataclass(frozen=True, slots=True)
class ResolvedOutcome:
    condition: OutcomeCondition
    """As the Workflow declares it; what reports show."""
    step: FlatStepKey
    """The flat step whose recorded output it reads."""
    part: str
    """That step's part: the export's inner part, or `choice` for a step's choice."""
```

- The kind check uses declared types: `check_passes` reads a part that gives only
  `dmwp:CheckReport`, `change_set_merged` one that gives only `dmwp:ChangeSet`, `choice_made` a
  person step's choice part.
- **Module C:** `WorkflowOutline.outcome_conditions` (`threads/domain/path_types.py:78`) becomes
  `outcomes: tuple[ResolvedOutcome, ...] | None`, filled from `flat.resolved_outcomes` in
  `threads/services/turns/outlines.py:122`. The evaluator (`threads/domain/workflow_outcome.py`)
  reads `outcome.step` and `outcome.part` instead of the condition's own key. `ConditionOutcome`
  keeps `condition` as declared, so the API's outcome body and the web app's outcome view do not
  change. `thread_status.py:189` passes the new field.

### D8 · Vocabulary and graph

Proposed names, for the core vocabulary owner's naming review (`dmw-process` 1.2.0, additive):

| Concept | Proposal's candidate | Recommended | Why |
|---|---|---|---|
| A placement with no definition | `DefinitionSlot` | `dmwp:AbstractStep` ⊑ `dmwp:WorkflowStep` | "Slot" is already DMW's word for a step's input (W-4; `dmwp:hasSlot`, "input slot", "Eingang"). The Wings workflow system (Gil et al., 2011) calls a template step typed by a component class an abstract component, specialised to a concrete one. |
| Which definitions may fill it | — | `dmwp:acceptsDefinition` (AbstractStep → `owl:Class`) | Beside `dmwp:valueType`, but for definitions, never data. |
| The binding at a use | — | `dmwp:DefinitionBinding`, from the sub-workflow's step by `dmwp:hasDefinitionBinding` | A node, so its own wiring has a subject for its `wfdesc:DataLink`s. |
| Which abstract step it fills | — | `dmwp:bindsAbstractStep` | |
| The bound definition | `bindsDefinition` | `dmwp:bindsDefinition` ⊑ `dmwp:pins` | Kept. `dmwp:usesDefinition` has the domain `dmwp:WorkflowStep` (`dmw-process.ttl:1200`); reusing it would type the binding as a step. |

- German labels: "abstrakter Schritt", "Definitionsbindung". The scope note of
  `dmwp:AbstractStep` tells it apart from the annotation `dmwp:abstract`, which marks a class
  without direct instances.
- **Projection** (`graph/item_triples.py`, `_workflow`): an abstract step is a
  `dmwp:WorkflowStep, dmwp:AbstractStep` with `dmwp:acceptsDefinition`, `schema:valueRequired`,
  `dmwp:stepRole`, `dmwp:startMode`, its label and description as parameters' are projected
  (V22), and its DataLinks; it has no `dmwp:usesDefinition`. A binding is
  `<use>/definitions/<key>` with `dmwp:bindsAbstractStep` (the child version's
  `<…>/steps/<key>`) and `dmwp:bindsDefinition`. Its wiring and a use's parent wiring are
  `wfdesc:DataLink`s into `<…>/inputs/<name>`, as step inputs are.
- **Shapes.** `dmwpc:WorkflowStepCardinality`
  (`seed/library/items/shapes/dmw-process-cardinalities.ttl:97`) keeps its key, plan, role and
  start constraints. Its `usesDefinition` constraint becomes an `sh:xone` of two node shapes:
  *concrete*, exactly one `dmwp:usesDefinition` and not a `dmwp:AbstractStep`; *abstract*, a
  `dmwp:AbstractStep` with at least one `dmwp:acceptsDefinition` and no `dmwp:usesDefinition`.
  A new `dmwpc:DefinitionBindingCardinality` gives a binding exactly one `bindsAbstractStep` and
  one `bindsDefinition`, whose value is a step or Workflow version. **PS-6**
  (`dmw-process-shapes.ttl:154`, no orphans) lists the pin properties it follows (`:176`); it
  gains `dmwp:bindsDefinition`, and a binding reaches its Workflow's lifecycle through
  `^dmwp:hasDefinitionBinding/p-plan:isStepOfPlan`.
- **Read back** (`graph/declaration_reader.py`): `PlacedStep` (`:75`, `definition: Iri`, read
  from `usesDefinition` at `:145`) becomes the union `PlacedStep | PlacedAbstractStep`, where
  `PlacedAbstractStep` has `key`, `accepts`, `required`, `role`, `start`, `label`,
  `description` and `wires` (its own `input_bindings`). A sub-workflow's `PlacedStep` gains `bindings: tuple[PlacedBinding, ...]`
  (abstract key, definition, wires) and `wires` (its parent wiring). The round trip reads every
  field back losslessly (V22).
- The vocabulary and shapes change in the same commit as the code (`ontology-moves-with-dmw`).

### D9 · What stays forbidden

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

### D10 · The skeleton the acceptance case uses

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

- Wiring inside it: `produce.examples ← examples.examples` (an optional slot of every bound
  producer); `check.candidate ← produce.result`; `review.input ← produce.result`; exports
  `result ← review.result`, `report ← check.report`, `comment ← review.comment`.
- The proposal's `context` and `postprocess` slots are not abstract steps. Context steps are
  ordinary steps before the skeleton use, wired in by D2. A producer with consolidation binds
  `produce` to a two-step Workflow (draft → consolidate). That keeps the skeleton to four
  placements and needs no fallback wiring. `revise` is the talk the review offers (TA-2).
- Start modes are the skeleton's: all `automatic`, as decision 5A asks (§0.3).

## Interface ledger

Every shared type or signature E1 and E6 change. Each owner is told before the change
(`rule.shared-interface-changes`).

| Owner | What changes | Readers to update |
|---|---|---|
| B `workflows.py` | `AbstractStepUse`; `SubWorkflowUse.input_bindings`, `.definitions`; `DefinitionBinding`; `WorkflowStep` has three variants; `is_abstract` | every `isinstance(…, SubWorkflowUse)` and two-variant `match`: `content/conflicts/item_usage.py:149` (assumes a non-`StepUse` has `.workflow`), `graph/item_triples.py:324`, `workflow_rules.py`, `declarations/workflow_declarations.py`; pins found by `definition_references.structured_references` (`definition_references.py:153`), which walks nested typed fields |
| B `workflow_outcomes.py` | `ChoiceMade.part` | `graph/outcome_triples.py`; web decoder |
| B `translations.py` | `Translation.abstract_steps` | web decoder; Workflow editor |
| B `flattening.py` | `FlatTree`, `flatten_draft`, `FlatStep.abstract`, `.binding_sites`, `resolved_outcomes`, `ResolvedOutcome`, `Absent`, `BindingSite` | module C outlines and evaluator (this ADR's D7) |
| B `definition_context.py` | `DefinitionContext.types` | each place that builds one |
| B `declarations/fitting.py` | `definition_fits`; `DisabledCode.ABSTRACT_WORKFLOW` | `prepare`; the web app's disabled-reason words (EN, DE) |
| B `process_listing.py` | `WorkflowListingEntry.abstract` | web library and start dialog |
| B `graph/` | projection, shapes, PS-6, `PlacedAbstractStep`, `PlacedBinding` | process graph reads, round-trip test |
| C `threads/` | `WorkflowOutline.outcomes`; evaluator reads flat step and part | `thread_status.py:189` |
| web app | `frontend/src/api/content/authoring/processContentDecoders.ts:156`, `:168` decode and encode the new `SubWorkflowUse` fields, `AbstractStepUse`, `ChoiceMade.part` and the translations; the editor keeps what it does not edit (ADR-0032 D8); the graph model (P-14) resolves bound definitions like sub-workflows | no new screen |

## Acceptance case

Fictional data, a disposable test database. Each "refused" names the path and the reason. Each
case fails before the change and passes with it, except 11 (bytes), which must pass both.

1. **One skeleton, two uses.** Annotation mode binds all four abstract steps; Draft the
   questions binds three and leaves `examples` unbound. Annotation mode flattens to
   `develop.examples.*`, `develop.produce` (the annotate step), `develop.check`,
   `develop.review`, `save_annotations`. Draft the questions has no `develop.examples` step,
   no waiting card and no skip entry in a Run.
2. **The canonical pair.** Modelling mode nests Annotation mode (which nests the skeleton) and
   its own skeleton use for the proposal. Both flatten, and the annotation and proposal
   producers sit at `annotation.develop.produce` and `develop.produce`.
3. **The skeleton saves alone; an unbound use does not.** "Develop a result" passes D4's
   structural layer. A use of it that leaves `produce` unbound is refused (B-1).
4. **Different values per use.** Annotation mode's `count` is 5 and Modelling mode's is 3, set as
   declared-input defaults at nested destinations. One Run of Modelling mode prepares both.
5. **Parent wiring, two levels deep.** Modelling mode wires Draft the questions' `intent` from
   its `intent` step; inside, the destination is the skeleton's `produce.intent`. The flat step
   `questions.develop.produce` reads Modelling mode's `intent`. A Run asks for the intent once.
6. **Collisions and leftovers.** A second wire to the same destination, a wire to an input the
   skeleton wires, and a wire nothing consumes are each refused.
7. **Only slots.** A wire to a tool parameter or to a Thread-binding input is refused (B-4).
8. **Absence.** With `examples` unbound, the producer's optional `examples` slot is simply
   unwired. A fixture whose producer requires `examples` is refused. An outcome condition on the
   absent part is refused, and so is a stored declared input with a default at a destination
   inside it. A fixture skeleton that exports `examples` loses that export in Draft the
   questions: a Workflow nesting Draft the questions that reads it optionally is valid, its
   flat plan's exports and Draft the questions' output declarations list no `examples`, and a
   required read of it is refused.
9. **Typed fit (E6).** An output that may give annotations or instance data, wired to an
   annotations-only input, is refused; before E6 it passes, because the kinds overlap. Binding
   `review` to an agent step is refused (B-2); binding a talk step anywhere is refused (B-3).
10. **Forbidden at run time.** A start value named after an abstract step, holding a step or
    Workflow reference, is refused as `unknown_input`, and the Run's plan is the pinned one.
    "Develop a result" is not offered as an entry point, and starting it is refused
    (`abstract_workflow`).
11. **Bytes.** Every existing Workflow file in the library and the RG seed parses and writes back
    byte for byte.
12. **O3, a rule-based producer fits the extraction unit.** The fixture's extraction unit binds
    `produce` to the agent step that extracts instance data: valid. A fictional tool step whose
    tool gives `instance_data` from fixed rules, bound in its place: valid, with the same check
    and review. A tool step that gives `text`: refused, because the check takes only
    `dmwp:ExtractionResult`. The tool step is test data only; nothing is built for mapping.
13. **Versions.** A second skeleton version with a changed check wiring leaves Annotation mode,
    which pins the first, unchanged: same flat plan, and a Run started before keeps its plan.
14. **Nested outcomes.** Modelling mode declares `check_passes` on the nested `annotation` use's
    `report` export. It validates, and a Run's outcome reads the nested check's report; the
    outcome body still shows the condition as declared.
15. **Graph.** The process graph holds `dmwp:AbstractStep`, `dmwp:DefinitionBinding` and
    `dmwp:bindsDefinition`, conforms to the amended shapes, and PS-6 finds a step pinned only
    through a binding. The declarations read back from the graph equal the files, abstract
    steps' own wires and bindings' wires included.
16. **Tonight's workaround is no longer needed** (the Workflows lead, 2 Nov). Today a nested step
    can't bind a parent's or a sibling's output (`flattening.py:221`), and no selector reads an
    earlier step (`SelectorKind`, `selectors.py:44`). So tonight's "Draft the questions" `draft` step, nested in
    Modelling mode and in Competency questions, reads the intent and the reviewed annotations
    from its Run with `read_thread_entries`, and in Modelling mode "Annotation (new)" holds the
    intent step so that `propose` can bind its export. With E1, Draft the questions stores the
    declared inputs `intent` and `annotations`; Modelling mode wires them from its own `intent`
    step and its `annotation` use's export, and Competency questions wires `intent` from its own.
    The `draft` turn's frozen input then holds both as wired inputs, with no
    `read_thread_entries` call for them, and the intent step sits in Modelling mode itself, as
    §0.4 lists it.

## Consequences

- Annotation, question drafting, modelling and the extraction unit share one visible
  orchestration. A change to it is one new skeleton version and explicit repins, not edits to
  five copied chains (WI-3.1, WI-3.4).
- The runner, the decision function T-7, readiness, sessions, talk (TA-2 reads flat bindings)
  and batches see ordinary flat steps and are unchanged, except the outcome evaluation (this
  ADR's D7).
- Draft the questions nested in Modelling mode can read the intent and the reviewed
  annotations (D3), which today's format can't express.
- A review placed after a composite producer reviews a tool's output (consolidate), so TA-2
  offers no talk there. Carrying the producing turn through tool steps is E2's job, designed
  separately tonight; E1 does not depend on it for Annotation mode or Modelling mode's
  producer.
- **Build scope (E1 + E6, one package):** the ledger above. Size, an estimate, not measured:
  about 700 lines of code and 450 of tests; one Opus lead, about 6 hours with its sol-loop.
- **After it:** the consuming steps' `slice` declarations (D6), then proposal CS-1 moves the five
  roots onto the skeleton as new versions, in DMW, as library content. Old versions keep running.
  CS-1 also removes tonight's workaround (acceptance 16): `draft` stops reading the intent and the
  annotations with `read_thread_entries`, and the intent step moves out of "Annotation (new)"
  into Modelling mode.
- The process assistant's authoring skill learns abstract steps and bindings (R6), so an
  agent can propose a specialisation.
- **Mechanical guard (proposal):** a `check-one-owner` rule that no code under
  `content/process/` outside `declarations/fitting.py` compares value-kind sets
  (`isdisjoint`, `issubset`) to decide a fit; `tool_step_checks.py` is its baseline entry.
- **Risk:** the stricter wiring rule refuses some current Workflows' next version (D6's slice
  case is one). The build lists them before merging.

## Questions

None for Johannes. Decided here within the design lead's authority, provisional:

- Start modes are the skeleton's; a binding cannot override one. No section 0 Workflow needs an
  override; `DefinitionBinding` is an object, so a `start` can be added later without a format
  change.
- Abstract steps declare no port types of their own (no type parameters). D1 types them by
  `accepts` and by the wiring around them, which every binding checks; O3 is met that way. A
  typed `expects` can be added when a picker needs to filter by ports (WI-12.5).

For the core vocabulary owner: the names in D8.

## Synthesis

Drafted by the design lead (Opus) from the proposal's §3.2, §10.2 and §10.4, without separate
candidate runners; the brief allowed two shapes in one document. A is the proposal's 1A, made
concrete. From B: none of its mechanism; its point that specialisations should be findable
became D8's reverse lookup through `dmwp:bindsAbstractStep`. Taken from the proposal: the
four-placement subset of its six slots, its D11 boundary and its acceptance idea ("one skeleton
version is used by annotation and modelling with different producer/check/review pins and
counts"). Changed from the proposal: "slot" became "abstract step" (naming clash, D8);
`context` and `postprocess` are not abstract steps (D10); values keep the existing
declared-input defaults instead of a new parent value binding (D3).

**Review r1** (Sol, gpt-6.1-sol, high, task `9ddea1bd`, on `a6774dd55`): block, with seven P1s
and one P2, all taken. D4 is new (validation of an abstract Workflow apart from a concrete one).
D5 now resolves wires where they are written, carries them by absolute destination, refuses
collisions and leftovers, and propagates absence. B-4 restricts wiring to slots. D6 states
coverage per input target and the slice migration. D7 gives the resolved-outcome contract and
module C's changes. D8 amends the placement shape, the reader and PS-6. The ledger and the
acceptance witnesses are new; the old acceptance claim "before E6 both pass" was wrong for a
pure instance-data wire and is replaced by the overlapping-union case.

**Review r2** (Sol, fix check, task `24362fc0`, on `542b235fe`): six of the seven closed; absence
at the public export boundary still open. Closed with the reviewer's own text in D5 step 6 and
`FlatTree.exports`, with acceptance 8 extended. Its non-blocking points are taken too:
`PlacedAbstractStep.wires`, "D7" qualified as ADR-0032's or this ADR's, and witnesses for
defaults and exported absence. The reviewer confirmed O3: `instance_data` already maps to
`dmwp:ExtractionResult` (`datatypes/base_types.py:143`), so no mapping code is needed. Per
template.code-review, the design lead hands off after this second blocking fix check; a third
round was not run. Acceptance 16 (tonight's workaround) came after r2, from the Workflows lead.
