"""Declared inputs and outputs in the process vocabulary (ADR-0032 D6; built provisionally,
awaiting acceptance). Pure.

A step or Workflow version `wfdesc:hasInput` each input and `wfdesc:hasOutput` each output.
Each is a `dmwp:Parameter`, with the classes the vocabulary puts it under, typed
`wfdesc:Input` or `wfdesc:Output`, with
its `dmwp:key`, a `dmwp:dataType` for each type it accepts or may give, the item classes a
change set may hold (`dmwp:holds`) and the segment type it takes (`dmwp:segmentType`),
`schema:multipleValues` true when one of its types takes many (D6), `dmwp:required` and
`dmwp:defaultValue` for an input, and `dmwp:destination` for a Workflow input. The
declarations are the one writer of these; a slot's parameter adds only its stored short
name. An input or output has the IRI of the parameter of its name (`<version>/inputs/<name>`,
`<version>/outputs/<name>`, a Workflow's `<version>/exports/<name>`), so a slot's parameter
and its input are one node.
Binding inputs are not `p-plan:hasInputVar`: that stays a slot's, whose required ones a
Workflow must wire (PG-3).

What a version says alone is written with it (`item_triples.py`); what needs its pins
resolved, a tool step's parameters and tool outputs, a Workflow's derived inputs and its
exports' types, is written with the content version (`process_graph.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.datatypes.type_model import stated_classes
from dmw.content.process.declarations.model import WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.errors import DmwError
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import RDF_TYPE, SCHEMA, WFDESC, XSD_BOOLEAN
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.datatypes.type_refs import TypeRef
    from dmw.content.process.declarations.model import InputDeclaration, OutputDeclaration
    from dmw.content.process.flattening import DefinitionReader
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface
    from dmw.kernel.instance_iris import InstanceIris

type Statement = tuple[Iri, Iri, Iri | Literal]

_TRUE: Final = Literal("true", XSD_BOOLEAN)
_FALSE: Final = Literal("false", XSD_BOOLEAN)


def declaration_statements(
    subject: Iri,
    inputs: Iterable[InputDeclaration],
    outputs: Iterable[OutputDeclaration],
    *,
    outputs_are_exports: bool = False,
) -> Iterator[Statement]:
    """The statements of these inputs and outputs of the version `subject`."""
    for declaration in inputs:
        parameter = subject.child("inputs", declaration.name)
        yield subject, WFDESC["hasInput"], parameter
        yield from _parameter(parameter, declaration.name, WFDESC["Input"], declaration.accepts)
        yield parameter, DMWP.term("required"), _TRUE if declaration.required else _FALSE
        if declaration.default is not None:
            text = compact_json_text(declaration.default, sort_keys=True)
            yield parameter, DMWP.term("defaultValue"), Literal(text)
        if isinstance(declaration, WorkflowInputDeclaration):
            yield parameter, DMWP.term("destination"), Literal(declaration.destination)
    for output in outputs:
        parameter = subject.child("exports" if outputs_are_exports else "outputs", output.name)
        yield subject, WFDESC["hasOutput"], parameter
        yield from _parameter(parameter, output.name, WFDESC["Output"], output.produces)


def pinned_declaration_statements(
    versions: Iterable[ProcessItemVersion], iris: InstanceIris
) -> Iterator[Statement]:
    """What the steps and Workflows among `versions` declare once their pins resolve among
    them: a tool step's parameters and tool outputs, a Workflow's derived inputs and its
    exports' kinds. `versions`: a content version's items and its libraries' (PG-5).
    Built-in tools are not among them, so a built-in tool step's parameters are left out."""
    contents = {version.reference: version.content for version in versions}
    read = contents.get
    for reference, content in contents.items():
        subject = iris.item_version(reference)
        if isinstance(content, StepContent):
            yield from _pinned_step(subject, content.definition, read)
        elif isinstance(content, WorkflowContent):
            yield from _pinned_workflow(subject, reference, content, read, len(contents))


def _parameter(
    parameter: Iri, name: str, direction: Iri, references: tuple[TypeRef, ...]
) -> Iterator[Statement]:
    for class_ in (*stated_classes(DMWP.term("Parameter")), direction):
        yield parameter, RDF_TYPE, class_
    yield parameter, DMWP.term("key"), Literal(name)
    for reference in references:
        yield parameter, DMWP.term("dataType"), Iri(reference.type)
        for held in reference.holds:
            yield parameter, DMWP.term("holds"), Iri(held)
        if reference.segment_type is not None:
            yield parameter, DMWP.term("segmentType"), Literal(reference.segment_type)
    many = any(reference.many for reference in references)
    yield parameter, SCHEMA["multipleValues"], _TRUE if many else _FALSE


def _pinned_step(
    subject: Iri, definition: StepDefinition, read: DefinitionReader
) -> Iterator[Statement]:
    tool = _item_tool(definition, read)
    if tool is None:
        return
    alone = step_declarations(definition, None)
    full = step_declarations(definition, tool)
    known_inputs = {item.name for item in alone.inputs}
    known_outputs = {item.name for item in alone.outputs}
    yield from declaration_statements(
        subject,
        (item for item in full.inputs if item.name not in known_inputs),
        (item for item in full.outputs if item.name not in known_outputs),
    )


def _pinned_workflow(
    subject: Iri,
    reference: VersionRef,
    workflow: WorkflowContent,
    read: DefinitionReader,
    maximum_depth: int,
) -> Iterator[Statement]:
    try:
        # Deeper than there are versions only through a cycle, which flattening refuses.
        flat = flatten_workflow(reference, read, maximum_depth=maximum_depth)
    except DmwError:
        return
    steps = {
        step.key: step_declarations(step.definition, _item_tool(step.definition, read))
        for step in flat.steps
    }
    declarations = workflow_declarations(workflow, flat, steps, read)
    yield from declaration_statements(
        subject,
        declarations.inputs if declarations.inputs_derived else (),
        declarations.outputs,
        outputs_are_exports=True,
    )


def _item_tool(definition: StepDefinition, read: DefinitionReader) -> ToolInterface | None:
    """A tool step's item tool among the versions; `None` for other steps and built-ins."""
    if not isinstance(definition, ToolStepDefinition):
        return None
    reference = definition.tool_reference
    if not isinstance(reference, VersionRef):
        return None
    content = read(reference)
    return content.interface() if isinstance(content, ToolContent) else None
