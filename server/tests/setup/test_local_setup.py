"""`just configure-local` writes connector settings with every agent and API route in
scope (ADR-0019, "Acceptance and provider scope"), none commented out, and no secret in
them (connector.md CN-3, CN-9). The script is standard library only; it is loaded from the
repository's `scripts/` folder."""

from __future__ import annotations

import importlib.util
import re
import sys
import tomllib
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

    import pytest

SCRIPT: Final = Path(__file__).resolve().parents[3] / "scripts" / "local_setup.py"
ORIGIN: Final = "http://127.0.0.1:5173"


def _local_setup() -> ModuleType:
    spec = importlib.util.spec_from_file_location("local_setup", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("local_setup", module)
    spec.loader.exec_module(module)
    return module


def test_the_connector_settings_name_every_provider_in_scope() -> None:
    text: str = _local_setup().connector_configuration(ORIGIN)
    settings = tomllib.loads(text)

    assert settings["servers"] == [{"origin": ORIGIN}]
    assert set(settings["agents"]) == {"claude-code", "codex", "gemini-cli"}
    assert set(settings["api_routes"]) == {"openai", "anthropic", "gemini", "kisski"}
    assert {route["api"] for route in settings["api_routes"].values()} == {
        "openai",
        "anthropic",
        "gemini",
        "openai_compatible",
    }
    assert settings["gta"]["requirement"].startswith(
        "gta[anthropic,kisski] @ git+ssh://git@github.com/HisQu/GTA.git@"
    )
    assert {route["key"] for route in settings["api_routes"].values()} == {
        "openai",
        "anthropic",
        "gemini",
        "kisski",
    }
    for agent in settings["agents"].values():
        assert agent["install_hint"]
        assert agent["login_hint"]
    for route in settings["api_routes"].values():
        assert route["key_hint"] == f"just connector-key {route['key']}"


def test_the_mvp2_workspace_and_converter_wheels_need_no_manual_edit() -> None:
    """MVP 2's converter tool reads the reports from a workspace through a profile that
    opts in (Q-81), and installs the converter from a wheel folder: both are this
    checkout's folders, which `just mvp2-prepare` fills."""
    local_setup = _local_setup()
    settings = tomllib.loads(local_setup.connector_configuration(ORIGIN))

    profile = settings["permission_profiles"]["annual-reports"]
    workspace = settings["workspaces"][profile["workspace"]]
    assert Path(workspace["path"]) == local_setup.WORKSPACE_DIRECTORY
    assert profile["item_tools_workspace"] == "read"
    assert {profile[access] for access in ("read", "write", "execute", "fetch")} == {"deny"}
    assert [Path(folder) for folder in settings["tool_runtimes"]["python"]["find_links"]] == [
        local_setup.WHEELS_DIRECTORY
    ]


def test_no_provider_is_commented_out_and_no_key_is_written() -> None:
    text: str = _local_setup().connector_configuration(ORIGIN)

    commented_tables = [line for line in text.splitlines() if re.match(r"^\s*#\s*\[", line)]
    assert commented_tables == []
    assert "{origin}" not in text
    assert re.search(r"\{[a-z_]+\}", text) is None, "every placeholder is filled"
    assert re.search(r"\b(sk-|AIza|ghp_)", text) is None
    assert "key = " in text, "keys are named, by the names `keys set` stores them under"


def test_local_session_cookie_names_are_stable_and_distinct_per_origin(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    setup = _local_setup()
    for setting in (
        "LOCAL_DIRECTORY",
        "WORKSPACE_DIRECTORY",
        "WHEELS_DIRECTORY",
        "SERVER_CONFIGURATION_FILE",
        "CONNECTOR_CONFIGURATION_FILE",
        "COMPOSE_ENVIRONMENT_FILE",
        "JUST_SETTINGS_FILE",
    ):
        monkeypatch.setattr(setup, setting, tmp_path / getattr(setup, setting).name)
    names = []
    for port in (5173, 5191, 5173):
        ports = setup.LocalPorts(web=port, server=8000, mongo=27017)
        assert setup.configure_local("native", ports) == 0
        configuration = tomllib.loads(setup.SERVER_CONFIGURATION_FILE.read_text(encoding="utf-8"))
        cookie = configuration["accounts"]["session_cookie"]
        assert cookie["secure"] is False
        assert re.fullmatch(r"dmw_session_[a-f0-9]{12}", cookie["name"])
        names.append(cookie["name"])
    assert names[0] == names[2]
    assert names[0] != names[1]

    assert setup.configure_local("docker", ports) == 0
    environment = setup.COMPOSE_ENVIRONMENT_FILE.read_text(encoding="utf-8")
    docker_name = re.search(r"DMW_ACCOUNTS__SESSION_COOKIE__NAME=(\w+)", environment)
    assert docker_name is not None
    assert docker_name[1] not in names
