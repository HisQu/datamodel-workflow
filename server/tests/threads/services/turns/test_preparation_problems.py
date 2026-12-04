"""A preparation failure is a `problem` entry naming the runner's candidate (threads.md,
"Blocked candidates"), whatever failed: the Run's log says what failed, and the step keeps
Run and Try again, rather than waiting with nothing recorded (usability audit A3-12, the
orchestrator's run-recovery brief of 26 Nov). Pure: no database. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.services.turns.preparation_problems import prepared_or_problem, recorded_if_failed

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


async def test_a_persons_own_run_that_fails_to_prepare_is_recorded_and_still_refused() -> None:
    """Sol r1 R1-04: Run or Try again whose preparation fails says so in the Run's log too, and
    the person still gets the error; it blocks nothing the runner would try."""
    recorded: list[EntryDraft] = []

    async def record(draft: EntryDraft) -> None:
        recorded.append(draft)

    async def preparing() -> EntryDraft:
        raise DmwError(ErrorCode.DEPENDENCY_UNAVAILABLE, "The fictional store is away.")

    with pytest.raises(DmwError) as refused:
        await recorded_if_failed(record, preparing(), "review")

    assert refused.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
    (draft,) = recorded
    assert isinstance(draft.payload, ProblemPayload)
    assert draft.payload.concerns.candidate is None
    assert draft.payload.concerns.step_key == "review"
