"""Review requests: one person asks another to look at a change set or some of its units
(curation-ui.md CU-10, hand-off).

A request grants nothing; it puts the change set in the recipient's inbox. Its state moves
only along `REVIEW_REQUEST_STATE_MACHINE`: it is `done` once the recipient decides on the
change set or marks every requested unit, `declined` by the recipient with a reason, or
`withdrawn` by the asker.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final, final

from dmw.kernel.ids import TypedIdentifier
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Set as AbstractSet
    from datetime import datetime

    from dmw.kernel.ids import ChangeSetId, UserId


@final
class ReviewRequestId(TypedIdentifier):
    __slots__ = ()


class ReviewRequestState(StrEnum):
    OPEN = "open"
    DONE = "done"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"


class ReviewRequestEvent(StrEnum):
    COMPLETE = "complete"
    """The recipient decided, or marked every requested unit."""
    DECLINE = "decline"
    WITHDRAW = "withdraw"


REVIEW_REQUEST_STATE_MACHINE: Final = StateMachine(
    name="review_request",
    transitions=[
        Transition(ReviewRequestState.OPEN, ReviewRequestEvent.COMPLETE, ReviewRequestState.DONE),
        Transition(
            ReviewRequestState.OPEN, ReviewRequestEvent.DECLINE, ReviewRequestState.DECLINED
        ),
        Transition(
            ReviewRequestState.OPEN, ReviewRequestEvent.WITHDRAW, ReviewRequestState.WITHDRAWN
        ),
    ],
)


@dataclass(frozen=True, slots=True)
class RequestStateChange:
    state: ReviewRequestState
    actor: UserId
    at: datetime
    reason: str


@dataclass(frozen=True, slots=True)
class ReviewRequest:
    """`content_review_requests`: `asked_by` asks `asked` to look at a change set."""

    request_id: ReviewRequestId
    change_set_id: ChangeSetId
    asked_by: UserId
    asked: UserId
    unit_keys: tuple[str, ...]
    """The units to look at; empty: the whole change set."""
    note: str
    state: ReviewRequestState
    at: datetime
    history: tuple[RequestStateChange, ...]
    revision: int

    def with_event(
        self, event: ReviewRequestEvent, *, actor: UserId, at: datetime, reason: str
    ) -> ReviewRequest:
        """The request after `event`; `illegal_state_transition` along no transition."""
        state = REVIEW_REQUEST_STATE_MACHINE.apply(self.state, event)
        return replace(
            self,
            state=state,
            history=(
                *self.history,
                RequestStateChange(state=state, actor=actor, at=at, reason=reason),
            ),
            revision=self.revision + 1,
        )

    def is_answered_by_marks(self, marked_unit_keys: AbstractSet[str]) -> bool:
        """Whether the recipient's current marks cover every requested unit. A request for
        the whole change set is answered by a decision only."""
        return bool(self.unit_keys) and set(self.unit_keys) <= marked_unit_keys
