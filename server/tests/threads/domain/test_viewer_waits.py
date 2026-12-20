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
from dmw.threads.domain.viewer_waits import WaitingWork, runs_waiting, set_aside, waits_for_input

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


# Spec: 5 Nov 08:32: an item whose Run is listed is that Run's row: the Run that decides it
# and the Runs it was made in wait for the person; an item no Run decides waits on none.
def test_the_runs_that_wait_are_the_deciding_ones_and_those_an_item_was_made_in() -> None:
    work = [
        WaitingWork(deciding_run=DECIDING, made_in=(MADE_IN,)),
        WaitingWork(deciding_run=None),
    ]
    assert runs_waiting(work) == {DECIDING, MADE_IN}
    assert runs_waiting([]) == frozenset()


# Spec: the orchestrator's decision of 1 Dec, on Johannes's 13:15 words: settling a Run means
# "not now" for what it decides; a Run the item was only made in decides nothing of it.
def test_settling_the_deciding_run_sets_its_item_aside_and_no_other_run_does() -> None:
    item = WaitingWork(deciding_run=DECIDING, made_in=(MADE_IN,))
    assert set_aside(item, {DECIDING})
    assert not set_aside(item, {MADE_IN})
    assert not set_aside(item, set())
    assert not set_aside(WaitingWork(deciding_run=None, made_in=(MADE_IN,)), {MADE_IN})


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
