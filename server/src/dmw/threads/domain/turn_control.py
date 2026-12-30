"""The turn record's one rule set: every move of a turn's status and every fact beside it
(threads.md, Turn; ADR-0026 option A).

`decide` is pure. Given the record as read, a command and the time, it returns the record to
write, or why nothing is written. `TurnRepository.apply` is its one caller and the one
writer of turn records, by one write conditional on the record's `revision`; a lost write
reads again and decides again, so no caller acts on a grant another write took away.

Two facts close the races between a turn's actors:

- A turn's result is first kept on its record (`completion`). The first keep wins, and
  every start (an offer, a claim, an acceptance, a requeue, a takeover) needs none kept.
- After the `turn_finished` entry, the commit point, one write stores the final state, the
  entry's number and clears what was kept. Only the end of the machine's path is stored.

A built-in turn's claim (a fencing token and its lease), a resend and a wait are facts
beside the machine's states, never edges of it.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.threads.domain.lifecycles import TURN_STATE_MACHINE, TurnEvent, TurnState
from dmw.threads.domain.thread_status import WaitKind
from dmw.threads.protocol.turns import ProviderContact, TurnOutcome

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.fencing import FencingToken
    from dmw.kernel.ids import ConnectorId
    from dmw.threads.domain.turn_record import TurnCompletion, TurnRecord
    from dmw.threads.protocol.tool_approval_messages import PendingToolApproval


@dataclass(frozen=True, slots=True)
class Offer:
    """Send the read `attempt` as the `turn.start` frame `start_message`: from `queued` the
    first time, or again from `dispatched` (`resend`) to the same connector before it
    answered (T-11)."""

    connector_id: ConnectorId
    attempt: int
    resend: bool
    start_message: str


@dataclass(frozen=True, slots=True)
class Accept:
    """The connector started the turn: `turn.accepted` (with its attempt), `turn.status`
    running, or a first tool call from the turn's own agent session (`connector_id` `None`:
    the session was checked)."""

    connector_id: ConnectorId | None
    attempt: int | None = None


@dataclass(frozen=True, slots=True)
class StartReply:
    """A connector's answer to one `turn.start`: `in_reply_to` is that frame's message ID."""

    connector_id: ConnectorId
    attempt: int
    in_reply_to: str | None


@dataclass(frozen=True, slots=True)
class Requeue:
    """A retriable rejection: queued again as the next attempt, waiting for `wait`."""

    reply: StartReply
    wait: WaitKind | None
    pending_approval: PendingToolApproval | None = None


@dataclass(frozen=True, slots=True)
class Cancel:
    """A participant cancels. `unsent` is the result kept if the turn is still queued."""

    reason: str
    unsent: TurnCompletion


class LeaseStep(StrEnum):
    CLAIM = "claim"
    """A queued built-in turn, claimed to run."""
    RENEW = "renew"
    """Its holder keeps the claim."""
    TAKE_OVER = "take_over"
    """A claim whose lease ran out, taken with a newer token."""


@dataclass(frozen=True, slots=True)
class Lease:
    """A built-in turn's claim (ADR-0026-D5): `token` holds it until `expires_at`."""

    step: LeaseStep
    token: FencingToken
    expires_at: datetime


@dataclass(frozen=True, slots=True)
class FromConnector:
    """`turn.finished` from the connector the turn was sent to."""

    connector_id: ConnectorId


@dataclass(frozen=True, slots=True)
class FromHolder:
    """A built-in turn's result, from the holder of the claim `token`."""

    token: FencingToken


@dataclass(frozen=True, slots=True)
class FinalRejection:
    """A `turn.rejected` that is not retriable: the connector never started the turn."""

    reply: StartReply


