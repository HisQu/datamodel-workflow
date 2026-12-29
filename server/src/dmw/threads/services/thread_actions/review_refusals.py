"""Why a change set's review step takes no answer, and what of it a review route tells."""

from __future__ import annotations

from contextlib import contextmanager
from typing import TYPE_CHECKING

from dmw.kernel.action_decisions import StepRefusal
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Iterator


class TakesNoAnswerError(DmwError):
    """The review step doesn't wait, its Run is closed or gone, or it reviews another change set
    now: an answer inside the Run is told which, a review route one reason (`one_reason`)."""


@contextmanager
def one_reason() -> Iterator[None]:
    """A review route's caller may not read the Run, so they learn nothing of where it stands.
    Any other failure keeps its code."""
    try:
        yield
    except TakesNoAnswerError as where:
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "The step that decides this change set takes no answer now.",
            details={"reason": StepRefusal.STEP_NOT_ANSWERABLE.value},
        ) from where
