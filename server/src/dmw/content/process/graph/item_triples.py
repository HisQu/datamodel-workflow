"""The triples of one process item version in the process ontology (process-governance.md
PG-1, PG-2). Pure: they depend only on the version (its reference and parsed content) and the IRI
base, so they are cached per blob and a new commit rebuilds only changed items.

No blank nodes: every node is an IRI built from the version's IRI (K-4), so the bytes are
canonical without a blank-node algorithm. Each node gets only its most specific DMW class:
the classes the vocabulary puts it under, the aligned standard classes included, are derived
with OWL 2 RL by whoever reads it, and an export materialises them (VR-7). Each item is
also the class of its versions (OWL 2 punning), and an item's `kind_of` makes it
`rdfs:subClassOf` the more general item, so `?v a <item>` finds the versions of every kind of
it (processes.md P-19). A step definition takes its slots with `dmwp:hasSlot` and gives its
outputs with `wfdesc:hasOutput`;
P-Plan's variable properties stay on workflow steps, whose domain they are (VR-4). A
workflow step has its start mode and step role (V22). Declared inputs and outputs, and a
tool's interface, are `declaration_triples.py`'s; this adds only what no declaration says. What
depends on more than the version (the module, curators, the change context) is added by
`process_graph.py`. The quads sit in the version's own named graph.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.content.process.artifacts import ANNOTATION_SET_SCHEMA, ArtifactContent
from dmw.content.process.bindings import ProjectBindings, project_bindings_of
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.definition_files import kind_of_field, lifecycle_field
from dmw.content.process.definition_values import (
    FloatingItemSelector,
    PinnedItemSelector,
    RoleItemSelector,
)
from dmw.content.process.graph.content_digests import content_digest
from dmw.content.process.graph.declaration_triples import (
    declaration_statements,
    tool_statements,
)
from dmw.content.process.graph.item_classes import (
    KIND_CLASSES,
    LIFECYCLE_STATES,
    PROPOSAL_CLASSES,
    STEP_KIND_CLASSES,
    WORKFLOW_PURPOSE_CLASSES,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.lifecycle import NO_REPLACEMENT, lifecycle_of
from dmw.content.process.prompts import PromptContent
from dmw.content.process.selectors import item_selectors_of
from dmw.content.process.skills import BundledArtifact, BundledTool, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.step_responses import ReviewOutputResponse
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationDestination,
    AnnotationsOutput,
    ChangeSetOutput,
    HumanStepDefinition,
    InstanceDataOutput,
    SessionMode,
    StepContent,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import (
    FORK_POINT_STEP,
    StepStart,
    StepUse,
    WorkflowContent,
    WorkflowRole,
)
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import (
    DCTERMS,
    OWL,
    P_PLAN,
    PROV,
    RDF_TYPE,
    RDFS,
    SCHEMA,
    WFDESC,
    XSD_BOOLEAN,
    XSD_INTEGER,
)
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from collections.abc import Set as AbstractSet

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.selectors import Selector
    from dmw.content.process.step_inputs import PlaceholderSource
    from dmw.content.process.steps import OutputContract
    from dmw.kernel.instance_iris import InstanceIris

_TRUE: Final = Literal("true", XSD_BOOLEAN)
_FALSE: Final = Literal("false", XSD_BOOLEAN)

START_MODES: Final[Mapping[StepStart, Iri]] = {
    StepStart.AUTOMATIC: DMWP.term("AutomaticStart"),
    StepStart.ON_REQUEST: DMWP.term("StartOnRequest"),
}
"""How a workflow step that runs a step definition starts (V22)."""

STEP_ROLES: Final[Mapping[WorkflowRole, Iri]] = {
    WorkflowRole.MAIN: DMWP.term("MainStep"),
    WorkflowRole.INPUT: DMWP.term("InputStep"),
}
"""Whether a workflow step is in the main pipeline or prepares an input (V22)."""

SESSION_MODES: Final[Mapping[SessionMode, Iri]] = {
    SessionMode.THREAD: DMWP.term("ThreadSession"),
    SessionMode.ISOLATED: DMWP.term("IsolatedSession"),
}
"""Which agent session an agent step runs in (W-3); a talk resumes it (F105)."""


class _Triples:
    """Collects the quads of one version, all in one graph."""

    __slots__ = ("_graph", "quads")

    def __init__(self, graph: Iri) -> None:
        self._graph = graph
        self.quads: list[Quad] = []

    def add(self, subject: Iri, predicate: Iri, object_: Iri | Literal) -> None:
        self.quads.append(Quad(subject, predicate, object_, self._graph))

    def types(self, subject: Iri, *classes: Iri) -> None:
        for class_ in classes:
            self.add(subject, RDF_TYPE, class_)


def item_version_quads(version: ProcessItemVersion, iris: InstanceIris) -> tuple[Quad, ...]:
    """The version, its item's state, and everything it pins, binds, exports and proposes,
    in the version's own named graph, so the quads depend on nothing but the version."""
    subject = iris.item_version(version.reference)
    triples = _Triples(subject)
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
    triples.add(subject, DMWP.term("contentDigest"), Literal(content_digest(content)))
    _item_state(triples, item, content, iris)
    match content:
        case WorkflowContent():
            _workflow(triples, subject, content, iris)
        case StepContent():
            _step(triples, subject, content, iris)
        case ToolContent():
            _tool(triples, subject, content)
        case SkillContent():
            _skill(triples, subject, content, iris)
        case ArtifactContent():
            for source in content.derived_from:
                triples.add(subject, PROV["wasDerivedFrom"], iris.version_reference(source))
                _version_of(triples, source, iris)
            bindings = project_bindings_of(content)
            if bindings is not None:
                _project_bindings(triples, subject, bindings, iris)
        case _:
            pass
    return tuple(triples.quads)


