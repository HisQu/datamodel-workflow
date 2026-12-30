"""How seeding reads a change set's review (reviews.md R-3): it never shows what blocks a
merge, so it asks without, and the server does not compare the head with its base for it."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter, ValidationError

from dmw.content.public.reviews import OpenFindings
from dmw.kernel.checks import CannotRunReason

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.seeding.saved_runs import ReplayedChangeSet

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


def review_findings(review: JsonValue) -> OpenFindings:
    """What is open at the head of a review read as JSON (module B's `OpenFindings`)."""
    return _OPEN_FINDINGS.validate_python(nested_value(review, "open_findings"))


def process_check_ids(review: JsonValue) -> set[str]:
    """The IDs of the review head's process checks (the check run's `process` section)."""
    results = _dicts(nested_value(review, "review", "checks", "process", "results"))
    return {str(result["check_id"]) for result in results if "check_id" in result}


def cannot_run_reasons(review: JsonValue) -> dict[str, set[CannotRunReason]]:
    """Why each check of the review's head that could not run did not, by its ID: test data
    checked with the data model and with the process graph has a result in each report."""
    reasons: dict[str, set[CannotRunReason]] = {}
    for report in (("results",), ("process", "results")):
        for result in _dicts(nested_value(review, "review", "checks", *report)):
            if result.get("cannot_run_reason") is not None:
                reason = CannotRunReason(str(result["cannot_run_reason"]))
                reasons.setdefault(str(result["check_id"]), set()).add(reason)
    return reasons


def with_reasons(review: JsonValue, check_ids: tuple[str, ...]) -> list[str]:
    """The checks as a refusal names them: one that could not run with its reasons."""
    reasons = cannot_run_reasons(review)
    return [f"{i} ({', '.join(sorted(reasons[i]))})" if i in reasons else i for i in check_ids]


def unchecked_questions_acknowledgement(review: JsonValue) -> dict[str, JsonValue] | None:
    """The acknowledgement of a review open only for questions that check nothing (D-2),
    naming the runs it saw; `None` if anything else is open, which a curator looks at. What
    is open is module B's rule (`OpenFindings.any`), read from the review."""
    try:
        findings = review_findings(review)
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
"""A finding as a curator acknowledges it: (finding kind, term, what uses the term: an item ID,
or for work another module keeps, its identifier)."""
OPEN_LEVELS: Final = ("conflict",)
"""What a merge must acknowledge (reviews.md R-3)."""
REVIEWED_LEVELS: Final = ("conflict", "check")
"""What a review lists for a curator to look at: an acknowledgement covers them all."""


def open_conflicts(
    review: JsonValue, levels: tuple[str, ...] = OPEN_LEVELS
) -> frozenset[ConflictKey] | None:
    """Every finding of `levels` a review read as JSON lists: its conflict check's findings and
    dependents. `None` when the check counts more findings of a level than it lists, so they
    cannot all be named."""
    findings = stored_findings(review, levels)
    if findings is None:
        return None
    check = nested_value(review, "conflict_check")
    return findings | {
        (f"dependent {d.get('kind')}", str(d.get("term")), str(d.get("identifier")))
        for d in _dicts(nested_value(check, "dependents"))
        if d.get("level") in levels
    }


def stored_findings(
    review: JsonValue, levels: tuple[str, ...] = OPEN_LEVELS
) -> frozenset[ConflictKey] | None:
    """The findings of `levels` the review's stored conflict check lists, without the
    dependents each read computes anew. `None` when it counts more than it lists."""
    check = nested_value(review, "conflict_check")
    if not isinstance(check, dict):
        return frozenset()
    findings = [f for f in _dicts(check.get("findings")) if f.get("level") in levels]
    for level in levels:
        counted = nested_value(check, "counts", level)
        listed = sum(1 for f in findings if f.get("level") == level)
        if isinstance(counted, int) and counted > listed:
            return None
    return frozenset(
        (str(f.get("kind")), str(f.get("term")), str(nested_value(f, "item", "item_id")))
        for f in findings
    )


def unrecorded_conflicts(review: JsonValue, change_set: ReplayedChangeSet) -> list[str]:
    """The replay's conflicts that the recorded merge did not acknowledge, as text; all of
    them if the review lists fewer than it counts. A record from before conflicts were
    recorded (`None`) names none to compare: it is acknowledged with its reason, as before."""
    if change_set.acknowledged_conflicts is None:
        return []
    current = open_conflicts(review)
    if current is None:
        return ["more conflicts than its review lists"]
    recorded = {conflict.key for conflict in change_set.acknowledged_conflicts or ()}
    return [f"{kind} {term} by {used_by}" for kind, term, used_by in sorted(current - recorded)]


def _dicts(value: JsonValue) -> list[dict[str, JsonValue]]:
    return [entry for entry in value if isinstance(entry, dict)] if isinstance(value, list) else []
