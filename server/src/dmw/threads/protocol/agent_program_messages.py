"""Choosing the tested program for one of a PC's agents, feature `agent_programs/1`
(ADR-0046 D-5, #203).

The PC's owner asks in the web app that an agent run the program the connector's release pins
and was tested with. The server asks that PC's connector, naming only the agent: never a
program, version, path or address. The connector switches to its own pinned program, the same
switch its page makes, and fetches it if it isn't there. The person's own install is never
changed (27 Oct).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.threads.protocol.values import LocalName, ProtocolModel

AGENT_PROGRAMS_FEATURE: Final = "agent_programs/1"


class AgentProgramChoice(StrEnum):
    """What came of an `agent_program.use_tested`, as the connector reports it."""

    SWITCHED = "switched"
    """The agent runs the tested program now."""
    DOWNLOADING = "downloading"
    """The agent is switched to it; the connector is fetching it."""
    NOT_AVAILABLE = "not_available"
    """No such agent there, no tested program for that system, or the connector is starting
    or stopping. Nothing changed."""


class AgentProgramRequest(ProtocolModel):
    agent_id: LocalName


class AgentProgramAnswer(ProtocolModel):
    outcome: AgentProgramChoice
