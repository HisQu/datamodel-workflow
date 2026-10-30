"""How seeding reads a change set's review (reviews.md R-3): it never shows what blocks a
merge, so it asks without, and the server does not compare the head with its base for it."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.public.reviews import OpenFindings

if TYPE_CHECKING:
    from pydantic import JsonValue

WITHOUT_BLOCKS: Final = {"merge_blocks": "false"}
UNCHECKED_QUESTIONS_NOTE: Final = (
    "The seed holds these questions without an expected answer: they ask and check nothing "
    "until one is written (reviews.md R-3)."
)
_OPEN_FINDINGS: Final = TypeAdapter(OpenFindings)


def review_path(change_set_id: str) -> str:
    return f"/content/change-sets/{change_set_id}/review"


def nested_value(value: JsonValue, *path: str) -> JsonValue:
    """The value at `path` in a review read as JSON; `None` where a step is missing."""
    for key in path:
        value = value.get(key) if isinstance(value, dict) else None
    return value


def unchecked_questions_acknowledgement(review: JsonValue) -> dict[str, JsonValue] | None:
    """The acknowledgement of a review open only for questions that check nothing (D-2),
    naming the runs it saw; `None` if anything else is open, which a curator looks at. What
    is open is module B's rule (`OpenFindings.any`), read from the review."""
    try:
        findings = _OPEN_FINDINGS.validate_python(nested_value(review, "open_findings"))
    except ValidationError:
        return None
    if not findings.unchecked_question_ids or replace(findings, unchecked_question_ids=()).any:
        return None
    return {
        "check_run_id": nested_value(review, "review", "checks", "check_run_id"),
        "conflict_check_id": nested_value(review, "conflict_check", "conflict_check_id"),
        "note": UNCHECKED_QUESTIONS_NOTE,
    }
