"""The installation's git-ignored `KEY=value` files in `.local/dmw/` (README.md, "Set up").
`settings.env` is the justfile's: `just configure-local` writes it, and the first
`just db-start` records in it which MongoDB container and volume this installation uses
(scripts/local_mongo.py). A settings file belongs to exactly one installation. Standard
library only."""

from __future__ import annotations

import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Final

from local_mongo import ContainerUnresolvedError, MongoContainer

RECORDED_CONTAINER: Final = "LOCAL_MONGO_CONTAINER"
RECORDED_VOLUME: Final = "LOCAL_MONGO_VOLUME"
RECORDED_PORT: Final = "LOCAL_MONGO_CONTAINER_PORT"
RECORD_KEYS: Final = (RECORDED_CONTAINER, RECORDED_VOLUME, RECORDED_PORT)


class RecordInvalidError(ContainerUnresolvedError):
    """The settings file holds part of a record, or a malformed one."""


def read_environment_file(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    lines = path.read_text(encoding="utf-8").splitlines()
    pairs = (line.split("=", 1) for line in lines if "=" in line and not line.startswith("#"))
    return {name.strip(): value.strip() for name, value in pairs}


def write_atomically(path: Path, text: str) -> None:
    """Replace the file in one step: a reader sees the old file or the new one, never a
    half-written one, even if this process stops in between."""
    path.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary = tempfile.mkstemp(
        dir=path.parent, prefix=f".{path.name}.", suffix=".tmp"
    )
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as file:
            file.write(text)
            file.flush()
            os.fsync(file.fileno())
        Path(temporary).replace(path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


@dataclass(frozen=True)
class SettingsContainerRecord:
    """The MongoDB container this installation chose on its first `db-start`, kept in its
    settings file. Recorded names never change when other installations on the PC come
    and go; only a different port infers and records anew."""

    path: Path

    def recorded(self, port: int) -> MongoContainer | None:
        """The container recorded for this port; None if none is, or one is for another
        port. Part of a record, or a malformed one, is an error, never "none": treating it
        as none would choose a container again."""
        values = read_environment_file(self.path)
        present = {key: values[key] for key in RECORD_KEYS if key in values}
        if not present:
            return None
        recorded_port = present.get(RECORDED_PORT, "")
        if (
            len(present) != len(RECORD_KEYS)
            or not all(present.values())
            or not recorded_port.isdigit()
        ):
            found = ", ".join(f"{key}={present.get(key, '(missing)')}" for key in RECORD_KEYS)
            message = (
                f"{self.path} holds an incomplete or malformed MongoDB record ({found}). "
                "Complete the three lines with the container this installation uses, or remove "
                "all three so the next `just db-start` chooses again; "
                "`docker ps -a --filter name=dmw-mongo` lists the candidates."
            )
            raise RecordInvalidError(message)
        if int(recorded_port) != port:
            return None
        return MongoContainer(present[RECORDED_CONTAINER], present[RECORDED_VOLUME])

    def record(self, container: MongoContainer, port: int) -> None:
        text = self.path.read_text(encoding="utf-8") if self.path.is_file() else ""
        kept = [line for line in text.splitlines() if line.split("=", 1)[0] not in RECORD_KEYS]
        recorded = [
            f"{RECORDED_CONTAINER}={container.name}",
            f"{RECORDED_VOLUME}={container.volume}",
            f"{RECORDED_PORT}={port}",
        ]
        write_atomically(self.path, "\n".join([*kept, *recorded]) + "\n")

    def lines(self) -> str:
        """The record as it stands, for `configure-local` to keep when it rewrites the file."""
        values = read_environment_file(self.path)
        return "".join(f"{key}={values[key]}\n" for key in RECORD_KEYS if key in values)
