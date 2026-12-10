"""The triples of one process item version in the process ontology (process-governance.md
PG-1, PG-2). Pure: they depend only on the version (its reference and parsed content) and the IRI
base, so they are cached per blob and a new commit rebuilds only changed items.

No blank nodes: every node is an IRI built from the version's IRI (K-4), so the bytes are
canonical without a blank-node algorithm. Each node gets only its most specific DMW class:
the classes the vocabulary puts it under, the aligned standard classes included, are derived
with OWL 2 RL by whoever reads it, and an export materialises them (VR-7). Each item is
also the class of its versions (OWL 2 punning), a subclass of its kind's class, and an
item's `kind_of` makes it `rdfs:subClassOf` the more general item, so `?v a <item>` finds the
versions of every kind of it (processes.md P-19). A step definition takes its slots with
`dmwp:hasSlot` and gives its outputs with `wfdesc:hasOutput`;
P-Plan's variable properties stay on workflow steps, whose domain they are (VR-4). A
workflow step has its start mode and step role (V22), a person step its response kind, a
corpus import its mode and an artifact its media type. Declared inputs and outputs, and a
tool's interface, are `declaration_triples.py`'s, a tool version's facts `tool_triples.py`'s,
every exact version an item pins `pin_triples.py`'s, a Workflow's outcome conditions
`outcome_triples.py`'s;
this adds only what no declaration says. What
depends on more than the version (the module, curators, the change context) is added by
`process_graph.py`. The quads sit in the version's own named graph.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.content.process.artifacts import (
    ArtifactContent,
)
from dmw.content.process.bindings import project_bindings_of
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.definition_files import kind_of_field, lifecycle_field
from dmw.content.process.graph.binding_triples import (
    bind_target,
    project_bindings,
    selector_bindings,
)
from dmw.content.process.graph.board_triples import work_board
from dmw.content.process.graph.content_digests import content_digest
from dmw.content.process.graph.declaration_triples import (
    choice_option_statements,
    declaration_statements,
    llm_requirements_statements,
)
from dmw.content.process.graph.item_classes import (
    KIND_CLASSES,
    LIFECYCLE_STATES,
    PROPOSAL_CLASSES,
    WORK_AREAS,
)
from dmw.content.process.graph.item_terms import (
    ANNOTATION_DESTINATION_CLASSES,
    IMPORT_MODES,
    MEDIA_TYPES,
    RESPONSE_KINDS,
    SESSION_MODES,
    START_MODES,
    STEP_ROLES,
    item_kind_class,
    project_types,
    version_class,
)
from dmw.content.process.graph.outcome_triples import outcome_statements
from dmw.content.process.graph.pin_triples import pin_statements
from dmw.content.process.graph.tool_triples import tool_facts
from dmw.content.process.graph.version_triples import VersionTriples
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.lifecycle import NO_REPLACEMENT, lifecycle_of
from dmw.content.process.prompts import PromptContent
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.step_responses import ReviewOutputResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationsOutput,
    ChangeSetOutput,
    HumanStepDefinition,
    InstanceDataOutput,
    StepContent,
)
from dmw.content.process.tool_steps import (
    BuiltinToolRef,
    CorpusProposalTarget,
    ToolStepDefinition,
)
from dmw.content.process.tools import ToolContent
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.work_items.boards import WORK_BOARD_SCHEMA, WorkBoard
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    AbstractStepUse,
    StepUse,
    SubWorkflowUse,
    WorkflowContent,
)
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.instance_iris import workflow_step_of
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import (
    DCAT,
    DCTERMS,
    OWL,
    P_PLAN,
    PROV,
    RDFS,
    SCHEMA,
    WFDESC,
    XSD_BOOLEAN,
)
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from collections.abc import Set as AbstractSet

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import OutputContract
    from dmw.content.process.workflows import InputBinding
    from dmw.kernel.instance_iris import InstanceIris

_TRUE: Final = Literal("true", XSD_BOOLEAN)
_FALSE: Final = Literal("false", XSD_BOOLEAN)


def item_version_quads(version: ProcessItemVersion, iris: InstanceIris) -> tuple[Quad, ...]:
    """The version, its item's state, and everything it pins, binds, exports and proposes,
    in the version's own named graph, so the quads depend on nothing but the version."""
    return _version_quads(version, iris, described=True)


