"""A step version's inputs and outputs: declared, or derived on read (ADR-0032 D2; built
provisionally, awaiting acceptance).

A step that declares `declared_inputs` or `declared_outputs` gives them as stored. A step
without them, every version written before ADR-0032, gets them derived from what it
already says, so its bytes and version stay as they are (as with P-18):

- **Bindings.** A `subject_text` selector reads the Thread's subject, so the step takes
  `subject`: a document or a segment, with the segment type when it renders segments of
  one type, and a document set when it renders the selection (W-15). A `source_scope` that
  names documents or segments of the bound corpus, or a proposal into the bound corpus,
  takes `corpus`. A `source_version` selector takes `source_version`. All are required:
  preparation fails without them.
- **Slots** (W-4): one input per slot, with the kinds it accepts and its `required`.
- **Tool parameters** (P-2): one input per parameter of the pinned tool, of its
  parameter type's base (`datatypes/base_types.py`). Its default is the step's value, else
  the tool's default; it is required only when it has neither.
- **Talk steps** (F105): `changes`, what the review changed in the reviewed output, and
  `request`, the person's request, both text. A talk step gives no output of its own: its
  run is a run of the reviewed agent step.
- **Outputs**: the step's parts (W-6), or a tool step's tool outputs and `result` when it
  proposes, each with every type it may give; a change set names the item classes it may
  hold.

An agent step also states what it needs of the LLM it runs with (`llm_requirements`, F106):
who carries it out, never an input it reads. Each need is a `dmwp:requiresCapability`; the
Thread's settings choose the route it runs with (`dmwp:runsWith`). Whether an LLM carries out
part of a step at all (`uses_llm`) follows from its kind and, for a tool step, its tool's
contract.

Stored short names become type references (`TypeRef.of_stored`). `input_target` says what
an input fills. Pure.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final, Literal

from dmw.content.corpus.source_scopes import (
    CorpusScope,
    DocumentsScope,
    ExceptScope,
    IntersectionScope,
    MetadataScope,
    SegmentRefsScope,
    SegmentsScope,
    UnionScope,
)
from dmw.content.process.datatypes.base_types import (
    REPRESENTATIONS,
    BaseType,
    parameter_base,
)
from dmw.content.process.datatypes.type_model import core_types, item_class
from dmw.content.process.datatypes.type_refs import TypeRef
from dmw.content.process.declarations.model import InputDeclaration, OutputDeclaration
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.process.selectors import (
    AcceptedInstanceDataSelector,
    SegmentTypeScope,
    SourceScopeSelector,
    SourceVersionSelector,
    SubjectTextSelector,
)
from dmw.content.process.step_inputs import InputSource, SelectorSource
from dmw.content.process.steps import (
    AgentStepDefinition,
    ChangeSetOutput,
    HumanStepDefinition,
    OutputPartName,
)
from dmw.content.process.talk_steps import (
    TALK_CHANGES_PLACEHOLDER,
    TALK_REQUEST_PLACEHOLDER,
    TalkStepDefinition,
)
from dmw.content.process.tool_steps import (
    CorpusProposalTarget,
    ProposalTarget,
    ToolStepDefinition,
)
from dmw.content.process.tools import ModelUse
from dmw.content.process.value_kinds import ValueKind

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping

    from pydantic import JsonValue

    from dmw.content.corpus.source_scopes import SourceScope
    from dmw.content.process.datatypes.type_model import TypeModel
    from dmw.content.process.requirements import CapabilityRequirement
    from dmw.content.process.step_inputs import InputSlot, PlaceholderSource
    from dmw.content.process.steps import StepDefinition
    from dmw.content.process.tools import ToolInterface, ToolParameter
    from dmw.content.project.item_kinds import ProjectItemKind

ThreadBinding = Literal["subject", "corpus", "source_version"]
"""A Thread binding a binding input takes (`binding_of`)."""
SUBJECT_INPUT: Final = "subject"
CORPUS_INPUT: Final = "corpus"
SOURCE_VERSION_INPUT: Final = "source_version"
_BINDING_SUFFIX: Final = "_binding"
"""Added to a binding input's name when a slot or parameter of the step has that name, with
a number after it while that is taken too."""


class InputTarget(StrEnum):
    """What a step input fills."""

    SLOT = "slot"
    """The input slot of its name (W-4)."""
    PARAMETER = "parameter"
    """The tool parameter of its name (P-2)."""
    BINDING = "binding"
    """A Thread binding its selectors read: the subject, the corpus or the source version."""
    TALK = "talk"
    """A talk step's placeholder of its name: the review's changes or the person's request
    (F105)."""


ROUTE_TYPE: Final = DMWP.term("LlmRoute").value
"""What an agent step runs with: the range of `dmwp:runsWith`."""

type StepKind = Literal["agent", "human", "tool", "talk"]
"""A step definition's `kind`."""


