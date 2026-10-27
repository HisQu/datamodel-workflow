"""Helpers shared by tests. Fixtures live in conftest.py."""

from __future__ import annotations

import json
import os
import socket
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.accounts import Action, ProjectResource
from dmw.kernel.config import ENVIRONMENT_VARIABLE_PREFIX, DmwSettings, load_settings
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    import io
    from pathlib import Path

    import pytest
    from pydantic import JsonValue

    from dmw.accounts import Principal, Resource
    from dmw.kernel.ids import ProjectId

MONGO_INTEGRATION_MARKER: Final = "mongo_integration"


def settings_with_local_configuration(tmp_path: Path, local_configuration: str) -> DmwSettings:
    """Settings from the real defaults file, overridden by `local_configuration` (TOML).
    The knowledge store goes into `tmp_path` unless the configuration places it."""
    if "[data.knowledge]" not in local_configuration:
        store = (tmp_path / "knowledge-store").as_posix()
        local_configuration += f'\n[data.knowledge]\nstore_directory = "{store}"\n'
    local_configuration_file = tmp_path / "local.toml"
    local_configuration_file.write_text(local_configuration, encoding="utf-8")
    return load_settings(local_configuration_file=local_configuration_file)


def clear_dmw_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the developer's DMW_ environment variables out of a test's settings."""
    for name in list(os.environ):
        if name.upper().startswith(ENVIRONMENT_VARIABLE_PREFIX):
            monkeypatch.delenv(name)


def unused_local_port() -> int:
    """A TCP port on 127.0.0.1 that nothing listens on right now."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
    return port


@dataclass(frozen=True, slots=True)
class FakeAccess:
    """Module A's permission check for tool tests: everything is permitted except reading
    the projects in `unreadable`."""

    unreadable: frozenset[ProjectId] = frozenset()

    async def require(self, principal: Principal, action: Action, resource: Resource) -> None:
        del principal
        if (
            action is Action.READ_PROJECT
            and isinstance(resource, ProjectResource)
            and resource.project_id in self.unreadable
        ):
            raise DmwError(ErrorCode.PERMISSION_DENIED, "You may not read project here.")


class JsonLogCapture:
    """The JSON lines DMW would write, formatted when emitted (as in production)."""

    def __init__(self, stream: io.StringIO) -> None:
        self._stream = stream

    def entries(self) -> list[dict[str, JsonValue]]:
        return [json.loads(line) for line in self._stream.getvalue().splitlines() if line]

    def entries_at_level(self, level: str) -> list[dict[str, JsonValue]]:
        return [entry for entry in self.entries() if entry["level"] == level]


def at(value: object, *path: str | int) -> object:
    """The part of decoded JSON at `path`, checking each step's type on the way."""
    for key in path:
        if isinstance(key, int):
            assert isinstance(value, list), f"expected a list at {key}"
            value = value[key]
        else:
            assert isinstance(value, dict), f"expected an object at {key}"
            value = value[key]
    return value


def each(value: object, *path: str | int) -> list[object]:
    """Every element of the list at `path`."""
    found = at(value, *path)
    assert isinstance(found, list)
    return list(found)