@dataclass(frozen=True, slots=True)
class ServerEnd:
    """The server ends the turn itself: access ended, its connector lost, revoked or unable
    to run it, or the connector no longer runs it. `sent_only`: only once it was sent.
    `unanswered`: only while its connector hasn't answered its start.
    `never_started`: the connector answered the `turn.cancel` sent after its start, on the
    same connection, that it does not know the turn. Its contact is decided here."""

    sent_only: bool = False
    unanswered: bool = False
    never_started: bool = False


type KeepSource = FromConnector | FromHolder | FinalRejection | ServerEnd


@dataclass(frozen=True, slots=True)
class Keep:
    """Keep `completion` as the turn's result, if none was decided yet."""

    completion: TurnCompletion
    source: KeepSource


@dataclass(frozen=True, slots=True)
class Finish:
    """The turn's `turn_finished` entry `entry` is in the log: its outcome, and whether the
    server wrote it."""

    entry: int
    outcome: TurnOutcome
    by_server: bool


type TurnCommand = Offer | Accept | Requeue | Cancel | Lease | Keep | Finish


class Verdict(StrEnum):
    APPLIED = "applied"
    UNCHANGED = "unchanged"
    """It holds already, or the turn's result was decided: nothing is written."""
    REFUSED = "refused"
    """Not from the record as it is now: an answer to an older start, a lost claim, a start
    after the result."""


@dataclass(frozen=True, slots=True)
class TurnDecision:
    record: TurnRecord
    """As written, or as read when nothing is written."""
    verdict: Verdict
    cancel_at: ConnectorId | None = None
    """Send `turn.cancel` to this connector after the write: a sent turn cancelled, or a start
    that met a decided result."""


def decide(turn: TurnRecord, command: TurnCommand, now: datetime) -> TurnDecision:  # noqa: PLR0911 - one return per command
    """What `command` does to `turn` at `now`, by the guard table in threads.md (Turn)."""
    match command:
        case Offer():
            return _offer(turn, command, now)
        case Accept():
            return _accept(turn, command, now)
        case Requeue():
            return _requeue(turn, command, now)
        case Cancel():
            return _cancel(turn, command)
        case Lease():
            return _lease(turn, command, now)
        case Keep():
            return _keep(turn, command)
        case Finish():
            return _finish(turn, command)


def _offer(turn: TurnRecord, offer: Offer, now: datetime) -> TurnDecision:
    if not _startable(turn) or turn.attempt != offer.attempt:
        return _refused(turn)
    if not offer.resend and turn.state is TurnState.QUEUED:
        sent = replace(
            turn,
            connector_id=offer.connector_id,
            dispatched_at=now,
            last_start=offer.start_message,
        )
        return _moved(sent, TurnEvent.DISPATCH)
    if (
        offer.resend
        and turn.state is TurnState.DISPATCHED
        and turn.connector_id == offer.connector_id
        and turn.accepted_at is None
    ):
        return _applied(replace(turn, dispatched_at=now, last_start=offer.start_message))
    return _refused(turn)


def _accept(turn: TurnRecord, accept: Accept, now: datetime) -> TurnDecision:
    if turn.runs_on_server or accept.connector_id not in {None, turn.connector_id}:
        return _refused(turn)
    if not turn.is_open or turn.state is TurnState.CANCELLING:
        # One rule with hello's: a turn the connector runs after its result gets a cancel.
        return TurnDecision(turn, Verdict.UNCHANGED, cancel_at=turn.connector_id)
    if turn.state is TurnState.RUNNING:
        return TurnDecision(turn, Verdict.UNCHANGED)
    if turn.state is not TurnState.DISPATCHED or accept.attempt not in {None, turn.attempt}:
        return _refused(turn)
    return _moved(_without_wait(replace(turn, accepted_at=now)), TurnEvent.ACCEPTED)


def _requeue(turn: TurnRecord, requeue: Requeue, now: datetime) -> TurnDecision:
    if not _answers_newest_start(turn, requeue.reply):
        return _refused(turn)
    approval = requeue.wait is WaitKind.APPROVAL
    waiting = replace(
        turn,
        attempt=turn.attempt + 1,
        awaiting_approval=approval,
        pending_approval=requeue.pending_approval if approval else None,
        waiting_for_slot_since=(
            (turn.waiting_for_slot_since or now) if requeue.wait is WaitKind.SLOT else None
        ),
    )
    return _moved(waiting, TurnEvent.REJECTED_RETRIABLE)