def version_class(content: ProcessContent) -> Iri:
    match content:
        case StepContent(definition=definition):
            return STEP_KIND_CLASSES[definition.kind]
        case ArtifactContent() if project_bindings_of(content) is not None:
            return DMWP.term("Bindings")
        case ArtifactContent(schema_name=schema) if schema == ANNOTATION_SET_SCHEMA:
            return DMWP.term("AnnotationSet")
        case WorkflowContent(purpose=purpose) if purpose is not None:
            return WORKFLOW_PURPOSE_CLASSES[purpose]
        case _:
            return KIND_CLASSES[content.item_kind]


def version_classes(content: ProcessContent) -> tuple[str, ...]:
    """The classes an item version is, besides `dmwp:ItemVersion`: its kind's (a step's
    kind's) and its P-18 `types` (ADR-0032 D1, D7)."""
    return (version_class(content).value, *project_types(content))


def project_types(content: ProcessContent) -> tuple[str, ...]:
    """The classes of the project's vocabulary the item is (processes.md P-18)."""
    match content:
        case StepContent(definition=definition):
            return definition.types or ()
        case WorkflowContent():
            return content.types or ()
        case _:
            return ()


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


def _item_state(triples: _Triples, item: Iri, content: ProcessContent, iris: InstanceIris) -> None:
    lifecycle = lifecycle_of(lifecycle_field(content))
    triples.types(item, DMWP.term("Item"), OWL["Class"])
    general = kind_of_field(content)
    if general is not None:
        # The item is the class of its versions; a more specific kind is its subclass (P-19).
        reference = VersionRef.parse(general)
        general_item = iris.item(reference.item_id)
        triples.add(item, RDFS["subClassOf"], general_item)
        triples.types(general_item, OWL["Class"])
        triples.add(iris.item_version(reference), DMWP.term("versionOf"), general_item)
    triples.add(item, DMWP.term("lifecycle"), LIFECYCLE_STATES[lifecycle.state])
    if lifecycle.state.ended:
        triples.add(item, OWL["deprecated"], _TRUE)
    if lifecycle.reason is not None:
        triples.add(item, DMWP.term("lifecycleReason"), Literal(lifecycle.reason))
    if lifecycle.replaced_by == NO_REPLACEMENT:
        triples.add(item, DMWP.term("noReplacement"), _TRUE)
    elif lifecycle.replaced_by is not None:
        triples.add(item, DCTERMS["isReplacedBy"], iris.item(ItemId.parse(lifecycle.replaced_by)))


