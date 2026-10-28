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
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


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


def next_reply(
    uncovered: Sequence[UncoveredMessage], *, host: str, serves_participants: bool
) -> tuple[UncoveredMessage, ...]:
    """The messages the next reply turn hands over, in log order: every uncovered message
    of the first sender whose turn may run now. Empty when none may."""
    runnable = [
        message
        for message in uncovered
        if runs_now(message, host=host, serves_participants=serves_participants)
    ]
    if not runnable:
        return ()
    sender = runnable[0].author_user_id
    return tuple(message for message in runnable if message.author_user_id == sender)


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