def _cancel(turn: TurnRecord, cancel: Cancel) -> TurnDecision:
    if not turn.is_open or turn.state is TurnState.CANCELLING:
        return TurnDecision(turn, Verdict.UNCHANGED)
    if turn.state is TurnState.QUEUED:
        # Nothing was sent for this attempt, and an earlier one was refused unstarted (Q-6).
        return _kept(turn, _with_contact(cancel.unsent, ProviderContact.NONE))
    moved = _moved(replace(turn, cancel_reason=cancel.reason), TurnEvent.CANCEL)
    # A built-in turn's claim stays with its holder, which finishes it (D5).
    return replace(moved, cancel_at=None if turn.runs_on_server else turn.connector_id)


def _lease(turn: TurnRecord, lease: Lease, now: datetime) -> TurnDecision:
    if not (turn.is_open and turn.runs_on_server):
        return _refused(turn)
    match lease.step:
        case LeaseStep.CLAIM if turn.state is TurnState.QUEUED and turn.lease_token is None:
            claimed = replace(
                turn, dispatched_at=now, lease_token=lease.token, lease_expires_at=lease.expires_at
            )
            return _moved(claimed, TurnEvent.DISPATCH)
        case LeaseStep.RENEW if turn.lease_token == lease.token:
            return _applied(replace(turn, lease_expires_at=lease.expires_at))
        case LeaseStep.TAKE_OVER if (
            turn.state in _CLAIMED_STATES
            and turn.lease_token is not None
            and lease.token > turn.lease_token
            and turn.lease_expires_at is not None
            and turn.lease_expires_at <= now
        ):
            return _applied(
                replace(turn, lease_token=lease.token, lease_expires_at=lease.expires_at)
            )
        case _:
            return _refused(turn)


def _keep(turn: TurnRecord, keep: Keep) -> TurnDecision:
    """The first result kept wins; a later finisher with the right to finish the turn gets
    the decided one, any other is refused (a superseded claim's holder among them)."""
    if not _may_finish(turn, keep.source):
        return _refused(turn)
    if not turn.is_open:
        return TurnDecision(turn, Verdict.UNCHANGED)
    match keep.source:
        case FinalRejection():
            completion = _with_contact(keep.completion, ProviderContact.NONE)
        case ServerEnd(never_started=never_started):
            unsent = turn.state is TurnState.QUEUED or never_started
            contact = ProviderContact.NONE if unsent else ProviderContact.POSSIBLE
            completion = _with_contact(keep.completion, contact)
        case FromConnector() | FromHolder():
            completion = keep.completion
    return _kept(turn, _stop_holds(turn, completion))


def _stop_holds(turn: TurnRecord, completion: TurnCompletion) -> TurnCompletion:
    """A turn being cancelled that then failed before any provider contact ends `cancelled`:
    the Stop decided it, so nothing a failure without contact brings back is asked again by
    itself (T-5, T-6)."""
    if (
        turn.state is TurnState.CANCELLING
        and completion.outcome is TurnOutcome.FAILED
        and completion.provider_contact is ProviderContact.NONE
    ):
        return completion.model_copy(update={"outcome": TurnOutcome.CANCELLED})
    return completion