def _pin(triples: _Triples, subject: Iri, predicate: str, text: str, iris: InstanceIris) -> None:
    reference = VersionRef.parse(text)
    target = iris.item_version(reference)
    triples.add(subject, DMWP.term(predicate), target)
    triples.add(target, DMWP.term("versionOf"), iris.item(reference.item_id))


def _version_of(triples: _Triples, text: str, iris: InstanceIris) -> None:
    """`dmwp:versionOf` for a source that is an item version, so questions find what was
    made from any version of an item (PCQ-9)."""
    try:
        reference = VersionRef.parse(text)
    except DmwError:
        return
    triples.add(iris.item_version(reference), DMWP.term("versionOf"), iris.item(reference.item_id))


def _workflow(
    triples: _Triples, subject: Iri, workflow: WorkflowContent, iris: InstanceIris
) -> None:
    previous: Iri | None = None
    for use in workflow.steps:
        step_use = _step_use(subject, use.key)
        triples.types(step_use, DMWP.term("WorkflowStep"))
        triples.add(step_use, P_PLAN["isStepOfPlan"], subject)
        triples.add(step_use, DMWP.term("key"), Literal(use.key))
        if previous is not None:
            triples.add(step_use, P_PLAN["isPreceededBy"], previous)
        previous = step_use
        triples.add(step_use, DMWP.term("stepRole"), STEP_ROLES[use.role])
        if isinstance(use, StepUse):
            triples.add(step_use, DMWP.term("startMode"), START_MODES[use.start])
            _pin(triples, step_use, "usesDefinition", use.step, iris)
            for slot, binding in sorted(use.input_bindings.items()):
                sink = _parameter(triples, step_use.child("inputs", slot), slot)
                triples.add(step_use, P_PLAN["hasInputVar"], sink)
                if binding.from_step == FORK_POINT_STEP:
                    continue  # bound to the fork point: no step of this Workflow produces it
                producer = _step_use(subject, binding.from_step)
                source = producer.child("outputs", binding.part)
                _data_link(triples, sink.child("link"), source, sink, binding.part)
                triples.add(source, P_PLAN["isOutputVarOf"], producer)
        else:
            _pin(triples, step_use, "usesDefinition", use.workflow, iris)
    for statement in declaration_statements(subject, workflow.declared_inputs or (), ()):
        triples.add(*statement)
    for name, export in sorted(workflow.exports.items()):
        exported = _parameter(triples, subject.child("exports", name), name)
        triples.add(subject, DMWP.term("exports"), exported)
        producer = _step_use(subject, export.from_step)
        source = producer.child("outputs", export.part)
        _data_link(triples, exported.child("link"), source, exported, export.part)
        triples.add(source, P_PLAN["isOutputVarOf"], producer)
    for entry in workflow.derived_from_thread_entries:
        triples.add(subject, PROV["wasDerivedFrom"], iris.thread_entry(entry))
    for reference in workflow.derived_from_workflows:
        target = iris.item_version(reference)
        triples.add(subject, PROV["wasDerivedFrom"], target)
        triples.add(target, DMWP.term("versionOf"), iris.item(reference.item_id))


def _step_use(workflow: Iri, key: str) -> Iri:
    return workflow.child("steps", key)


def _data_link(triples: _Triples, link: Iri, source: Iri, sink: Iri, part: str) -> None:
    """A step use's input or a Workflow's export fed from an earlier step's output part."""
    _parameter(triples, source, part)
    triples.types(link, WFDESC["DataLink"])
    triples.add(link, WFDESC["hasSource"], source)
    triples.add(link, WFDESC["hasSink"], sink)


def _parameter(
    triples: _Triples, parameter: Iri, name: str, *, required: bool | None = None
) -> Iri:
    """An input or output definition; what fills it (a binding, a data link) is not one."""
    triples.types(parameter, DMWP.term("Parameter"))
    triples.add(parameter, DMWP.term("key"), Literal(name))
    if required is not None:
        triples.add(parameter, SCHEMA["valueRequired"], _TRUE if required else _FALSE)
    return parameter


