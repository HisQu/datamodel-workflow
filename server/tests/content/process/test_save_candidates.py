"""Spec: reviews.md R-8: what a Run offers to a save as a process schema is what the save
accepts: "a `turn_requested` that finished `completed`, or a `human_step_requested` that was
answered". One table holds both, so a Run never lists an entry its save refuses, or keeps back
one it accepts. The Thread logs are synthetic, the content module is real. Fictional texts."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import StepStart
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, TurnId
from dmw.threads import WorkflowPick
from dmw.threads.domain.saved_picks import (
    PickedKind,
    SaveCandidate,
    offers_a_save,
    save_candidates,
)
from dmw.threads.protocol.turns import TurnOutcome
from tests.content.process.test_workflow_saving import AUTHOR, _pinned_review_step, _saving
from tests.threads.log_builder import LogBuilder
from tests.threads.tool_turn_log import built_in_tool_request, tool_turn_finished

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content import ContentModule

type _Entry = Callable[[LogBuilder, str], int]
"""Writes one thing a Run may hold, with the step version it pins; gives its entry."""


def _turn(step_key: str | None, outcome: TurnOutcome | None, *, says: str | None = None) -> _Entry:
    """An agent's turn that ended with `outcome`, or is still open."""

    def written(log: LogBuilder, step: str) -> int:
        covers = () if says is None else (log.message(says),)
        turn = TurnId.generate()
        pinned = step if step_key else None
        request = log.requested(turn, step_key=step_key, covers=covers, step=pinned)
        if outcome is not None:
            log.finished(turn, request, outcome=outcome)
        return request

    return written


def _person_step(*, answered: bool) -> _Entry:
    def written(log: LogBuilder, step: str) -> int:
        request = log.human_step("check")
        payload = log.entries[-1].payload.model_copy(update={"step": step})
        log.entries[-1] = log.entries[-1].model_copy(update={"payload": payload})
        if answered:
            log.answered(request)
        return request

    return written


def _tool_step(log: LogBuilder, _step: str) -> int:
    turn = TurnId.generate()
    request = log.appended(built_in_tool_request(turn, step_key="convert", based_on_entry=1))
    log.appended(tool_turn_finished(turn, request))
    return request


_DONE = TurnOutcome.COMPLETED
_ASKED = "Name the fictional abbey, as {{tag}}."


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("written", "offered"),
    [
        (_turn("annotate", _DONE), (PickedKind.STEP_TURN, "annotate", "", StepStart.ON_REQUEST)),
        (
            _turn("outer.mark", _DONE),
            (PickedKind.STEP_TURN, "outer.mark", "", StepStart.ON_REQUEST),
        ),
        (
            _turn(None, _DONE, says=_ASKED),
            (PickedKind.REPLY_TURN, None, _ASKED, StepStart.ON_REQUEST),
        ),
        (_person_step(answered=True), (PickedKind.HUMAN_STEP, "check", "", StepStart.AUTOMATIC)),
        (_turn("annotate", TurnOutcome.FAILED), None),
        (_turn("annotate", TurnOutcome.CANCELLED), None),
        (_turn("annotate", None), None),
        (_turn(None, _DONE), None),
        (_person_step(answered=False), None),
        (_tool_step, None),
        (lambda log, _step: log.message("A message is no step."), None),
    ],
    ids=[
        "step",
        "step-of-a-sub-workflow",
        "reply",
        "answered-person-step",
        "failed-step",
        "cancelled-step",
        "open-step",
        "reply-to-no-message",
        "unanswered-person-step",
        "tool-step",
        "message",
    ],
)
async def test_a_run_offers_an_entry_exactly_when_its_save_accepts_it(
    content_module: ContentModule,
    written: _Entry,
    offered: tuple[PickedKind, str | None, str, StepStart] | None,
) -> None:
    project = ProjectId.generate()
    log = LogBuilder().started(workflow=False)
    entry = written(log, await _pinned_review_step(content_module, project))
    save = _saving(log, project, content_module).save_as_workflow(
        log.thread_id,
        saved_at=log.entries[-1].number,
        picks=[WorkflowPick(entry, None, StepStart.ON_REQUEST)],
        name="Fictional process",
        description="Saved from a fictional Thread.",
        actor=AUTHOR,
    )

    assert save_candidates(log.entries) == (
        () if offered is None else (SaveCandidate(entry, *offered),)
    )
    assert offers_a_save(log.entries) is (offered is not None)
    if offered is not None:
        assert [step.entry_number for step in (await save).steps] == [entry]
        return
    with pytest.raises(DmwError) as refused:
        await save
    assert refused.value.code is ErrorCode.INVALID_VALUE
