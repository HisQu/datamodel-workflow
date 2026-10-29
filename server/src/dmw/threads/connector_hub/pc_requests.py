"""What a person asks of their own PC through the server, and waits on: open the connector's
page there at a section (F85), start one agent's sign-in there (F122), or answer a tool
version waiting there (TA-6).

The server sends the request and waits up to `PC_REQUEST_ANSWER_SECONDS` for the
connector's one answer, `in_reply_to` the request. The PC decides and does the rest itself;
nothing secret passes the server. An answer nobody waits for any more is dropped.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from dmw.threads.connector_hub.connection import ConnectorConnection

PC_REQUEST_ANSWER_SECONDS: Final = 10
"""How long a web request waits for the connector's answer."""


class PcRequestUnanswered(StrEnum):
    """Why a connected connector gave no answer."""

    NO_ANSWER = "no_answer"
    """It did not answer in time, or its connection closed meanwhile."""
    UPDATE_NEEDED = "update_needed"
    """Its version does not speak the request's feature."""


@dataclass(slots=True)
class AnswerWaits[Answer]:
    """One connection's requests of one kind: message ID → the web request waiting for the
    connector's answer to it."""

    _waiting: dict[str, asyncio.Future[Answer]] = field(default_factory=dict)

    async def ask(
        self, connection: ConnectorConnection, *, feature: str, frame: str, message_id: str
    ) -> Answer | PcRequestUnanswered:
        """Send the request `frame` and wait for its answer."""
        if feature not in connection.features:
            return PcRequestUnanswered.UPDATE_NEEDED
        answer: asyncio.Future[Answer] = asyncio.get_running_loop().create_future()
        self._waiting[message_id] = answer
        try:
            if not await connection.send(frame):
                return PcRequestUnanswered.NO_ANSWER
            return await asyncio.wait_for(answer, timeout=PC_REQUEST_ANSWER_SECONDS)
        except TimeoutError:
            return PcRequestUnanswered.NO_ANSWER
        finally:
            del self._waiting[message_id]

    def answered(self, in_reply_to: str | None, outcome: Answer) -> None:
        answer = self._waiting.get(in_reply_to or "")
        if answer is not None and not answer.done():
            answer.set_result(outcome)
