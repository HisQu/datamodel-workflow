from __future__ import annotations
import asyncio
import json
import sys
from pathlib import Path
import pytest
from datetime import UTC, datetime, timedelta
from dmw_connect.client import DeviceIdentity, PendingPairing, RevokedError
from dmw_connect import __main__ as cli
from dmw_connect.lifecycle import RunnerLease


@pytest.fixture(autouse=True)
def isolated_runner_lease(monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "RunnerLease", lambda: RunnerLease(tmp_path / "runner.lock"))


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
    output = json.loads(capsys.readouterr().out)
    assert output["reported_providers"] == [{"provider": "openai", "capability_state": "unverified"}]
    assert output["guidance"][0]["actions"] == ["manual_install", "recheck"]


def test_pairing_still_requires_explicit_server(monkeypatch) -> None:
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "pair", "--label", "Device"])
    with pytest.raises(SystemExit) as error:
        cli.main()
    assert error.value.code == 2


@pytest.mark.parametrize("confirmed", [True, False])
def test_pairing_reports_pending_and_saves_only_after_owner_confirmation(monkeypatch, capsys, confirmed):
    pending = PendingPairing("d" * 32, "private-credential" * 3, "p" * 32,
                             datetime.now(UTC) + timedelta(minutes=5))
    saved = []

    async def exchange(*args):
        return pending

    async def wait(*args):
        assert saved == []
        if not confirmed:
            raise RevokedError("private diagnostic")
        return DeviceIdentity(pending.device_id, pending.credential)

    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--server", "https://example.org", "pair", "--label", "Device"])
    monkeypatch.setattr(cli, "require_store", lambda: None)
    monkeypatch.setattr(cli.getpass, "getpass", lambda prompt: "code")
    monkeypatch.setattr(cli, "exchange_code", exchange)
    monkeypatch.setattr(cli, "await_confirmation", wait)
    monkeypatch.setattr(cli, "save", lambda origin, identity: saved.append(identity))
    assert cli.main() == (0 if confirmed else 1)
    output = capsys.readouterr()
    assert "pending owner confirmation" in output.out
    assert ("Paired." in output.out) is confirmed
    assert len(saved) == int(confirmed)
    assert pending.credential not in output.out + output.err
    assert "private diagnostic" not in output.out + output.err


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
    assert json.loads(capsys.readouterr().err.splitlines()[1])["guidance"]["state"] == "failed"


def test_status_does_not_print_provider_exception_details(monkeypatch, capsys) -> None:
    async def observations(**kwargs):
        raise OSError("sensitive internal diagnostic")
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "status"])
    monkeypatch.setattr(cli, "probe_observations", observations)
    assert cli.main() == 1
    captured = capsys.readouterr()
    assert "sensitive internal diagnostic" not in captured.err
    assert json.loads(captured.err.splitlines()[1])["guidance"]["state"] == "failed"
    assert captured.out == ""


def test_status_passes_explicit_dedicated_profile_without_printing_paths(monkeypatch, capsys, tmp_path) -> None:
    native = tmp_path / "codex.exe"
    async def observations(**kwargs):
        assert kwargs == {"codex_home": tmp_path, "codex_native_executable": native,
                          "gemini_home": None, "gemini_cli_bundle": None, "gemini_node_executable": None}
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


@pytest.mark.parametrize("command", ["status", "run"])
def test_cli_passes_same_gemini_configuration_without_printing_paths(
    monkeypatch, capsys, tmp_path, command,
) -> None:
    home = tmp_path / "gemini"
    bundle, node = tmp_path / "bundle" / "gemini.js", tmp_path / "node.exe"
    expected = {"gemini_home": home, "gemini_cli_bundle": bundle, "gemini_node_executable": node}
    arguments = [command, "--gemini-home", str(home), "--gemini-bundle", str(bundle), "--gemini-node", str(node)]

    async def observations(**kwargs):
        assert kwargs == {"codex_home": None, "codex_native_executable": None, **expected}
        return [{"provider": "google", "reason_code": "subscription_auth_required"}]

    async def serve(origin, identity, *, options):
        assert origin == "https://example.org"
        assert options.gemini_home == home
        assert options.gemini_cli_bundle == bundle
        assert options.gemini_node_executable == node

    if command == "run":
        arguments = ["--server", "https://example.org", *arguments]
    monkeypatch.setattr(sys, "argv", ["dmw-connect", *arguments])
    monkeypatch.setattr(cli, "probe_observations", observations)
    monkeypatch.setattr(cli, "serve", serve)
    monkeypatch.setattr(cli, "require_store", lambda: None)
    monkeypatch.setattr(cli, "load", lambda origin: object())
    assert cli.main() == 0
    assert str(tmp_path) not in capsys.readouterr().out


def test_partial_gemini_cli_configuration_cannot_probe(monkeypatch, capsys, tmp_path) -> None:
    from dmw_connect.providers import probe_observations

    monkeypatch.setattr(sys, "argv", ["dmw-connect", "status", "--gemini-home", str(tmp_path)])
    monkeypatch.setattr(cli, "probe_observations", probe_observations)
    assert cli.main() == 1
    assert json.loads(capsys.readouterr().err.splitlines()[1])["guidance"]["state"] == "failed"
