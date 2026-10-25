"""The triples of one process item version in `dmw-process@1` (process-governance.md PG-1,
PG-2). Pure: they depend only on the version (its reference and parsed content) and the IRI
base, so they are cached per blob and a new commit rebuilds only changed items.

No blank nodes: every node is an IRI built from the version's IRI (K-4), so the bytes are
canonical without a blank-node algorithm. Each node gets its DMW class and the aligned
standard classes, so a consumer needs no reasoner. What depends on more than the version
(the module, curators, the change context) is added by `process_graph.py`. The quads sit
in the version's own named graph.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.content.process.artifacts import ANNOTATION_SET_SCHEMA, ArtifactContent
from dmw.content.process.bindings import ProjectBindings, project_bindings_of
from dmw.content.process.definition_files import lifecycle_field
from dmw.content.process.definition_values import (
    FloatingItemSelector,
    PinnedItemSelector,
    RoleItemSelector,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.lifecycle import NO_REPLACEMENT, LifecycleState, lifecycle_of
from dmw.content.process.prompts import PromptContent
from dmw.content.process.selectors import item_selectors_of
from dmw.content.process.skills import BundledArtifact, BundledTool, SkillContent
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.steps import (
    AgentStepDefinition,
    AnnotationDestination,
    AnnotationsOutput,
    ChangeSetOutput,
    HumanStepDefinition,
    InstanceDataOutput,
    ReviewOutputResponse,
    StepContent,
)
from dmw.content.process.tool_steps import CorpusProposalTarget, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.workflows import FORK_POINT_STEP, StepUse, WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.json_forms.stored_forms import legacy_sorted_indent_json_bytes
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import (
    DCTERMS,
    OWL,
    P_PLAN,
    PROV,
    RDF_TYPE,
    SCHEMA,
    WFDESC,
    XSD_BOOLEAN,
    XSD_INTEGER,
)
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.definition_values import ItemSelector
    from dmw.content.process.selectors import Selector
    from dmw.content.process.step_inputs import InputSlot, PlaceholderSource
    from dmw.content.process.steps import OutputContract
    from dmw.kernel.instance_iris import InstanceIris

_TRUE: Final = Literal("true", XSD_BOOLEAN)
_FALSE: Final = Literal("false", XSD_BOOLEAN)
_DIGEST_EXCLUDED: Final = frozenset({"name", "lifecycle"})

PROCESS_ITEM_KINDS: Final = frozenset(
    {
        ProjectItemKind.WORKFLOW,
        ProjectItemKind.STEP,
        ProjectItemKind.PROMPT,
        ProjectItemKind.TOOL,
        ProjectItemKind.SKILL,
        ProjectItemKind.ARTIFACT,
        ProjectItemKind.LABEL_LIST,
    }
)
"""The kinds the process graph describes (process-governance.md, Concepts). Capability
overrides are configuration, not process; cookbooks have no format yet. Bindings are
artifacts of schema `dmw-bindings/1`, typed `dmwp:Bindings` as well (PG-5); a run's reviewed
annotations, schema `dmw-annotation-set/1`, are typed `dmwp:AnnotationSet`."""

KIND_CLASSES: Final[Mapping[ProjectItemKind, Iri]] = {
    ProjectItemKind.WORKFLOW: DMWP.term("Workflow"),
    ProjectItemKind.STEP: DMWP.term("Step"),
    ProjectItemKind.PROMPT: DMWP.term("Prompt"),
    ProjectItemKind.TOOL: DMWP.term("Tool"),
    ProjectItemKind.SKILL: DMWP.term("Skill"),
    ProjectItemKind.ARTIFACT: DMWP.term("Artifact"),
    ProjectItemKind.LABEL_LIST: DMWP.term("LabelList"),
    ProjectItemKind.ONTOLOGY_MODULE: DMWP.term("OntologyModule"),
    ProjectItemKind.SHAPES: DMWP.term("ShapesGraph"),
    ProjectItemKind.COMPETENCY_QUESTION: DMWP.term("CompetencyQuestion"),
    ProjectItemKind.FEW_SHOT_EXAMPLE: DMWP.term("FewShotExample"),
    ProjectItemKind.CAPABILITY_OVERRIDES: DMWP.term("CapabilityOverrides"),
}
"""The class of each item kind, as the object of `dmwp:proposes`. A step version is typed by
its step kind instead (`dmwp:AgentStep` …)."""

LIFECYCLE_STATES: Final[Mapping[LifecycleState, Iri]] = {
    LifecycleState.DRAFT: DMWP.term("Draft"),
    LifecycleState.ACTIVE: DMWP.term("Active"),
    LifecycleState.DEPRECATED: DMWP.term("Deprecated"),
    LifecycleState.RETIRED: DMWP.term("Retired"),
    LifecycleState.WITHDRAWN: DMWP.term("Withdrawn"),
}

_ALIGNED_CLASSES: Final[Mapping[ProjectItemKind, tuple[Iri, ...]]] = {
    ProjectItemKind.WORKFLOW: (P_PLAN["Plan"], WFDESC["Workflow"]),
    ProjectItemKind.STEP: (DMWP.term("Step"), PROV["Plan"]),
    ProjectItemKind.PROMPT: (SCHEMA["CreativeWork"],),
    ProjectItemKind.TOOL: (SCHEMA["SoftwareSourceCode"], WFDESC["ProcessImplementation"]),
    ProjectItemKind.SKILL: (SCHEMA["CreativeWork"],),
    ProjectItemKind.ARTIFACT: (SCHEMA["CreativeWork"],),
    ProjectItemKind.LABEL_LIST: (SCHEMA["CreativeWork"],),
}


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
    triples.types(subject, DMWP.term("ItemVersion"), _version_class(content))
    triples.types(subject, *_ALIGNED_CLASSES.get(content.item_kind, ()))
    triples.types(subject, *(Iri(iri) for iri in _project_types(content)))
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
            if content.schema_name == ANNOTATION_SET_SCHEMA:
                triples.types(subject, DMWP.term("AnnotationSet"))
        case _:
            pass
    return tuple(triples.quads)


def content_digest(content: ProcessContent) -> str:
    """SHA-256 of the content without ID, name and lifecycle (PS-10); stored, so frozen."""
    model = content.definition if isinstance(content, StepContent) else content
    fields = model.model_dump(mode="json", by_alias=True, exclude=set(_DIGEST_EXCLUDED))
    return sha256_digest(legacy_sorted_indent_json_bytes({"kind": _kind_name(content), **fields}))


def _kind_name(content: ProcessContent) -> str:
    if isinstance(content, StepContent):
        return f"step/{content.definition.kind}"
    return content.item_kind.value


def _version_class(content: ProcessContent) -> Iri:
    match content:
        case StepContent(definition=AgentStepDefinition()):
            return DMWP.term("AgentStep")
        case StepContent(definition=HumanStepDefinition()):
            return DMWP.term("HumanStep")
        case StepContent():
            return DMWP.term("ToolStep")
        case _:
            return KIND_CLASSES[content.item_kind]


def _project_types(content: ProcessContent) -> tuple[str, ...]:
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
    triples.types(item, DMWP.term("Item"))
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
        triples.types(step_use, DMWP.term("StepUse"), P_PLAN["Step"], WFDESC["Process"])
        triples.add(step_use, P_PLAN["isStepOfPlan"], subject)
        triples.add(step_use, DMWP.term("key"), Literal(use.key))
        if previous is not None:
            triples.add(step_use, P_PLAN["isPreceededBy"], previous)
        previous = step_use
        if isinstance(use, StepUse):
            _pin(triples, step_use, "runs", use.step, iris)
            for slot, binding in sorted(use.input_bindings.items()):
                sink = _port(triples, step_use.child("inputs", slot), slot)
                triples.add(step_use, P_PLAN["hasInputVar"], sink)
                if binding.from_step == FORK_POINT_STEP:
                    continue  # bound to the fork point: no step of this Workflow produces it
                producer = _step_use(subject, binding.from_step)
                source = producer.child("outputs", binding.part)
                _data_link(triples, sink.child("link"), source, sink, binding.part)
                triples.add(source, P_PLAN["isOutputVarOf"], producer)
        else:
            _pin(triples, step_use, "runs", use.workflow, iris)
    for name, export in sorted(workflow.exports.items()):
        port = _port(triples, subject.child("exports", name), name)
        triples.add(subject, DMWP.term("exports"), port)
        producer = _step_use(subject, export.from_step)
        source = producer.child("outputs", export.part)
        _data_link(triples, port.child("link"), source, port, export.part)
        triples.add(source, P_PLAN["isOutputVarOf"], producer)
    for entry in workflow.derived_from_thread_entries:
        triples.add(subject, PROV["wasDerivedFrom"], iris.thread_entry(entry))
    for reference in workflow.derived_from_workflows:
        target = iris.item_version(reference)
        triples.add(subject, DMWP.term("derivedFrom"), target)
        triples.add(subject, PROV["wasDerivedFrom"], target)
        triples.add(target, DMWP.term("versionOf"), iris.item(reference.item_id))


def _step_use(workflow: Iri, key: str) -> Iri:
    return workflow.child("steps", key)


def _data_link(triples: _Triples, link: Iri, source: Iri, sink: Iri, part: str) -> None:
    """A step use's input or a Workflow's export fed from an earlier step's output part."""
    _port(triples, source, part)
    triples.types(link, WFDESC["DataLink"])
    triples.add(link, WFDESC["hasSource"], source)
    triples.add(link, WFDESC["hasSink"], sink)


