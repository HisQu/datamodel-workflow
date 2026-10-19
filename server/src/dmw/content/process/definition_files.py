"""The file formats of process definitions (workflows.md W-1, W-2).

Prompts are Markdown with a header (`prompts.py`). Label lists, steps and Workflows are
canonical JSON (content D-4): the content's fields, `format` and `item_id`. A step file
holds its definition's fields, whose `kind` is `agent` or `human`. Equal content always
gives equal bytes, so an unchanged definition keeps its blob and its version.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from pydantic import JsonValue, TypeAdapter, ValidationError

from dmw.content.model.canonical_json import canonical_json_bytes
from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.prompts import (
    PROMPT_FILE_START,
    PromptContent,
    parse_prompt,
    serialise_prompt,
)
from dmw.content.process.steps import StepContent, StepDefinition
from dmw.content.process.workflows import WorkflowContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from collections.abc import Mapping

type ProcessContent = PromptContent | LabelListContent | StepContent | WorkflowContent

DEFINITION_FORMATS: Final[Mapping[ProjectItemKind, str]] = MappingProxyType(
    {
        ProjectItemKind.PROMPT: "dmw-prompt/1",
        ProjectItemKind.LABEL_LIST: "dmw-label-list/1",
        ProjectItemKind.STEP: "dmw-step/1",
        ProjectItemKind.WORKFLOW: "dmw-workflow/1",
    }
)
_KIND_OF_JSON_FORMAT: Final = {
    file_format: kind
    for kind, file_format in DEFINITION_FORMATS.items()
    if kind is not ProjectItemKind.PROMPT
}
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


@dataclass(frozen=True, slots=True)
class StoredDefinition:
    item_id: ItemId
    content: ProcessContent


def serialise_definition(
    item_id: ItemId, content: ProcessContent, limits: DefinitionLimits
) -> bytes:
    """The canonical file of a definition; `CONTENT_LIMIT_EXCEEDED` past a limit."""
    _check_size_limits(content, limits)
    if isinstance(content, PromptContent):
        file_content = serialise_prompt(item_id, content)
    else:
        fields: dict[str, JsonValue] = (
            content.definition.model_dump(mode="json")
            if isinstance(content, StepContent)
            else content.model_dump(mode="json", exclude={_KIND_FIELD})
        )
        file_content = canonical_json_bytes(
            {
                **fields,
                _FORMAT_FIELD: DEFINITION_FORMATS[content.item_kind],
                _ITEM_ID_FIELD: str(item_id),
            }
        )
    if len(file_content) > limits.maximum_item_bytes:
        message = f"An item may have at most {limits.maximum_item_bytes} bytes."
        raise _limit_exceeded(message, "content.maximum_item_bytes")
    return file_content


def is_definition_file(content: bytes) -> bool:
    """Whether a stored file is a definition rather than an RDF item or a question."""
    return content.startswith(PROMPT_FILE_START) or json_definition_format(content) is not None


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
    kind = json_definition_format(content)
    if kind is None:
        raise _stored_invalid(None)
    try:
        fields = json.loads(content)
        fields.pop(_FORMAT_FIELD)
        item_id = ItemId.parse(str(fields.pop(_ITEM_ID_FIELD, "")))
        parsed: ProcessContent
        match kind:
            case ProjectItemKind.LABEL_LIST:
                parsed = LabelListContent.model_validate({**fields, _KIND_FIELD: kind.value})
            case ProjectItemKind.STEP:
                parsed = StepContent(
                    kind="step", definition=_STEP_DEFINITION_ADAPTER.validate_python(fields)
                )
            case _:
                parsed = WorkflowContent.model_validate({**fields, _KIND_FIELD: kind.value})
    except (ValueError, ValidationError, DmwError) as error:
        raise _stored_invalid(kind, cause=error) from error
    return StoredDefinition(item_id=item_id, content=parsed)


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
