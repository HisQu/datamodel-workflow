"""Server keys and server hosts as module C records them (provider-routes.md, Owns).

A server key keeps its API key only sealed by the server's vault; revoking it deletes the
ciphertext. It carries its own budget and its counters for the current month. A server host
keeps one person's device key sealed: who has one follows the projects' rules (MA-C4).
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Final

from pydantic import JsonValue, model_validator

from dmw.kernel.secret_vault import SealedSecret
from dmw.threads.domain.values import ThreadsModel
from dmw.threads.server_keys.budgets import Budget, KeyState, Usage

_RETIRED_KEY_FIELDS: Final = frozenset({"trial_allowed", "host_pays_allowed"})
"""Flags of the per-user grants and the Thread's host paying for others, both retired on
2026-10-28 (MA-C4)."""


def server_key_associated_data(key_id: str) -> str:
    """Binds an API key's ciphertext to its server key record."""
    return f"dmw-server-key/1|{key_id}"


def device_key_associated_data(connector_id: str) -> str:
    """Binds a server host's device key to its connector."""
    return f"dmw-server-host/1|{connector_id}"


class KeyUsage(ThreadsModel):
    period: str
    """`YYYY-MM`; empty before the key's first turn."""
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


NO_USAGE: Final = KeyUsage(period="", used_calls=0, used_tokens=0, reserved_calls=0)


class ServerKey(ThreadsModel):
    key_id: uuid.UUID
    route_id: str
    api: str
    """`openai`, `anthropic`, `gemini` or `openai_compatible` (the connector's `ApiKind`)."""
    base_url: str | None
    models: list[dict[str, JsonValue]]
    """`OfferedModel`s as GTA listed them when the key was added."""
    facts: list[dict[str, JsonValue]]
    """`CapabilityFact`s of the route and its models, from GTA's listing."""
    hint: str
    """The key's last four characters, as providers' consoles show them."""
    key_fingerprint: str
    sealed: SealedSecret | None
    """`None` once revoked: the ciphertext is gone."""
    state: KeyState
    added_by: uuid.UUID
    added_at: datetime
    revoked_at: datetime | None
    budget_calls: int | None = None
    """Provider calls per calendar month (UTC); `None`: no limit. Absent from records made
    before budgets moved onto keys (28 Oct 2026): no limit."""
    budget_tokens: int | None = None
    """Tokens per calendar month; `None`: no limit."""
    usage: KeyUsage = NO_USAGE
    revision: int = 1
    """Moves with every change of the budget or the state, so a reservation made on a key
    as read fails once it changed."""

    @model_validator(mode="before")
    @classmethod
    def _without_retired_flags(cls, data: object) -> object:
        """Keys stored before 28 Oct 2026 carry the retired grants' flags; read away."""
        if isinstance(data, dict) and _RETIRED_KEY_FIELDS & data.keys():
            return {key: value for key, value in data.items() if key not in _RETIRED_KEY_FIELDS}
        return data

    def budget(self) -> Budget:
        return Budget(calls=self.budget_calls, tokens=self.budget_tokens)


class ServerHostRecord(ThreadsModel):
    """One person's server host: a connector of theirs served inside the server (PR-1)."""

    user_id: uuid.UUID
    connector_id: uuid.UUID
    device_key: SealedSecret
    device_public_key: str
    paired_at: datetime