def _port(
    triples: _Triples,
    port: Iri,
    name: str,
    value_kinds: Iterable[ValueKind] = (),
    *,
    required: bool | None = None,
) -> Iri:
    triples.types(port, DMWP.term("Port"), P_PLAN["Variable"])
    triples.add(port, DMWP.term("key"), Literal(name))
    for kind in value_kinds:
        triples.add(port, DMWP.term("valueKind"), Literal(kind.value))
    if required is not None:
        triples.add(port, DMWP.term("required"), _TRUE if required else _FALSE)
    return port


def _step(triples: _Triples, subject: Iri, step: StepContent, iris: InstanceIris) -> None:
    definition = step.definition
    for name, slot in sorted(definition.slots().items()):
        triples.add(subject, P_PLAN["hasInputVar"], _slot_port(triples, subject, name, slot))
    match definition:
        case AgentStepDefinition():
            _pin(triples, subject, "usesPrompt", definition.prompt, iris)
            for use in definition.skills:
                _pin(triples, subject, "usesSkill", use.skill, iris)
            for tool in definition.tools.item_tools:
                _pin(triples, subject, "usesTool", tool, iris)
            _bindings(triples, subject, definition.placeholders, iris)
            _outputs(triples, subject, definition.output_part_kinds())
            _proposals(triples, subject, definition.output)
        case HumanStepDefinition():
            _outputs(triples, subject, definition.output_part_kinds())
            response = definition.response
            reviewed = (
                definition.inputs.get(response.input)
                if isinstance(response, ReviewOutputResponse)
                else None
            )
            if reviewed is not None and set(reviewed.accepts) == {ValueKind.INSTANCE_DATA}:
                # A reviewed ABox is knowledge data, as the agent's own would be (K-1, K-9).
                triples.add(subject, DMWP.term("proposes"), DMWP.term("ExtractionResult"))
        case ToolStepDefinition():
            if isinstance(definition.tool_reference, VersionRef):
                _pin(triples, subject, "usesTool", definition.tool, iris)
            _bindings(triples, subject, definition.inputs, iris)
            if definition.propose is not None:
                target = definition.propose.target
                proposed = (
                    DMWP.term("CorpusImport")
                    if isinstance(target, CorpusProposalTarget)
                    else KIND_CLASSES[target.kind]
                )
                triples.add(subject, DMWP.term("proposes"), proposed)
                triples.add(
                    subject, DMWP.term("proposesOutput"), Literal(definition.propose.output)
                )


