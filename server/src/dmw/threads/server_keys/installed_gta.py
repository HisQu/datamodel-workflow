"""The pinned GTA the server image installs at build time (server/Dockerfile, ADR-0020).

A server then runs GTA without uv, SSH or GitHub access. The source is the pin's tree that
`just deploy-archive` puts in server/gta/, with the requirement it is in `REQUIREMENT_FILE`.
The build installs it only when that is the server's own `gta_requirement`, and records it
beside the installation; a server runs it only while that is still its configured pin."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import Final

from dmw.kernel.config import load_settings

INSTALL_DIRECTORY: Final = Path("/opt/gta")
REQUIREMENT_FILE: Final = ".dmw-requirement"
"""In the source and the installation: the requirement they are."""


def installed_command(requirement: str) -> tuple[str, ...] | None:
    """The installed GTA, if it is `requirement`."""
    executable = INSTALL_DIRECTORY / "bin" / "gta"
    recorded = INSTALL_DIRECTORY / REQUIREMENT_FILE
    if executable.is_file() and _read(recorded) == requirement:
        return (str(executable),)
    return None


def install(source: Path) -> None:
    """Install GTA from `source` as the connector installs its pin: the requirement's extras,
    resolved as of `gta_exclude_newer`. Refuses a source that is not the server's pin."""
    settings = load_settings(local_configuration_file=None).threads.server_keys
    requirement = settings.gta_requirement
    if _read(source / REQUIREMENT_FILE) != requirement:
        message = f"{source} is not the pinned GTA {requirement}: make it with just deploy-archive"
        raise SystemExit(message)
    python = INSTALL_DIRECTORY / "bin" / "python"
    pinned = f"{requirement.split(' @ ', 1)[0]}@{source.as_uri()}"
    for arguments in (
        ["venv", "--quiet", str(INSTALL_DIRECTORY)],
        [
            "pip",
            "install",
            "--quiet",
            "--python",
            str(python),
            "--exclude-newer",
            settings.gta_exclude_newer,
            pinned,
        ],
    ):
        subprocess.run(["uv", *arguments], check=True)  # noqa: S603, S607 - the build's uv, the server's pin
    (INSTALL_DIRECTORY / REQUIREMENT_FILE).write_text(f"{requirement}\n", encoding="utf-8")


def _read(path: Path) -> str | None:
    return path.read_text(encoding="utf-8").strip() if path.is_file() else None


if __name__ == "__main__":
    install(Path(sys.argv[1]))
