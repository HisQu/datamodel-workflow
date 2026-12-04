"""Problems stored before they were kept whole (M1-4): batch items, their earlier attempts and
chunks kept `{code, detail, step_key}`, maintained rebuilds `{code, message}`. Both lost the
title, the status and the details, the part that says the cause.

One upcast serves the reads, so an old record reads in today's shape until the upgrade has
rewritten it (`threads/batches/persistence/problems_kept_whole.py`), and the upgrade itself.
It never refuses: the upgrade runs at server start on the permanent database. A code the
registry doesn't know becomes `failure_unclassified`, keeping the old code in
`details.former_code`. Temporary: it goes with the upgrade, whose header says when.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.threads.domain.turn_entries import without_echoed_words

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

FORMER_CODES: Final = {
    "turn_failed": ErrorCode.AGENT_FAILED,
    "step_failed": ErrorCode.OUTPUT_MISSING,
    "context_over_budget": ErrorCode.CONTEXT_LIMIT_EXCEEDED,
}
"""Codes the batches invented, as their registry codes: a turn that ended without a result
(before 2 Dec), a step whose turn handed in no required output, and earlier results over a
batch plan's context allowance."""


def former_problem(stored: object) -> Mapping[str, object] | None:
    """A stored problem in the reduced shape (a code, no title); `None` for anything else."""
    if isinstance(stored, dict) and "code" in stored and "title" not in stored:
        return stored
    return None


def upcast_step_problem(stored: object) -> object:
    """A batch item's or attempt's stored problem in today's shape; else unchanged."""
    former = former_problem(stored)
    return stored if former is None else whole_problem(former, keep_step=True)


def upcast_problem(stored: object) -> object:
    """A chunk's or rebuild's stored problem in today's shape; else unchanged."""
    former = former_problem(stored)
    return stored if former is None else whole_problem(former, keep_step=False)


def whole_problem(stored: Mapping[str, object], *, keep_step: bool) -> dict[str, JsonValue]:
    """An old `{code, detail | message, step_key?}` as the whole problem a record keeps now."""
    former = str(stored.get("code", ""))
    code = FORMER_CODES.get(former) or ErrorCode.of_identifier(former)
    details: dict[str, JsonValue] = {}
    if code is None:
        code = ErrorCode.FAILURE_UNCLASSIFIED
        details["former_code"] = former
    detail = stored.get("detail", stored.get("message"))
    whole: dict[str, JsonValue] = {
        "code": code.identifier,
        "title": code.title,
        "status": code.http_status.value,
        "detail": without_echoed_words(detail) if isinstance(detail, str) else "",
        "details": details,
    }
    step_key = stored.get("step_key")
    if keep_step and isinstance(step_key, str):
        whole["step_key"] = step_key
    return whole
