"""Whose messages the agent answers next: pure functions over the uncovered messages
(threads.md T-6, FR-THREAD-7 as amended by R2; built provisionally, awaiting acceptance).

Every message is a request to the agent (F70), and runs as one turn on its sender's route
(Q-101): one sender's messages per reply turn, never two people's in one call. The
attached connector runs the host's own turns. It runs another participant's turns only
when it serves participants: a server host on administrator-held keys, whose payer rules
then charge the sender (ADR-0023). Otherwise a participant's messages wait, visibly, until
the participant holds the Thread and runs them on their own connector.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.domain.lifecycles import ThreadState

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.entries import ThreadEntry

REVIEW_CHANGE_SET_RESPONSE: Final = "review_change_set"
DECIDE_RESULTS_RESPONSE: Final = "decide_results"
REVIEW_MEMORY_RESPONSE: Final = "review_memory"


class RequestAudience(StrEnum):
    """Who may answer a person step's request (W-22 slice 1): the one its response kind names,
    whoever hosts, or else whoever may write in the Run."""

    HOST = "host"
    """A saved Run's request: only its host writes."""
    PARTICIPANTS = "participants"
    """A live Run's request: anyone who may write in it."""
    CHANGE_SET_CURATORS = "change_set_curators"
    """A change set's review: the curators of its touched items decide (ADR-0026-D2)."""
    RESULT_CURATORS = "result_curators"
    """A result's acceptance: the result's curators decide (ADR-0026 slice 3a)."""
    MEMORY_OWNER = "memory_owner"
    """A proposed memory's review: its owner decides (ADR-0031 D5)."""

    @property
    def writes(self) -> bool:
        """Answered by whoever may write in the Run (`guards.may_write`), not by an owner."""
        return self in {RequestAudience.HOST, RequestAudience.PARTICIPANTS}


_OWNED_BY: Final = {
    REVIEW_CHANGE_SET_RESPONSE: RequestAudience.CHANGE_SET_CURATORS,
    DECIDE_RESULTS_RESPONSE: RequestAudience.RESULT_CURATORS,
    REVIEW_MEMORY_RESPONSE: RequestAudience.MEMORY_OWNER,
}


def decides_results(request: ThreadEntry | None) -> bool:
    """Whether the entry asks curators to accept or reject a result (`decide_results`)."""
    return (
        request is not None
        and isinstance(request.payload, HumanStepRequestedPayload)
        and request.payload.response.get("kind") == DECIDE_RESULTS_RESPONSE
    )


def request_audience(response_kind: str, state: ThreadState) -> RequestAudience:
    """Who may answer a request of `response_kind` in a Run in `state`; a closed Run's guards
    refuse every answer."""
    owner = _OWNED_BY.get(response_kind)
    if owner is not None:
        return owner
    return RequestAudience.PARTICIPANTS if state is ThreadState.LIVE else RequestAudience.HOST


@dataclass(frozen=True, slots=True)
class UncoveredMessage:
    """A message on the path that no turn has covered yet."""

    number: int
    author_user_id: str
    text: str


def runs_for(user: str, *, host: str, serves_participants: bool) -> bool:
    """Whether the attached connector may run `user`'s agent turns: the host's own, or
    anyone's on a connector that serves participants."""
    return serves_participants or user == host


def runs_now(message: UncoveredMessage, *, host: str, serves_participants: bool) -> bool:
    return runs_for(message.author_user_id, host=host, serves_participants=serves_participants)


def replies(
    uncovered: Sequence[UncoveredMessage], *, host: str, serves_participants: bool
) -> tuple[tuple[UncoveredMessage, ...], ...]:
    """The reply turns that may run now, first sender first: each one sender's uncovered
    messages, in log order."""
    by_sender: dict[str, list[UncoveredMessage]] = {}
    for message in uncovered:
        if runs_now(message, host=host, serves_participants=serves_participants):
            by_sender.setdefault(message.author_user_id, []).append(message)
    return tuple(tuple(messages) for messages in by_sender.values())


def own_messages(uncovered: Sequence[UncoveredMessage], user: str) -> tuple[UncoveredMessage, ...]:
    """`user`'s uncovered messages: what a turn run for `user` hands over, so no one's
    request is answered, or paid for, as another person's."""
    return tuple(message for message in uncovered if message.author_user_id == user)


def waiting_for_sender(
    uncovered: Sequence[UncoveredMessage], *, host: str, serves_participants: bool
) -> tuple[int, ...]:
    """The messages that wait until their sender holds the Thread, by entry number."""
    return tuple(
        message.number
        for message in uncovered
        if not runs_now(message, host=host, serves_participants=serves_participants)
    )
