"""A server key's states and budget, and why a turn on it is refused, as pure values
(provider-routes.md PR-4, PR-5).

Who may use the keys is the project's rule (MA-C4; Johannes, 2026-10-28): members of the
groups it names, as module A answers. The sender pays: a turn counts as its causer's use,
on the key's own budget, in calls and tokens per calendar month (UTC). Nothing here reads a
database or a clock; the server host passes what it read.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition
from dmw.threads.protocol.turns import ProviderContact

if TYPE_CHECKING:
    from datetime import datetime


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


class Reservation(StrEnum):
    """What reserving a turn's calls on a key came to."""

    RESERVED = "reserved"
    OVER_BUDGET = "over_budget"
    """The key, as it is now, does not allow the calls: other turns took them."""
    KEY_CHANGED = "key_changed"
    """The key changed since it was read, or counts a later period than the time asked for:
    read it and the time again."""


class Refusal(StrEnum):
    """Why a turn on a server key was refused before any provider contact."""

    NOT_A_KEY_USER = "not_a_server_key_user"
    """Whoever caused the turn is in none of the groups the project's rule names."""
    KEY_REVOKED = "key_revoked"
    BUDGET_EXHAUSTED = "budget_exhausted"
    KEY_CHANGED = "key_changed"
    """The key changed each time it was read to admit the turn; starting the turn again
    reads it anew."""


@dataclass(frozen=True, slots=True, kw_only=True)
class Budget:
    """A key's limits per calendar month; `None`: no limit of that unit."""

    calls: int | None
    tokens: int | None


@dataclass(frozen=True, slots=True, kw_only=True)
class Usage:
    """A key's counters for one period. `reserved_calls` are held by running turns."""

    period: str
    used_calls: int
    used_tokens: int
    reserved_calls: int


def budget_period(now: datetime) -> str:
    """The calendar month (UTC) a turn at `now` counts in."""
    return f"{now.year:04d}-{now.month:02d}"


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


@dataclass(frozen=True, slots=True, kw_only=True)
class Settlement:
    """What a turn is charged. `unknown_calls` of its `calls` are charged without a report,
    so later usage can lower them (provider-loops PL-01)."""

    calls: int
    tokens: int
    unknown_calls: int


def settled_usage(
    reported: list[tuple[int | None, int | None]],
    *,
    contact: ProviderContact,
    reserved_calls: int,
    unknown_tokens_per_call: int,
) -> Settlement:
    """What a turn is charged: the calls GTA reported, their unknown token counts at the
    estimate. A turn that may have reached the provider but reports no call, because it
    timed out, was cancelled or lost GTA, stays charged at its whole reservation, as
    unknown: GTA may have made every call it reserved (Q-50, unknown usage is never 0)."""
    if contact is ProviderContact.POSSIBLE and not reported:
        return Settlement(
            calls=reserved_calls,
            tokens=reserved_calls * unknown_tokens_per_call,
            unknown_calls=reserved_calls,
        )
    return Settlement(
        calls=len(reported),
        tokens=charged_tokens(reported, unknown_tokens_per_call),
        unknown_calls=0,
    )