def pinned_version_quads(version: ProcessItemVersion, iris: InstanceIris) -> tuple[Quad, ...]:
    """A version an item pins that no module's tree holds, such as an older step: what its
    pinners follow, the roles and items it reads and what it pins in turn, without its digest
    or its item's state. So the shapes judge only the versions the graph describes, and the
    item's version in the tree gives the item's state (`tool_triples.py` does the same for a
    tool)."""
    return _version_quads(version, iris, described=False)


def _version_quads(
    version: ProcessItemVersion, iris: InstanceIris, *, described: bool
) -> tuple[Quad, ...]:
    subject = iris.item_version(version.reference)
    triples = VersionTriples(subject)
    item = iris.item(version.reference.item_id)
    content = version.content
    triples.types(
        subject, version_class(content), *(Iri(iri) for iri in project_types(content)), item
    )
    triples.add(subject, DMWP.term("versionOf"), item)
    triples.add(subject, SCHEMA["name"], Literal(content.name))
    description = _description(content)
    if description:
        triples.add(subject, SCHEMA["description"], Literal(description))
    if isinstance(content, (WorkflowContent, StepContent, ToolContent)):
        for language, translation in (content.translations or {}).items():
            triples.add(subject, SCHEMA["name"], Literal(translation.name, language=language))
            triples.add(
                subject, SCHEMA["description"], Literal(translation.description, language=language)
            )
    if described:
        triples.add(subject, DMWP.term("contentDigest"), Literal(content_digest(content)))
        _item_state(triples, item, content, iris)
    match content:
        case WorkflowContent():
            _workflow(triples, subject, content, iris)
        case StepContent():
            _step(triples, subject, content, iris)
        case ToolContent():
            tool_facts(triples, subject, content)
        case SkillContent():
            _skill(triples, subject, content, iris)
        case ArtifactContent():
            _artifact(triples, subject, content, iris)
        case _:
            pass
    pin_statements(triples, subject, content, iris)
    return tuple(triples.quads)


def _artifact(
    triples: VersionTriples, subject: Iri, content: ArtifactContent, iris: InstanceIris
) -> None:
    triples.add(subject, DCTERMS["format"], MEDIA_TYPES[content.media_type])
    for source in content.derived_from:
        triples.add(subject, PROV["wasDerivedFrom"], iris.version_reference(source))
        _version_of(triples, source, iris)
    bindings = project_bindings_of(content)
    if bindings is not None:
        project_bindings(triples, subject, bindings, iris)
    if content.schema_name == WORK_BOARD_SCHEMA:
        work_board(triples, subject, WorkBoard.model_validate(content.content))


def _description(content: ProcessContent) -> str | None:
    match content:
        case StepContent(definition=definition):
            return definition.description
        case (
            WorkflowContent()
            | ToolContent()
            | SkillContent()
            | LabelListContent()
            | PromptContent()
            | ArtifactContent()
        ):
            return content.description
        case _:
            return None


def _item_state(
    triples: VersionTriples, item: Iri, content: ProcessContent, iris: InstanceIris
) -> None:
    lifecycle = lifecycle_of(lifecycle_field(content))
    triples.types(item, DMWP.term("Item"), OWL["Class"])
    # The item is the class of its versions, so it is a subclass of the class all of them
    # are (ADR-0038, audit F22); each version states its own (`version_classes`).
    triples.add(item, RDFS["subClassOf"], item_kind_class(content))
    general = kind_of_field(content)
    if general is not None:
        # The item is the class of its versions; a more specific kind is its subclass (P-19).
        reference = VersionRef.parse(general)
        general_item = iris.item(reference.item_id)
        general_version = iris.item_version(reference)
        triples.add(item, RDFS["subClassOf"], general_item)
        triples.types(general_item, OWL["Class"])
        triples.types(general_version, general_item)
        triples.add(general_version, DMWP.term("versionOf"), general_item)
    triples.add(item, DMWP.term("lifecycle"), LIFECYCLE_STATES[lifecycle.state])
    if lifecycle.state.ended:
        triples.add(item, OWL["deprecated"], _TRUE)
    if lifecycle.reason is not None:
        triples.add(item, DMWP.term("lifecycleReason"), Literal(lifecycle.reason))
    if lifecycle.replaced_by == NO_REPLACEMENT:
        triples.add(item, DMWP.term("noReplacement"), _TRUE)
    elif lifecycle.replaced_by is not None:
        triples.add(item, DCTERMS["isReplacedBy"], iris.item(ItemId.parse(lifecycle.replaced_by)))


