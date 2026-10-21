"""Key-use grants and their admission, as pure values (provider-routes.md PR-4, PR-5).

An account administrator grants a user the use of server keys: some or all routes, an
optional budget in calls and tokens, an optional expiry. A trial grant is the same record
with `kind: trial`: it needs an expiry, counts its budget over its whole life and only
reaches keys marked `trial_allowed`. `admit_turn` and the budget arithmetic read no
database and no clock; the server host passes what it read and the turn's time.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition

if TYPE_CHECKING:
    from datetime import datetime


class GrantKind(StrEnum):
    STANDARD = "standard"
    TRIAL = "trial"


class GrantState(StrEnum):
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"
    """Final: the user's server host is revoked with it."""


class GrantEvent(StrEnum):
    SUSPEND = "suspend"
    RESUME = "resume"
    REVOKE = "revoke"


GRANT_STATE_MACHINE: Final = StateMachine(
    name="key-use grant",
    transitions=[
        Transition(GrantState.ACTIVE, GrantEvent.SUSPEND, GrantState.SUSPENDED),
        Transition(GrantState.SUSPENDED, GrantEvent.RESUME, GrantState.ACTIVE),
        Transition(GrantState.ACTIVE, GrantEvent.REVOKE, GrantState.REVOKED),
        Transition(GrantState.SUSPENDED, GrantEvent.REVOKE, GrantState.REVOKED),
    ],
)


class KeyState(StrEnum):
    ACTIVE = "active"
    REVOKED = "revoked"
    """Final: the ciphertext is deleted."""


class KeyEvent(StrEnum):
    REVOKE = "revoke"


KEY_STATE_MACHINE: Final = StateMachine(
    name="server key",
    transitions=[Transition(KeyState.ACTIVE, KeyEvent.REVOKE, KeyState.REVOKED)],
)


class Refusal(StrEnum):
    """Why a turn on a server key was refused before any provider contact."""

    GRANT_INACTIVE = "grant_inactive"
    GRANT_EXPIRED = "grant_expired"
    ROUTE_NOT_GRANTED = "route_not_granted"
    ROUTE_NOT_TRIAL = "route_not_trial"
    KEY_REVOKED = "key_revoked"
    BUDGET_EXHAUSTED = "budget_exhausted"


@dataclass(frozen=True, slots=True, kw_only=True)
class Budget:
    """Limits per period; `None`: no limit of that unit."""

    calls: int | None
    tokens: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Usage:
    """A grant's counters for one period. `reserved_calls` are held by running turns."""

    period: str
    used_calls: int
    used_tokens: int
    reserved_calls: int


@dataclass(frozen=True, slots=True, kw_only=True)
class GrantTerms:
    """What admission needs of a grant."""

    kind: GrantKind
    state: GrantState
    routes: frozenset[str] | None
    """`None`: every route."""
    expires_at: datetime | None


@dataclass(frozen=True, slots=True, kw_only=True)
class KeyTerms:
    """What admission needs of a server key."""

    route_id: str
    state: KeyState
    trial_allowed: bool


TOTAL_PERIOD: Final = "total"


def budget_period(kind: GrantKind, now: datetime) -> str:
    """The period a turn at `now` counts in: the calendar month (UTC) for a standard
    grant, the grant's whole life for a trial."""
    return TOTAL_PERIOD if kind is GrantKind.TRIAL else f"{now.year:04d}-{now.month:02d}"


def admit_turn(grant: GrantTerms, key: KeyTerms, now: datetime) -> Refusal | None:
    """`None` if a turn on `key` may start under `grant` at `now`; otherwise why not.
    The budget is checked by the reservation (`reservation_fits`)."""
    if grant.state is not GrantState.ACTIVE:
        return Refusal.GRANT_INACTIVE
    if grant.expires_at is not None and now >= grant.expires_at:
        return Refusal.GRANT_EXPIRED
    if key.state is not KeyState.ACTIVE:
        return Refusal.KEY_REVOKED
    if grant.routes is not None and key.route_id not in grant.routes:
        return Refusal.ROUTE_NOT_GRANTED
    if grant.kind is GrantKind.TRIAL and not key.trial_allowed:
        return Refusal.ROUTE_NOT_TRIAL
    return None


def offered_routes(grant: GrantTerms, keys: list[KeyTerms]) -> list[str]:
    """The routes the user's server host reports: active keys the grant covers."""
    return [
        key.route_id
        for key in keys
        if key.state is KeyState.ACTIVE
        and (grant.routes is None or key.route_id in grant.routes)
        and (grant.kind is GrantKind.STANDARD or key.trial_allowed)
    ]


def reservation_fits(budget: Budget, usage: Usage, calls: int) -> bool:
    """Whether a turn that may make `calls` provider calls fits the budget: every call
    reserved stays within the calls limit, and the tokens limit is not yet reached."""
    if budget.calls is not None and usage.used_calls + usage.reserved_calls + calls > budget.calls:
        return False
    return budget.tokens is None or usage.used_tokens < budget.tokens


def charged_tokens(
    reported: list[tuple[int | None, int | None]], unknown_tokens_per_call: int
) -> int:
    """The tokens a turn is charged: input plus output of each call as reported, and
    `unknown_tokens_per_call` for a call whose counts are unknown, never 0."""
    total = 0
    for input_tokens, output_tokens in reported:
        if input_tokens is None or output_tokens is None:
            total += unknown_tokens_per_call
        else:
            total += input_tokens + output_tokens
    return total