@dataclass(frozen=True, slots=True)
class KindAxes:
    """What a step's kind alone says on Johannes's two axes (30 Oct 11:35; WD-1+3)."""

    needs_person: bool | None
    """A person answers every step of the kind; `None` where its placement decides."""
    uses_llm: bool
    """An LLM carries out part of every step of the kind; a tool step's own tool's contract
    says it for that step (`uses_llm`), and no tool contract can say yes yet."""


KIND_AXES: Final[Mapping[StepKind, KindAxes]] = MappingProxyType(
    {
        "agent": KindAxes(needs_person=None, uses_llm=True),
        "human": KindAxes(needs_person=True, uses_llm=False),
        "tool": KindAxes(needs_person=None, uses_llm=False),
        "talk": KindAxes(needs_person=True, uses_llm=True),
    }
)
"""The one table of what each step kind implies: a person step's response and a talk step's
request are a person's; an agent's and a talk step's agent is an LLM. The planner
(`StepPlan.needs_person`) and `uses_llm` read it, and the web app is served it, so a kind's
mark and the legend say what the kind implies and a card marks only the rest."""


@dataclass(frozen=True, slots=True)
class LlmRequirements:
    """What an agent step needs of the LLM it runs with: a route of `ROUTE_TYPE` that meets
    `requirements` (`dmwp:requiresCapability`). Which route it runs with is the Thread's."""

    requirements: tuple[CapabilityRequirement, ...]


@dataclass(frozen=True, slots=True)
class StepDeclarations:
    inputs: tuple[InputDeclaration, ...]
    outputs: tuple[OutputDeclaration, ...]
    inputs_derived: bool
    """`True` when the step stores no `declared_inputs`."""
    outputs_derived: bool
    llm_requirements: LlmRequirements | None = None
    """An agent step's; `None` for a human or tool step, which no LLM carries out."""
    uses_llm: bool | None = None
    """An LLM carries out part of the step (`uses_llm`); `None` while its tool doesn't
    resolve."""

    def required_inputs(self) -> tuple[InputDeclaration, ...]:
        return tuple(declaration for declaration in self.inputs if declaration.required)


def step_declarations(definition: StepDefinition, tool: ToolInterface | None) -> StepDeclarations:
    """The step's inputs and outputs. `tool`, a tool step's pinned tool or built-in; `None`
    when it does not resolve, so its parameters and tool outputs are unknown."""
    return StepDeclarations(
        inputs=(
            definition.declared_inputs
            if definition.declared_inputs is not None
            else derived_inputs(definition, tool)
        ),
        outputs=(
            definition.declared_outputs
            if definition.declared_outputs is not None
            else derived_outputs(definition, tool)
        ),
        inputs_derived=definition.declared_inputs is None,
        outputs_derived=definition.declared_outputs is None,
        llm_requirements=(
            LlmRequirements(tuple(definition.requirements))
            if isinstance(definition, AgentStepDefinition)
            else None
        ),
        uses_llm=uses_llm(definition, tool),
    )


def uses_llm(definition: StepDefinition, tool: ToolInterface | None) -> bool | None:
    """Whether an LLM carries out part of the step (Johannes, 30 Oct: "agentic ones having
    LLMs as part of it"): what its kind implies (`KIND_AXES`), but for a tool step its pinned
    tool's contract (`model_use`): no tool use writes text with an LLM (`completion` is
    reserved, `tools.parse_tool`), and an embedding model is no LLM. `None` while the tool
    doesn't resolve: unknown, never a guessed no."""
    if isinstance(definition, ToolStepDefinition):
        return None if tool is None else _tool_uses_llm(tool.model_use)
    return KIND_AXES[definition.kind].uses_llm


def _tool_uses_llm(use: ModelUse) -> bool:
    """Each model use, named, so a new one needs its own answer here."""
    match use:
        case ModelUse.NONE | ModelUse.EMBEDDING:
            return False


def input_target(
    definition: StepDefinition, declaration: InputDeclaration, types: TypeModel | None = None
) -> InputTarget:
    """What a step input fills: the slot of its name; else a binding when it takes only
    Thread bindings; else, in a tool step, the tool parameter of its name (P-2); else a
    binding. `types`: the closure's type model, for an input of a project type; the core's
    when `None`."""
    if declaration.name in definition.slots():
        return InputTarget.SLOT
    if isinstance(definition, TalkStepDefinition):
        return InputTarget.TALK
    if isinstance(definition, ToolStepDefinition) and not takes_only_bindings(declaration, types):
        return InputTarget.PARAMETER
    return InputTarget.BINDING


