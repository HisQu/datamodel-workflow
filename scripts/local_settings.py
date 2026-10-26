"""The installation's git-ignored `KEY=value` files in `.local/dmw/` (README.md, "Set up").
`settings.env` is the justfile's: `just configure-local` writes it, and the first
`just db-start` records in it which MongoDB container and volume this installation uses
(scripts/local_mongo.py). Standard library only."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from local_mongo import MongoContainer

if TYPE_CHECKING:
    from pathlib import Path

RECORDED_CONTAINER: Final = "LOCAL_MONGO_CONTAINER"
RECORDED_VOLUME: Final = "LOCAL_MONGO_VOLUME"
RECORDED_PORT: Final = "LOCAL_MONGO_CONTAINER_PORT"
RECORD_KEYS: Final = (RECORDED_CONTAINER, RECORDED_VOLUME, RECORDED_PORT)


def read_environment_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    pairs = (line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    return {name.strip(): value.strip() for name, value in pairs}


@dataclass(frozen=True)
class SettingsContainerRecord:
    """The MongoDB container this installation chose on its first `db-start`, kept in its
    settings file. Recorded names never change when other installations on the PC come
    and go; only a different port infers and records anew."""

    path: Path

    def recorded(self, port: int) -> MongoContainer | None:
        values = read_environment_file(self.path)
        name, volume = values.get(RECORDED_CONTAINER), values.get(RECORDED_VOLUME)
        if not name or not volume or values.get(RECORDED_PORT) != str(port):
            return None
        return MongoContainer(name, volume)

    def record(self, container: MongoContainer, port: int) -> None:
        text = self.path.read_text(encoding="utf-8") if self.path.is_file() else ""
        kept = [line for line in text.splitlines() if line.split("=", 1)[0] not in RECORD_KEYS]
        recorded = [
            f"{RECORDED_CONTAINER}={container.name}",
            f"{RECORDED_VOLUME}={container.volume}",
            f"{RECORDED_PORT}={port}",
        ]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("\n".join([*kept, *recorded]) + "\n", encoding="utf-8", newline="\n")

    def lines(self) -> str:
        """The record as it stands, for `configure-local` to keep when it rewrites the file."""
        values = read_environment_file(self.path)
        return "".join(f"{key}={values[key]}\n" for key in RECORD_KEYS if key in values)
