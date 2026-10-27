"""The connector's release channel (O-5; docs/plans/connector-installer.md CI-9): the signed
connector releases this server offers its connectors' trays and the web app's download button.

The release job writes each release into its own folder, and the operator names the one
offered in `current`:

    <release folder>/current                 the offered version, such as `0.2.0`
    <release folder>/0.2.0/latest.json       Tauri's updater manifest; each `url` a file name
    <release folder>/0.2.0/downloads.json    the installers per system, with size and SHA-256
    <release folder>/0.2.0/SHA256SUMS
    <release folder>/0.2.0/dmw-connector-0.2.0-…  the installers and update archives

Older version folders stay: the tray's recovery route installs the last version that ran.
The server only serves what the release job signed; it can withhold an update, never forge one.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

_VERSION: Final = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+$")
_FILE_NAME: Final = re.compile(r"^dmw-connector-[0-9]+\.[0-9]+\.[0-9]+-[A-Za-z0-9._-]+$")

type FileUrl = Callable[[str, str], str]
"""The absolute address of a release file, from its version and name."""


def is_release_version(text: str) -> bool:
    return _VERSION.fullmatch(text) is not None


@dataclass(frozen=True, slots=True)
class ReleaseChannel:
    """The release folder, read on each request: publishing a release needs no restart."""

    folder: Path

    def current_version(self) -> str | None:
        """The offered version, or `None` before the first release is published."""
        try:
            version = (self.folder / "current").read_text(encoding="utf-8").strip()
        except OSError:
            return None
        return version if is_release_version(version) and (self.folder / version).is_dir() else None

    def manifest(self, version: str, file_url: FileUrl) -> dict[str, object] | None:
        """A version's updater manifest, each platform's `url` made absolute with `file_url`."""
        document = self._read_json(version, "latest.json")
        platforms = document.get("platforms") if document is not None else None
        if document is None or not isinstance(platforms, dict):
            return None
        absolute: dict[str, object] = {}
        for platform, entry in platforms.items():
            if isinstance(entry, dict) and isinstance(entry.get("url"), str):
                absolute[platform] = {**entry, "url": file_url(version, entry["url"])}
        return {**document, "platforms": absolute}

    def downloads(self, version: str, file_url: FileUrl) -> list[dict[str, object]]:
        """The installers of a version, each with its absolute `url`."""
        document = self._read_json(version, "downloads.json")
        entries = document.get("downloads") if document is not None else None
        if not isinstance(entries, list):
            return []
        return [
            {**entry, "url": file_url(version, entry["file"])}
            for entry in entries
            if isinstance(entry, dict) and isinstance(entry.get("file"), str)
        ]

    def file(self, version: str, name: str) -> Path | None:
        """A release file, only by a version and a name the release job writes."""
        if not is_release_version(version) or (
            _FILE_NAME.fullmatch(name) is None and name != "SHA256SUMS"
        ):
            return None
        path = self.folder / version / name
        return path if path.is_file() else None

    def _read_json(self, version: str, name: str) -> dict[str, object] | None:
        if not is_release_version(version):
            return None
        try:
            text = (self.folder / version / name).read_text(encoding="utf-8")
            document: object = json.loads(text)
        except (OSError, ValueError):
            return None
        return document if isinstance(document, dict) else None


def nothing_newer(latest: str, current: str | None, staged: str | None) -> bool:
    """Whether a tray that runs `current` and has downloaded `staged` needs nothing: the
    updater's 204 (`connector/packaging/tray/src-tauri/src/updates.rs`)."""
    return latest in {current, staged}
