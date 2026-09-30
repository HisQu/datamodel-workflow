from __future__ import annotations

import plistlib
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from dmw_connect import __main__ as cli
from dmw_connect import lifecycle
from dmw_connect.lifecycle import RunnerBusyError, RunnerLease, StartupPlan


def test_startup_plan_has_fixed_connect_command_and_no_secret(tmp_path: Path) -> None:
    plan = StartupPlan(tmp_path / "DMW Connect" / "dmw-connect.exe", tmp_path / "profile space" / "config.json")
    assert plan.arguments == (str(plan.executable), "--config", str(plan.config), "run")
    value = plistlib.loads(lifecycle.startup_plist(plan))
    assert value["ProgramArguments"] == list(plan.arguments)
    assert value["RunAtLoad"] is True
    assert "KeepAlive" not in value
    assert lifecycle._owned_windows_value(subprocess.list2cmdline(plan.arguments), plan.executable)
    for executable in (Path("relative/dmw-connect.exe"), tmp_path / "powershell.exe"):
        with pytest.raises(ValueError):
            StartupPlan(executable, plan.config)


def test_windows_startup_preserves_foreign_registration_and_is_idempotent(monkeypatch, tmp_path: Path) -> None:
    values = {}

    class Key:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

    def open_key(root, name, *args):
        assert root == "current-user"
        assert name == r"Software\Microsoft\Windows\CurrentVersion\Run"
        return Key()

    def query(key, name):
        if name not in values:
            raise FileNotFoundError
        return values[name], 1

    registry = SimpleNamespace(
        HKEY_CURRENT_USER="current-user", REG_SZ=1, KEY_SET_VALUE=2,
        OpenKey=open_key, CreateKey=open_key, QueryValueEx=query,
        SetValueEx=lambda key, name, reserved, kind, value: values.__setitem__(name, value),
        DeleteValue=lambda key, name: values.pop(name),
    )
    monkeypatch.setitem(sys.modules, "winreg", registry)
    monkeypatch.setattr(lifecycle.sys, "platform", "win32")
    plan = StartupPlan(tmp_path / "dmw-connect.exe", tmp_path / "config.json")
    assert lifecycle.startup_status(plan) == "absent"
    lifecycle.enable_startup(plan)
    assert lifecycle.startup_status(plan) == "enabled"
    lifecycle.enable_startup(plan)
    lifecycle.disable_startup(plan.executable)
    lifecycle.disable_startup(plan.executable)
    assert values == {}
    values["DMWConnect"] = "foreign-app --private-options"
    assert lifecycle.startup_status(plan) == "conflict"
    with pytest.raises(ValueError):
        lifecycle.enable_startup(plan)
    with pytest.raises(ValueError):
        lifecycle.disable_startup(plan.executable)
    assert values == {"DMWConnect": "foreign-app --private-options"}


def test_mac_startup_only_changes_owned_plist_in_isolated_directory(monkeypatch, tmp_path: Path) -> None:
    path = tmp_path / "LaunchAgents" / "dmw.plist"
    monkeypatch.setattr(lifecycle, "_agent_path", lambda: path)
    monkeypatch.setattr(lifecycle.sys, "platform", "darwin")
    plan = StartupPlan(tmp_path / "DMW Connect", tmp_path / "config.json")
    assert lifecycle.startup_status(plan) == "absent"
    lifecycle.enable_startup(plan)
    assert lifecycle.startup_status(plan) == "enabled"
    assert plistlib.loads(path.read_bytes())["ProgramArguments"] == list(plan.arguments)
    lifecycle.disable_startup(plan.executable)
    lifecycle.disable_startup(plan.executable)
    path.write_bytes(plistlib.dumps({"Label": "another-app", "ProgramArguments": ["foreign"]}))
    original = path.read_bytes()
    with pytest.raises(ValueError):
        lifecycle.disable_startup(plan.executable)
    assert path.read_bytes() == original


def test_os_lease_excludes_running_and_update_consumers_and_releases_after_failure(tmp_path: Path) -> None:
    path = tmp_path / "runner.lock"
    with RunnerLease(path):
        with pytest.raises(RunnerBusyError):
            with RunnerLease(path):
                raise AssertionError("A second operation cannot acquire the lease")
    with pytest.raises(RuntimeError):
        with RunnerLease(path):
            raise RuntimeError("simulated run failure")
    with RunnerLease(path):
        pass


def test_startup_disable_needs_no_configuration_or_keyring(monkeypatch, capsys, tmp_path: Path) -> None:
    removed = []

    def unexpected(*args):
        raise AssertionError("Unregistering Connect must not load config or keyring")

    monkeypatch.setattr(cli, "disable_startup", removed.append)
    monkeypatch.setattr(cli, "load_configuration", unexpected)
    monkeypatch.setattr(cli, "require_store", unexpected)
    monkeypatch.setattr(cli, "load", unexpected)
    monkeypatch.setattr(sys, "argv", ["dmw-connect", "--config", str(tmp_path / "absent.json"), "startup", "disable"])
    assert cli.main() == 0
    assert removed == [Path(sys.executable).resolve()]
    captured = capsys.readouterr()
    assert captured.err == ""
    assert str(tmp_path) not in captured.out


@pytest.mark.parametrize("content", [b'<?xml version="1.0"?><plist><dict>', b"invalid plist"])
def test_malformed_mac_registration_is_a_controlled_conflict_and_preserved(
    monkeypatch, tmp_path: Path, content: bytes,
) -> None:
    path = tmp_path / "owned.plist"
    path.write_bytes(content)
    monkeypatch.setattr(lifecycle, "_agent_path", lambda: path)
    monkeypatch.setattr(lifecycle.sys, "platform", "darwin")
    with pytest.raises(ValueError):
        lifecycle.disable_startup(tmp_path / "DMW Connect")
    assert path.read_bytes() == content
