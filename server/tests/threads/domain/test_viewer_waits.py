"""Spec: WEB-1 (the orchestrator's brief of 20 Dec): module C decides once, for every caller,
what a person's waiting work means for their Runs; the web app only words it. The rules are
those the web app held until 20 Dec (the orchestrator, 5 Nov 08:32 and 08:49, 1 Dec and
15 Dec, on Johannes's words). Pure; fictional IDs."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.kernel.ids import ThreadId
from dmw.threads.domain.status_projection import ThreadProjection
from dmw.threads.domain.thread_status import ThreadDisplayStatus, waited_on_status
from dmw.threads.domain.viewer_waits import runs_waiting, set_aside, waiting_run, waits_for_input

DECIDING: Final = ThreadId.generate()
MADE_IN: Final = ThreadId.generate()
ELSEWHERE: Final = ThreadId.generate()
ADA: Final = "ada"


def _projection(own: ThreadDisplayStatus) -> ThreadProjection:
    return ThreadProjection(
        revision=1, through_entry=1, display_status=own, waited_on_status=waited_on_status(own)
    )


# Spec: 5 Nov 08:49, on Johannes's 08:45 words ("when there is action to do, it halts the run
# anyways"): a ready Run shows Input to the person it waits on; Working and the rest stay.
@pytest.mark.parametrize(
    ("own", "shown"),
    [
        (ThreadDisplayStatus.READY, ThreadDisplayStatus.INPUT),
        (ThreadDisplayStatus.WORKING, ThreadDisplayStatus.WORKING),
        (ThreadDisplayStatus.APPROVAL, ThreadDisplayStatus.APPROVAL),
        (ThreadDisplayStatus.FAILED, ThreadDisplayStatus.FAILED),
        (ThreadDisplayStatus.DONE, ThreadDisplayStatus.DONE),
        (ThreadDisplayStatus.CLOSED, ThreadDisplayStatus.CLOSED),
    ],
)
def test_a_ready_run_shows_input_to_the_person_it_waits_on(
    own: ThreadDisplayStatus, shown: ThreadDisplayStatus
) -> None:
    assert waited_on_status(own) is shown


# Spec: the orchestrator's rule of 20 Dec: an item waits in the Run whose step decides it, where
# a send-back also makes the rework due; until a step has claimed it, in the one Run it was made
# in; with no origin or several Runs it was made in (a batch's change set), in none.
def test_an_item_waits_in_its_deciding_run_else_the_one_run_it_was_made_in_else_none() -> None:
    assert waiting_run(DECIDING, (MADE_IN,)) == DECIDING
    assert waiting_run(None, (MADE_IN, MADE_IN)) == MADE_IN
    assert waiting_run(None, (MADE_IN, ELSEWHERE)) is None
    assert waiting_run(None) is None


# Spec: 5 Nov 08:32 (an item whose Run is listed is that Run's row) and the rule of 20 Dec:
# the Runs that wait for the person are the Runs their items wait in, and only those.
def test_the_runs_that_wait_are_those_the_items_wait_in() -> None:
    assert runs_waiting([DECIDING, None, DECIDING]) == {DECIDING}
    assert runs_waiting([]) == frozenset()


# Spec: the orchestrator's decision of 1 Dec, on Johannes's 13:15 words: settling a Run means
# "not now" for what waits in it. The rule of 20 Dec: the same one Run, so an item made in X
# and decided in Y is set aside by settling Y, an unclaimed one by settling the Run it was made in.
def test_settling_the_run_an_item_waits_in_sets_it_aside_and_no_other_run_does() -> None:
    decided_elsewhere = waiting_run(DECIDING, (MADE_IN,))
    assert set_aside(decided_elsewhere, {DECIDING})
    assert not set_aside(decided_elsewhere, {MADE_IN})
    assert set_aside(waiting_run(None, (MADE_IN,)), {MADE_IN})
    assert not set_aside(waiting_run(None, (MADE_IN, ELSEWHERE)), {MADE_IN, ELSEWHERE})


# Spec: Johannes, 1 Dec 13:07 and 15 Dec; 30 Nov 13:40 ("we don'T want to settle them"): only
# the person's own Run that may be settled and shows them Input waits for their input; a ready
# Run shows it only to a person it waits on.
def test_only_the_persons_own_settleable_run_showing_input_waits_for_their_input() -> None:
    asks = _projection(ThreadDisplayStatus.INPUT)
    ready = _projection(ThreadDisplayStatus.READY)

    def waits(projection: ThreadProjection, *, host: str = ADA, can_settle: bool = True) -> bool:
        return waits_for_input(
            projection, waits_for_viewer=False, host=host, viewer=ADA, can_settle=can_settle
        )

    assert waits(asks)
    assert not waits(asks, host="bea")
    assert not waits(asks, can_settle=False)
    assert not waits(ready)
    assert waits_for_input(ready, waits_for_viewer=True, host=ADA, viewer=ADA, can_settle=True)
