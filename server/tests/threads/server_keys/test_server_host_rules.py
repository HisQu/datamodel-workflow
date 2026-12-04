"""Server keys' pure rules: a key's states and budget, records from before grants retired,
and the key vault (provider-routes.md PR-2, PR-5). Who may use the keys is module A's
`can` (tests/accounts/test_permissions.py). All keys here are fictional."""

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.secret_vault import KeyVault
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.protocol.turns import UsageRecord
from dmw.threads.server_keys.budgets import (
    KEY_STATE_MACHINE,
    Budget,
    KeyEvent,
    KeyState,
    Usage,
    budget_period,
    charged_tokens,
    reservation_fits,
)
from dmw.threads.server_keys.model import (
    NO_USAGE,
    ServerKey,
    device_key_associated_data,
    server_key_associated_data,
)

if TYPE_CHECKING:
    from pathlib import Path

NOW = datetime(2026, 10, 21, 12, 0, tzinfo=UTC)


def test_a_key_moves_only_along_its_machine() -> None:
    revoked = KEY_STATE_MACHINE.apply(KeyState.ACTIVE, KeyEvent.REVOKE)
    with pytest.raises(IllegalStateTransitionError):
        KEY_STATE_MACHINE.apply(revoked, KeyEvent.REVOKE)


def test_a_key_stored_with_a_grants_flags_reads_without_them_and_without_a_budget() -> None:
    """Keys stored before 28 Oct 2026 carry the retired grants' flags (MA-C4)."""
    stored: dict[str, object] = {
        "key_id": "019a2222-0000-7000-8000-000000000001",
        "route_id": "fictional-openai",
        "api": "openai",
        "base_url": None,
        "trial_allowed": True,
        "host_pays_allowed": False,
        "models": [],
        "facts": [],
        "hint": "abcd",
        "key_fingerprint": "sha256:fictional",
        "sealed": None,
        "state": "revoked",
        "added_by": "019a2222-0000-7000-8000-000000000002",
        "added_at": NOW,
        "revoked_at": NOW,
    }

    key = ServerKey.model_validate(stored)

    assert key.budget() == Budget(calls=None, tokens=None)
    assert key.usage == NO_USAGE
    assert "trial_allowed" not in key.model_dump()


def test_a_usage_record_that_named_a_grant_reads_without_a_payer() -> None:
    """Thread logs written before 28 Oct 2026 name a key-use grant as the payer."""
    record: dict[str, object] = {
        "route_kind": "api_key",
        "agent_name": None,
        "agent_version": None,
        "provider": "api.openai.com",
        "model_id": "fictional-model",
        "input_tokens": 3,
        "output_tokens": 4,
        "cached_input_tokens": None,
        "reasoning_tokens": None,
        "cost": None,
        "source": "provider_reported",
        "payer": {
            "kind": "pool",
            "user_id": None,
            "grant_id": "019a2222-0000-7000-8000-000000000003",
        },
    }

    assert UsageRecord.model_validate(record).payer is None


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
    assert budget_period(NOW) == "2026-10"
    assert budget_period(NOW + timedelta(days=11)) == "2026-11"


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
