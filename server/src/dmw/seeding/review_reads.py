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


ConflictKey = tuple[str, str, str]
"""A conflict as a curator acknowledges it: (finding kind, term, what uses the term: an item ID,
or for work another module keeps, its identifier)."""
_CONFLICT: Final = "conflict"


def open_conflicts(review: JsonValue) -> frozenset[ConflictKey] | None:
    """Every conflict a review read as JSON lists: its conflict check's conflict-level findings
    and dependents. `None` when the check counts more conflict findings than it lists, so they
    cannot all be named."""
    check = nested_value(review, "conflict_check")
    if not isinstance(check, dict):
        return frozenset()
    findings = [f for f in _dicts(check.get("findings")) if f.get("level") == _CONFLICT]
    counted = nested_value(check, "counts", _CONFLICT)
    if isinstance(counted, int) and counted > len(findings):
        return None
    keys = {
        (str(f.get("kind")), str(f.get("term")), str(nested_value(f, "item", "item_id")))
        for f in findings
    }
    keys |= {
        (f"dependent {d.get('kind')}", str(d.get("term")), str(d.get("identifier")))
        for d in _dicts(check.get("dependents"))
        if d.get("level") == _CONFLICT
    }
    return frozenset(keys)


def _dicts(value: JsonValue) -> list[dict[str, JsonValue]]:
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []
