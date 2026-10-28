"""Key-use grants, who pays for a turn, and admission, as pure values (provider-routes.md
PR-4, PR-5).

An account administrator grants a user the use of server keys: some or all routes, an
optional budget in calls and tokens, an optional expiry. A trial grant is the same record
with `kind: trial`: it needs an expiry, counts its budget over its whole life and only
reaches keys marked `trial_allowed`. The one `pool` grant belongs to no user: any user of
the installation may draw from it, within its own budget.

The user who caused a turn pays for it (Johannes, 2026-10-21: "the client sending the
message pays or its from global pool"): with their own grant, else from the pool. The
Thread's host pays for others' turns only where the key's provider allows it
(`host_pays_allowed`, set by an administrator, off by default) and the Thread opts in.
Nothing here reads a database or a clock; the server host passes what it read.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.state_machine import StateMachine, Transition
from dmw.threads.protocol.turns import PayerKind, ProviderContact

if TYPE_CHECKING:
    from datetime import datetime


class GrantKind(StrEnum):
    STANDARD = "standard"
    TRIAL = "trial"
    POOL = "pool"
    """The installation's global pool: no user, no server host; at most one is open."""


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


class Reservation(StrEnum):
    """What reserving a turn's calls on a grant came to."""

    RESERVED = "reserved"
    OVER_BUDGET = "over_budget"
    """The grant, as it is now, does not allow the calls: other turns took them."""
    GRANT_CHANGED = "grant_changed"
    """The grant changed since it was read, or counts a later period than the time asked
    for: read it and the time again, and check its terms again."""


class Refusal(StrEnum):
    """Why a turn on a server key was refused before any provider contact."""

    NO_PAYER = "no_payer"
    """The user who caused the turn has no grant for the key, no pool covers it, and the
    host does not pay for others here."""
    GRANT_INACTIVE = "grant_inactive"
    GRANT_EXPIRED = "grant_expired"
    ROUTE_NOT_GRANTED = "route_not_granted"
    ROUTE_NOT_TRIAL = "route_not_trial"
    KEY_REVOKED = "key_revoked"
    BUDGET_EXHAUSTED = "budget_exhausted"
    GRANT_CHANGED = "grant_changed"
    """The paying grant changed each time it was read to admit the turn; starting the turn
    again reads it anew."""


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
    host_pays_allowed: bool = False
    """The provider's terms allow one user's key use to pay for another's turns."""


TOTAL_PERIOD: Final = "total"


def budget_period(kind: GrantKind, now: datetime) -> str:
    """The period a turn at `now` counts in: the calendar month (UTC) for a standard
    grant, the grant's whole life for a trial."""
    return TOTAL_PERIOD if kind is GrantKind.TRIAL else f"{now.year:04d}-{now.month:02d}"


def admit_turn(grant: GrantTerms, key: KeyTerms, now: datetime) -> Refusal | None:
    """`None` if a turn on `key` may start under `grant` at `now`; otherwise why not.
    The budget is checked by the reservation, in the store, as `reservation_fits` states."""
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


@dataclass(frozen=True, slots=True, kw_only=True)
class TurnParties:
    """Who caused a turn and whose Thread it is."""

    causer: str
    """The user who caused it: the requester, the author of the message it answers, or
    for the runner's own turns the host."""
    host: str
    thread_host_pays: bool
    """The Thread's opt-in to let its host pay for others' turns."""


def payer_candidates[GrantT](  # noqa: PLR0913 - the parties, then each grant by name
    parties: TurnParties,
    key: KeyTerms,
    now: datetime,
    *,
    own: tuple[GrantT, GrantTerms] | None,
    host: tuple[GrantT, GrantTerms] | None,
    pool: tuple[GrantT, GrantTerms] | None,
) -> list[tuple[PayerKind, GrantT]] | Refusal:
    """The grants that may pay for the turn, in order of preference, each admitted for
    the key; the budget decides among them. Without any: the causer's own grant's refusal
    if they have one, else `no_payer`."""
    candidates: list[tuple[PayerKind, GrantT]] = []
    own_refusal: Refusal | None = None
    if own is not None:
        own_refusal = admit_turn(own[1], key, now)
        if own_refusal is None:
            candidates.append((PayerKind.OWN, own[0]))
    host_may_pay = (
        parties.causer != parties.host and parties.thread_host_pays and key.host_pays_allowed
    )
    if host_may_pay and host is not None and admit_turn(host[1], key, now) is None:
        candidates.append((PayerKind.HOST, host[0]))
    if pool is not None and admit_turn(pool[1], key, now) is None:
        candidates.append((PayerKind.POOL, pool[0]))
    if candidates:
        return candidates
    return own_refusal or Refusal.NO_PAYER


def offered_routes(grant: GrantTerms, keys: list[KeyTerms]) -> list[str]:
    """The routes the user's server host reports: active keys the grant covers."""
    return [
        key.route_id
        for key in keys
        if key.state is KeyState.ACTIVE
        and (grant.routes is None or key.route_id in grant.routes)
        and (grant.kind is not GrantKind.TRIAL or key.trial_allowed)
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
