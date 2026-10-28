"""Steps: one generic step format, `dmw-step/2`, with three kinds (W-3, W-6, W-9 to W-11,
processes.md P-1, P-9).

An agent step pins its prompt and its skills, fills each placeholder from a selector or an
input, and declares its tools, output, session, compaction and capability requirements. A
human step shows instructions and its inputs and asks for a response. A tool step
(`tool_steps.py`) runs one pinned tool on frozen inputs. NER-like annotation and OPA-like
proposal are configurations of the same format, with no step-specific code.

`dmw-step/1` files are read as `/2` (`definition_files.py`): no skills, no item tools, the
capability object as requirements. Rules within one step are checked here; rules across
items (the prompt's placeholders, pinned versions, the catalogue) in
`definition_checks.py`.
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import Field, JsonValue, StringConstraints, model_validator

from dmw.content.process.declarations.model import DeclaredInputs, DeclaredOutputs
from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    LocalName,
    VersionRefText,
    is_unset,
)
from dmw.content.process.lifecycle import OptionalLifecycle
from dmw.content.process.requirements import (
    CapabilityKey,
    CapabilityRequirement,
    requires,
)
from dmw.content.process.selectors import LabelListSelector, SourceVersionSelector
from dmw.content.process.step_inputs import (
    InputSlot,
    InputSource,
    PlaceholderSource,
    SelectorSource,
)
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.vocabulary_types import ProjectTypes
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping

MAXIMUM_PLACEHOLDERS: Final = 50
MAXIMUM_INPUT_SLOTS: Final = 20
MAXIMUM_TOOLS: Final = 50
MAXIMUM_SKILLS: Final = 20


class OutputPartName(StrEnum):
    """The parts agent and human steps produce (W-6). A tool step's parts are its tool's
    output names (`tool_steps.py`)."""

    ANSWER = "answer"
    RESULT = "result"
    COMMENT = "comment"
    CHOICE = "choice"


class ToolPermissions(DefinitionModel):
    dmw: tuple[KeyName, ...] = Field(max_length=MAXIMUM_TOOLS)
    """DMW tools (MCP endpoint) the step may call."""
    item_tools: tuple[VersionRefText, ...] = Field(max_length=MAXIMUM_TOOLS)
    """Tool versions the agent may run itself through `run_tool` (pinned; wave 2)."""
    skill_servers: tuple[LocalName, ...] = Field(max_length=MAXIMUM_TOOLS)
    """MCP servers configured on the connector."""


class SkillUseMode(StrEnum):
    OFFERED = "offered"
    """The agent sees the description and decides."""
    REQUESTED = "requested"
    """The turn note asks the agent to use it; whether it read the skill is recorded."""


class SkillUse(DefinitionModel):
    skill: VersionRefText
    """The skill version, pinned (W-5)."""
    use: SkillUseMode


class TextOutput(DefinitionModel):
    kind: Literal["text"]


class AnnotationDestination(StrEnum):
    """Where an annotation step's result goes (Q-43)."""

    CONTENT_CHANGE_SET = "content_change_set"
    """Content annotations: what a document contains. Proposed as an artifact in a change
    set of project content, reviewed by curators, bound to the versions it was made from."""
    KNOWLEDGE_DATA = "knowledge_data"
    """Extraction annotations: handed to knowledge data (module D, knowledge-data.md K-1),
    accepted there by a curator of the label list."""


class AnnotationsOutput(DefinitionModel):
    """Annotations submitted with `submit_annotations`, checked against the label list the
    named placeholder resolved to."""

    kind: Literal["annotations"]
    label_list_placeholder: KeyName
    required: bool
    destination: AnnotationDestination
    """Required, no default: content and extraction annotations go to different places."""


class InstanceDataOutput(DefinitionModel):
    """Instance data submitted with `submit_instance_data` (knowledge-data.md K-9): an ABox
    about the subject document, written against the Thread's pinned model. It goes to
    knowledge data; the step may not change the model."""

    kind: Literal["instance_data"]
    required: bool


class ChangeSetOutput(DefinitionModel):
    kind: Literal["change_set"]
    allowed_item_kinds: tuple[ProjectItemKind, ...] = Field(min_length=1)
    required: bool


type OutputContract = Annotated[
    TextOutput | AnnotationsOutput | InstanceDataOutput | ChangeSetOutput,
    Field(discriminator="kind"),
]


