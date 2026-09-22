from pathlib import Path
import os
import sys
from types import SimpleNamespace

import src.datamodel_workflow.env as runtime_env


def test_load_runtime_env_loads_dmw_env_before_haiu_bootstrap(monkeypatch):
    calls: list[tuple[str, object, bool | None]] = []

    def fake_load_dotenv(path: Path, *, override: bool) -> bool:
        calls.append(("dotenv", Path(path).name, override))
        return True

    def fake_bootstrap_haiu_runtime() -> None:
        calls.append(("haiu", None, None))

    monkeypatch.setattr(runtime_env, "load_dotenv", fake_load_dotenv)
    monkeypatch.setattr(
        runtime_env,
        "bootstrap_haiu_runtime",
        fake_bootstrap_haiu_runtime,
    )

    runtime_env.load_runtime_env()

    assert calls == [
        ("dotenv", "env.shared", False),
        ("dotenv", ".env", True),
        ("haiu", None, None),
    ]


def test_bootstrap_haiu_runtime_is_process_idempotent(monkeypatch):
    calls: list[str] = []
    fake_config = SimpleNamespace(bootstrap=lambda: calls.append("bootstrap"))

    monkeypatch.setattr(runtime_env, "_HAIU_RUNTIME_BOOTSTRAPPED", False)
    monkeypatch.setitem(
        sys.modules,
        "haiu.config",
        SimpleNamespace(HAIU_CONFIG=fake_config),
    )

    runtime_env.bootstrap_haiu_runtime()
    runtime_env.bootstrap_haiu_runtime()

    assert calls == ["bootstrap"]


def test_application_runtime_resolves_settings_before_legacy_mutation(monkeypatch):
    variable = "DMW_PROJECT__DATAMODEL_SOURCE__REPOSITORY"
    monkeypatch.setenv(variable, "ProcessRepository")

    def fake_dotenv(path: Path, *, override: bool) -> bool:
        if override:
            monkeypatch.setenv(variable, "LegacyRepository")
        return True

    monkeypatch.setattr(runtime_env, "load_dotenv", fake_dotenv)
    monkeypatch.setattr(runtime_env, "bootstrap_haiu_runtime", lambda: None)

    settings = runtime_env.load_application_runtime()

    assert settings.project.datamodel_source.repository == "ProcessRepository"
    assert os.environ[variable] == "LegacyRepository"
