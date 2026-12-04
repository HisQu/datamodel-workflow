"""The tool SDK as the server sends it: the files of its current version for one runtime.

The SDK's files sit in `sdk/` beside this module, as package data. `sdk/tool-sdk.lock.toml` is
the one record of which version is current and which bytes each version is: every version names
exactly one set of bytes (`just check-tool-sdk` keeps it so). This module reads the current
version and refuses to send files whose bytes differ from the lock, so a server never sends an
SDK under a version it does not record.
"""

from __future__ import annotations

import hashlib
import tomllib
from dataclasses import dataclass
from functools import cache
from importlib import resources
from typing import TYPE_CHECKING, Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.protocol.tool_runs import sdk_digest

if TYPE_CHECKING:
    from collections.abc import Mapping
    from importlib.resources.abc import Traversable

LOCK_FILE: Final = "tool-sdk.lock.toml"


@dataclass(frozen=True, slots=True)
class SdkFile:
    """One file of the SDK, by the name it gets in the run folder."""

    name: str
    text: str


@dataclass(frozen=True, slots=True)
class ToolSdk:
    """The SDK for one runtime: its version and its files."""

    version: str
    files: tuple[SdkFile, ...]


@dataclass(frozen=True, slots=True)
class SdkLock:
    """`tool-sdk.lock.toml`: the current version, and each version's files by name with the
    `sha256:` of their bytes."""

    current: str
    versions: Mapping[str, Mapping[str, str]]


@cache
def tool_sdk(tool_file_suffix: str) -> ToolSdk:
    """The current SDK the server ships, for the runtime whose tool files end in
    `tool_file_suffix` (`.py`, `.mjs`)."""
    return sdk_in(resources.files("dmw.threads.tool_runs").joinpath("sdk"), tool_file_suffix)


def sdk_in(folder: Traversable, tool_file_suffix: str) -> ToolSdk:
    """The lock's current version in `folder`: its files with that suffix, each checked
    against the lock."""
    lock = sdk_lock(folder)
    recorded = lock.versions[lock.current]
    files: list[SdkFile] = []
    for name in sorted(recorded):
        if not name.endswith(tool_file_suffix):
            continue
        data = folder.joinpath(name).read_bytes()
        if f"sha256:{hashlib.sha256(data).hexdigest()}" != recorded[name]:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A tool SDK file differs from the version its lock records.",
                details={"file": name, "version": lock.current},
            )
        files.append(SdkFile(name=name, text=data.decode("utf-8")))
    if not files:
        raise DmwError(
            ErrorCode.INTERNAL_ERROR,
            "The tool SDK has no file for this runtime.",
            details={"suffix": tool_file_suffix, "version": lock.current},
        )
    return ToolSdk(version=lock.current, files=tuple(files))


def sdk_lock(folder: Traversable) -> SdkLock:
    """The lock in `folder`, checked for shape."""
    raw = tomllib.loads(folder.joinpath(LOCK_FILE).read_text("utf-8"))
    current, versions = raw.get("current"), raw.get("versions")
    if not isinstance(current, str) or not isinstance(versions, dict) or current not in versions:
        raise DmwError(ErrorCode.INTERNAL_ERROR, "The tool SDK lock names no current version.")
    checked: dict[str, dict[str, str]] = {}
    for version, files in versions.items():
        if not isinstance(files, dict) or not all(
            isinstance(digest, str) for digest in files.values()
        ):
            raise DmwError(
                ErrorCode.INTERNAL_ERROR,
                "A tool SDK lock version is not a table of file digests.",
                details={"version": str(version)},
            )
        checked[str(version)] = {str(name): str(digest) for name, digest in files.items()}
    return SdkLock(current=current, versions=checked)


def sdk_identity(version: str, tool_file_suffix: str) -> str | None:
    """What a connector reports for having staged `version`'s files of one runtime:
    `sha256-jcs:` of `{file name: "sha256:<its bytes>"}`, from the lock the server ships;
    `None` for a version the lock does not record."""
    files = shipped_lock().versions.get(version)
    if files is None:
        return None
    chosen = {name: digest for name, digest in files.items() if name.endswith(tool_file_suffix)}
    return sdk_digest(chosen) if chosen else None


@cache
def shipped_lock() -> SdkLock:
    """The lock the server ships."""
    return sdk_lock(resources.files("dmw.threads.tool_runs").joinpath("sdk"))