def _may_finish(turn: TurnRecord, source: KeepSource) -> bool:
    match source:
        case FromConnector(connector_id=connector_id):
            return (
                not turn.runs_on_server
                and turn.lease_token is None
                and turn.connector_id == connector_id
            )
        case FromHolder(token=token):
            return turn.runs_on_server and turn.lease_token == token
        case FinalRejection(reply=reply):
            return _answers_newest_start(turn, reply)
        case ServerEnd(sent_only=sent_only, unanswered=unanswered, never_started=never_started):
            # Its evidence must hold on the record it ends; a decided result is delivered.
            return not turn.is_open or (
                (not sent_only or turn.state is not TurnState.QUEUED)
                and (not unanswered or turn.state in {TurnState.QUEUED, TurnState.DISPATCHED})
                and (
                    not never_started
                    or (turn.state is TurnState.CANCELLING and turn.accepted_at is None)
                )
            )


def _finish(turn: TurnRecord, finish: Finish) -> TurnDecision:
    if turn.finished_entry is not None:
        return TurnDecision(turn, Verdict.UNCHANGED)
    state = turn.state
    while not state.is_final:
        state = TURN_STATE_MACHINE.apply(state, _toward(state, finish))
    finished = replace(turn, state=state, finished_entry=finish.entry, completion=None)
    return _applied(_without_wait(finished))


def _toward(state: TurnState, finish: Finish) -> TurnEvent:
    """The next event on the machine's path from `state` to the end `finish` records; only
    the end is stored."""
    if finish.outcome is TurnOutcome.CANCELLED and state in _CANCELLABLE_STATES:
        return TurnEvent.CANCEL
    if finish.by_server and finish.outcome is TurnOutcome.FAILED and state in _UNSTARTED_STATES:
        return TurnEvent.SERVER_FAILED
    if state is TurnState.QUEUED:
        return TurnEvent.DISPATCH
    if state is TurnState.DISPATCHED:
        return TurnEvent.ACCEPTED
    return _FINISHING_EVENTS[finish.outcome]


def _startable(turn: TurnRecord) -> bool:
    return turn.is_open and not turn.runs_on_server


def _answers_newest_start(turn: TurnRecord, reply: StartReply) -> bool:
    """The connector answered the newest `turn.start` of this attempt, and nothing else
    moved the turn since it was sent."""
    return (
        _startable(turn)
        and turn.state is TurnState.DISPATCHED
        and turn.connector_id == reply.connector_id
        and turn.attempt == reply.attempt
        and reply.in_reply_to is not None
        and reply.in_reply_to == turn.last_start
    )


def _with_contact(completion: TurnCompletion, contact: ProviderContact) -> TurnCompletion:
    return completion.model_copy(update={"provider_contact": contact})


def _kept(turn: TurnRecord, completion: TurnCompletion) -> TurnDecision:
    return _applied(replace(turn, completion=completion))


def _moved(turn: TurnRecord, event: TurnEvent) -> TurnDecision:
    return _applied(replace(turn, state=TURN_STATE_MACHINE.apply(turn.state, event)))


def _without_wait(turn: TurnRecord) -> TurnRecord:
    """A turn accepted or finished waits for nothing (TR-B1-01, X-2)."""
    return replace(
        turn, awaiting_approval=False, pending_approval=None, waiting_for_slot_since=None
    )


def _applied(record: TurnRecord) -> TurnDecision:
    return TurnDecision(record, Verdict.APPLIED)


def _refused(turn: TurnRecord) -> TurnDecision:
    return TurnDecision(turn, Verdict.REFUSED)


_CLAIMED_STATES: Final = frozenset({TurnState.DISPATCHED, TurnState.CANCELLING})
"""A built-in turn's claim holds until its result is kept; a cancel lets it finish."""
_CANCELLABLE_STATES: Final = frozenset({TurnState.QUEUED, TurnState.DISPATCHED, TurnState.RUNNING})
_UNSTARTED_STATES: Final = frozenset({TurnState.QUEUED, TurnState.DISPATCHED})
_FINISHING_EVENTS: Final = {
    TurnOutcome.COMPLETED: TurnEvent.FINISHED_COMPLETED,
    TurnOutcome.FAILED: TurnEvent.FINISHED_FAILED,
    TurnOutcome.CANCELLED: TurnEvent.FINISHED_CANCELLED,
}
