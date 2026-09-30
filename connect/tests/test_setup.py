from __future__ import annotations

import json
import sys

import pytest

from dmw_connect import __main__ as cli
from dmw_connect import setup
from dmw_connect.client import ConnectionOptions
from dmw_connect.lifecycle import RunnerBusyError, RunnerLease


@pytest.fixture(autouse=True)
def isolated_lease(monkeypatch, tmp_path):
    monkeypatch.setattr(setup, "RunnerLease", lambda: RunnerLease(tmp_path / "runner.lock"))


def test_sign_in_uses_exact_provider_plan_and_visible_stdio(monkeypatch, tmp_path):
    upstream = pytest.importorskip("gta.completion.local.setup")
    argv = (str(tmp_path / "codex.exe"), "-c", 'forced_login_method="chatgpt"', "login")

    async def plan(provider, **profiles):
        assert provider == "openai"
        assert profiles["codex_profile"].state_home == tmp_path
        return upstream.LocalSignInPlan(provider, argv, (("CODEX_HOME", str(tmp_path)),), "0.159.2", "https://example.invalid/auth")

    def run(command, **kwargs):
        assert command == argv
        assert kwargs == {"env": {"SYSTEMROOT": "synthetic", "CODEX_HOME": str(tmp_path)}}
        class Process:
            def wait(self):
                return 7
        return Process()

    monkeypatch.setattr(upstream, "plan_local_sign_in", plan)
    monkeypatch.setattr(setup.os, "environ", {"SYSTEMROOT": "synthetic"})
    monkeypatch.setattr(setup.subprocess, "Popen", run)
    result = setup.sign_in("openai", ConnectionOptions(codex_home=tmp_path))
    assert result.state == "auth_process_exited"
    assert result.exit_code == 7
    assert result.reason_code is None


def test_cli_manual_sign_in_displays_exact_profile_without_launch_or_keyring(monkeypatch, capsys, tmp_path):
    upstream = pytest.importorskip("gta.completion.local.setup")

    async def plan(provider, **profiles):
        assert profiles["gemini_profile"].state_home == tmp_path
        return upstream.LocalSignInManual(provider, tmp_path, "0.62.0", ("Set GEMINI_CLI_HOME to this state_home.",), "https://example.invalid/auth")

    def forbidden(*args, **kwargs):
        raise AssertionError("Manual guidance must not launch, pair or recheck")

    monkeypatch.setattr(upstream, "plan_local_sign_in", plan)
    monkeypatch.setattr(setup.subprocess, "Popen", forbidden)
    monkeypatch.setattr(cli, "require_store", forbidden)
    monkeypatch.setattr(cli, "probe_observations", forbidden)
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "sign-in", "google", "--gemini-home", str(tmp_path),
                                     "--gemini-bundle", str(tmp_path / "gemini.js"), "--gemini-node", str(tmp_path / "node.exe")])
    assert cli.main() == 0
    output = json.loads(capsys.readouterr().out)
    assert output["state"] == "manual"
    assert output["state_home"] == str(tmp_path)
    assert output["exit_code"] is None


def test_blocked_sign_in_preserves_provider_reason_without_launch(monkeypatch):
    upstream = pytest.importorskip("gta.completion.local.setup")

    async def plan(provider, **profiles):
        return upstream.LocalSignInBlocked(provider, "credential_environment_conflict")

    def forbidden(*args, **kwargs):
        raise AssertionError("Blocked auth must not launch")

    monkeypatch.setattr(upstream, "plan_local_sign_in", plan)
    monkeypatch.setattr(setup.subprocess, "Popen", forbidden)
    result = setup.sign_in("openai", ConnectionOptions())
    assert result.state == "blocked"
    assert result.reason_code == "credential_environment_conflict"


def test_sign_in_without_optional_gta_is_blocked(monkeypatch):
    monkeypatch.setitem(sys.modules, "gta.completion.local.setup", None)
    result = setup.sign_in("openai", ConnectionOptions())
    assert result.state == "blocked"
    assert result.reason_code == "local_setup_unavailable"


def test_sign_in_owns_lease_before_planning_and_through_native_exit(monkeypatch, tmp_path):
    upstream = pytest.importorskip("gta.completion.local.setup")
    lease = tmp_path / "runner.lock"

    async def plan(provider, **profiles):
        with pytest.raises(RunnerBusyError):
            with RunnerLease(lease):
                raise AssertionError("Sign-in must exclude active runner during planning")
        return upstream.LocalSignInPlan(provider, ("fixed-owner-executable", "auth", "login"), (), "1", "https://example.invalid")

    class Process:
        def wait(self):
            with pytest.raises(RunnerBusyError):
                with RunnerLease(lease):
                    raise AssertionError("Native auth must retain runner exclusion")
            return 0

    monkeypatch.setattr(upstream, "plan_local_sign_in", plan)
    monkeypatch.setattr(setup.subprocess, "Popen", lambda *args, **kwargs: Process())
    assert setup.sign_in("anthropic", ConnectionOptions()).exit_code == 0
    with RunnerLease(lease), pytest.raises(RunnerBusyError):
        setup.sign_in("anthropic", ConnectionOptions())
