"""Starting one agent's sign-in on the connector's PC, feature `agent_sign_in/1` (F122).

The person asks in the web app to sign one of a PC's agents in; the server asks that PC's
connector to start the agent's own login there, the same one its page and `agents login`
start. The login opens in that PC's browser and only the person there completes it: no
credential passes the server, which learns only whether the login started (F49 as amended).
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.threads.protocol.values import LocalName, ProtocolModel

AGENT_SIGN_IN_FEATURE: Final = "agent_sign_in/1"


class AgentSignInStart(StrEnum):
    """What came of an `agent_sign_in.start`, as the connector reports it."""

    STARTED = "started"
    """The agent's own login started; it opens in that PC's browser."""
    ALREADY_OPEN = "already_open"
    """A login of that agent is open there already; it ends when done or timed out."""
    NOT_AVAILABLE = "not_available"
    """No such agent is on there, or the connector is starting or stopping."""


class AgentSignInRequest(ProtocolModel):
    agent_id: LocalName


class AgentSignInAnswer(ProtocolModel):
    outcome: AgentSignInStart