def takes_only_bindings(declaration: InputDeclaration, types: TypeModel | None = None) -> bool:
    """Whether every type the input accepts is a Thread binding (W-5): a corpus entry, a
    corpus or a source version."""
    model = types or core_types()
    bases = [model.base_of(reference.type) for reference in declaration.accepts]
    return all(base is not None and REPRESENTATIONS[base].binding for base in bases)


def value_inputs(definition: StepDefinition) -> frozenset[str]:
    """The slots a step run's value can fill: those a placeholder or a tool input reads
    (W-4), and every slot of a human step, which shows each to its participants. A slot
    only a few-shot ranking reads takes an entry, not a value."""
    if isinstance(definition, HumanStepDefinition):
        return frozenset(definition.inputs)
    return frozenset(
        source.input for source in _sources(definition) if isinstance(source, InputSource)
    )


def binding_of(declaration: InputDeclaration, types: TypeModel | None = None) -> ThreadBinding:
    """The binding a binding input fills, by its types' bases: `corpus`, `source_version`, or
    else `subject`."""
    model = types or core_types()
    bases = {model.base_of(reference.type) for reference in declaration.accepts}
    for base, binding in _BINDINGS:
        if base in bases:
            return binding
    return SUBJECT_INPUT


_BINDINGS: Final[tuple[tuple[BaseType, ThreadBinding], ...]] = (
    (BaseType.CORPUS, CORPUS_INPUT),
    (BaseType.SOURCE_VERSION, SOURCE_VERSION_INPUT),
)


def derived_inputs(
    definition: StepDefinition, tool: ToolInterface | None
) -> tuple[InputDeclaration, ...]:
    if isinstance(definition, TalkStepDefinition):
        return _TALK_INPUTS
    slots = definition.slots()
    parameters = {} if tool is None else dict(tool.parameters)
    taken = {*slots, *parameters}
    inputs = [
        *_binding_inputs(definition, taken),
        *(
            _slot_input(name, slot, _slot_description(definition, name, tool))
            for name, slot in slots.items()
        ),
        *(
            _parameter_input(name, parameter, definition)
            for name, parameter in parameters.items()
            if name not in slots
        ),
    ]
    return tuple(inputs)


def derived_outputs(
    definition: StepDefinition, tool: ToolInterface | None
) -> tuple[OutputDeclaration, ...]:
    if isinstance(definition, ToolStepDefinition):
        parts = definition.output_part_kinds_for({} if tool is None else tool.outputs)
    else:
        parts = definition.output_part_kinds()
    held = tuple(item_class(kind) for kind in proposed_item_kinds(definition))
    return tuple(
        OutputDeclaration(
            name=name,
            produces=tuple(
                _output_type(kind, held if name == OutputPartName.RESULT.value else ())
                for kind in ValueKind
                if kind in kinds
            ),
        )
        for name, kinds in parts.items()
    )


def _output_type(kind: ValueKind, held: tuple[str, ...]) -> TypeRef:
    """A part's type; a proposal's change set names the item classes it may hold."""
    reference = TypeRef.of_stored(kind)
    if kind is ValueKind.CHANGE_SET and held:
        return reference.model_copy(update={"holds": held})
    return reference


def proposed_item_kinds(definition: StepDefinition) -> tuple[ProjectItemKind, ...]:
    """The item kinds the change set in a step's `result` may hold."""
    if isinstance(definition, AgentStepDefinition) and isinstance(
        definition.output, ChangeSetOutput
    ):
        return definition.output.allowed_item_kinds
    if (
        isinstance(definition, ToolStepDefinition)
        and definition.propose is not None
        and isinstance(definition.propose.target, ProposalTarget)
    ):
        return (definition.propose.target.kind,)
    return ()


def _sources(definition: StepDefinition) -> Iterable[PlaceholderSource]:
    if isinstance(definition, AgentStepDefinition):
        return definition.placeholders.values()
    if isinstance(definition, ToolStepDefinition):
        return definition.inputs.values()
    return ()


def _binding_inputs(definition: StepDefinition, taken: set[str]) -> list[InputDeclaration]:
    selectors = [
        source.selector for source in _sources(definition) if isinstance(source, SelectorSource)
    ]
    subject_reads = [
        selector for selector in selectors if isinstance(selector, SubjectTextSelector)
    ]
    inputs: list[InputDeclaration] = []
    # `accepted_instance_data@2` reads what was accepted on the subject document.
    if subject_reads or any(
        isinstance(selector, AcceptedInstanceDataSelector) and selector.version != 1
        for selector in selectors
    ):
        inputs.append(_subject_input(_free_name(SUBJECT_INPUT, taken), subject_reads))
    proposes_into_corpus = (
        isinstance(definition, ToolStepDefinition)
        and definition.propose is not None
        and isinstance(definition.propose.target, CorpusProposalTarget)
    )
    if proposes_into_corpus or any(
        isinstance(selector, SourceScopeSelector) and _reads_corpus(selector.scope)
        for selector in selectors
    ):
        inputs.append(
            _binding(
                _free_name(CORPUS_INPUT, taken),
                (TypeRef.of_base(BaseType.CORPUS),),
                "The corpus version the Thread is bound to.",
            )
        )
    if any(isinstance(selector, SourceVersionSelector) for selector in selectors):
        inputs.append(
            _binding(
                _free_name(SOURCE_VERSION_INPUT, taken),
                (TypeRef.of_stored(ValueKind.SOURCE_VERSION),),
                "The commit of a hosted source the Thread is bound to.",
            )
        )
    return inputs


