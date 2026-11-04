"""The server sends the tool SDK of the lock's current version, one runtime's files at a time,
and never bytes the lock does not record for that version (tool-agnostic connector, design note
§3.3 and §10)."""

from __future__ import annotations

import hashlib
from importlib import resources
from typing import TYPE_CHECKING

import pytest

from dmw.kernel.errors import DmwError
from dmw.threads.tool_runs.sdk_files import sdk_in, sdk_lock, tool_sdk

if TYPE_CHECKING:
    from pathlib import Path


def _digest(data: bytes) -> str:
    return f"sha256:{hashlib.sha256(data).hexdigest()}"


def _folder(tmp_path: Path, files: dict[str, bytes], recorded: dict[str, bytes]) -> Path:
    for name, data in files.items():
        (tmp_path / name).write_bytes(data)
    entries = "".join(f'"{name}" = "{_digest(data)}"\n' for name, data in recorded.items())
    lock = f'current = "dmw-tool-sdk/9"\n[versions."dmw-tool-sdk/9"]\n{entries}'
    (tmp_path / "tool-sdk.lock.toml").write_text(lock, encoding="utf-8")
    return tmp_path


def test_each_runtime_gets_only_its_own_files_of_the_current_version() -> None:
    python, node = tool_sdk(".py"), tool_sdk(".mjs")
    current = sdk_lock(resources.files("dmw.threads.tool_runs").joinpath("sdk")).current
    assert python.version == node.version == current
    assert [file.name for file in python.files] == ["dmw_tool_sdk.py"]
    assert [file.name for file in node.files] == ["dmw-tool-sdk.mjs"]
    assert f'sdk_version: Final = "{current}"' in python.files[0].text
    assert f'export const sdkVersion = "{current}";' in node.files[0].text


def test_bytes_the_lock_does_not_record_are_never_sent(tmp_path: Path) -> None:
    recorded = {"dmw_tool_sdk.py": b"recorded\n"}
    folder = _folder(tmp_path, {"dmw_tool_sdk.py": b"changed\n"}, recorded)
    with pytest.raises(DmwError, match="differs from the version its lock records"):
        sdk_in(folder, ".py")


def test_a_runtime_without_sdk_files_is_refused(tmp_path: Path) -> None:
    files = {"dmw_tool_sdk.py": b"recorded\n"}
    folder = _folder(tmp_path, files, files)
    with pytest.raises(DmwError, match="no file for this runtime"):
        sdk_in(folder, ".mjs")
