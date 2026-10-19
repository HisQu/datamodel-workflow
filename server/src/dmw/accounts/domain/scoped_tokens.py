"""Scoped tokens: what an agent presents at the MCP endpoint (ADR-0009, mcp-endpoint.md).

A token acts for one user (the Thread's host) in one project, for one scope. Module C
defines the scope (`thread_agent_session` with the Thread, session key and connector);
module A stores it and matches it, never interprets it, as with curator item kinds.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import TYPE_CHECKING, Final

from dmw.accounts.domain.values import invalid_value
from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.accounts.domain.identifiers import ScopedTokenId
    from dmw.kernel.ids import ProjectId, UserId

MAXIMUM_SCOPE_ATTRIBUTES: Final = 10
MAXIMUM_SCOPE_VALUE_LENGTH: Final = 200
_SCOPE_NAME: Final = re.compile(r"[a-z][a-z0-9_]{0,62}")


def _check_scope_name(name: str, *, field_name: str) -> None:
    if _SCOPE_NAME.fullmatch(name) is None:
        raise invalid_value(
            field=field_name,
            rule="format",
            message=f"A scope {field_name} is a lowercase letter, then lowercase letters, digits "
            "or underscores.",
        )


@dataclass(frozen=True, slots=True)
class TokenScope:
    """What a token is for: a kind and named values, such as the Thread it serves."""

    kind: str
    attributes: Mapping[str, str]

    def __post_init__(self) -> None:
        _check_scope_name(self.kind, field_name="kind")
        if len(self.attributes) > MAXIMUM_SCOPE_ATTRIBUTES:
            raise invalid_value(
                field="attributes",
                rule="maximum_count",
                message=f"A scope has at most {MAXIMUM_SCOPE_ATTRIBUTES} attributes.",
            )
        for name, value in self.attributes.items():
            _check_scope_name(name, field_name="attribute")
            if not 0 < len(value) <= MAXIMUM_SCOPE_VALUE_LENGTH:
                raise invalid_value(
                    field="attributes",
                    rule="length",
                    message=f"A scope attribute has 1 to {MAXIMUM_SCOPE_VALUE_LENGTH} characters.",
                )
        object.__setattr__(self, "attributes", MappingProxyType(dict(self.attributes)))


@dataclass(frozen=True, slots=True)
class TokenScopeFilter:
    """Selects tokens by scope kind and some of its attributes, for revocation."""

    kind: str
    attributes: Mapping[str, str]

    def __post_init__(self) -> None:
        TokenScope(kind=self.kind, attributes=self.attributes)


class ScopedTokenState(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"
    """Never stored: observed when an active token reaches its expiry."""


class ScopedTokenEvent(StrEnum):
    REVOKE = "revoke"
    EXPIRE = "expire"


SCOPED_TOKEN_STATE_MACHINE: Final = StateMachine[ScopedTokenState, ScopedTokenEvent](
    name="scoped_token",
    transitions=[
        Transition(ScopedTokenState.ACTIVE, ScopedTokenEvent.REVOKE, ScopedTokenState.REVOKED),
        Transition(ScopedTokenState.ACTIVE, ScopedTokenEvent.EXPIRE, ScopedTokenState.EXPIRED),
    ],
)


@dataclass(frozen=True, slots=True, kw_only=True)
class ScopedToken:
    id: ScopedTokenId
    user_id: UserId
    project_id: ProjectId
    scope: TokenScope
    stored_state: ScopedTokenState
    issued_at: datetime
    expires_at: datetime
    revoked_at: datetime | None

    def observed_state(self, now: datetime) -> ScopedTokenState:
        if self.stored_state is ScopedTokenState.ACTIVE and now >= self.expires_at:
            return SCOPED_TOKEN_STATE_MACHINE.apply(
                ScopedTokenState.ACTIVE, ScopedTokenEvent.EXPIRE
            )
        return self.stored_state
