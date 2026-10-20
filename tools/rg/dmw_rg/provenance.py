"""The source revision, when converting a local RG_data clone."""

from __future__ import annotations

import json
import subprocess
from typing import TYPE_CHECKING

from dmw_rg.output import JsonValue, file_sha256
from dmw_rg.source import VOLUME_FILE_NAME_PATTERN, SourceError, find_volumes

if TYPE_CHECKING:
    from pathlib import Path


def source_commit(source: Path) -> str | None:
    source = source.resolve()
    for root in (source, *source.parents):
        if (root / ".git").exists():
            if source not in (root, root / "rg_xml", root / "rg_json"):
                return None
            result = subprocess.run(  # noqa: S603 - fixed read-only Git command
                ["git", "-C", str(root), "rev-parse", "HEAD"],  # noqa: S607
                check=False,
                capture_output=True,
                text=True,
            )
            return result.stdout.strip() if result.returncode == 0 else None
    return None


def source_generation(source: Path) -> dict[str, JsonValue] | None:
    """Retain the upstream manifest and reject stale regenerated volume files."""
    path = source / "manifest.json"
    if not path.is_file():
        return None
    try:
        value: JsonValue = json.loads(path.read_bytes())
    except ValueError as error:
        message = "Invalid RG_data generation manifest JSON"
        raise SourceError(message) from error
    if not isinstance(value, dict) or value.get("format") != "rgdata-json/1":
        msg = "Unrecognised RG_data generation manifest"
        raise SourceError(msg)
    volumes = value.get("volumes")
    if not isinstance(volumes, list):
        msg = "RG_data generation manifest has no volumes"
        raise SourceError(msg)
    names: list[str] = []
    for volume in volumes:
        if not isinstance(volume, dict):
            msg = "Invalid RG_data generation volume"
            raise SourceError(msg)
        name = volume.get("file")
        if not isinstance(name, str) or not VOLUME_FILE_NAME_PATTERN.fullmatch(name):
            message = "Invalid RG_data generation file name"
            raise SourceError(message)
        names.append(name)
        json_path = source / name
        xml_path = source.parent / "rg_xml" / (json_path.stem + ".xml")
        for file, field in ((json_path, "json_sha256"), (xml_path, "xml_sha256")):
            if not file.is_file() or file_sha256(file) != volume.get(field):
                msg = f"Stale RG_data export: {file.name}; regenerate rg_json"
                raise SourceError(msg)
    if sorted(names) != sorted(volume.path.name for volume in find_volumes(source)):
        message = "RG_data generation manifest does not cover every volume exactly once"
        raise SourceError(message)
    for file, field in (
        (source.parent / "List_of_errors_RG.json", "errors_sha256"),
        (source / "collisions.json", "collisions_sha256"),
    ):
        if value.get(field) is not None and (
            not file.is_file() or file_sha256(file) != value[field]
        ):
            message = f"Stale RG_data export: {file.name}; regenerate rg_json"
            raise SourceError(message)
    return value
