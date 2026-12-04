"""The file formats of process definitions (workflows.md W-1, W-2, processes.md P-2, P-7,
P-8).

Prompts and skills are Markdown with a line header (`prompts.py`, `skills.py`); tools are
scripts with a TOML header (`tools.py`); text artifacts are Markdown and structured ones
canonical JSON (`artifacts.py`). Label lists, steps, Workflows and capability overrides
(capabilities.md CAP-4) are canonical JSON
(content D-4): the content's fields, `format` and `item_id`. A step file holds its
definition's fields, whose `kind` is `agent`, `human` or `tool`. Equal content always
gives equal bytes, so an unchanged definition keeps its blob and its version.

Steps and Workflows are written as `dmw-step/2` and `dmw-workflow/2`. Files of `/1` stay
readable: they are read as `/2` (processes.md P-1, P-13), so their blobs and versions do
not change.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pydantic import JsonValue, TypeAdapter, ValidationError

from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.process.artifacts import (
    ARTIFACT_FORMAT,
    ArtifactContent,
    is_artifact_file,
    parse_artifact,
    serialise_artifact,
)
from dmw.content.process.capability_overrides import CapabilityOverridesContent
from dmw.content.process.declarations.first_draft import declarations_of_first_draft
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.prompts import (
    PROMPT_FILE_START,
    PromptContent,
    parse_prompt,
    serialise_prompt,
)
from dmw.content.process.requirements import RequiredCapabilities, requirements_of_version_1
from dmw.content.process.skills import SkillContent, is_skill_file, parse_skill, serialise_skill
from dmw.content.process.steps import StepContent, StepDefinition
from dmw.content.process.tools import ToolContent, is_tool_file, parse_tool, serialise_tool
from dmw.content.process.workflows import WorkflowContent, WorkflowRole
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Mapping

    from dmw.content.process.lifecycle import ItemLifecycle

type ProcessContent = (
    PromptContent
    | LabelListContent
    | StepContent
    | WorkflowContent
    | ToolContent
    | SkillContent
    | ArtifactContent
    | CapabilityOverridesContent
)

PROCESS_CONTENT_TYPES: Final = (
    PromptContent,
    LabelListContent,
    StepContent,
    WorkflowContent,
    ToolContent,
    SkillContent,
    ArtifactContent,
    CapabilityOverridesContent,
)
"""The classes of `ProcessContent`, for `isinstance`."""

CAPABILITY_OVERRIDES_FORMAT: Final = "dmw-capability-overrides/1"
DEFINITION_FORMATS: Final[Mapping[ProjectItemKind, str]] = MappingProxyType(
    {
        ProjectItemKind.PROMPT: "dmw-prompt/1",
        ProjectItemKind.LABEL_LIST: "dmw-label-list/1",
        ProjectItemKind.STEP: "dmw-step/2",
        ProjectItemKind.WORKFLOW: "dmw-workflow/2",
        ProjectItemKind.TOOL: "dmw-tool/1",
        ProjectItemKind.SKILL: "dmw-skill/1",
        ProjectItemKind.ARTIFACT: ARTIFACT_FORMAT,
        ProjectItemKind.CAPABILITY_OVERRIDES: CAPABILITY_OVERRIDES_FORMAT,
    }
)
STEP_FORMAT_VERSION_1: Final = "dmw-step/1"
WORKFLOW_FORMAT_VERSION_1: Final = "dmw-workflow/1"
# `dmw-step/2` and `dmw-workflow/2` read two shapes of declared inputs and outputs: ADR-0032's
# first draft (data `kinds`), stored on 27 Oct before its revision, and today's type references
# (`accepts`, `produces`). Stored files keep their bytes (clean provenance), so the reader
# converts the first draft (`declarations/first_draft.py`); writes use today's shape. A
# format version of its own for the new shape is a follow-up (batch 8 backlog: `/3`, for the
# files that declare inputs or outputs).
_KIND_OF_JSON_FORMAT: Final[Mapping[str, ProjectItemKind]] = MappingProxyType(
    {
        "dmw-label-list/1": ProjectItemKind.LABEL_LIST,
        STEP_FORMAT_VERSION_1: ProjectItemKind.STEP,
        "dmw-step/2": ProjectItemKind.STEP,
        WORKFLOW_FORMAT_VERSION_1: ProjectItemKind.WORKFLOW,
        "dmw-workflow/2": ProjectItemKind.WORKFLOW,
        ARTIFACT_FORMAT: ProjectItemKind.ARTIFACT,
        CAPABILITY_OVERRIDES_FORMAT: ProjectItemKind.CAPABILITY_OVERRIDES,
    }
)
_STEP_DEFINITION_ADAPTER: Final = TypeAdapter[StepDefinition](StepDefinition)
_FORMAT_FIELD: Final = "format"
_ITEM_ID_FIELD: Final = "item_id"
_KIND_FIELD: Final = "kind"


@dataclass(frozen=True, slots=True)
class DefinitionLimits:
    maximum_item_bytes: int
    maximum_prompt_characters: int
    maximum_labels_per_list: int
    maximum_workflow_steps: int
    maximum_workflow_depth: int
    maximum_tool_file_bytes: int
    maximum_skill_description_characters: int


@dataclass(frozen=True, slots=True)
class StoredDefinition:
    item_id: ItemId
    content: ProcessContent


def serialise_definition(
    item_id: ItemId, content: ProcessContent, limits: DefinitionLimits
) -> bytes:
    """The canonical file of a definition; `CONTENT_LIMIT_EXCEEDED` past a limit."""
    _check_size_limits(content, limits)
    match content:
        case PromptContent():
            file_content = serialise_prompt(item_id, content)
        case ToolContent():
            file_content = serialise_tool(item_id, content)
        case SkillContent():
            file_content = serialise_skill(item_id, content)
        case ArtifactContent():
            file_content = serialise_artifact(item_id, content)
        case _:
            fields: dict[str, JsonValue] = (
                content.definition.model_dump(mode="json", by_alias=True)
                if isinstance(content, StepContent)
                else content.model_dump(mode="json", by_alias=True, exclude={_KIND_FIELD})
            )
            file_content = canonical_json_bytes(
                {
                    **fields,
                    _FORMAT_FIELD: DEFINITION_FORMATS[content.item_kind],
                    _ITEM_ID_FIELD: str(item_id),
                }
            )
    maximum = (
        limits.maximum_tool_file_bytes
        if isinstance(content, ToolContent)
        else limits.maximum_item_bytes
    )
    if len(file_content) > maximum:
        setting = (
            "content.maximum_tool_file_bytes"
            if isinstance(content, ToolContent)
            else "content.maximum_item_bytes"
        )
        msg = f"An item may have at most {maximum} bytes."
        raise _limit_exceeded(msg, setting)
    return file_content


def lifecycle_field(content: ProcessContent) -> ItemLifecycle | None:
    """The stored `lifecycle` of a process item; capability overrides have none."""
    match content:
        case StepContent(definition=definition):
            return definition.lifecycle
        case CapabilityOverridesContent():
            return None
        case _:
            return content.lifecycle


def kind_of_field(content: ProcessContent) -> str | None:
    """The stored `kind_of` of a process item (processes.md P-19); capability overrides are
    configuration and have none."""
    match content:
        case StepContent(definition=definition):
            return definition.kind_of
        case CapabilityOverridesContent():
            return None
        case _:
            return content.kind_of


def is_definition_file(content: bytes) -> bool:
    """Whether a stored file is a definition rather than an RDF item or a question."""
    return (
        content.startswith(PROMPT_FILE_START)
        or is_tool_file(content)
        or is_skill_file(content)
        or is_artifact_file(content)
        or json_definition_format(content) is not None
    )


def json_definition_format(content: bytes) -> ProjectItemKind | None:
    if not content.startswith(b"{"):
        return None
    try:
        fields = json.loads(content)
    except ValueError:
        return None
    if not isinstance(fields, dict):
        return None
    return _KIND_OF_JSON_FORMAT.get(str(fields.get(_FORMAT_FIELD)))


def parse_definition(content: bytes) -> StoredDefinition:
    """A stored definition file; `STORED_CONTENT_INVALID` if it is not one."""
    if content.startswith(PROMPT_FILE_START):
        stored_prompt = parse_prompt(content)
        return StoredDefinition(item_id=stored_prompt.item_id, content=stored_prompt.content)
    if is_tool_file(content):
        stored_tool = parse_tool(content)
        return StoredDefinition(item_id=stored_tool.item_id, content=stored_tool.content)
    if is_skill_file(content):
        stored_skill = parse_skill(content)
        return StoredDefinition(item_id=stored_skill.item_id, content=stored_skill.content)
    if is_artifact_file(content):
        stored_artifact = parse_artifact(content)
        return StoredDefinition(item_id=stored_artifact.item_id, content=stored_artifact.content)
    kind = json_definition_format(content)
    if kind is None:
        raise _stored_invalid(None)
    try:
        fields = json.loads(content)
        file_format = fields.pop(_FORMAT_FIELD)
        item_id = ItemId.parse(str(fields.pop(_ITEM_ID_FIELD, "")))
        parsed: ProcessContent
        match kind:
            case ProjectItemKind.LABEL_LIST:
                parsed = LabelListContent.model_validate({**fields, _KIND_FIELD: kind.value})
            case ProjectItemKind.CAPABILITY_OVERRIDES:
                parsed = CapabilityOverridesContent.model_validate(
                    {**fields, _KIND_FIELD: kind.value}
                )
            case ProjectItemKind.STEP:
                if file_format == STEP_FORMAT_VERSION_1:
                    fields = step_fields_of_version_1(fields)
                fields = declarations_of_first_draft(fields)
                parsed = StepContent(
                    kind="step", definition=_STEP_DEFINITION_ADAPTER.validate_python(fields)
                )
            case _:
                if file_format == WORKFLOW_FORMAT_VERSION_1:
                    fields = workflow_fields_of_version_1(fields)
                fields = declarations_of_first_draft(fields)
                parsed = WorkflowContent.model_validate({**fields, _KIND_FIELD: kind.value})
    except (ValueError, ValidationError, DmwError) as error:
        raise _stored_invalid(kind, cause=error) from error
    return StoredDefinition(item_id=item_id, content=parsed)


def step_fields_of_version_1(fields: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """A `dmw-step/1` file's fields as `/2` (processes.md P-1): an agent step gets no skills
    and no item tools, its capability object becomes requirements, its limits allow no
    item tool runs, and an annotations output keeps its destination, knowledge data.
    `tools.agent_skills` (local names) is dropped: a step depends only on versioned items
    (P-9). Human steps are unchanged."""
    if fields.get(_KIND_FIELD) != "agent":
        return fields
    tools = fields.get("tools")
    capabilities = fields.get("required_capabilities")
    if not isinstance(tools, dict) or not isinstance(capabilities, dict):
        message = "a dmw-step/1 agent step has tools and required_capabilities objects"
        raise ValueError(message)  # noqa: TRY004 - reported as stored content invalid
    requirements = requirements_of_version_1(RequiredCapabilities.model_validate(capabilities))
    limits = fields.get("limits")
    converted: dict[str, JsonValue] = {
        key: value for key, value in fields.items() if key != "required_capabilities"
    }
    converted["skills"] = []
    converted["tools"] = {
        "dmw": tools.get("dmw", []),
        "item_tools": [],
        "skill_servers": tools.get("skill_servers", []),
    }
    converted["requirements"] = [
        requirement.model_dump(mode="json") for requirement in requirements
    ]
    if isinstance(limits, dict):
        converted["limits"] = {**limits, "maximum_tool_runs": 0}
    output = fields.get("output")
    if isinstance(output, dict) and output.get(_KIND_FIELD) == "annotations":
        # As built before Q-43: annotation results went to knowledge data (K-1).
        converted["output"] = {**output, "destination": "knowledge_data"}
    return converted


def workflow_fields_of_version_1(fields: dict[str, JsonValue]) -> dict[str, JsonValue]:
    """A `dmw-workflow/1` file's fields as `/2` (processes.md P-13): every step `main`, no
    exports."""
    steps = fields.get("steps")
    if not isinstance(steps, list):
        message = "a dmw-workflow/1 Workflow has a list of steps"
        raise ValueError(message)  # noqa: TRY004 - reported as stored content invalid
    return {
        **fields,
        "steps": [
            {**step, "role": WorkflowRole.MAIN.value} if isinstance(step, dict) else step
            for step in steps
        ],
        "exports": {},
    }


def _check_size_limits(content: ProcessContent, limits: DefinitionLimits) -> None:
    exceeded: tuple[str, str] | None = None
    if isinstance(content, PromptContent) and len(content.text) > limits.maximum_prompt_characters:
        exceeded = (
            f"A prompt may have at most {limits.maximum_prompt_characters} characters.",
            "content.maximum_prompt_characters",
        )
    elif (
        isinstance(content, LabelListContent)
        and len(content.labels) > limits.maximum_labels_per_list
    ):
        exceeded = (
            f"A label list may have at most {limits.maximum_labels_per_list} labels.",
            "content.maximum_labels_per_list",
        )
    elif (
        isinstance(content, WorkflowContent) and len(content.steps) > limits.maximum_workflow_steps
    ):
        exceeded = (
            f"A Workflow may have at most {limits.maximum_workflow_steps} steps.",
            "content.maximum_workflow_steps",
        )
    elif (
        isinstance(content, SkillContent)
        and len(content.description) > limits.maximum_skill_description_characters
    ):
        exceeded = (
            "A skill's description may have at most "
            f"{limits.maximum_skill_description_characters} characters.",
            "content.maximum_skill_description_characters",
        )
    if exceeded is not None:
        message, setting = exceeded
        raise _limit_exceeded(message, setting)


def _limit_exceeded(message: str, setting: str) -> DmwError:
    return DmwError(ErrorCode.CONTENT_LIMIT_EXCEEDED, message, details={"setting": setting})


def _stored_invalid(
    kind: ProjectItemKind | None, *, cause: BaseException | None = None
) -> DmwError:
    file_format = DEFINITION_FORMATS[kind] if kind is not None else "a definition format"
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match {file_format}.",
        details={"format": file_format},
        cause=cause,
    )
