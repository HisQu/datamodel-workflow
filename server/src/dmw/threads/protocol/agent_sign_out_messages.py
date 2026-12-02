"""Signing one of a PC's agents out, or changing its account, feature `agent_sign_out/1`.

The person asks in the web app to sign an agent out on one of their PCs, or to change the
account it uses: a sign-out followed by the agent's own login, which opens in that PC's
browser as `agent_sign_in/1`'s does. The server asks that PC's connector, naming only the
agent; the agent signs itself out of the login its DMW turns use. No credential and no account
passes the server, which learns only whether the sign-out started.

An agent set up with the person's own login (their own Claude Code or Codex setup) shares that
login with everything else on the PC. Its connector signs it out only when the request says the
person was told so (`own_login`); otherwise it answers `own_login` and changes nothing.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.threads.protocol.values import LocalName, ProtocolModel

AGENT_SIGN_OUT_FEATURE: Final = "agent_sign_out/1"


class AgentSignOutAction(StrEnum):
    """What the person asked for."""

    SIGN_OUT = "sign_out"
    CHANGE_ACCOUNT = "change_account"
    """Sign out, then start the agent's own login there, for another account."""


class AgentSignOutStart(StrEnum):
    """What came of an `agent_sign_out.start`, as the connector reports it."""

    STARTED = "started"
    """The agent's own sign-out runs; its state comes with the connector's next report."""
    BUSY = "busy"
    """A sign-in or sign-out of that agent runs there already; nothing else started."""
    OWN_LOGIN = "own_login"
    """The agent uses the person's own login there, and the request did not confirm signing
    that out. Nothing changed."""
    NOT_AVAILABLE = "not_available"
    """No such agent is on there, or the connector is starting or stopping."""


class AgentSignOutRequest(ProtocolModel):
    agent_id: LocalName
    action: AgentSignOutAction
    own_login: bool = False
    """The person was told that this agent's login is their own on that PC, and still asked."""


class AgentSignOutAnswer(ProtocolModel):
    outcome: AgentSignOutStart
