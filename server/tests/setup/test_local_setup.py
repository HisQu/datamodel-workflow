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


def test_no_provider_is_commented_out_and_no_key_is_written() -> None:
    text: str = _local_setup().connector_configuration(ORIGIN)

    commented_tables = [line for line in text.splitlines() if re.match(r"^\s*#\s*\[", line)]
    assert commented_tables == []
    assert "{origin}" not in text
    assert "{gta_requirement}" not in text
    assert re.search(r"\b(sk-|AIza|ghp_)", text) is None
    assert "key = " in text, "keys are named, by the names `keys set` stores them under"
