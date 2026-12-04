"""The file format `dmw-competency-question/1`: canonical JSON (D-4, D-10)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from pydantic import ValidationError

from dmw.content.domain.canonical_json import canonical_json_bytes
from dmw.content.project.item_contents import CompetencyQuestionContent
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from pydantic import JsonValue

COMPETENCY_QUESTION_FORMAT: Final = "dmw-competency-question/1"
_KIND_FIELD: Final = "kind"
_COMPETENCY_QUESTION_KIND: Final = "competency_question"


@dataclass(frozen=True, slots=True)
class StoredCompetencyQuestion:
    item_id: ItemId
    content: CompetencyQuestionContent


def serialise_competency_question(item_id: ItemId, content: CompetencyQuestionContent) -> bytes:
    exclude = {_KIND_FIELD} if content.provenance is not None else {_KIND_FIELD, "provenance"}
    fields: dict[str, JsonValue] = content.model_dump(mode="json", exclude=exclude)
    return canonical_json_bytes(
        {**fields, "format": COMPETENCY_QUESTION_FORMAT, "item_id": str(item_id)}
    )


def parse_competency_question(content: bytes) -> StoredCompetencyQuestion:
    """A stored file; `STORED_CONTENT_INVALID` if it is not one."""
    try:
        fields = json.loads(content)
        if not isinstance(fields, dict) or fields.pop("format", None) != COMPETENCY_QUESTION_FORMAT:
            raise _stored_invalid()
        item_id = ItemId.parse(str(fields.pop("item_id", "")))
        question = CompetencyQuestionContent.model_validate(
            {**fields, _KIND_FIELD: _COMPETENCY_QUESTION_KIND}
        )
    except (ValueError, ValidationError, DmwError) as error:
        raise _stored_invalid(cause=error) from error
    return StoredCompetencyQuestion(item_id=item_id, content=question)


def _stored_invalid(*, cause: BaseException | None = None) -> DmwError:
    return DmwError(
        ErrorCode.STORED_CONTENT_INVALID,
        f"A stored file does not match the format {COMPETENCY_QUESTION_FORMAT}.",
        details={"format": COMPETENCY_QUESTION_FORMAT},
        cause=cause,
    )
