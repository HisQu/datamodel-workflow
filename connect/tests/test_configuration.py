from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from dmw_connect import __main__ as cli
from dmw_connect.client import ConnectionOptions, DeviceIdentity
from dmw_connect.config import (
    LocalConfiguration, configuration_dict, configuration_from_dict,
    load_configuration, save_configuration,
)
from dmw_connect.lifecycle import RunnerLease


def test_configuration_roundtrip_preserves_choices_without_credentials(tmp_path: Path) -> None:
    profile = tmp_path / "provider"
    profile.mkdir()
    authentication = profile / "opaque-auth"
    authentication.write_bytes(b"provider-owned-state")
    config = LocalConfiguration("https://example.org/", ConnectionOptions(
        maximum_frame_bytes=500_000, codex_home=profile,
        gemini_home=tmp_path / "gemini", gemini_cli_bundle=tmp_path / "gemini.js",
        gemini_node_executable=tmp_path / "node.exe",
    ))
    path = tmp_path / "settings" / "config.json"
    save_configuration(path, config)
    assert load_configuration(path) == config
    content = path.read_text()
    assert "credential" not in content and "ready" not in content and "auth_state" not in content
    assert configuration_dict(config)["server"] == "https://example.org"
    assert authentication.read_bytes() == b"provider-owned-state"
    assert list(path.parent.iterdir()) == [path]


@pytest.mark.parametrize("connection", [
    {"maximum_frame_bytes": 0}, {"maximum_frame_bytes": True},
    {"maximum_frame_bytes": 4096.5}, {"heartbeat_seconds": "10"},
    {"heartbeat_seconds": float("nan")}, {"handshake_timeout": -1},
    {"maximum_reconnect_seconds": True}, {"codex_home": 4},
    {"gemini_home": ""}, {"gemini_home": "selected-but-incomplete"},
    {"credential": "not-config"}, {"ready": True},
])
def test_invalid_connection_configuration_is_rejected(connection: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        configuration_from_dict({"version": 1, "server": "https://example.org", "connection": connection})


@pytest.mark.parametrize("extra", [{"credential": "private"}, {"version": True}, {"version": 2}, {"server": "https://example.org/path"}])
def test_invalid_or_unknown_configuration_fields_are_rejected(extra: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        configuration_from_dict({"version": 1, "server": "https://example.org", "connection": {}, **extra})


def test_configuration_load_is_bounded(tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    path.write_bytes(b" " * 16_385)
    with pytest.raises(ValueError):
        load_configuration(path)


def test_configure_status_and_run_share_configuration(monkeypatch, capsys, tmp_path: Path) -> None:
    path = tmp_path / "config.json"
    profile = tmp_path / "codex"
    recorded = []

    def unexpected(*args):
        raise AssertionError("Configuration/recheck must not pair or access keyring")

    monkeypatch.setattr(cli, "require_store", unexpected)
    monkeypatch.setattr(cli, "load", unexpected)
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--config", str(path), "--server", "https://example.org",
                                     "configure", "--codex-home", str(profile), "--max-frame-bytes", "500000"])
    assert cli.main() == 0
    configured = load_configuration(path)

    async def observe(**kwargs):
        assert kwargs == configured.connection.provider_options()
        return [{"provider": "openai", "capability_state": "unverified"}]

    monkeypatch.setattr(cli, "probe_observations", observe)
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--config", str(path), "status"])
    assert cli.main() == 0
    assert str(profile) not in capsys.readouterr().out

    async def serve(origin, identity, *, options):
        assert origin == configured.server
        assert options == configured.connection
        recorded.append(identity.device_id)

    monkeypatch.setattr(cli, "require_store", lambda: None)
    monkeypatch.setattr(cli, "load", lambda origin: DeviceIdentity("local", "private-keyring-value"))
    monkeypatch.setattr(cli, "serve", serve)
    monkeypatch.setattr(cli, "RunnerLease", lambda: RunnerLease(tmp_path / "run.lock"))
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--config", str(path), "run"])
    assert cli.main() == 0
    assert recorded == ["local"]
    assert "private-keyring-value" not in path.read_text()


@pytest.mark.parametrize("arguments", [
    ["--server", "https://other.example", "status"],
    ["status", "--codex-home", "different"],
    ["run", "--max-frame-bytes", "500000"],
])
def test_config_cannot_silently_mix_direct_overrides(monkeypatch, capsys, tmp_path: Path, arguments) -> None:
    path = tmp_path / "config.json"
    save_configuration(path, LocalConfiguration("https://example.org"))
    original = json.loads(path.read_bytes())
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--config", str(path), *arguments])
    assert cli.main() == 1
    assert capsys.readouterr().out == ""
    assert json.loads(path.read_bytes()) == original


@pytest.mark.parametrize("connection", [{"heartbeat_seconds": False}, {"codex_home": 2}, {"unknown_setting": 1}])
def test_cli_rejects_invalid_configuration_before_probe(monkeypatch, capsys, tmp_path: Path, connection) -> None:
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"version": 1, "server": "https://example.org", "connection": connection}))

    async def unexpected(**kwargs):
        raise AssertionError("Invalid settings must not reach GTA")

    monkeypatch.setattr(cli, "probe_observations", unexpected)
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--config", str(path), "status"])
    assert cli.main() == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err.splitlines()[0] == "Provider status unavailable; retry the recheck."
    assert json.loads(captured.err.splitlines()[1])["guidance"]["reason_code"] == "probe_not_completed"
