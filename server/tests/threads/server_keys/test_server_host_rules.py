"""Server keys' pure rules: admission, who pays, budgets and the key vault
(provider-routes.md PR-2, PR-4, PR-5). All keys here are fictional."""

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.secret_vault import KeyVault
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.protocol.turns import PayerKind
from dmw.threads.server_keys.grants import (
    GRANT_STATE_MACHINE,
    TOTAL_PERIOD,
    Budget,
    GrantEvent,
    GrantKind,
    GrantState,
    GrantTerms,
    KeyState,
    KeyTerms,
    Refusal,
    TurnParties,
    Usage,
    admit_turn,
    budget_period,
    charged_tokens,
    offered_routes,
    payer_candidates,
    reservation_fits,
)
from dmw.threads.server_keys.records import (
    device_key_associated_data,
    server_key_associated_data,
)

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)
OPEN_KEY = KeyTerms(route_id="fictional-open", state=KeyState.ACTIVE, trial_allowed=True)
GROUP_KEY = KeyTerms(route_id="fictional-group", state=KeyState.ACTIVE, trial_allowed=False)


def _grant(
    *,
    kind: GrantKind = GrantKind.STANDARD,
    state: GrantState = GrantState.ACTIVE,
    routes: frozenset[str] | None = None,
    expires_at: datetime | None = None,
) -> GrantTerms:
    return GrantTerms(kind=kind, state=state, routes=routes, expires_at=expires_at)


@pytest.mark.parametrize(
    ("grant", "key", "refusal"),
    [
        (_grant(), OPEN_KEY, None),
        (_grant(state=GrantState.SUSPENDED), OPEN_KEY, Refusal.GRANT_INACTIVE),
        (_grant(state=GrantState.REVOKED), OPEN_KEY, Refusal.GRANT_INACTIVE),
        (_grant(expires_at=NOW), OPEN_KEY, Refusal.GRANT_EXPIRED),
        (_grant(expires_at=NOW + timedelta(seconds=1)), OPEN_KEY, None),
        (
            _grant(),
            KeyTerms(route_id="fictional-open", state=KeyState.REVOKED, trial_allowed=True),
            Refusal.KEY_REVOKED,
        ),
        (_grant(routes=frozenset({"fictional-group"})), OPEN_KEY, Refusal.ROUTE_NOT_GRANTED),
        (_grant(routes=frozenset({"fictional-group"})), GROUP_KEY, None),
        (
            _grant(kind=GrantKind.TRIAL, expires_at=NOW + timedelta(days=1)),
            GROUP_KEY,
            Refusal.ROUTE_NOT_TRIAL,
        ),
        (_grant(kind=GrantKind.TRIAL, expires_at=NOW + timedelta(days=1)), OPEN_KEY, None),
    ],
)
def test_admission_names_each_refusal(
    grant: GrantTerms, key: KeyTerms, refusal: Refusal | None
) -> None:
    assert admit_turn(grant, key, NOW) is refusal


SHARED_KEY = KeyTerms(
    route_id="fictional-shared",
    state=KeyState.ACTIVE,
    trial_allowed=False,
    host_pays_allowed=True,
)
GUEST = TurnParties(causer="guest", host="host", thread_host_pays=False)
GUEST_HOST_PAYS = TurnParties(causer="guest", host="host", thread_host_pays=True)


@pytest.mark.parametrize(
    ("parties", "key", "own", "host", "pool", "expected"),
    [
        # The sender pays with their own grant.
        (GUEST, OPEN_KEY, _grant(), _grant(), _grant(kind=GrantKind.POOL), ["own", "pool"]),
        # A participant without a grant cannot spend the host's grant by default...
        (GUEST, SHARED_KEY, None, _grant(), None, Refusal.NO_PAYER),
        # ...nor where the Thread opts in but the key's provider does not allow it...
        (GUEST_HOST_PAYS, OPEN_KEY, None, _grant(), None, Refusal.NO_PAYER),
        # ...only where both allow it.
        (GUEST_HOST_PAYS, SHARED_KEY, None, _grant(), None, ["host"]),
        # The pool pays for anyone without a grant of their own.
        (GUEST, OPEN_KEY, None, _grant(), _grant(kind=GrantKind.POOL), ["pool"]),
        # The host's own turns are their own.
        (
            TurnParties(causer="host", host="host", thread_host_pays=True),
            SHARED_KEY,
            _grant(),
            _grant(),
            None,
            ["own"],
        ),
        # A suspended own grant says why, when nothing else pays.
        (GUEST, OPEN_KEY, _grant(state=GrantState.SUSPENDED), None, None, Refusal.GRANT_INACTIVE),
        (
            GUEST,
            OPEN_KEY,
            _grant(state=GrantState.SUSPENDED),
            None,
            _grant(kind=GrantKind.POOL),
            ["pool"],
        ),
    ],
)
def test_the_sender_or_the_pool_pays_and_the_host_only_where_allowed(  # noqa: PLR0917 - a table
    parties: TurnParties,
    key: KeyTerms,
    own: GrantTerms | None,
    host: GrantTerms | None,
    pool: GrantTerms | None,
    expected: list[str] | Refusal,
) -> None:
    found = payer_candidates(
        parties,
        key,
        NOW,
        own=("own", own) if own is not None else None,
        host=("host", host) if host is not None else None,
        pool=("pool", pool) if pool is not None else None,
    )
    if isinstance(expected, Refusal):
        assert found is expected
        return
    assert not isinstance(found, Refusal)
    assert [grant for _, grant in found] == expected
    assert [kind for kind, _ in found] == [PayerKind(name) for name in expected]


