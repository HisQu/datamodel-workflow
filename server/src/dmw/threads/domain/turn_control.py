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

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.fencing import FencingToken
    from dmw.kernel.ids import ConnectorId
    from dmw.threads.domain.thread_status import WaitKind
    from dmw.threads.domain.turn_record import TurnCompletion, TurnRecord
    from dmw.threads.protocol.tool_approval_messages import PendingToolApproval
    from dmw.threads.protocol.turns import TurnOutcome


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
    `never_started`: the connector answered the `turn.cancel` sent after its start, on the
    same connection, that it does not know the turn. Its contact is decided here."""

    sent_only: bool = False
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


def decide(turn: TurnRecord, command: TurnCommand, now: datetime) -> TurnDecision:
    """What `command` does to `turn` at `now`, by the guard table in threads.md (Turn)."""
    raise NotImplementedError((turn, command, now))