class SessionMode(StrEnum):
    THREAD = "thread"
    """Continue the Thread's agent session: the agent remembers the conversation."""
    ISOLATED = "isolated"
    """A fresh session that sees only this step's input."""


class SessionPolicy(DefinitionModel):
    mode: SessionMode


class CompactionMethod(DefinitionModel):
    """A named, versioned method of fitting the rendered input to its budget (W-9); the
    step catalogue says which exist and checks their parameters."""

    method: KeyName
    version: Annotated[int, Field(ge=1)]
    parameters: dict[str, JsonValue]


class StepLimits(DefinitionModel):
    timeout_seconds: Annotated[int, Field(ge=1)]
    maximum_tool_rounds: Annotated[int, Field(ge=1)]
    maximum_tool_runs: Annotated[int, Field(ge=0)]
    """How many item tools the agent may run in one turn (`run_tool`, wave 2)."""


class AgentStepDefinition(DefinitionModel):
    kind: Literal["agent"]
    name: ItemName
    description: DefinitionText
    prompt: VersionRefText
    """The prompt version, pinned (W-5)."""
    placeholders: dict[KeyName, PlaceholderSource] = Field(max_length=MAXIMUM_PLACEHOLDERS)
    inputs: dict[KeyName, InputSlot] = Field(max_length=MAXIMUM_INPUT_SLOTS)
    skills: tuple[SkillUse, ...] = Field(max_length=MAXIMUM_SKILLS)
    tools: ToolPermissions
    output: OutputContract
    session: SessionPolicy
    context_compaction: CompactionMethod
    requirements: tuple[CapabilityRequirement, ...] = Field(max_length=MAXIMUM_TOOLS)
    """What the route's model must offer (capabilities.md CAP-5)."""
    limits: StepLimits | None
    """`None` takes the `[threads]` defaults."""
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    types: ProjectTypes = None
    """Classes of the project's vocabulary this step is (processes.md P-18)."""
    declared_inputs: DeclaredInputs = None
    """What the step takes (ADR-0032 D2); `None` derives it on read."""
    declared_outputs: DeclaredOutputs = None
    """What the step gives (ADR-0032 D2); `None` derives it on read."""

    @model_validator(mode="after")
    def _sources_outputs_and_capabilities_agree(self) -> Self:
        for name, placeholder in self.placeholders.items():
            if isinstance(placeholder, InputSource) and placeholder.input not in self.inputs:
                message = (
                    f"placeholder '{name}' reads input '{placeholder.input}', which is not declared"
                )
                raise ValueError(message)
        if isinstance(self.output, AnnotationsOutput):
            source = self.placeholders.get(self.output.label_list_placeholder)
            if not (
                isinstance(source, SelectorSource)
                and isinstance(source.selector, LabelListSelector)
            ):
                message = (
                    "label_list_placeholder must name a placeholder filled by a label_list selector"
                )
                raise ValueError(message)  # noqa: TRY004 - pydantic reports ValueErrors
        structured_output = not isinstance(self.output, TextOutput)
        needs_tools = bool(self.tools.dmw or self.tools.item_tools or self.skills)
        if (needs_tools or structured_output) and not requires(
            self.requirements, CapabilityKey.TOOLS
        ):
            message = (
                "a step with DMW tools, item tools, skills or a structured output requires "
                "the capability 'tools' (skills reach the agent through DMW's MCP)"
            )
            raise ValueError(message)
        skills = [use.skill for use in self.skills]
        if len(set(skills)) != len(skills):
            message = "a skill version is listed twice"
            raise ValueError(message)
        return self

    def slots(self) -> Mapping[str, InputSlot]:
        return MappingProxyType(self.inputs)

    def output_part_kinds(self) -> Mapping[str, frozenset[ValueKind]]:
        parts = {OutputPartName.ANSWER.value: frozenset({ValueKind.TEXT})}
        if isinstance(self.output, AnnotationsOutput):
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.ANNOTATIONS})
        elif isinstance(self.output, InstanceDataOutput):
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.INSTANCE_DATA})
        elif isinstance(self.output, ChangeSetOutput):
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.CHANGE_SET})
        return MappingProxyType(parts)


class TextResponse(DefinitionModel):
    kind: Literal["text"]


