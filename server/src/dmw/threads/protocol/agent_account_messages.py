"""Signing one of a PC's agents in or out from the web app, feature `agent_account/1` (C1-I1,
F122; built provisionally, awaiting acceptance). It succeeds `agent_sign_in/1`, which only
starts a login, additively: that feature stays for older peers.

The person asks in the web app; the server asks that PC's connector once, with an operation
ID it makes, and the connector answers with the operation's state or why none started. The
connector then reports each change until an end. Its agent's own login or logout runs on that
PC, and only the person there completes it: the link, the code, the manual completion and the
account name stay there. The server only follows the state (connector-protocol.md).

The payloads forbid fields they do not know, unlike the rest of the protocol: nothing that is
not in them can travel, in either direction. A later field is `agent_account/2`.
"""

from __future__ import annotations

from enum import StrEnum
from typing import TYPE_CHECKING, Final, Self

from pydantic import ConfigDict, Field, model_validator

from dmw.threads.protocol.turns import AgentSetupKind
from dmw.threads.protocol.values import LocalName, ProtocolModel, UuidV7

if TYPE_CHECKING:
    from pydantic.config import JsonDict

AGENT_ACCOUNT_FEATURE: Final = "agent_account/1"


class AgentAccountAction(StrEnum):
    """What the person asks of an agent's own account on the PC."""

    SIGN_IN = "sign_in"
    SIGN_OUT = "sign_out"
    CHANGE_ACCOUNT = "change_account"
    """Sign out, then sign in, as one operation the connector runs."""


class AgentAccountState(StrEnum):
    """Where an operation is on the PC, as the connector reports it; the connector owns the
    transitions. The last four are ends, and an end never changes."""

    STARTING = "starting"
    """Accepted; the operation is being prepared."""
    AWAITING_PERSON = "awaiting_person"
    """A person must act on that PC: confirm signing out a shared `extend` login, or use the
    provider's page or code. All of it is shown only there."""
    CHECKING = "checking"
    """Native steps that need nobody: the logout itself, the sign-in status check."""
    SUCCEEDED = "succeeded"
    """Verified in the same setup."""
    FAILED = "failed"
    """With its `failure`."""
    CANCELLED = "cancelled"
    EXPIRED = "expired"
    """Not done within the operation's ten minutes."""


class AgentAccountFailure(StrEnum):
    """Why an operation `failed`, as the connector names it: a reason, never its text."""

    NO_METHOD = "no_method"
    """The agent offers no login DMW can start."""
    LOGIN_FAILED = "login_failed"
    NOT_VERIFIED = "not_verified"
    """No native status confirmed it."""
    STILL_SIGNED_IN = "still_signed_in"
    """After signing out the agent still reports a login, such as an API key from its
    environment."""
    AGENT_FAILED = "agent_failed"
    """The agent's adapter did not start."""


class AgentAccountRefusal(StrEnum):
    """Why no operation started, as the connector answers."""

    BUSY = "busy"
    """A DMW turn or another account operation holds that agent and setup."""
    NOT_AVAILABLE = "not_available"
    """No such agent is on, or the connector is starting or stopping."""
    UNSUPPORTED = "unsupported"
    """The agent can't do this action in this setup."""


class _ClosedPayload(ProtocolModel):
    """A payload with no room for anything else: an unknown field is refused."""

    model_config = ConfigDict(extra="forbid")


class AgentAccountStart(_ClosedPayload):
    operation_id: UuidV7
    """Made by the server; the connector answers a repeat with the operation's state and
    starts nothing again."""
    agent_id: LocalName
    setup: AgentSetupKind
    """Which of the agent's sign-ins: the person's own setup, or DMW's own folder."""
    action: AgentAccountAction


def _failure_matches(state: object, failure: AgentAccountFailure | None) -> None:
    if (state is AgentAccountState.FAILED) != (failure is not None):
        message = "`failure` comes with `failed`, and only with it"
        raise ValueError(message)


def _failure_only_with_failed(state_field: str) -> JsonDict:
    """The schema form of the rule `_failure_matches` checks, so the connector's own outbound
    check holds it too, as `TurnFinished` exports its rule."""
    return {
        "if": {"properties": {state_field: {"const": "failed"}}, "required": [state_field]},
        "then": {"required": ["failure"], "properties": {"failure": {"not": {"type": "null"}}}},
        "else": {"properties": {"failure": {"type": "null"}}},
    }


class AgentAccountStarted(_ClosedPayload):
    model_config = ConfigDict(json_schema_extra=_failure_only_with_failed("outcome"))

    operation_id: UuidV7
    outcome: AgentAccountState | AgentAccountRefusal
    """The operation's state now, `starting` when new; or why none started."""
    failure: AgentAccountFailure | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """With `failed` only: an answer to a start the connector already holds can be an end."""

    @model_validator(mode="after")
    def _failure_with_failed(self) -> Self:
        _failure_matches(self.outcome, self.failure)
        return self


class AgentAccountChanged(_ClosedPayload):
    model_config = ConfigDict(json_schema_extra=_failure_only_with_failed("state"))

    operation_id: UuidV7
    state: AgentAccountState
    failure: AgentAccountFailure | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    """With `failed` only."""

    @model_validator(mode="after")
    def _failure_with_failed(self) -> Self:
        _failure_matches(self.state, self.failure)
        return self
