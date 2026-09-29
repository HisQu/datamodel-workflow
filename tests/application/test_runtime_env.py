from pathlib import Path
import os
import sys

import src.datamodel_workflow.env as runtime_env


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