def _step(triples: _Triples, subject: Iri, step: StepContent, iris: InstanceIris) -> None:
    definition = step.definition
    # A tool step's declarations need its tool, so they come with the pins.
    declarations = step_declarations(definition, None)
    if not isinstance(definition, ToolStepDefinition):
        for statement in declaration_statements(subject, declarations.inputs, declarations.outputs):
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
            _pin(triples, subject, "usesPrompt", definition.prompt, iris)
            triples.add(subject, DMWP.term("sessionMode"), SESSION_MODES[definition.session.mode])
            for use in definition.skills:
                _pin(triples, subject, "usesSkill", use.skill, iris)
            for tool in definition.tools.item_tools:
                _pin(triples, subject, "usesTool", tool, iris)
            _bindings(triples, subject, definition.placeholders, iris)
            _outputs(triples, subject, definition.output_part_kinds(), declared_outputs)
            _proposals(triples, subject, definition.output)
        case HumanStepDefinition():
            _outputs(triples, subject, definition.output_part_kinds(), declared_outputs)
            response = definition.response
            reviewed = (
                definition.inputs.get(response.input)
                if isinstance(response, ReviewOutputResponse)
                else None
            )
            if reviewed is not None and set(reviewed.accepts) == {ValueKind.INSTANCE_DATA}:
                # A reviewed ABox is knowledge data, as the agent's own would be (K-1, K-9).
                triples.add(subject, DMWP.term("proposes"), DMWP.term("ExtractionResult"))
            if isinstance(response, ReviewOutputResponse) and response.talk is not None:
                _pin(triples, subject, "offersTalk", response.talk, iris)
        case ToolStepDefinition():
            _tool_step(triples, subject, definition, iris)
        case TalkStepDefinition():
            _pin(triples, subject, "usesPrompt", definition.prompt, iris)


def _tool_step(
    triples: _Triples, subject: Iri, definition: ToolStepDefinition, iris: InstanceIris
) -> None:
    reference = definition.tool_reference
    if isinstance(reference, BuiltinToolRef):
        triples.add(subject, DMWP.term("usesBuiltInTool"), builtin_tool_iri(iris, reference))
    else:
        _pin(triples, subject, "usesTool", definition.tool, iris)
    _bindings(triples, subject, definition.inputs, iris)
    if (propose := definition.propose) is not None:
        triples.add(subject, DMWP.term("proposes"), PROPOSAL_CLASSES[propose.target.kind])
        triples.add(subject, DMWP.term("proposesOutput"), Literal(propose.output))


def _outputs(
    triples: _Triples, subject: Iri, names: Iterable[str], declared: AbstractSet[str]
) -> None:
    """The parts no declared output names; a declared one is its declaration's."""
    for name in sorted(set(names) - declared):
        output = _parameter(triples, subject.child("outputs", name), name)
        triples.add(subject, WFDESC["hasOutput"], output)


def _proposals(triples: _Triples, subject: Iri, output: OutputContract) -> None:
    if isinstance(output, ChangeSetOutput):
        for kind in output.allowed_item_kinds:
            triples.add(subject, DMWP.term("proposes"), KIND_CLASSES[kind])
    elif isinstance(output, InstanceDataOutput):
        triples.add(subject, DMWP.term("proposes"), DMWP.term("ExtractionResult"))
    elif isinstance(output, AnnotationsOutput):
        proposed = (
            KIND_CLASSES[ProjectItemKind.ARTIFACT]
            if output.destination is AnnotationDestination.CONTENT_CHANGE_SET
            else DMWP.term("ExtractionResult")
        )
        triples.add(subject, DMWP.term("proposes"), proposed)


def _bindings(
    triples: _Triples,
    subject: Iri,
    sources: Mapping[str, PlaceholderSource],
    iris: InstanceIris,
) -> None:
    for name, source in sorted(sources.items()):
        if isinstance(source, SelectorSource):
            _binding(triples, subject, name, source.selector, iris)


