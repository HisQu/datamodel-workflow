"""MongoDB Search beside DMW's mongod (scripts/mongo_search.py; content.md D-16): every stack runs
the same mongod command and mongot start, compose.yaml included, which cannot import them and
keeps literal copies. Light mode only leaves mongot out and sets the server's one engine setting."""

from __future__ import annotations

import importlib
import re
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from types import ModuleType

REPOSITORY: Final = Path(__file__).resolve().parents[3]


def _mongo_search() -> ModuleType:
    scripts = str(REPOSITORY / "scripts")
    if scripts not in sys.path:
        sys.path.insert(0, scripts)
    return importlib.import_module("mongo_search")


SEARCH: Final = _mongo_search()


def _read(relative: str) -> str:
    return (REPOSITORY / relative).read_text(encoding="utf-8")


def _service(compose: str, name: str) -> str:
    return compose.split(f"\n  {name}:\n", 1)[1].split("\n\n", 1)[0]


def test_compose_runs_the_mongod_command_and_mongot_start_of_every_other_stack() -> None:
    compose = _read("compose.yaml")
    command = re.search(r"^    command: \[(.*)\]$", _service(compose, "mongo"), re.MULTILINE)
    mongot = _service(compose, "mongot")

    assert command is not None
    assert re.findall(r'"([^"]*)"', command[1]) == [
        *SEARCH.MONGOD_COMMAND,
        "--auth",
        "--keyFile",
        "/run/mongo/keyfile",
    ]
    assert f"      - {SEARCH.MONGOT_START.replace('$', '$$')}\n" in mongot + "\n"
    assert "ports:" not in mongot, "only mongod reaches mongot"


def test_mongot_config_and_replica_set_setup_name_the_same_user_and_members() -> None:
    config = _read(SEARCH.MONGOT_CONFIG)
    setup = _read(SEARCH.REPLICA_SET_SETUP)
    user = re.search(r'const MONGOT_USERNAME = "([^"]+)"', setup)
    member = re.search(r'const MEMBER_HOST = "([^"]+)"', setup)

    assert user is not None
    assert member is not None
    assert re.search(rf"^\s+username: {user[1]}$", config, re.MULTILINE)
    assert member[1] == f"{SEARCH.MONGO_ALIAS}:27017"
    assert f'hostAndPort: "{member[1]}"' in config
    assert f'address: "0.0.0.0:{SEARCH.MONGOT_GRPC_PORT}"' in config
    assert f"mongotHost={SEARCH.MONGOT_ALIAS}:{SEARCH.MONGOT_GRPC_PORT}" in SEARCH.MONGOD_COMMAND


def test_light_mode_sets_only_the_search_engine_and_leaves_mongot_out() -> None:
    """The server owns content.search_engine and its default; `--light` only picks the light
    value, from one file for both paths, and runs no mongot."""
    settings = [
        line for line in _read("light-mode.env").splitlines() if line and not line.startswith("#")
    ]
    light = _read("compose.light.yaml")
    justfile = _read("justfile")

    assert settings == ["DMW_CONTENT__SEARCH_ENGINE=sqlite_fts5"]
    assert "path: light-mode.env" in light
    assert "profiles:" in _service(light, "mongot")
    assert "mongot" not in _service(light, "server")
    assert justfile.count('"--env-file " + quote(light_mode_settings)') == 1
    assert "sqlite_fts5" not in justfile + _read("compose.yaml"), "no second copy of the value"