def _version_of(triples: VersionTriples, text: str, iris: InstanceIris) -> None:
    """`dmwp:versionOf` for a source that is an item version, so questions find what was
    made from any version of an item (PCQ-9)."""
    try:
        reference = VersionRef.parse(text)
    except DmwError:
        return
    version = iris.item_version(reference)
    item = iris.item(reference.item_id)
    triples.types(item, OWL["Class"])
    triples.types(version, item)
    triples.add(version, DMWP.term("versionOf"), item)


def _workflow(
    triples: VersionTriples, subject: Iri, workflow: WorkflowContent, iris: InstanceIris
) -> None:
    if workflow.theme is not None:
        triples.add(subject, DCAT["theme"], WORK_AREAS[workflow.theme])
    if workflow.proven is not None:
        triples.add(subject, DMWP.term("proven"), _TRUE if workflow.proven else _FALSE)
    previous: Iri | None = None
    for use in workflow.steps:
        step_use = workflow_step_of(subject, use.key)
        # Its most specific DMW class only (VR-7): an abstract step is a `dmwp:AbstractStep`.
        placement = "AbstractStep" if isinstance(use, AbstractStepUse) else "WorkflowStep"
        triples.types(step_use, DMWP.term(placement))
        triples.add(step_use, P_PLAN["isStepOfPlan"], subject)
        triples.add(step_use, DMWP.term("key"), Literal(use.key))
        if previous is not None:
            triples.add(step_use, P_PLAN["isPrecededBy"], previous)
        previous = step_use
        triples.add(step_use, DMWP.term("stepRole"), STEP_ROLES[use.role])
        match use:
            case StepUse():
                triples.add(step_use, DMWP.term("startMode"), START_MODES[use.start])
                _wires(triples, subject, step_use, use.input_bindings, input_vars=True)
            case SubWorkflowUse():
                _wires(triples, subject, step_use, use.input_bindings or {}, input_vars=True)
                _definition_bindings(triples, subject, step_use, use, iris)
            case AbstractStepUse():
                _abstract_step(triples, subject, step_use, use)
    declared = declaration_statements(
        subject, workflow.declared_inputs or (), (), translations=workflow.translations
    )
    for statement in declared:
        triples.add(*statement)
    for statement in outcome_statements(subject, workflow.outcome_conditions or ()):
        triples.add(*statement)
    for name, export in sorted(workflow.exports.items()):
        exported = _parameter(triples, subject.child("exports", name), name)
        triples.add(subject, DMWP.term("exports"), exported)
        producer = workflow_step_of(subject, export.from_step)
        source = producer.child("outputs", export.part)
        _data_link(triples, exported.child("link"), source, exported, export.part)
        triples.add(source, P_PLAN["isOutputVarOf"], producer)
    for entry in workflow.derived_from_thread_entries:
        triples.add(subject, PROV["wasDerivedFrom"], iris.thread_entry(entry))
    _derived_from(triples, subject, workflow.derived_from_workflows, iris)


def _derived_from(
    triples: VersionTriples, subject: Iri, sources: tuple[VersionRef, ...], iris: InstanceIris
) -> None:
    """The exact versions a Workflow or step version was derived from (P-16, FR-WF-7)."""
    for reference in sources:
        target = iris.item_version(reference)
        item = iris.item(reference.item_id)
        triples.add(subject, PROV["wasDerivedFrom"], target)
        triples.types(item, OWL["Class"])
        triples.types(target, item)
        triples.add(target, DMWP.term("versionOf"), item)


