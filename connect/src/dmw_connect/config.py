"""One immutable, non-secret local configuration for Connect consumers."""

from __future__ import annotations

import json
import os
import sys
import tempfile
from dataclasses import dataclass, fields
from pathlib import Path
from typing import Any

from .client import ConnectionOptions, server_origin

_MAX_CONFIG_BYTES = 16_384
_PATH_FIELDS = frozenset({
    "codex_home", "codex_native_executable", "gemini_home",
    "gemini_cli_bundle", "gemini_node_executable",
})


@dataclass(frozen=True)
class LocalConfiguration:
    """User-selected connection settings; credentials and observations stay elsewhere."""

    server: str
    connection: ConnectionOptions = ConnectionOptions()

    def __post_init__(self) -> None:
        object.__setattr__(self, "server", server_origin(self.server))


def default_config_path() -> Path:
    """Return the current user's config location without creating it."""
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        root = Path.home() / "Library" / "Application Support"
    else:
        root = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config"))
    return root / "DMWConnect" / "config.json"


def configuration_dict(config: LocalConfiguration) -> dict[str, Any]:
    options = {
        field.name: str(value) if isinstance(value, Path) else value
        for field in fields(ConnectionOptions)
        if (value := getattr(config.connection, field.name)) is not None
    }
    return {"version": 1, "server": config.server, "connection": options}


def configuration_from_dict(value: object) -> LocalConfiguration:
    if not isinstance(value, dict) or set(value) != {"version", "server", "connection"}:
        raise ValueError("Invalid Connect configuration")
    if type(value["version"]) is not int or value["version"] != 1 or not isinstance(value["server"], str):
        raise ValueError("Unsupported Connect configuration")
    options = value["connection"]
    allowed = {field.name for field in fields(ConnectionOptions)}
    if not isinstance(options, dict) or not set(options) <= allowed:
        raise ValueError("Invalid Connect connection settings")
    parsed = dict(options)
    for name, setting in options.items():
        if name in _PATH_FIELDS:
            if setting is not None and (not isinstance(setting, str) or not setting):
                raise ValueError("Invalid Connect profile path")
            parsed[name] = Path(setting) if setting is not None else None
        elif type(setting) not in {int, float}:
            raise ValueError("Invalid Connect numeric setting")
    return LocalConfiguration(value["server"], ConnectionOptions(**parsed))


def load_configuration(path: Path) -> LocalConfiguration:
    with path.open("rb") as stream:
        content = stream.read(_MAX_CONFIG_BYTES + 1)
    if len(content) > _MAX_CONFIG_BYTES:
        raise ValueError("Connect configuration exceeds its size limit")
    return configuration_from_dict(json.loads(content))


def save_configuration(path: Path, config: LocalConfiguration) -> None:
    """Replace only the selected non-secret config, leaving keyring/profile state intact."""
    content = json.dumps(configuration_dict(config), allow_nan=False, indent=2).encode() + b"\n"
    if len(content) > _MAX_CONFIG_BYTES:
        raise ValueError("Connect configuration exceeds its size limit")
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(prefix=".connect-config-", dir=path.parent)
    try:
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
