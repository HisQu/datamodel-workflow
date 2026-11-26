"""A preparation failure is a `problem` entry naming the runner's candidate (threads.md,
"Blocked candidates"), whatever failed: the Run's log says what failed, and the step keeps
Run and Try again, rather than waiting with nothing recorded (usability audit A3-12, the
orchestrator's run-recovery brief of 26 Nov). Pure: no database. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.services.turns.runner import prepared_or_problem

if TYPE_CHECKING:
    from dmw.threads.services.thread_log.log import EntryDraft

pytestmark = pytest.mark.asyncio


@pytest.mark.parametrize(
    "code",
    [ErrorCode.INVALID_VALUE, ErrorCode.DEPENDENCY_UNAVAILABLE, ErrorCode.INTERNAL_ERROR],
)
async def test_a_failed_preparation_records_a_problem_for_its_candidate(code: ErrorCode) -> None:
    async def preparing() -> EntryDraft:
        raise DmwError(code, "The fictional step's input could not be read.")

    draft = await prepared_or_problem(preparing(), "step:review", "review")

    payload = draft.payload
    assert isinstance(payload, ProblemPayload)
    assert payload.problem.code == code.identifier
    assert payload.concerns.candidate == "step:review"
    assert payload.concerns.step_key == "review"