def _wires(
    triples: VersionTriples,
    workflow: Iri,
    holder: Iri,
    bindings: Mapping[str, InputBinding],
    *,
    input_vars: bool,
) -> None:
    """Each wire a placement or a definition binding holds: a `wfdesc:DataLink` into
    `<holder>/inputs/<name>` from the earlier step's output. A workflow step also has the
    sink as its `p-plan:hasInputVar`; a definition binding is no step, so it has none."""
    for name, binding in sorted(bindings.items()):
        sink = _parameter(triples, holder.child("inputs", name), name)
        if input_vars:
            triples.add(holder, P_PLAN["hasInputVar"], sink)
        if binding.from_step == FORK_POINT_STEP:
            continue  # bound to the fork point: no step of this Workflow produces it
        producer = workflow_step_of(workflow, binding.from_step)
        source = producer.child("outputs", binding.part)
        _data_link(triples, sink.child("link"), source, sink, binding.part)
        triples.add(source, P_PLAN["isOutputVarOf"], producer)


def _abstract_step(
    triples: VersionTriples, workflow: Iri, step_use: Iri, use: AbstractStepUse
) -> None:
    """An abstract step: what may fill it, its contract and its own wires, but no definition
    (ADR-0043 D8)."""
    triples.add(step_use, DMWP.term("startMode"), START_MODES[use.start])
    for accepted in use.accepts:
        triples.add(step_use, DMWP.term("acceptsDefinition"), Iri(accepted))
    triples.add(step_use, SCHEMA["valueRequired"], _TRUE if use.required else _FALSE)
    triples.add(step_use, SCHEMA["name"], Literal(use.label))
    if use.description:
        triples.add(step_use, SCHEMA["description"], Literal(use.description))
    _wires(triples, workflow, step_use, use.input_bindings, input_vars=True)


def _definition_bindings(
    triples: VersionTriples,
    workflow: Iri,
    step_use: Iri,
    use: SubWorkflowUse,
    iris: InstanceIris,
) -> None:
    """What a sub-workflow use fills the nested version's abstract steps with: a node per
    binding, so its own wires have a subject (ADR-0043 D8)."""
    nested = iris.item_version(VersionRef.parse(use.workflow))
    for key, binding in sorted((use.definitions or {}).items()):
        node = step_use.child("definitions", key)
        triples.types(node, DMWP.term("DefinitionBinding"))
        triples.add(node, DMWP.term("key"), Literal(key))
        triples.add(step_use, DMWP.term("hasDefinitionBinding"), node)
        triples.add(node, DMWP.term("bindsAbstractStep"), workflow_step_of(nested, key))
        _wires(triples, workflow, node, binding.input_bindings or {}, input_vars=False)


def _data_link(triples: VersionTriples, link: Iri, source: Iri, sink: Iri, part: str) -> None:
    """A step use's input or a Workflow's export fed from an earlier step's output part."""
    _parameter(triples, source, part)
    triples.types(link, WFDESC["DataLink"])
    triples.add(link, WFDESC["hasSource"], source)
    triples.add(link, WFDESC["hasSink"], sink)


def _parameter(
    triples: VersionTriples, parameter: Iri, name: str, *, required: bool | None = None
) -> Iri:
    """An input or output definition; what fills it (a binding, a data link) is not one."""
    triples.types(parameter, DMWP.term("Parameter"))
    triples.add(parameter, DMWP.term("key"), Literal(name))
    if required is not None:
        triples.add(parameter, SCHEMA["valueRequired"], _TRUE if required else _FALSE)
    return parameter


def _step(triples: VersionTriples, subject: Iri, step: StepContent, iris: InstanceIris) -> None:
    definition = step.definition
    _derived_from(triples, subject, step.derived_from_steps, iris)
    # A tool step's declarations need its tool, so they come with the pins.
    declarations = step_declarations(definition, None)
    if not isinstance(definition, ToolStepDefinition):
        for statement in declaration_statements(
            subject, declarations.inputs, declarations.outputs, translations=step.translations
        ):
            triples.add(*statement)
        for statement in llm_requirements_statements(subject, declarations.llm_requirements):
            triples.add(*statement)
    declared_inputs = {declaration.name for declaration in declarations.inputs}
    declared_outputs = {declaration.name for declaration in declarations.outputs}
    for name, slot in sorted(definition.slots().items()):
        parameter = subject.child("inputs", name)
        triples.add(subject, DMWP.term("hasSlot"), parameter)
        if name not in declared_inputs:  # its declaration, if any, writes its facts
            _parameter(triples, parameter, name, required=slot.required)
    match definition:
        case AgentStepDefinition():
            triples.add(subject, DMWP.term("sessionMode"), SESSION_MODES[definition.session.mode])
            selector_bindings(triples, subject, definition.placeholders, iris)
            _outputs(triples, subject, definition.output_part_kinds(), declared_outputs)
            _proposals(triples, subject, definition.output)
        case HumanStepDefinition():
            _human_step(triples, subject, definition, declared_outputs)
        case ToolStepDefinition():
            _tool_step(triples, subject, definition, iris)


