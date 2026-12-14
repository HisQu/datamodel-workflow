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

from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.domain.lifecycles import ThreadState
from dmw.threads.protocol.turns import ProviderContact, TurnKind, TurnOutcome

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.domain.path_types import PathView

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


@dataclass(frozen=True, slots=True)
class FailedReply:
    """A reply turn that failed: its request entry and the messages it covered."""

    request_entry: int
    covers: tuple[UncoveredMessage, ...]

    def covers_by_number(self) -> dict[int, UncoveredMessage]:
        return {message.number: message for message in self.covers}


@dataclass(slots=True)
class PendingMessages:
    """A path's messages to the agent as it is folded: those no turn has covered yet, those
    the open turn covers, and the reply that failed since the last turn (T-6, A3-3)."""

    uncovered: dict[int, UncoveredMessage] = field(default_factory=dict)
    covered_by_open_turn: tuple[UncoveredMessage, ...] = ()
    failed_reply: FailedReply | None = None
    came_back: set[int] = field(default_factory=set)
    """Messages a turn that failed without provider contact made pending again."""
    held: set[int] = field(default_factory=set)
    """Messages that came back a second time: still pending, so a newer message's reply or a
    Try again hands them over, but the runner does not ask them again by itself (T-6, T-11)."""

    def turn_opened(self, covers: Sequence[int]) -> None:
        """The turn covers what it names: uncovered messages, and a failed reply's when it
        tries that reply again (Sol r1 R1-01)."""
        pending = dict(self.failed_reply.covers_by_number() if self.failed_reply else {})
        pending.update(self.uncovered)
        self.failed_reply = None
        self.covered_by_open_turn = tuple(pending[number] for number in covers if number in pending)
        for number in covers:
            self.uncovered.pop(number, None)

    def turn_closed(
        self, kind: TurnKind, request_entry: int, outcome: TurnOutcome, contact: ProviderContact
    ) -> None:
        """A failed turn that paid nothing makes its messages pending again (T-6), and the
        runner asks them once more; the second time they are `held`. A failed reply is never
        sent again on its own (T-11), but a person's Try again sends it."""
        covered, self.covered_by_open_turn = self.covered_by_open_turn, ()
        if outcome is not TurnOutcome.FAILED:
            return
        if contact is ProviderContact.NONE:
            self.uncovered.update((message.number, message) for message in covered)
            numbers = {message.number for message in covered}
            self.held |= numbers & self.came_back
            self.came_back |= numbers
        if kind is TurnKind.REPLY:
            self.failed_reply = FailedReply(request_entry, covered)

    def forked(self) -> None:
        """At a fork the parent's messages are history, never pending (T-10)."""
        self.uncovered.clear()
        self.failed_reply = None
        self.came_back.clear()
        self.held.clear()

    def pending(self) -> tuple[UncoveredMessage, ...]:
        return tuple(self.uncovered[number] for number in sorted(self.uncovered))


def turn_covers(view: PathView, user: str, kind: TurnKind) -> tuple[UncoveredMessage, ...]:
    """What a turn `user` asks for hands over: their uncovered messages, and for a reply those
    of a reply that failed since the last turn, with their original text, oldest first (A3-3).
    A failed reply is never sent again on its own (T-11); a person's Try again sends it."""
    again = view.failed_reply if kind is TurnKind.REPLY else None
    failed = again.covers if again is not None else ()
    pending = {message.number: message for message in (*failed, *view.uncovered_messages)}
    return own_messages(tuple(pending[number] for number in sorted(pending)), user)


def reply_to_retry(view: PathView, actor: str) -> int | None:
    """The request entry of the reply that failed since the last turn, when it covered any of
    `actor`'s messages: the one reply their Try again tries (A3-3); `None` otherwise."""
    failed = view.failed_reply
    if failed is None or not own_messages(failed.covers, actor):
        return None
    return failed.request_entry


def require_retried_reply(view: PathView, retries: int | None, kind: TurnKind, actor: str) -> None:
    """A Try again names the failed reply it was offered at; refused unless that is still
    `actor`'s reply to try again (`reply_to_retry`), so a page left open, or another person,
    starts no other turn (Sol r1 R1-02, r2 R2-02)."""
    if retries is not None and (
        kind is not TurnKind.REPLY or reply_to_retry(view, actor) != retries
    ):
        raise DmwError(
            ErrorCode.ILLEGAL_STATE_TRANSITION,
            "That reply was tried again already, or something else ran since.",
            details={"retries_reply": retries},
        )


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
