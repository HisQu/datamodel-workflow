"""Declared inputs and outputs in the process ontology (ADR-0032 D6, V22; built
provisionally, awaiting acceptance). Pure.

The declarations are the one source; these statements are their complete projection, and
`declaration_reader.py` reads them back unchanged. A step or Workflow version
`wfdesc:hasInput` each input and `wfdesc:hasOutput` each output; the property alone says
which it is. Each is a `dmwp:Parameter` with its `dmwp:key`, its order (`schema:position`,
from 1) and a `dmwp:typeAlternative` node per type it accepts or may give, in order, each
with its `dmwp:valueType`, `schema:multipleValues`, the item classes a change set may hold
(`dmwp:holds`) and the segment type it takes (`dmwp:segmentType`). An input adds its label
(`schema:name`), description, `schema:valueRequired`, `schema:defaultValue` (an `rdf:JSON`
literal), `dmwp:destination` for a Workflow input, and the contract of the tool parameter it
fills (`dmwp:toolParameter`): a `schema:PropertyValueSpecification` with its `sh:datatype`,
bounds, pattern, choices (`sh:in`, an RDF list), default and description.

These statements alone write a declaration's facts. An input or output has the IRI of the
parameter of its name (`<version>/inputs/<name>`, `<version>/outputs/<name>`, a Workflow's
`<version>/exports/<name>`), so a slot's parameter and its input are one node: the slot adds
only `dmwp:hasSlot`, and a Workflow's export loop the export's type, key and data link. A
binding input is a `wfdesc:hasInput` but not a `dmwp:hasSlot`: that is a slot's, whose
required ones a Workflow must wire (PG-3, VR-4).

What an agent step needs of its LLM (`llm_requirements`, F106) is no input: the step
`dmwp:requiresCapability` each requirement, a `dmwp:CapabilityRequirement` with its
capability key (`schema:propertyID`) and the value it must equal (`schema:value`) or its least
value (`schema:minValue`). Which route it runs with is the Thread's, never the version's.

A tool, item or built-in, gives its interface the same way (`tool_statements`): each input
with the types of its stored short names, each parameter's contract, each output.

What a version says alone is written with it (`item_triples.py`); what needs its pins
resolved, a tool step's declarations and a Workflow's derived inputs and exports, is
written with the content version (`process_graph.py`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final
from urllib.parse import quote

from dmw.content.process.datatypes.base_types import parameter_base
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import WorkflowInputDeclaration
from dmw.content.process.declarations.step_declarations import step_declarations
from dmw.content.process.declarations.workflow_declarations import workflow_declarations
from dmw.content.process.flattening import flatten_workflow
from dmw.content.process.graph.item_terms import MODEL_USES
from dmw.content.process.graph.renamed_classes import current_class_iri
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.requirements import AtLeastRequirement
from dmw.content.process.step_responses import ChoiceResponse
from dmw.content.process.steps import StepContent
from dmw.content.process.tool_parameters import (
    EnumParameter,
    IntegerParameter,
    NumberParameter,
    StringParameter,
)
from dmw.content.process.tool_steps import BuiltinToolRef, ToolStepDefinition
from dmw.content.process.tools import ToolContent
from dmw.content.process.translations import ToolPart, ToolTranslation
from dmw.content.process.workflows import WorkflowContent
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.instance_iris import workflow_step_of
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.rdf import Iri, Literal
from dmw.kernel.rdf_vocabularies import (
    RDF,
    RDF_JSON,
    RDF_TYPE,
    SCHEMA,
    SH,
    WFDESC,
    XSD,
    XSD_BOOLEAN,
    XSD_INTEGER,
)

if TYPE_CHECKING:
    from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.domain.project_items import ProcessItemVersion
    from dmw.content.process.declarations.model import InputDeclaration, OutputDeclaration
    from dmw.content.process.declarations.step_declarations import LlmRequirements
    from dmw.content.process.definition_files import ProcessContent
    from dmw.content.process.flattening import DefinitionReader, FlatWorkflow
    from dmw.content.process.step_responses import HumanResponse
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tool_parameters import ToolParameter
    from dmw.content.process.tools import ToolInterface, ToolOutput
    from dmw.content.process.translations import Translation
    from dmw.kernel.instance_iris import InstanceIris
    from dmw.kernel.refs import VersionRef

type Statement = tuple[Iri, Iri, Iri | Literal]
type BuiltinTools = Mapping[BuiltinToolRef, ToolInterface]

_TRUE: Final = Literal("true", XSD_BOOLEAN)
_FALSE: Final = Literal("false", XSD_BOOLEAN)
XSD_DOUBLE: Final = XSD["double"]
"""A bound that is a float; an int is an `xsd:integer`."""


def declaration_statements(
    subject: Iri,
    inputs: Sequence[InputDeclaration],
    outputs: Iterable[OutputDeclaration],
    *,
    outputs_are_exports: bool = False,
    translations: Mapping[str, Translation] | None = None,
) -> Iterator[Statement]:
    """The statements of these inputs and outputs of the version `subject`, with the labels
    its `translations` give its inputs."""
    yield from _translated_texts(
        subject, translations, {"inputs": [declaration.name for declaration in inputs]}
    )
    for position, declaration in enumerate(inputs, 1):
        parameter = subject.child("inputs", declaration.name)
        yield subject, WFDESC["hasInput"], parameter
        yield from _parameter(parameter, declaration.name, declaration.accepts)
        yield parameter, SCHEMA["position"], integer_literal(position)
        yield parameter, SCHEMA["name"], Literal(declaration.label)
        yield from _description(parameter, declaration.description)
        yield parameter, SCHEMA["valueRequired"], boolean_literal(declaration.required)
        yield from _default(parameter, declaration.default)
        if declaration.parameter is not None:
            contract = parameter.child("parameter")
            yield parameter, DMWP.term("toolParameter"), contract
            yield from contract_statements(contract, declaration.parameter)
        if isinstance(declaration, WorkflowInputDeclaration):
            yield parameter, DMWP.term("destination"), Literal(declaration.destination)
    for position, output in enumerate(outputs, 1):
        parameter = subject.child("exports" if outputs_are_exports else "outputs", output.name)
        yield subject, WFDESC["hasOutput"], parameter
        # An export's type and key are its export loop's (`item_triples.py`).
        yield from _parameter(
            parameter, output.name, output.produces, identified=not outputs_are_exports
        )
        yield parameter, SCHEMA["position"], integer_literal(position)


def llm_requirements_statements(
    subject: Iri, llm_requirements: LlmRequirements | None
) -> Iterator[Statement]:
    """What the agent step `subject` needs of the LLM it runs with; nothing for other steps."""
    for requirement in () if llm_requirements is None else llm_requirements.requirements:
        node = subject.child("requirements", quote(requirement.capability, safe=""))
        yield subject, DMWP.term("requiresCapability"), node
        yield node, RDF_TYPE, DMWP.term("CapabilityRequirement")
        yield node, SCHEMA["propertyID"], Literal(requirement.capability)
        if isinstance(requirement, AtLeastRequirement):
            yield node, SCHEMA["minValue"], integer_literal(requirement.at_least)
        elif isinstance(requirement.equals, bool):
            yield node, SCHEMA["value"], boolean_literal(requirement.equals)
        elif isinstance(requirement.equals, int):
            yield node, SCHEMA["value"], integer_literal(requirement.equals)
        else:
            yield node, SCHEMA["value"], Literal(requirement.equals)


def choice_option_statements(
    subject: Iri, response: HumanResponse, translations: Mapping[str, Translation] | None
) -> Iterator[Statement]:
    """The options a person step `subject` offers when it asks for a choice (F23), in order,
    each with its key and its label in every language its translations give."""
    if not isinstance(response, ChoiceResponse):
        return
    for position, option in enumerate(response.options, 1):
        node = subject.child("options", option.key)
        yield subject, DMWP.term("offersOption"), node
        yield node, RDF_TYPE, DMWP.term("ChoiceOption")
        yield node, DMWP.term("key"), Literal(option.key)
        yield node, SCHEMA["name"], Literal(option.label)
        yield node, SCHEMA["position"], integer_literal(position)
        for language, translation in sorted((translations or {}).items()):
            label = (translation.choice_labels or {}).get(option.key)
            if label is not None:
                yield node, SCHEMA["name"], Literal(label, language=language)


def tool_statements(
    subject: Iri,
    interface: ToolInterface,
    outputs: Mapping[str, ToolOutput],
    translations: Mapping[str, ToolTranslation] | None = None,
) -> Iterator[Statement]:
    """A tool's interface, item or built-in: each input with the types of its stored short
    names, whether it is required, its label and description; each parameter's contract; each
    output with its type and, from the item's `outputs`, its label and description; each of
    these texts in the languages an item tool's `translations` give; and whether it calls an
    AI model itself."""
    yield subject, DMWP.term("hasModelUse"), MODEL_USES[interface.model_use]
    yield from _translated_texts(
        subject,
        translations,
        {
            "inputs": list(interface.inputs),
            "parameters": list(interface.parameters),
            "outputs": list(interface.outputs),
        },
    )
    for name, tool_input in sorted(interface.inputs.items()):
        parameter = subject.child("inputs", name)
        yield subject, WFDESC["hasInput"], parameter
        accepts = tuple(TypeRef.of_stored(kind) for kind in tool_input.accepts)
        yield from _parameter(parameter, name, accepts)
        yield parameter, SCHEMA["valueRequired"], boolean_literal(tool_input.required)
        yield from _label(parameter, tool_input.label)
        yield from _description(parameter, tool_input.description)
    for name, contract in sorted(interface.parameters.items()):
        node = subject.child("parameters", name)
        yield subject, DMWP.term("toolParameter"), node
        yield node, DMWP.term("key"), Literal(name)
        yield from contract_statements(node, contract)
    for name, kind in sorted(interface.outputs.items()):
        parameter = subject.child("outputs", name)
        yield subject, WFDESC["hasOutput"], parameter
        yield from _parameter(parameter, name, (TypeRef.of_stored(kind),))
        declared = outputs.get(name)
        if declared is not None:
            yield from _label(parameter, declared.label)
            yield from _description(parameter, declared.description)


def contract_statements(contract: Iri, parameter: ToolParameter) -> Iterator[Statement]:
    """A tool parameter's contract (P-2): its type, bounds, pattern or choices, default,
    label and description."""
    yield contract, RDF_TYPE, SCHEMA["PropertyValueSpecification"]
    yield contract, SH["datatype"], Iri(parameter_base(parameter.type).value)
    match parameter:
        case IntegerParameter() | NumberParameter():
            if parameter.minimum is not None:
                yield contract, SCHEMA["minValue"], number_literal(parameter.minimum)
            if parameter.maximum is not None:
                yield contract, SCHEMA["maxValue"], number_literal(parameter.maximum)
        case StringParameter(pattern=pattern) if pattern is not None:
            yield contract, SCHEMA["valuePattern"], Literal(pattern)
        case EnumParameter(values=values):
            yield from _list(contract, SH["in"], [Literal(value) for value in values])
        case _:
            pass
    yield from _default(contract, parameter.default)
    yield from _label(contract, parameter.label)
    yield from _description(contract, parameter.description)


def pinned_declaration_statements(
    versions: Iterable[ProcessItemVersion],
    iris: InstanceIris,
    builtin_tools: BuiltinTools,
    pinned_items: Mapping[VersionRef, ProcessContent | None],
) -> Iterator[Statement]:
    """What the steps and Workflows among `versions` and the resolved `pinned_items` declare
    once their pins resolve among them and the built-in tools: a tool step's declarations, a
    Workflow's derived inputs, its inputs' wiring and its exports' types. `versions`: a
    content version's items and its libraries' (PG-5). A tool whose pin does not resolve
    leaves its parameters and outputs out."""
    contents = {version.reference: version.content for version in versions}
    resolved = {**pinned_items, **contents}

    def tool_of(definition: StepDefinition) -> ToolInterface | None:
        return resolved_tool(definition, resolved.get, builtin_tools)

    for reference, content in resolved.items():
        subject = iris.item_version(reference)
        if isinstance(content, StepContent) and isinstance(content.definition, ToolStepDefinition):
            declarations = step_declarations(content.definition, tool_of(content.definition))
            yield from declaration_statements(
                subject,
                declarations.inputs,
                declarations.outputs,
                translations=content.translations,
            )
        elif isinstance(content, WorkflowContent):
            yield from _pinned_workflow(reference, content, resolved, tool_of, iris)


def boolean_literal(value: bool) -> Literal:  # noqa: FBT001 - a value, not a switch
    return _TRUE if value else _FALSE


def integer_literal(value: int) -> Literal:
    return Literal(str(value), XSD_INTEGER)


def number_literal(value: float) -> Literal:
    """An int as `xsd:integer`, a float as `xsd:double`, so it reads back as it was."""
    if isinstance(value, int):
        return integer_literal(value)
    return Literal(repr(value), XSD_DOUBLE)


def _parameter(
    parameter: Iri, name: str, references: Sequence[TypeRef], *, identified: bool = True
) -> Iterator[Statement]:
    if identified:
        yield parameter, RDF_TYPE, DMWP.term("Parameter")
        yield parameter, DMWP.term("key"), Literal(name)
    for position, reference in enumerate(references, 1):
        alternative = parameter.child("types", str(position))
        yield parameter, DMWP.term("typeAlternative"), alternative
        yield alternative, RDF_TYPE, DMWP.term("TypeAlternative")
        yield alternative, SCHEMA["position"], integer_literal(position)
        yield alternative, DMWP.term("valueType"), Iri(current_class_iri(reference.type))
        yield alternative, SCHEMA["multipleValues"], boolean_literal(reference.many)
        for held in reference.holds:
            yield alternative, DMWP.term("holds"), Iri(current_class_iri(held))
        if reference.segment_type is not None:
            yield alternative, DMWP.term("segmentType"), Literal(reference.segment_type)


def _label(subject: Iri, label: str | None) -> Iterator[Statement]:
    """A tool part's own label, where it gives one; a step input's is always stated."""
    if label:
        yield subject, SCHEMA["name"], Literal(label)


_TRANSLATED_PARTS: Final = {
    "inputs": ToolPart.INPUT,
    "parameters": ToolPart.SETTING,
    "outputs": ToolPart.OUTPUT,
}
"""Where each kind of part a translation names has its node: `<version>/<folder>/<name>`."""


def _translated_texts(
    subject: Iri,
    translations: Mapping[str, Translation] | None,
    parts: Mapping[str, Sequence[str]],
) -> Iterator[Statement]:
    """Each translation's labels and descriptions of the parts the graph has, by folder, as
    `schema:name` and `schema:description` tagged with its language (processes.md P-21): a
    step's or Workflow's labels its inputs; a tool's also describes them, and labels and
    describes its settings and outputs. A name the version does not have is left out."""
    for language, translation in sorted((translations or {}).items()):
        for folder, names in parts.items():
            part = _TRANSLATED_PARTS[folder]
            if isinstance(translation, ToolTranslation):
                labels, descriptions = translation.texts(part)
            elif part is ToolPart.INPUT:
                labels, descriptions = translation.input_labels or {}, {}
            else:
                continue
            for name in sorted(names):
                node = subject.child(folder, name)
                if name in labels:
                    yield node, SCHEMA["name"], Literal(labels[name], language=language)
                if name in descriptions:
                    yield (
                        node,
                        SCHEMA["description"],
                        Literal(descriptions[name], language=language),
                    )


def _description(subject: Iri, description: str | None) -> Iterator[Statement]:
    if description:
        yield subject, SCHEMA["description"], Literal(description)


def _default(subject: Iri, default: JsonValue) -> Iterator[Statement]:
    if default is not None:
        text = compact_json_text(default, sort_keys=True)
        yield subject, SCHEMA["defaultValue"], Literal(text, RDF_JSON)


def _list(subject: Iri, predicate: Iri, members: Sequence[Literal]) -> Iterator[Statement]:
    """An RDF list whose cells are IRIs under `subject` (`<subject>/in/1` …), so the graph
    has no blank nodes."""
    cells = [subject.child("in", str(position)) for position in range(1, len(members) + 1)]
    yield subject, predicate, cells[0] if cells else RDF["nil"]
    for index, (cell, member) in enumerate(zip(cells, members, strict=True)):
        yield cell, RDF["first"], member
        yield cell, RDF["rest"], cells[index + 1] if index + 1 < len(cells) else RDF["nil"]


def _pinned_workflow(
    reference: VersionRef,
    workflow: WorkflowContent,
    contents: Mapping[VersionRef, ProcessContent | None],
    tool_of: Callable[[StepDefinition], ToolInterface | None],
    iris: InstanceIris,
) -> Iterator[Statement]:
    subject = iris.item_version(reference)
    try:
        flat = flatten_workflow(reference, contents.get, maximum_depth=len(contents))
    except DmwError as error:
        if error.code is not ErrorCode.DEFINITION_INVALID:
            raise
        # A Workflow's pinned library may no longer be bound.
        declarations = workflow_declarations(workflow, None, {})
    else:
        steps = {
            step.key: step_declarations(step.definition, tool_of(step.definition))
            for step in flat.steps
        }
        declarations = workflow_declarations(workflow, flat, steps, contents.get)
        yield from _filled_inputs(subject, declarations.inputs, flat, iris)
    yield from declaration_statements(
        subject,
        declarations.inputs if declarations.inputs_derived else (),
        declarations.outputs,
        outputs_are_exports=True,
        translations=workflow.translations,
    )


def _filled_inputs(
    subject: Iri, inputs: Iterable[InputDeclaration], flat: FlatWorkflow, iris: InstanceIris
) -> Iterator[Statement]:
    """Each Workflow input's link to the input it fills (F26), the link form of its stored
    `dmwp:destination`: the input of the step's own placement, in the Workflow version that
    places it, however deep (`FlatWorkflow.placement`)."""
    for declaration in inputs:
        if not isinstance(declaration, WorkflowInputDeclaration):
            continue
        step = flat.step(declaration.destination_step)
        if step is None:
            continue  # the definition check names a destination no step has
        placed_by, key = flat.placement(step)
        filled = workflow_step_of(iris.item_version(placed_by), key).child(
            "inputs", declaration.destination_input
        )
        yield subject.child("inputs", declaration.name), DMWP.term("fillsInput"), filled
        # An input no wire feeds has no node of its own yet: it gets its key here.
        yield filled, RDF_TYPE, DMWP.term("Parameter")
        yield filled, DMWP.term("key"), Literal(declaration.destination_input)


def resolved_tool(
    definition: StepDefinition, read: DefinitionReader, builtin_tools: BuiltinTools
) -> ToolInterface | None:
    """A tool step's item tool among the versions or its built-in tool; `None` for other
    steps and for a pin that does not resolve."""
    if not isinstance(definition, ToolStepDefinition):
        return None
    reference = definition.tool_reference
    if isinstance(reference, BuiltinToolRef):
        return builtin_tools.get(reference)
    content = read(reference)
    return content.interface() if isinstance(content, ToolContent) else None