def _subject_input(name: str, reads: list[SubjectTextSelector]) -> InputDeclaration:
    """A document, a segment (of the one segment type the step renders, if it names one),
    and, when a selector renders the selection, several corpus entries (W-15)."""
    segment_types = {
        read.scope.segment_type for read in reads if isinstance(read.scope, SegmentTypeScope)
    }
    accepts = [
        TypeRef.of_base(BaseType.DOCUMENT),
        TypeRef(
            type=BaseType.SEGMENT.value,
            segment_type=next(iter(segment_types)) if len(segment_types) == 1 else None,
        ),
    ]
    if any(read.scope == "selection" for read in reads):
        accepts.append(TypeRef.of_base(BaseType.CORPUS_ENTRY, many=True))
    return _binding(
        name, tuple(accepts), "The document, segment or selected entries the Thread works on."
    )


def _reads_corpus(scope: SourceScope) -> bool:
    match scope:
        case (
            CorpusScope()
            | DocumentsScope()
            | MetadataScope()
            | SegmentsScope()
            | SegmentRefsScope()
        ):
            return True
        case UnionScope():
            return any(_reads_corpus(part) for part in scope.union)
        case IntersectionScope():
            return any(_reads_corpus(part) for part in scope.intersection)
        case ExceptScope():
            return any(_reads_corpus(part) for part in scope.except_)
        case _:
            return False


def _free_name(name: str, taken: set[str]) -> str:
    """`name`, or the first of `<name>_binding`, `<name>_binding_2`, … no slot or parameter
    of the step has, so `input_target` calls it a binding."""
    candidates = (name, f"{name}{_BINDING_SUFFIX}")
    free = next((candidate for candidate in candidates if candidate not in taken), None)
    number = 2
    while free is None:
        candidate = f"{name}{_BINDING_SUFFIX}_{number}"
        free = None if candidate in taken else candidate
        number += 1
    return free


_TALK_INPUTS: Final = (
    InputDeclaration(
        name=TALK_CHANGES_PLACEHOLDER,
        accepts=(TypeRef.of_base(BaseType.STRING),),
        required=True,
        label="Changes",
        description="What the review changed in the reviewed output.",
    ),
    InputDeclaration(
        name=TALK_REQUEST_PLACEHOLDER,
        accepts=(TypeRef.of_base(BaseType.STRING),),
        required=True,
        label="Request",
        description="What the person asks the agent to do.",
    ),
)
"""A talk step's inputs: the review gives the changes, the person the request (F105)."""


def _binding(name: str, accepts: tuple[TypeRef, ...], description: str) -> InputDeclaration:
    return InputDeclaration(
        name=name, accepts=accepts, required=True, label=_label(name), description=description
    )


def _slot_input(name: str, slot: InputSlot, description: str) -> InputDeclaration:
    return InputDeclaration(
        name=name,
        accepts=tuple(TypeRef.of_stored(kind) for kind in slot.accepts),
        required=slot.required,
        label=_label(name),
        description=description,
    )


def _slot_description(definition: StepDefinition, slot: str, tool: ToolInterface | None) -> str:
    """The description of the tool input a tool step's slot fills, if it has one."""
    if not isinstance(definition, ToolStepDefinition) or tool is None:
        return ""
    for tool_input, source in definition.inputs.items():
        declared = tool.inputs.get(tool_input)
        if isinstance(source, InputSource) and source.input == slot and declared is not None:
            return declared.description or ""
    return ""


def _parameter_input(
    name: str, parameter: ToolParameter, definition: StepDefinition
) -> InputDeclaration:
    values: Mapping[str, JsonValue] = (
        definition.parameters if isinstance(definition, ToolStepDefinition) else {}
    )
    default: JsonValue = values.get(name, parameter.default)
    return InputDeclaration(
        name=name,
        accepts=(TypeRef.of_base(parameter_base(parameter.type)),),
        required=default is None,
        default=default,
        label=_label(name),
        description=parameter.description or "",
        parameter=parameter,
    )


def _label(name: str) -> str:
    return name.replace("_", " ").capitalize()