def _human_step(
    triples: VersionTriples,
    subject: Iri,
    definition: HumanStepDefinition,
    declared_outputs: AbstractSet[str],
) -> None:
    _outputs(triples, subject, definition.output_part_kinds(), declared_outputs)
    response = definition.response
    triples.add(subject, DMWP.term("responseKind"), RESPONSE_KINDS[response.kind])
    for statement in choice_option_statements(subject, response, definition.translations):
        triples.add(*statement)
    reviewed = (
        definition.inputs.get(response.input)
        if isinstance(response, ReviewOutputResponse)
        else None
    )
    if reviewed is not None and set(reviewed.accepts) == {ValueKind.INSTANCE_DATA}:
        # A reviewed ABox is knowledge data, as the agent's own would be (K-1, K-9).
        triples.add(subject, DMWP.term("proposes"), DMWP.term("ExtractedStatements"))


def _tool_step(
    triples: VersionTriples, subject: Iri, definition: ToolStepDefinition, iris: InstanceIris
) -> None:
    reference = definition.tool_reference
    if isinstance(reference, BuiltinToolRef):  # an item tool is a pin (`pin_triples.py`)
        triples.add(subject, DMWP.term("usesBuiltInTool"), builtin_tool_iri(iris, reference))
    selector_bindings(triples, subject, definition.inputs, iris)
    if (propose := definition.propose) is not None:
        triples.add(subject, DMWP.term("proposes"), PROPOSAL_CLASSES[propose.target.kind])
        triples.add(subject, DMWP.term("proposesOutput"), Literal(propose.output))
        # The link form of the key: the output it names (F26), identified here, since an
        # unresolved tool pin or a pinned-only step has no declarations to identify it.
        output = _parameter(triples, subject.child("outputs", propose.output), propose.output)
        triples.add(subject, DMWP.term("proposesParameter"), output)
        if isinstance(propose.target, CorpusProposalTarget):
            triples.add(subject, DMWP.term("importMode"), IMPORT_MODES[propose.target.mode])


def _outputs(
    triples: VersionTriples, subject: Iri, names: Iterable[str], declared: AbstractSet[str]
) -> None:
    """The parts no declared output names; a declared one is its declaration's."""
    for name in sorted(set(names) - declared):
        output = _parameter(triples, subject.child("outputs", name), name)
        triples.add(subject, WFDESC["hasOutput"], output)


def _proposals(triples: VersionTriples, subject: Iri, output: OutputContract) -> None:
    if isinstance(output, ChangeSetOutput):
        for kind in output.allowed_item_kinds:
            triples.add(subject, DMWP.term("proposes"), KIND_CLASSES[kind])
    elif isinstance(output, InstanceDataOutput):
        triples.add(subject, DMWP.term("proposes"), DMWP.term("ExtractedStatements"))
    elif isinstance(output, AnnotationsOutput):
        triples.add(
            subject, DMWP.term("proposes"), ANNOTATION_DESTINATION_CLASSES[output.destination]
        )


def builtin_tool_iri(iris: InstanceIris, reference: BuiltinToolRef) -> Iri:
    """A built-in tool, by name and version: the same for every project (P-3)."""
    return iris.base.child("builtin-tools", reference.name, str(reference.version))


def _skill(triples: VersionTriples, subject: Iri, skill: SkillContent, iris: InstanceIris) -> None:
    for bundled in skill.files:  # a bundled tool is a pin (`pin_triples.py`)
        if isinstance(bundled, BundledArtifact):
            binding = subject.child("bindings", quote(bundled.path, safe=""))
            triples.types(binding, DMWP.term("Binding"))
            triples.add(subject, DMWP.term("binds"), binding)
            triples.add(binding, DMWP.term("key"), Literal(bundled.path))
            bind_target(triples, binding, bundled.artifact, iris)
