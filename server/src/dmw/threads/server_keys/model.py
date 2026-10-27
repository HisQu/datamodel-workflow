"""Server keys and their grants as module C records them (provider-routes.md, Owns).

A server key keeps its API key only sealed by the server's vault; revoking it deletes the
ciphertext. A grant keeps its server host's device key sealed and its budget counters for
the current period.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import JsonValue

from dmw.kernel.secret_vault import StoredSealed
from dmw.threads.domain.values import ThreadsModel
from dmw.threads.server_keys.grants import (
    Budget,
    GrantKind,
    GrantState,
    GrantTerms,
    KeyState,
    KeyTerms,
    Usage,
)


def server_key_associated_data(key_id: str) -> str:
    """Binds an API key's ciphertext to its server key record."""
    return f"dmw-server-key/1|{key_id}"


def device_key_associated_data(connector_id: str) -> str:
    """Binds a server host's device key to its connector."""
    return f"dmw-server-host/1|{connector_id}"


class ServerKey(ThreadsModel):
    key_id: uuid.UUID
    route_id: str
    api: str
    """`openai`, `anthropic`, `gemini` or `openai_compatible` (the connector's `ApiKind`)."""
    base_url: str | None
    trial_allowed: bool
    host_pays_allowed: bool = False
    """The provider's terms allow a Thread's host to pay for others' turns on this key."""
    models: list[dict[str, JsonValue]]
    """`OfferedModel`s as GTA listed them when the key was added."""
    facts: list[dict[str, JsonValue]]
    """`CapabilityFact`s of the route and its models, from GTA's listing."""
    hint: str
    """The key's last four characters, as providers' consoles show them."""
    key_fingerprint: str
    sealed: StoredSealed | None
    """`None` once revoked: the ciphertext is gone."""
    state: KeyState
    added_by: uuid.UUID
    added_at: datetime
    revoked_at: datetime | None

    def terms(self) -> KeyTerms:
        return KeyTerms(
            route_id=self.route_id,
            state=self.state,
            trial_allowed=self.trial_allowed,
            host_pays_allowed=self.host_pays_allowed,
        )


class GrantUsage(ThreadsModel):
    period: str
    used_calls: int
    used_tokens: int
    reserved_calls: int
    unknown_calls: int = 0
    """Of `used_calls`, those charged at a turn's reservation because its usage is unknown
    (Q-50), not reported; late usage can lower them (provider-loops PL-01)."""

    def usage(self) -> Usage:
        return Usage(
            period=self.period,
            used_calls=self.used_calls,
            used_tokens=self.used_tokens,
            reserved_calls=self.reserved_calls,
        )


class ServerKeyGrant(ThreadsModel):
    grant_id: uuid.UUID
    user_id: uuid.UUID | None
    """`None` for the pool."""
    kind: GrantKind
    state: GrantState
    routes: list[str] | None
    budget_calls: int | None
    budget_tokens: int | None
    expires_at: datetime | None
    connector_id: uuid.UUID | None
    """The user's server host; `None` for the pool, which hosts nothing."""
    device_key: StoredSealed | None
    device_public_key: str | None
    usage: GrantUsage
    issued_by: uuid.UUID
    issued_at: datetime
    updated_at: datetime
    revision: int

    def terms(self) -> GrantTerms:
        return GrantTerms(
            kind=self.kind,
            state=self.state,
            routes=frozenset(self.routes) if self.routes is not None else None,
            expires_at=self.expires_at,
        )

    def budget(self) -> Budget:
        return Budget(calls=self.budget_calls, tokens=self.budget_tokens)
