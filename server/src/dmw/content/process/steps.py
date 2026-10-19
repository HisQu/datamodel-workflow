"""Steps: one generic step format, `dmw-step/1`, with two kinds (W-3, W-6, W-9 to W-11).

An agent step pins its prompt, fills each placeholder from a selector or an input, and
declares its tools, output, session, compaction and required capabilities. A human step
shows instructions and its inputs and asks for a response. NER-like annotation and
OPA-like proposal are configurations of the same format, with no step-specific code.

Rules within one step are checked here; rules across items (the prompt's placeholders,
pinned versions, the catalogue) in `definition_checks.py`.
"""

from __future__ import annotations

from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Annotated, Final, Literal, Self

from pydantic import Field, JsonValue, model_validator

from dmw.content.process.definition_values import (
    DefinitionModel,
    DefinitionText,
    ItemName,
    KeyName,
    LocalName,
    VersionRefText,
)
from dmw.content.process.selectors import LabelListSelector, Selector
from dmw.content.project.item_kinds import ProjectItemKind

if TYPE_CHECKING:
    from collections.abc import Mapping

MAXIMUM_PLACEHOLDERS: Final = 50
MAXIMUM_INPUT_SLOTS: Final = 20
MAXIMUM_TOOLS: Final = 50


class PartKind(StrEnum):
    """Kinds of step output parts and of what input slots accept (W-6)."""

    TEXT = "text"
    CHOICE = "choice"
    ANNOTATIONS = "annotations"
    CHANGE_SET = "change_set"


class OutputPartName(StrEnum):
    ANSWER = "answer"
    RESULT = "result"
    COMMENT = "comment"
    CHOICE = "choice"


class InputSlot(DefinitionModel):
    accepts: tuple[PartKind, ...] = Field(min_length=1)
    required: bool


class SelectorSource(DefinitionModel):
    source: Literal["selector"]
    selector: Selector


class InputSource(DefinitionModel):
    source: Literal["input"]
    input: KeyName
    """The input slot whose bound part fills the placeholder."""


type PlaceholderSource = Annotated[SelectorSource | InputSource, Field(discriminator="source")]


class ToolPermissions(DefinitionModel):
    dmw: tuple[KeyName, ...] = Field(max_length=MAXIMUM_TOOLS)
    """DMW tools (MCP endpoint) the step may call."""
    skill_servers: tuple[LocalName, ...] = Field(max_length=MAXIMUM_TOOLS)
    agent_skills: tuple[LocalName, ...] = Field(max_length=MAXIMUM_TOOLS)


class TextOutput(DefinitionModel):
    kind: Literal["text"]


class AnnotationsOutput(DefinitionModel):
    """Annotations submitted with `submit_annotations`, checked against the label list the
    named placeholder resolved to."""

    kind: Literal["annotations"]
    label_list_placeholder: KeyName
    required: bool


class ChangeSetOutput(DefinitionModel):
    kind: Literal["change_set"]
    allowed_item_kinds: tuple[ProjectItemKind, ...] = Field(min_length=1)
    required: bool


type OutputContract = Annotated[
    TextOutput | AnnotationsOutput | ChangeSetOutput, Field(discriminator="kind")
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


class RequiredCapabilities(DefinitionModel):
    text: bool
    reasoning: bool
    tools: bool
    skills: bool
    image_input: bool
    minimum_context_tokens: Annotated[int, Field(ge=1)] | None


class StepLimits(DefinitionModel):
    timeout_seconds: Annotated[int, Field(ge=1)]
    maximum_tool_rounds: Annotated[int, Field(ge=1)]


class AgentStepDefinition(DefinitionModel):
    kind: Literal["agent"]
    name: ItemName
    description: DefinitionText
    prompt: VersionRefText
    """The prompt version, pinned (W-5)."""
    placeholders: dict[KeyName, PlaceholderSource] = Field(max_length=MAXIMUM_PLACEHOLDERS)
    inputs: dict[KeyName, InputSlot] = Field(max_length=MAXIMUM_INPUT_SLOTS)
    tools: ToolPermissions
    output: OutputContract
    session: SessionPolicy
    context_compaction: CompactionMethod
    required_capabilities: RequiredCapabilities
    limits: StepLimits | None
    """`None` takes the `[threads]` defaults."""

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
        capabilities = self.required_capabilities
        structured_output = not isinstance(self.output, TextOutput)
        if (self.tools.dmw or structured_output) and not capabilities.tools:
            message = "a step with DMW tools or a structured output requires tools: true"
            raise ValueError(message)
        if self.tools.agent_skills and not capabilities.skills:
            message = "a step with agent skills requires skills: true"
            raise ValueError(message)
        return self

    def output_part_kinds(self) -> Mapping[OutputPartName, frozenset[PartKind]]:
        parts = {OutputPartName.ANSWER: frozenset({PartKind.TEXT})}
        if isinstance(self.output, AnnotationsOutput):
            parts[OutputPartName.RESULT] = frozenset({PartKind.ANNOTATIONS})
        elif isinstance(self.output, ChangeSetOutput):
            parts[OutputPartName.RESULT] = frozenset({PartKind.CHANGE_SET})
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


type HumanResponse = Annotated[
    TextResponse | ChoiceResponse | ReviewOutputResponse, Field(discriminator="kind")
]


class HumanStepDefinition(DefinitionModel):
    kind: Literal["human"]
    name: ItemName
    description: DefinitionText
    instructions: DefinitionText
    """Markdown shown to participants."""
    inputs: dict[KeyName, InputSlot] = Field(max_length=MAXIMUM_INPUT_SLOTS)
    response: HumanResponse

    @model_validator(mode="after")
    def _reviewed_input_is_declared(self) -> Self:
        if (
            isinstance(self.response, ReviewOutputResponse)
            and self.response.input not in self.inputs
        ):
            message = f"review_output reads input '{self.response.input}', which is not declared"
            raise ValueError(message)
        return self

    def output_part_kinds(self) -> Mapping[OutputPartName, frozenset[PartKind]]:
        parts = {OutputPartName.COMMENT: frozenset({PartKind.TEXT})}
        if isinstance(self.response, ChoiceResponse):
            parts[OutputPartName.CHOICE] = frozenset({PartKind.CHOICE})
        elif isinstance(self.response, ReviewOutputResponse):
            parts[OutputPartName.RESULT] = frozenset(self.inputs[self.response.input].accepts)
        return MappingProxyType(parts)


type StepDefinition = Annotated[
    AgentStepDefinition | HumanStepDefinition, Field(discriminator="kind")
]


class StepContent(DefinitionModel):
    """A step item: its definition, told apart from other item kinds by `kind: "step"`.
    The file holds the definition's fields, whose own `kind` is `agent` or `human`."""

    kind: Literal["step"]
    definition: StepDefinition

    @property
    def item_kind(self) -> ProjectItemKind:
        return ProjectItemKind.STEP

    @property
    def name(self) -> str:
        return self.definition.name
