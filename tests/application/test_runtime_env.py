from pathlib import Path
import os
import sys

import pytest

import datamodel_workflow.runtime.settings.bootstrap as runtime_env


def test_load_runtime_env_preserves_shared_then_private_file_precedence(monkeypatch):
    calls: list[tuple[str, object, bool | None]] = []

    def fake_load_dotenv(path: Path, *, override: bool) -> bool:
        calls.append(("dotenv", Path(path).name, override))
        return True

    monkeypatch.setattr(runtime_env, "load_dotenv", fake_load_dotenv)

    runtime_env.load_runtime_env()

    assert calls == [
        ("dotenv", "env.shared", False),
        ("dotenv", ".env", True),
    ]


def test_application_runtime_starts_without_haiu(monkeypatch):
    monkeypatch.setattr(runtime_env, "load_dotenv", lambda *args, **kwargs: False)
    monkeypatch.setitem(sys.modules, "haiu", None)
    monkeypatch.setitem(sys.modules, "haiu.config", None)

    assert runtime_env.load_application_runtime(environ={}).project.project_id == "rg"


def test_application_runtime_resolves_settings_before_legacy_mutation(monkeypatch):
    variable = "DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY"
    monkeypatch.setenv(variable, "ProcessRepository")

    def fake_dotenv(path: Path, *, override: bool) -> bool:
        if override:
            monkeypatch.setenv(variable, "LegacyRepository")
        return True

    monkeypatch.setattr(runtime_env, "load_dotenv", fake_dotenv)

    settings = runtime_env.load_application_runtime()

    assert settings.project.datamodel_source.repository == "ProcessRepository"
    assert os.environ[variable] == "LegacyRepository"


@pytest.mark.parametrize("component", ["app", "worker"])
def test_actual_composition_captures_initialized_installation_key(component):
    """Invoke real bootstrap; stop at credential capture before any runtime I/O."""
    import subprocess
    from tests.conftest import _SYSTEM_VARIABLES

    code = r"""
import asyncio
import importlib
import os
from pathlib import Path
from unittest.mock import patch
from datamodel_workflow.runtime.settings import bootstrap as env
from datamodel_workflow.runtime.settings.application import capture_application_environment
from datamodel_workflow.runtime import credentials

class Captured(Exception):
    pass

def dotenv(path, *, override):
    if override:
        os.environ["OPENAI_API_KEY"] = "bootstrap-only-fixture"
    return True

original = credentials.installation_credentials

def capture(environ=None):
    values = original(environ)
    assert values["openai"].api_key == "bootstrap-only-fixture"
    assert "OPENAI_API_KEY" not in capture_application_environment()
    raise Captured

with patch.object(env, "load_dotenv", dotenv), patch.object(credentials, "installation_credentials", capture):
    try:
        component = importlib.import_module("datamodel_workflow." + __import__("sys").argv[1])
        if __import__("sys").argv[1] == "worker":
            asyncio.run(component.run_worker(lock_file=Path("unused.lock"), until_idle=True))
    except Captured:
        pass
    else:
        raise AssertionError("actual composition did not capture installation credentials")
"""
    # No user's provider/settings variables or dotenv files enter this child.
    child_env = {
        key.upper(): value
        for key, value in os.environ.items()
        if key.upper() in _SYSTEM_VARIABLES
    }
    child_env["PYTHONPATH"] = str(Path(__file__).resolve().parents[2] / "src")
    result = subprocess.run(
        [sys.executable, "-c", code, component],
        env=child_env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert result.returncode == 0, result.stderr