def _slot_port(triples: _Triples, subject: Iri, name: str, slot: InputSlot) -> Iri:
    return _port(triples, subject.child("inputs", name), name, slot.accepts, required=slot.required)


def _outputs(triples: _Triples, subject: Iri, parts: Mapping[str, frozenset[ValueKind]]) -> None:
    for name, kinds in sorted(parts.items()):
        port = _port(triples, subject.child("outputs", name), name, sorted(kinds))
        triples.add(subject, P_PLAN["hasOutputVar"], port)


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
    triples.types(subject, DMWP.term("Bindings"))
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
        triples.add(subject, DMWP.term("runsWorkflow"), iris.item(ItemId.parse(workflow)))


def _tool(triples: _Triples, subject: Iri, tool: ToolContent) -> None:
    triples.add(subject, DMWP.term("runtime"), Literal(tool.runtime.value))
    triples.add(subject, DMWP.term("modelUse"), Literal(tool.model_use.value))
    for name, tool_input in sorted(tool.inputs.items()):
        port = _port(
            triples,
            subject.child("inputs", name),
            name,
            tool_input.accepts,
            required=tool_input.required,
        )
        triples.add(subject, P_PLAN["hasInputVar"], port)
    _outputs(
        triples, subject, {name: frozenset({output.kind}) for name, output in tool.outputs.items()}
    )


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