class ChoiceOption(DefinitionModel):
    key: KeyName
    label: ItemName


class ChoiceResponse(DefinitionModel):
    kind: Literal["choice"]
    options: tuple[ChoiceOption, ...] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _option_keys_are_unique(self) -> Self:
        keys = [option.key for option in self.options]
        if len(set(keys)) != len(keys):
            message = "choice option keys must be unique"
            raise ValueError(message)
        return self


class CommentRule(StrEnum):
    OPTIONAL = "optional"
    REQUIRED = "required"


class ReviewOutputResponse(DefinitionModel):
    """The participant confirms or edits the structured input `input`."""

    kind: Literal["review_output"]
    input: KeyName
    comment: CommentRule


FileSuffix = Annotated[str, StringConstraints(pattern=r"^\.[a-z0-9]{1,10}$")]
"""A lowercase file name suffix with its dot, such as `.pdf`."""


class WorkspaceFileResponse(DefinitionModel):
    """The participant names one file in the host's workspace by its relative path (Q-81).
    The part `result` is a `workspace_file` value; the file itself stays on the host's PC,
    where a tool step reads it."""

    kind: Literal["workspace_file"]
    suffixes: tuple[FileSuffix, ...] = Field(min_length=1, max_length=10)
    """The file name must end with one of these, compared without case."""


class ReviewChangeSetResponse(DefinitionModel):
    """Curators review the change set the input `input` names (ADR-0026-D2): each answers
    approve, request changes, scrap or merge on its exact head, through module B's review
    rules. The step settles on a merge, a send-back or a scrap; a send-back makes the step
    that produced the change set due again."""

    kind: Literal["review_change_set"]
    input: KeyName


class ProposeChangeResponse(DefinitionModel):
    """The participant edits in the step's view, today's form or editor, and answers with
    the change set they saved (ADR-0031 D2, built provisionally, awaiting acceptance). The
    part `result` is that change set; the review step after it decides it."""

    kind: Literal["propose_change"]


class ReleasePart(StrEnum):
    """The parts of a release, one person step each, as the release dialog's pages were."""

    WHAT = "what"
    """The model version and the accepted results."""
    METADATA = "metadata"
    WHERE = "where"
    """Whether the release goes to the installation's ResearchSpace."""


class ReleasePartResponse(DefinitionModel):
    """The participant fills one part of a release (ADR-0026 slice 3b, Johannes 27 Oct): the
    step's view is that part's form, and the answer's `result` is the whole
    `release_request` with this part filled. Every part after the first reads the request so
    far from the input `input` and keeps what it holds."""

    kind: Literal["release_part"]
    part: ReleasePart
    input: KeyName | None = None


class KeepMemoryResponse(DefinitionModel):
    """The participant keeps the passages the step's inputs name as a memory, with a title,
    an optional note and a scope, in the step's view (ADR-0031 D5, built provisionally,
    awaiting acceptance). Module C creates it through its memories service; the part
    `result` names the memory. A memory active at once ends the Workflow; a proposed one
    waits for the review step after it."""

    kind: Literal["keep_memory"]
    origin: KeyName | None = Field(default=None, exclude_if=is_unset)
    """The input that names where the memory is kept from: a Thread ID, with `/<step key>`
    when it is kept from a step. `None`: no origin is recorded."""


class ReviewMemoryResponse(DefinitionModel):
    """A participant who may approve confirms or discards the proposed memory the input
    `input` names (ADR-0031 D5, built provisionally): the part `choice` is `confirm` or
    `discard`, applied through module C's memories service."""

    kind: Literal["review_memory"]
    input: KeyName


type HumanResponse = Annotated[
    TextResponse
    | ChoiceResponse
    | ReviewOutputResponse
    | WorkspaceFileResponse
    | ReviewChangeSetResponse
    | ProposeChangeResponse
    | ReleasePartResponse
    | KeepMemoryResponse
    | ReviewMemoryResponse,
    Field(discriminator="kind"),
]


