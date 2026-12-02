"""What a person asks of their own PC through the server, and waits on: open the connector's
page there at a section (F85), start one agent's sign-in there (F122) or its sign-out
(IM-CONNECTORS), have one agent run the tested program there (ADR-0046 D-5), answer a tool
version waiting there (TA-6), or read the draft file of a turn running there (T-3b). And one
that waits on nothing: have its tray install the newer connector release (F159).

The server sends the request and waits up to `PC_REQUEST_ANSWER_SECONDS` for the
connector's one answer, `in_reply_to` the request. The PC decides and does the rest itself;
nothing secret passes the server. An answer nobody waits for any more is dropped.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.threads.connector_hub import outbound
from dmw.threads.protocol.agent_program_messages import AGENT_PROGRAMS_FEATURE
from dmw.threads.protocol.agent_sign_in_messages import AGENT_SIGN_IN_FEATURE
from dmw.threads.protocol.agent_sign_out_messages import AGENT_SIGN_OUT_FEATURE
from dmw.threads.protocol.draft_messages import RUN_BOXES_FEATURE, DraftRead
from dmw.threads.protocol.page_messages import PAGES_FEATURE
from dmw.threads.protocol.update_messages import UPDATES_FEATURE, UpdateRequested

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.threads.connector_hub.connection import ConnectorConnection
    from dmw.threads.protocol.agent_program_messages import AgentProgramChoice
    from dmw.threads.protocol.agent_sign_in_messages import AgentSignInStart
    from dmw.threads.protocol.agent_sign_out_messages import AgentSignOutRequest, AgentSignOutStart
    from dmw.threads.protocol.draft_messages import DraftText, DraftUnavailable
    from dmw.threads.protocol.page_messages import PageOpening, PageSection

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


type UpdateRequestOutcome = UpdateRequested | PcRequestUnanswered


async def send_update_install(
    connection: ConnectorConnection, now: datetime
) -> UpdateRequestOutcome:
    """Pass the owner's Update to the PC's tray (feature `updates/1`). There is no answer to
    wait for: the tray asks the release channel, verifies and installs the newer signed release
    itself once the turns end, and the connector's report after its restart names the version.
    A connector that runs without a tray does not speak the feature."""
    if UPDATES_FEATURE not in connection.features:
        return PcRequestUnanswered.UPDATE_NEEDED
    if not await connection.send(outbound.update_install(now)):
        return PcRequestUnanswered.NO_ANSWER
    return UpdateRequested.SENT


async def ask_page_open(
    connection: ConnectorConnection, now: datetime, section: PageSection
) -> PageOpening | PcRequestUnanswered:
    """Open the connector's own page on its PC at `section`, signed in with a link only it
    makes (feature `pages/1`, F85)."""
    frame, message_id = outbound.page_open(now, section)
    return await connection.page_openings.ask(
        connection, feature=PAGES_FEATURE, frame=frame, message_id=message_id
    )


async def ask_draft_read(
    connection: ConnectorConnection, now: datetime, turn_id: str, maximum_bytes: int
) -> DraftText | DraftUnavailable | PcRequestUnanswered:
    """The draft file of the turn `turn_id` running on this connector, with its digest and
    size (feature `run_boxes/1`, T-3b)."""
    frame, message_id = outbound.draft_read(
        now, DraftRead(turn_id=turn_id, maximum_bytes=maximum_bytes)
    )
    return await connection.draft_reads.ask(
        connection, feature=RUN_BOXES_FEATURE, frame=frame, message_id=message_id
    )


async def ask_agent_sign_in(
    connection: ConnectorConnection, now: datetime, agent_id: str
) -> AgentSignInStart | PcRequestUnanswered:
    """Start one agent's own login on its PC (feature `agent_sign_in/1`, F122); only the person
    there completes it."""
    frame, message_id = outbound.agent_sign_in_start(now, agent_id)
    return await connection.sign_in_starts.ask(
        connection, feature=AGENT_SIGN_IN_FEATURE, frame=frame, message_id=message_id
    )


async def ask_agent_sign_out(
    connection: ConnectorConnection, now: datetime, request: AgentSignOutRequest
) -> AgentSignOutStart | PcRequestUnanswered:
    """Sign one agent out on its PC, or change its account there (feature `agent_sign_out/1`).
    The connector answers once the sign-out started; the agent's new state comes with its next
    capability report. An older connector is never sent the frame."""
    frame, message_id = outbound.agent_sign_out_start(now, request)
    return await connection.sign_out_starts.ask(
        connection, feature=AGENT_SIGN_OUT_FEATURE, frame=frame, message_id=message_id
    )


async def ask_tested_program(
    connection: ConnectorConnection, now: datetime, agent_id: str
) -> AgentProgramChoice | PcRequestUnanswered:
    """Have one agent run the program the connector's release pins (feature `agent_programs/1`,
    ADR-0046 D-5). The request names only the agent."""
    frame, message_id = outbound.agent_program_use_tested(now, agent_id)
    return await connection.program_choices.ask(
        connection, feature=AGENT_PROGRAMS_FEATURE, frame=frame, message_id=message_id
    )