def _binding(
    triples: _Triples, subject: Iri, name: str, selector: Selector, iris: InstanceIris
) -> None:
    binding = subject.child("bindings", name)
    triples.types(binding, DMWP.term("Binding"))
    triples.add(subject, DMWP.term("binds"), binding)
    triples.add(binding, DMWP.term("key"), Literal(name))
    triples.add(binding, DMWP.term("selectorKind"), Literal(selector.kind))
    triples.add(binding, DMWP.term("selectorVersion"), Literal(str(selector.version), XSD_INTEGER))
    for item_selector in item_selectors_of(selector):
        _bind_target(triples, binding, item_selector, iris)


def _bind_target(
    triples: _Triples, binding: Iri, selector: ItemSelector, iris: InstanceIris
) -> None:
    """What a binding reads: an item (floating), an item version (pinned) or a role."""
    match selector:
        case FloatingItemSelector():
            triples.add(binding, DMWP.term("bindsItem"), iris.item(selector.item_id))
        case PinnedItemSelector():
            target = iris.item_version(selector.reference)
            triples.add(target, DMWP.term("versionOf"), iris.item(selector.item_id))
            triples.add(binding, DMWP.term("bindsItem"), target)
        case RoleItemSelector():
            triples.add(binding, DMWP.term("bindsRole"), _role(triples, selector.role, iris))


def role_iri(iris: InstanceIris, name: str) -> Iri:
    """A role, by name: one name means one data slot across libraries (PG-5)."""
    return iris.base.child("roles", name)


def _role(triples: _Triples, name: str, iris: InstanceIris) -> Iri:
    role = role_iri(iris, name)
    triples.types(role, DMWP.term("Role"))
    triples.add(role, DMWP.term("key"), Literal(name))
    return role


def _project_bindings(
    triples: _Triples, subject: Iri, bindings: ProjectBindings, iris: InstanceIris
) -> None:
    """A bindings artifact: each role it fills, and the item it fills it with (PG-5).
    Its library pins belong to the module (`process_graph.py`, `dmwp:dependsOn`)."""
    for name, target in sorted(bindings.roles.items()):
        binding = subject.child("bindings", name)
        triples.types(binding, DMWP.term("Binding"))
        triples.add(subject, DMWP.term("binds"), binding)
        triples.add(binding, DMWP.term("key"), Literal(name))
        triples.add(binding, DMWP.term("selectorKind"), Literal("role_binding"))
        triples.add(binding, DMWP.term("selectorVersion"), Literal("1", XSD_INTEGER))
        triples.add(binding, DMWP.term("bindsRole"), _role(triples, name, iris))
        triples.add(binding, DMWP.term("bindsItem"), iris.item(ItemId.parse(target)))
    for workflow in sorted(set(bindings.workflows)):
        triples.add(subject, DMWP.term("bindsWorkflow"), iris.item(ItemId.parse(workflow)))


def builtin_tool_iri(iris: InstanceIris, reference: BuiltinToolRef) -> Iri:
    """A built-in tool, by name and version: the same for every project (P-3)."""
    return iris.base.child("builtin-tools", reference.name, str(reference.version))


def _tool(triples: _Triples, subject: Iri, tool: ToolContent) -> None:
    triples.add(subject, SCHEMA["runtimePlatform"], Literal(tool.runtime.value))
    descriptions = {name: output.description for name, output in tool.outputs.items()}
    for statement in tool_statements(subject, tool.interface(), descriptions):
        triples.add(*statement)


def _skill(triples: _Triples, subject: Iri, skill: SkillContent, iris: InstanceIris) -> None:
    for bundled in skill.files:
        match bundled:
            case BundledTool():
                _pin(triples, subject, "usesTool", bundled.tool, iris)
            case BundledArtifact():
                binding = subject.child("bindings", quote(bundled.path, safe=""))
                triples.types(binding, DMWP.term("Binding"))
                triples.add(subject, DMWP.term("binds"), binding)
                triples.add(binding, DMWP.term("key"), Literal(bundled.path))
                triples.add(binding, DMWP.term("selectorKind"), Literal("bundled_artifact"))
                triples.add(binding, DMWP.term("selectorVersion"), Literal("1", XSD_INTEGER))
                _bind_target(triples, binding, bundled.artifact, iris)
