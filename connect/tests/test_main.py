from __future__ import annotations
import asyncio
import json
import sys
from pathlib import Path
import pytest
from dmw_connect import __main__ as cli


def test_status_rechecks_without_pairing_or_keyring(monkeypatch, capsys) -> None:
    async def observations(**kwargs):
        return [{"provider": "openai", "capability_state": "unverified"}]
    def unexpected(*args):
        raise AssertionError("Pairing/keyring must not run for observation")
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "status"])
    monkeypatch.setattr(cli, "probe_observations", observations)
    monkeypatch.setattr(cli, "require_store", unexpected)
    monkeypatch.setattr(cli, "load", unexpected)
    assert cli.main() == 0
    assert json.loads(capsys.readouterr().out) == {"reported_providers": [{"provider": "openai", "capability_state": "unverified"}]}


def test_pairing_still_requires_explicit_server(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "pair", "--label", "Device"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2


def test_hung_status_has_bounded_sanitized_failure_and_cleans_task(monkeypatch, capsys) -> None:
    cancelled = False
    async def observations(**kwargs):
        nonlocal cancelled
        try:
            await asyncio.Event().wait()
        finally:
            cancelled = True
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "status", "--probe-timeout-seconds", "0.01"])
    monkeypatch.setattr(cli, "probe_observations", observations)
    assert cli.main() == 1
    assert cancelled
    assert capsys.readouterr().err == "Provider status unavailable; retry the recheck.\n"


def test_status_does_not_print_provider_exception_details(monkeypatch, capsys) -> None:
    async def observations(**kwargs):
        raise OSError("sensitive internal diagnostic")
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "status"])
    monkeypatch.setattr(cli, "probe_observations", observations)
    assert cli.main() == 1
    captured = capsys.readouterr()
    assert captured.err == "Provider status unavailable; retry the recheck.\n"
    assert captured.out == ""


def test_status_passes_explicit_dedicated_profile_without_printing_paths(monkeypatch, capsys, tmp_path) -> None:
    native = tmp_path / "codex.exe"
    async def observations(**kwargs):
        assert kwargs == {"codex_home": tmp_path, "codex_native_executable": native}
        return [{"provider": "openai", "reason_code": "subscription_auth_required"}]
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "status", "--codex-home", str(tmp_path),
                                     "--codex-executable", str(native)])
    monkeypatch.setattr(cli, "probe_observations", observations)
    assert cli.main() == 0
    assert str(tmp_path) not in capsys.readouterr().out


def test_run_uses_same_profile_configuration_as_status(monkeypatch, tmp_path) -> None:
    native = tmp_path / "codex.exe"
    async def serve(origin, identity, *, options):
        assert origin == "https://example.org"
        assert options.codex_home == Path(tmp_path)
        assert options.codex_native_executable == native
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--server", "https://example.org", "run",
                                     "--codex-home", str(tmp_path), "--codex-executable", str(native)])
    monkeypatch.setattr(cli, "require_store", lambda: None)
    monkeypatch.setattr(cli, "load", lambda origin: object())
    monkeypatch.setattr(cli, "serve", serve)
    assert cli.main() == 0
