"""Steps: one generic step format, `dmw-step/2`, with four kinds (W-3, W-6, W-9 to W-11,
processes.md P-1, P-9, F105).

An agent step pins its prompt and its skills, fills each placeholder from a selector or an
input, and declares its tools, output, session, compaction and capability requirements. A
human step shows instructions and its inputs and asks for a response. A tool step
(`tool_steps.py`) runs one pinned tool on frozen inputs. A talk step (`talk_steps.py`) frames
a person's follow-up to the agent of a reviewed step. NER-like annotation and OPA-like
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

from pydantic import Field, JsonValue, model_validator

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
from dmw.content.process.step_responses import (
    ChoiceResponse,
    DecideResultsResponse,
    HumanResponse,
    KeepMemoryResponse,
    ProposeChangeResponse,
    ReleasePart,
    ReleasePartResponse,
    ReviewChangeSetResponse,
    ReviewMemoryResponse,
    ReviewOutputResponse,
    WorkspaceFileResponse,
)
from dmw.content.process.talk_steps import TalkStepDefinition
from dmw.content.process.tool_steps import ToolStepDefinition
from dmw.content.process.translations import Translations
from dmw.content.process.value_kinds import ValueKind
from dmw.content.process.vocabulary_types import KindOf, ProjectTypes, StepDerivation
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.refs import VersionRef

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
    THREAD_LOG = "thread_log"
    """Kept in the Thread log for a later step of the Run, such as a review and
    `builtin:save_annotations@1`, which saves them into a change set: neither proposed in
    the background nor handed to knowledge data (G2; built provisionally, awaiting
    acceptance)."""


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
    translations: Translations = None
    prompt: VersionRefText
    """The prompt version, pinned (W-5)."""
    agent_instructions: Annotated[VersionRefText | None, Field(exclude_if=is_unset)] = None
    """This step's own agent instructions: a prompt version with no placeholders, sent as written
    in the step's turn beside the run's (WD-1+3 VA-05, D-2). `None`: the run's alone."""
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
    kind_of: KindOf = None
    """The more general item this one is a kind of (P-19); `None` for none."""
    derived_from: StepDerivation = None
    """The exact step versions this one was derived from (P-16); `None` for none."""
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


class HumanStepDefinition(DefinitionModel):
    kind: Literal["human"]
    name: ItemName
    description: DefinitionText
    translations: Translations = None
    instructions: DefinitionText
    """Markdown shown to participants."""
    inputs: dict[KeyName, InputSlot] = Field(max_length=MAXIMUM_INPUT_SLOTS)
    response: HumanResponse
    lifecycle: OptionalLifecycle = None
    """`None` is active (process-governance.md PG-6)."""
    types: ProjectTypes = None
    """Classes of the project's vocabulary this step is (processes.md P-18)."""
    kind_of: KindOf = None
    """The more general item this one is a kind of (P-19); `None` for none."""
    derived_from: StepDerivation = None
    """The exact step versions this one was derived from (P-16); `None` for none."""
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
                response,
                ReviewOutputResponse
                | ReviewChangeSetResponse
                | ReviewMemoryResponse
                | DecideResultsResponse,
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
        # A result's key was `text` before it had a kind of its own (A8); stored versions keep it.
        # An item is an assembled vita's manifest, deciding its parts together (E4).
        if isinstance(response, DecideResultsResponse) and not set(slot.accepts) <= {
            ValueKind.ANNOTATIONS,
            ValueKind.INSTANCE_DATA,
            ValueKind.RESULT,
            ValueKind.TEXT,
            ValueKind.ITEM,
        }:
            message = (
                f"decide_results reads input '{response.input}', which accepts a result: "
                "annotations, instance_data, a recorded result (result) or an assembled vita "
                "(item)"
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
        elif isinstance(self.response, ReviewMemoryResponse | DecideResultsResponse):
            # Confirm or discard; accept or reject: the decision is the step's output.
            parts[OutputPartName.CHOICE.value] = frozenset({ValueKind.CHOICE})
        return MappingProxyType(parts)


type StepDefinition = Annotated[
    AgentStepDefinition | HumanStepDefinition | ToolStepDefinition | TalkStepDefinition,
    Field(discriminator="kind"),
]


class StepContent(DefinitionModel):
    """A step item: its definition, told apart from other item kinds by `kind: "step"`.
    The file holds the definition's fields, whose own `kind` is `agent`, `human`, `tool`
    or `talk`."""

    kind: Literal["step"]
    definition: StepDefinition

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.STEP

    @property
    def name(self) -> str:
        return self.definition.name

    @property
    def description(self) -> str:
        return self.definition.description

    @property
    def translations(self) -> Translations:
        return self.definition.translations

    @property
    def derived_from_steps(self) -> tuple[VersionRef, ...]:
        """The exact step versions it was derived from (P-16)."""
        return tuple(VersionRef.parse(source) for source in self.definition.derived_from or ())


def reads_source_version(definition: StepDefinition) -> bool:
    """Whether the step reads the Thread's bound source version, as a Workflow that imports a
    hosted source's commits must (content.md D-18)."""
    return bool(source_version_selectors(definition))


def source_version_selectors(definition: StepDefinition) -> tuple[SourceVersionSelector, ...]:
    """The step's reads of the Thread's bound source version, each with the paths it takes."""
    if isinstance(definition, ToolStepDefinition):
        sources = definition.inputs.values()
    elif isinstance(definition, AgentStepDefinition):
        sources = definition.placeholders.values()
    else:
        return ()
    return tuple(
        source.selector
        for source in sources
        if isinstance(source, SelectorSource) and isinstance(source.selector, SourceVersionSelector)
    )
