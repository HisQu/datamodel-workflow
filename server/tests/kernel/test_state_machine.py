"""State machines: only listed transitions happen; everything else is a typed error."""

from __future__ import annotations

from enum import StrEnum
from typing import Final

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.state_machine import IllegalStateTransitionError, StateMachine, Transition


class ChangeSetState(StrEnum):
    """A fictional review lifecycle, used only to exercise the helper."""

    OPEN = "open"
    IN_REVIEW = "in_review"
    MERGED = "merged"
    SCRAPPED = "scrapped"


class ChangeSetEvent(StrEnum):
    SUBMIT = "submit"
    SEND_BACK = "send_back"
    MERGE = "merge"
    SCRAP = "scrap"


CHANGE_SET_STATE_MACHINE: Final = StateMachine(
    name="change set",
    transitions=[
        Transition(ChangeSetState.OPEN, ChangeSetEvent.SUBMIT, ChangeSetState.IN_REVIEW),
        Transition(ChangeSetState.OPEN, ChangeSetEvent.SCRAP, ChangeSetState.SCRAPPED),
        Transition(ChangeSetState.IN_REVIEW, ChangeSetEvent.SEND_BACK, ChangeSetState.OPEN),
        Transition(ChangeSetState.IN_REVIEW, ChangeSetEvent.MERGE, ChangeSetState.MERGED),
        Transition(ChangeSetState.IN_REVIEW, ChangeSetEvent.SCRAP, ChangeSetState.SCRAPPED),
    ],
)


@pytest.mark.parametrize(
    ("state", "event", "expected_state"),
    [
        (ChangeSetState.OPEN, ChangeSetEvent.SUBMIT, ChangeSetState.IN_REVIEW),
        (ChangeSetState.OPEN, ChangeSetEvent.SCRAP, ChangeSetState.SCRAPPED),
        (ChangeSetState.IN_REVIEW, ChangeSetEvent.SEND_BACK, ChangeSetState.OPEN),
        (ChangeSetState.IN_REVIEW, ChangeSetEvent.MERGE, ChangeSetState.MERGED),
        (ChangeSetState.IN_REVIEW, ChangeSetEvent.SCRAP, ChangeSetState.SCRAPPED),
    ],
)
def test_listed_transition_gives_its_target(
    state: ChangeSetState, event: ChangeSetEvent, expected_state: ChangeSetState
) -> None:
    assert CHANGE_SET_STATE_MACHINE.apply(state, event) is expected_state


@pytest.mark.parametrize(
    ("state", "event"),
    [
        (ChangeSetState.OPEN, ChangeSetEvent.MERGE),
        (ChangeSetState.OPEN, ChangeSetEvent.SEND_BACK),
        (ChangeSetState.IN_REVIEW, ChangeSetEvent.SUBMIT),
        (ChangeSetState.MERGED, ChangeSetEvent.SCRAP),
        (ChangeSetState.SCRAPPED, ChangeSetEvent.SUBMIT),
    ],
)
def test_unlisted_transition_raises_typed_error(
    state: ChangeSetState, event: ChangeSetEvent
) -> None:
    with pytest.raises(IllegalStateTransitionError) as raised:
        CHANGE_SET_STATE_MACHINE.apply(state, event)

    error = raised.value
    assert isinstance(error, DmwError)
    assert error.code is ErrorCode.ILLEGAL_STATE_TRANSITION
    assert error.state is state
    assert error.event is event
    assert error.details["state_machine"] == "change set"
    assert error.details["allowed_events"] == sorted(
        allowed.value for allowed in CHANGE_SET_STATE_MACHINE.allowed_events(state)
    )


def test_final_states_allow_no_events() -> None:
    assert CHANGE_SET_STATE_MACHINE.allowed_events(ChangeSetState.MERGED) == frozenset()
    assert CHANGE_SET_STATE_MACHINE.allowed_events(ChangeSetState.SCRAPPED) == frozenset()
    assert CHANGE_SET_STATE_MACHINE.allowed_events(ChangeSetState.IN_REVIEW) == {
        ChangeSetEvent.SEND_BACK,
        ChangeSetEvent.MERGE,
        ChangeSetEvent.SCRAP,
    }


def test_ambiguous_definition_is_rejected() -> None:
    with pytest.raises(DmwError) as raised:
        StateMachine(
            name="ambiguous",
            transitions=[
                Transition(ChangeSetState.OPEN, ChangeSetEvent.SUBMIT, ChangeSetState.IN_REVIEW),
                Transition(ChangeSetState.OPEN, ChangeSetEvent.SUBMIT, ChangeSetState.MERGED),
            ],
        )

    assert raised.value.code is ErrorCode.STATE_MACHINE_DEFINITION_INVALID


def test_empty_definition_is_rejected() -> None:
    empty_transitions: list[Transition[ChangeSetState, ChangeSetEvent]] = []

    with pytest.raises(DmwError) as raised:
        StateMachine(name="empty", transitions=empty_transitions)

    assert raised.value.code is ErrorCode.STATE_MACHINE_DEFINITION_INVALID
