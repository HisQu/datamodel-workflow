from __future__ import annotations

import os
from pathlib import Path

import src.datamodel_workflow.runtime_bootstrap as bootstrap_module


def _clear_haiu_env(monkeypatch) -> None:
    for key in tuple(os.environ):
        if key.startswith(("HAIU_", "HAIURAG_", "LIGHTRAG_")):
            monkeypatch.delenv(key, raising=False)


def test_load_project_env_loads_dotenv_and_bootstraps_haiu(
    monkeypatch,
    tmp_path: Path,
) -> None:
    calls: list[tuple[Path, bool]] = []
    bootstrap_calls: list[None] = []

    def fake_load_dotenv(path: Path, override: bool = False) -> bool:
        calls.append((Path(path), override))
        return True

    def fake_bootstrap_haiu_env() -> None:
        bootstrap_calls.append(None)

    env_file = tmp_path / ".env"
    monkeypatch.setattr(bootstrap_module, "_ENV_FILE", env_file)
    monkeypatch.setattr(bootstrap_module, "load_dotenv", fake_load_dotenv)
    monkeypatch.setattr(
        bootstrap_module,
        "bootstrap_haiu_env",
        fake_bootstrap_haiu_env,
    )

    bootstrap_module.load_project_env()

    assert calls == [(env_file, False)]
    assert bootstrap_calls == [None]


def test_load_project_env_can_skip_haiu_bootstrap(
    monkeypatch,
    tmp_path: Path,
) -> None:
    calls: list[Path] = []
    env_file = tmp_path / ".env"
    monkeypatch.setattr(bootstrap_module, "_ENV_FILE", env_file)
    monkeypatch.setattr(
        bootstrap_module,
        "load_dotenv",
        lambda path, override=False: calls.append(Path(path)),
    )
    monkeypatch.setattr(
        bootstrap_module,
        "bootstrap_haiu_env",
        lambda: (_ for _ in ()).throw(
            AssertionError("Haiu bootstrap should be optional")
        ),
    )

    bootstrap_module.load_project_env(bootstrap_haiu=False)

    assert calls == [env_file]


def test_load_project_env_bootstraps_real_haiu_single_storage(
    monkeypatch,
    tmp_path: Path,
) -> None:
    _clear_haiu_env(monkeypatch)
    env_file = tmp_path / ".env"
    env_file.write_text("# test env\n", encoding="utf-8")
    storage_root = tmp_path / "haiu-storage"
    storage_root.mkdir()
    (storage_root / ".env.local").touch()

    monkeypatch.setattr(bootstrap_module, "_ENV_FILE", env_file)
    monkeypatch.setenv("HAIU_STORAGE", str(storage_root))

    bootstrap_module.load_project_env()

    assert os.environ["HAIU_STORAGE"] == str(storage_root.resolve())
