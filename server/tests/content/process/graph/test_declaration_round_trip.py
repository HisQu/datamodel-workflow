"""V22 (AR-06): the process graph is the complete, lossless projection of the runtime
declarations. Declarations → graph → declarations is equal for every step, Workflow and
tool of every seed, and for every built-in tool the server ships: inputs and outputs in
order, labels, descriptions, defaults, each type alternative with its own cardinality and
facets, tool parameters' bounds, patterns and choices, and each workflow step's start mode
and step role."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.datatypes.base_types import BaseType
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import (
    InputDeclaration,
    OutputDeclaration,
    WorkflowInputDeclaration,
)
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.graph.declaration_reader import (
    DeclarationReader,
    GraphDeclarations,
    GraphTool,
    GraphToolInput,
    GraphToolOutput,
    PlacedStep,
)
from dmw.content.process.graph.declaration_triples import declaration_statements
from dmw.content.process.graph.item_triples import builtin_tool_iri
from dmw.content.process.graph.process_graph import (
    LibraryGraphInput,
    ProcessGraphInput,
    process_graph_quads,
)
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import EnumParameter, NumberParameter, ToolContent, ToolInterface
from dmw.content.process.workflows import StepUse, WorkflowContent
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import CollectionId, ProjectId
from dmw.kernel.instance_iris import InstanceIris
from dmw.kernel.rdf import Quad
from dmw.kernel.refs import CollectionVersionRef, GitObjectId, VersionRef
from dmw.threads.preparation.step_catalogue.catalogue import ThreadsStepCatalogue
from tests.seed.test_library_seed import LIBRARY, SEED_GRAPHS, _versions

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.steps import StepDefinition

IRIS: Final = InstanceIris("http://dmw.test/id")
LIBRARY_VERSION: Final = CollectionVersionRef(CollectionId.generate(), GitObjectId("b" * 40))
BUILTIN_TOOLS: Final = ThreadsStepCatalogue().listing().builtin_tools


def _closure(seed: str) -> tuple[DeclarationReader, tuple[ProcessItemVersion, ...]]:
    layers, pins_library = SEED_GRAPHS[seed]
    versions = _versions(*layers)
    libraries = (
        (
            LibraryGraphInput(
                project_id=ProjectId.generate(),
                content_version=LIBRARY_VERSION,
                versions=_versions(LIBRARY / "items"),
            ),
        )
        if pins_library
        else ()
    )
    quads = process_graph_quads(
        ProcessGraphInput(
            content_version=CollectionVersionRef(CollectionId.generate(), GitObjectId("a" * 40)),
            project_id=ProjectId.generate(),
            versions=versions,
            libraries=libraries,
            builtin_tools=BUILTIN_TOOLS,
        ),
        IRIS,
    )
    closure = (*versions, *(version for library in libraries for version in library.versions))
    return DeclarationReader(quads), closure


def _tool(
    definition: StepDefinition, contents: Mapping[VersionRef, ProcessContent]
) -> ToolInterface | None:
    if not isinstance(definition, ToolStepDefinition):
        return None
    reference = definition.tool_reference
    if isinstance(reference, BuiltinToolRef):
        return next((tool.interface for tool in BUILTIN_TOOLS if tool.reference == reference), None)
    content = contents.get(reference)
    return content.interface() if isinstance(content, ToolContent) else None


def _declared(
    reference: VersionRef, content: ProcessContent, contents: Mapping[VersionRef, ProcessContent]
) -> GraphDeclarations:
    """What the runtime declares for a step or Workflow version among `contents`."""
    if isinstance(content, StepContent):
        step = step_declarations(content.definition, _tool(content.definition, contents))
        return GraphDeclarations(step.inputs, step.outputs)
    assert isinstance(content, WorkflowContent)
    try:
        flat = flatten_workflow(reference, contents.get, maximum_depth=len(contents))
    except DmwError:
        workflow = workflow_declarations(content, None, {})
    else:
        steps = {
            step.key: step_declarations(step.definition, _tool(step.definition, contents))
            for step in flat.steps
        }
        workflow = workflow_declarations(content, flat, steps, contents.get)
    return GraphDeclarations(workflow.inputs, workflow.outputs)


def _held_in_order(declarations: GraphDeclarations) -> GraphDeclarations:
    """The item classes a change set may hold, sorted: their order carries no meaning and a
    graph keeps none for repeated objects."""

    def sort(references: tuple[TypeRef, ...]) -> tuple[TypeRef, ...]:
        return tuple(
            reference.model_copy(update={"holds": tuple(sorted(reference.holds))})
            for reference in references
        )

    def input_(declaration: InputDeclaration) -> InputDeclaration:
        return declaration.model_copy(update={"accepts": sort(declaration.accepts)})

    def output(declaration: OutputDeclaration) -> OutputDeclaration:
        return declaration.model_copy(update={"produces": sort(declaration.produces)})

    return GraphDeclarations(
        tuple(input_(item) for item in declarations.inputs),
        tuple(output(item) for item in declarations.outputs),
    )


def _graph_tool(interface: ToolInterface, descriptions: Mapping[str, str | None]) -> GraphTool:
    return GraphTool(
        inputs={
            name: GraphToolInput(
                accepts=tuple(TypeRef.of_stored(kind) for kind in tool_input.accepts),
                required=tool_input.required,
                description=tool_input.description,
            )
            for name, tool_input in interface.inputs.items()
        },
        parameters=dict(interface.parameters),
        outputs={
            name: GraphToolOutput(TypeRef.of_stored(kind), descriptions.get(name))
            for name, kind in interface.outputs.items()
        },
        model_use=interface.model_use,
    )


@pytest.mark.parametrize("seed", sorted(SEED_GRAPHS))
def test_declarations_survive_the_graph_on_every_seed(seed: str) -> None:
    # Spec: V22 (AR-06): every seeded step, Workflow and tool reads back as declared.
    reader, closure = _closure(seed)
    contents = {version.reference: version.content for version in closure}
    checked = 0
    for version in closure:
        subject = IRIS.item_version(version.reference)
        content = version.content
        if isinstance(content, StepContent | WorkflowContent):
            declared = _declared(version.reference, content, contents)
            assert reader.declarations(subject) == _held_in_order(declared), subject
            checked += 1
        if isinstance(content, WorkflowContent):
            assert reader.workflow_steps(subject) == tuple(
                PlacedStep(
                    key=use.key,
                    definition=IRIS.item_version(
                        VersionRef.parse(use.step if isinstance(use, StepUse) else use.workflow)
                    ),
                    role=use.role,
                    start=use.start if isinstance(use, StepUse) else None,
                )
                for use in content.steps
            )
        if isinstance(content, ToolContent):
            descriptions = {name: output.description for name, output in content.outputs.items()}
            assert reader.tool(subject) == _graph_tool(content.interface(), descriptions)
            checked += 1
    assert checked > 0


def test_every_built_in_tool_survives_the_graph() -> None:
    # Spec: V22 (AR-06): the built-in tools the server ships are described in the graph.
    reader, _ = _closure("library")
    assert BUILTIN_TOOLS
    for tool in BUILTIN_TOOLS:
        assert reader.tool(builtin_tool_iri(IRIS, tool.reference)) == _graph_tool(
            tool.interface, {}
        )


def test_a_declaration_with_every_field_reads_back() -> None:
    # Spec: V22 (AR-06): what the seeds do not use survives as well: choices as sh:in, a
    # segment type, float bounds, and alternatives of different cardinality.
    subject = IRIS.base.child("items", "fictional-step", "v1")
    inputs = (
        WorkflowInputDeclaration(
            name="pace",
            accepts=(TypeRef.of_base(BaseType.STRING),),
            required=False,
            default="fast",
            label="Pace",
            description="How carefully to read.",
            parameter=EnumParameter(
                type="enum", values=("fast", "careful"), default="careful", description="Pace."
            ),
            destination="tag.pace",
        ),
        InputDeclaration(
            name="letter",
            accepts=(
                TypeRef(type=BaseType.SEGMENT.value, segment_type="letter"),
                TypeRef.of_base(BaseType.CORPUS_ENTRY, many=True),
            ),
            required=True,
            label="Letter",
            description="",
        ),
        InputDeclaration(
            name="threshold",
            accepts=(TypeRef.of_base(BaseType.DECIMAL),),
            required=False,
            default=0.5,
            label="Threshold",
            description="",
            parameter=NumberParameter(type="number", minimum=0, maximum=1.5),
        ),
    )
    outputs = (
        OutputDeclaration(
            name="result",
            produces=(
                TypeRef(
                    type=BaseType.CHANGE_SET.value,
                    holds=(DMWP.term("Prompt").value, DMWP.term("Workflow").value),
                ),
            ),
        ),
    )
    graph = IRIS.base.child("graph")
    statements = declaration_statements(subject, inputs, outputs)
    quads = [Quad(*statement, graph) for statement in statements]
    assert DeclarationReader(quads).declarations(subject) == GraphDeclarations(inputs, outputs)
