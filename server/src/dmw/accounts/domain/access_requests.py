"""Requests for access (GS-8): someone refused for a permission they lack asks for it where
they meet the refusal, and whoever may grant it puts them into a group that gives it, or
declines. One pending request per person, scope and permission."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.values import invalid_value
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.accounts.domain.identifiers import AccessRequestId, GroupId
    from dmw.accounts.domain.permission_sets import Grant
    from dmw.kernel.ids import ProjectId, UserId


ACCESS_REQUEST_LIFETIME: Final = timedelta(days=30)
"""How long a request waits for a decision, as an invitation does; then it is expired and the
person may ask again. Built provisionally."""
REASON_MAXIMUM_LENGTH: Final = 500


class AccessRequestState(StrEnum):
    PENDING = "pending"
    GRANTED = "granted"
    DECLINED = "declined"
    WITHDRAWN = "withdrawn"
    EXPIRED = "expired"
    """Observed once a pending request reaches its expiry; stored when the person asks again."""


class AccessRequestEvent(StrEnum):
    GRANT = "grant"
    DECLINE = "decline"
    WITHDRAW = "withdraw"
    EXPIRE = "expire"


ACCESS_REQUEST_STATE_MACHINE: Final = StateMachine[AccessRequestState, AccessRequestEvent](
    name="access_request",
    transitions=[
        Transition(AccessRequestState.PENDING, event, target)
        for event, target in (
            (AccessRequestEvent.GRANT, AccessRequestState.GRANTED),
            (AccessRequestEvent.DECLINE, AccessRequestState.DECLINED),
            (AccessRequestEvent.WITHDRAW, AccessRequestState.WITHDRAWN),
            (AccessRequestEvent.EXPIRE, AccessRequestState.EXPIRED),
        )
    ],
)


@dataclass(frozen=True, slots=True)
class RequestReason:
    """What the person says about why they ask; may be empty."""

    text: str

    def __post_init__(self) -> None:
        if len(self.text) > REASON_MAXIMUM_LENGTH or self.text != self.text.strip():
            raise invalid_value(
                field="reason",
                rule="reason",
                message=f"A reason has at most {REASON_MAXIMUM_LENGTH} characters, without "
                "leading or trailing spaces.",
            )


@dataclass(frozen=True, slots=True, kw_only=True)
class AccessRequest:
    id: AccessRequestId
    requester: UserId
    project_id: ProjectId | None
    """The project the permission is asked in; None for an installation permission."""
    grant: Grant
    reason: RequestReason
    stored_state: AccessRequestState
    requested_at: datetime
    expires_at: datetime
    decided_by: UserId | None = None
    decided_at: datetime | None = None
    granted_through: GroupId | None = None
    """The group the person was put into."""

    def observed_state(self, now: datetime) -> AccessRequestState:
        """The state at `now`: a pending request past its expiry is expired."""
        if self.stored_state is AccessRequestState.PENDING and now >= self.expires_at:
            return ACCESS_REQUEST_STATE_MACHINE.apply(
                AccessRequestState.PENDING, AccessRequestEvent.EXPIRE
            )
        return self.stored_state