class HumanStepDefinition(DefinitionModel):
    kind: Literal["human"]
    name: ItemName
    description: DefinitionText
    instructions: DefinitionText
    """Markdown shown to participants."""
    inputs: dict[KeyName, InputSlot] = Field(max_length=MAXIMUM_INPUT_SLOTS)
    response: HumanResponse
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    types: ProjectTypes = None
    """Classes of the project's vocabulary this step is (processes.md P-18)."""
    declared_inputs: DeclaredInputs = None
    """What the step takes (ADR-0032 D2); `None` derives it on read."""
    declared_outputs: DeclaredOutputs = None
    """What the step gives (ADR-0032 D2); `None` derives it on read."""

    @model_validator(mode="after")
    def _reviewed_input_is_declared(self) -> Self:
        response = self.response
        if isinstance(response, ReleasePartResponse):
            return self._release_input_is_declared(response)
        named = (
            response.origin
            if isinstance(response, KeepMemoryResponse)
            else response.input
            if isinstance(
                response, ReviewOutputResponse | ReviewChangeSetResponse | ReviewMemoryResponse
            )
            else None
        )
        if named is None:
            return self
        slot = self.inputs.get(named)
        if slot is None:
            message = f"{response.kind} reads input '{named}', which is not declared"
            raise ValueError(message)
        if isinstance(response, ReviewChangeSetResponse) and tuple(slot.accepts) != (
            ValueKind.CHANGE_SET,
        ):
            message = (
                f"review_change_set reads input '{response.input}', which must accept change_set"
            )
            raise ValueError(message)
        return self

    def _release_input_is_declared(self, response: ReleasePartResponse) -> Self:
        if response.part is ReleasePart.WHAT:
            if response.input is not None:
                message = "release_part 'what' starts the release, so it reads no input"
                raise ValueError(message)
            return self
        slot = self.inputs.get(response.input) if response.input is not None else None
        if slot is None or tuple(slot.accepts) != (ValueKind.RELEASE_REQUEST,):
            message = (
                f"release_part '{response.part.value}' reads the release so far from an input "
                "that accepts release_request"
            )
            raise ValueError(message)
        return self

    def slots(self) -> Mapping[str, InputSlot]:
        return MappingProxyType(self.inputs)

    def output_part_kinds(self) -> Mapping[str, frozenset[ValueKind]]:
        parts = {OutputPartName.COMMENT.value: frozenset({ValueKind.TEXT})}
        if isinstance(self.response, ChoiceResponse):
            parts[OutputPartName.CHOICE.value] = frozenset({ValueKind.CHOICE})
        elif isinstance(self.response, ReviewOutputResponse):
            parts[OutputPartName.RESULT.value] = frozenset(self.inputs[self.response.input].accepts)
        elif isinstance(self.response, ReviewChangeSetResponse):
            # The decision, and the change set at the head it was made on.
            parts[OutputPartName.CHOICE.value] = frozenset({ValueKind.CHOICE})
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.CHANGE_SET})
        elif isinstance(self.response, WorkspaceFileResponse):
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.WORKSPACE_FILE})
        elif isinstance(self.response, ProposeChangeResponse):
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.CHANGE_SET})
        elif isinstance(self.response, ReleasePartResponse):
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.RELEASE_REQUEST})
        elif isinstance(self.response, KeepMemoryResponse):
            # The memory, by its ID; review steps written before `memory` read it as text.
            parts[OutputPartName.RESULT.value] = frozenset({ValueKind.MEMORY, ValueKind.TEXT})
        elif isinstance(self.response, ReviewMemoryResponse):
            parts[OutputPartName.CHOICE.value] = frozenset({ValueKind.CHOICE})
        return MappingProxyType(parts)


type StepDefinition = Annotated[
    AgentStepDefinition | HumanStepDefinition | ToolStepDefinition, Field(discriminator="kind")
]


class StepContent(DefinitionModel):
    """A step item: its definition, told apart from other item kinds by `kind: "step"`.
    The file holds the definition's fields, whose own `kind` is `agent`, `human` or
    `tool`."""

    kind: Literal["step"]
    definition: StepDefinition

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.STEP

    @property
    def name(self) -> str:
        return self.definition.name


def reads_source_version(definition: StepDefinition) -> bool:
    """Whether the step reads the Thread's bound source version, as a Workflow that imports a
    hosted source's commits must (content.md D-18)."""
    if isinstance(definition, ToolStepDefinition):
        sources = definition.inputs.values()
    elif isinstance(definition, AgentStepDefinition):
        sources = definition.placeholders.values()
    else:
        return False
    return any(
        isinstance(source, SelectorSource) and isinstance(source.selector, SourceVersionSelector)
        for source in sources
    )
