"""Native package contract controls without installing a package."""

import importlib.util
import hashlib
import shutil
import subprocess
from pathlib import Path
import sys
import tomllib
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("connect_native_build", ROOT / "packaging/build.py")
assert SPEC is not None and SPEC.loader is not None
BUILD = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(BUILD)


def test_release_gate_runs_before_build_or_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(sys, "argv", ["build.py", "--release"])
    monkeypatch.setattr(BUILD, "native_target", lambda value: calls.append(value))
    monkeypatch.setattr(BUILD.subprocess, "run", lambda *args, **kwargs: calls.append(args))
    with pytest.raises(SystemExit) as error:
        BUILD.main()
    assert error.value.code == 2
    assert calls == []


def test_native_targets_and_closed_wheel_install(tmp_path: Path) -> None:
    assert BUILD.native_target("Windows") == ("windows", "msi")
    assert BUILD.native_target("Darwin") == ("macOS", "pkg")
    with pytest.raises(ValueError):
        BUILD.native_target("Linux")
    override = BUILD.wheel_override([tmp_path / "example-1.0-py3-none-any.whl"])
    assert tomllib.loads(override)["requires"] == [str((tmp_path / "example-1.0-py3-none-any.whl").resolve())]
    with pytest.raises(ValueError):
        BUILD.wheel_override([])


def test_native_metadata_is_development_only_per_user_console() -> None:
    config = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    briefcase = config["tool"]["briefcase"]
    app = briefcase["app"]["dmw-connect"]
    assert briefcase["license"] == "LicenseRef-Unspecified"
    assert app["console_app"] is True
    assert app["requires"] == []
    assert app["requirement_installer_args"] == ["--no-index", "--no-deps"]
    assert app["windows"]["system_installer"] is False
    assert app["windows"]["install_launcher"] is False
    assert app["macOS"]["universal_build"] is False
    hook = (ROOT / app["windows"]["pre_uninstall_script"]).read_text()
    assert '"%~dp0..\\dmw-connect.exe" startup disable' in hook
    assert "%CD%" not in hook


def test_registry_wheel_requires_existing_lock_integrity(tmp_path: Path) -> None:
    wheel = tmp_path / "example.name-1.0-py3-none-any.whl"
    wheel.write_bytes(b"locked artifact")
    lock = {"package": [{"name": "example-name", "version": "1.0", "source": {"registry": "https://pypi.org/simple"}, "wheels": [{"hash": "sha256:" + hashlib.sha256(wheel.read_bytes()).hexdigest()}]}]}
    BUILD.verify_registry_wheels([wheel], lock)
    wheel.write_bytes(b"altered artifact")
    with pytest.raises(ValueError):
        BUILD.verify_registry_wheels([wheel], lock)


def test_release_policy_wheel_inclusion_uses_synthetic_staging(tmp_path: Path) -> None:
    pytest.importorskip("setuptools.build_meta", reason="Run with the frozen packaging group for wheel proof")
    shutil.copy(ROOT / "pyproject.toml", tmp_path / "pyproject.toml")
    shutil.copytree(ROOT / "src/dmw_connect", tmp_path / "src/dmw_connect")
    policy = tmp_path / "src/dmw_connect/release-policy.json"
    policy.write_text('{"synthetic_test":true}', encoding="utf-8")
    subprocess.run(
        [sys.executable, "-c", "from setuptools.build_meta import build_wheel; build_wheel('dist')"],
        cwd=tmp_path, check=True, capture_output=True, timeout=60,
    )
    with zipfile.ZipFile(next((tmp_path / "dist").glob("*.whl"))) as wheel:
        assert wheel.read("dmw_connect/release-policy.json") == b'{"synthetic_test":true}'
    assert not (ROOT / "src/dmw_connect/release-policy.json").exists()