def test_a_host_reports_only_the_keys_its_grant_covers() -> None:
    keys = [OPEN_KEY, GROUP_KEY]
    assert offered_routes(_grant(), keys) == ["fictional-open", "fictional-group"]
    assert offered_routes(_grant(kind=GrantKind.TRIAL), keys) == ["fictional-open"]
    assert offered_routes(_grant(routes=frozenset({"fictional-group"})), keys) == [
        "fictional-group"
    ]


def test_grants_move_only_along_their_machine() -> None:
    suspended = GRANT_STATE_MACHINE.apply(GrantState.ACTIVE, GrantEvent.SUSPEND)
    assert GRANT_STATE_MACHINE.apply(suspended, GrantEvent.RESUME) is GrantState.ACTIVE
    revoked = GRANT_STATE_MACHINE.apply(suspended, GrantEvent.REVOKE)
    with pytest.raises(IllegalStateTransitionError):
        GRANT_STATE_MACHINE.apply(revoked, GrantEvent.RESUME)


def test_the_last_calls_of_a_budget_go_to_one_turn_only() -> None:
    budget = Budget(calls=10, tokens=None)
    usage = Usage(period="2026-10", used_calls=2, used_tokens=0, reserved_calls=4)
    assert reservation_fits(budget, usage, 4)
    assert not reservation_fits(budget, usage, 5)
    assert not reservation_fits(
        Budget(calls=None, tokens=100),
        Usage(period="2026-10", used_calls=0, used_tokens=100, reserved_calls=0),
        1,
    )
    assert reservation_fits(Budget(calls=None, tokens=None), usage, 1000)


def test_unknown_usage_is_charged_never_zero_and_periods_roll_over() -> None:
    assert charged_tokens([(10, 5), (None, 3), (7, None)], 4000) == 15 + 4000 + 4000
    assert budget_period(GrantKind.STANDARD, NOW) == "2026-10"
    assert budget_period(GrantKind.STANDARD, NOW + timedelta(days=11)) == "2026-11"
    assert budget_period(GrantKind.TRIAL, NOW) == TOTAL_PERIOD


def _kek_file(tmp_path: Path, name: str) -> Path:
    path = tmp_path / name
    path.write_text(base64.b64encode(os.urandom(32)).decode(), encoding="utf-8")
    return path


def test_the_vault_binds_each_secret_to_its_record(tmp_path: Path) -> None:
    vault = KeyVault.from_files(_kek_file(tmp_path, "kek"))
    secret = "sk-fictional-0000-key"  # noqa: S105 - fictional
    sealed = vault.seal(secret, server_key_associated_data("key-a"))
    assert secret.encode() not in sealed.ciphertext
    assert vault.open(sealed, server_key_associated_data("key-a")) == secret
    with pytest.raises(DmwError) as moved:
        vault.open(sealed, server_key_associated_data("key-b"))
    assert moved.value.code is ErrorCode.INTERNAL_ERROR
    with pytest.raises(DmwError):
        vault.open(sealed, device_key_associated_data("key-a"))
    assert "sk-fictional" not in repr(vault)


def test_a_previous_kek_still_opens_what_it_sealed(tmp_path: Path) -> None:
    old, new = _kek_file(tmp_path, "old"), _kek_file(tmp_path, "new")
    sealed = KeyVault.from_files(old).seal("fictional", server_key_associated_data("k"))
    rotated = KeyVault.from_files(new, [old])
    assert rotated.open(sealed, server_key_associated_data("k")) == "fictional"
    assert rotated.seal("fictional", "x").kek_id == rotated.active_kek_id != sealed.kek_id
    with pytest.raises(DmwError) as missing:
        KeyVault.from_files(new).open(sealed, server_key_associated_data("k"))
    assert missing.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE


def test_an_unreadable_kek_file_is_unavailable(tmp_path: Path) -> None:
    short = tmp_path / "short"
    short.write_text(base64.b64encode(b"too short").decode(), encoding="utf-8")
    for path in (short, tmp_path / "missing"):
        with pytest.raises(DmwError) as unavailable:
            KeyVault.from_files(path)
        assert unavailable.value.code is ErrorCode.DEPENDENCY_UNAVAILABLE
