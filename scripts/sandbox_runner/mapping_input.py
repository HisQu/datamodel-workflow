"""One fixture-owned provenance mapping, read before any seed or cache lookup."""

from __future__ import annotations

import hashlib
import stat
import tomllib
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from . import SandboxError


def declared_file(root: Path, name: str) -> Path:
    """Only ordinary files beneath the app's fixture/seed trees, without links."""
    parts = PurePosixPath(name).parts
    if (
        "\\" in name
        or ":" in name
        or not parts
        or PurePosixPath(name).is_absolute()
        or any(part in {".", ".."} for part in name.split("/"))
        or parts[:2] not in {("server", "seed"), ("server", "tests")}
    ):
        message = "fixture provenance mapping must name a repository seed/test file"
        raise SandboxError(message)
    current = root
    for part in parts:
        current /= part
        info = current.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
            message = "fixture provenance mapping cannot traverse links"
            raise SandboxError(message)
    if not current.is_file() or not current.resolve().is_relative_to(root.resolve()):
        message = "fixture provenance mapping must stay inside the app"
        raise SandboxError(message)
    return current


@dataclass(frozen=True)
class MappingInput:
    declaration: str
    content: bytes

    @property
    def digest(self) -> str:
        return hashlib.sha256(self.content).hexdigest()

    @property
    def identity(self) -> str:
        return f"provenance-mapping:{self.declaration}:{self.digest}"


def from_file(files: Path, name: str) -> MappingInput:
    """One declared mapping file under `server/seed` or `server/tests`, without links."""
    if not name:
        message = "fixture provenance mapping must name a file"
        raise SandboxError(message)
    try:
        return MappingInput(name, declared_file(files, name).read_bytes())
    except (OSError, ValueError) as error:
        message = f"invalid fixture provenance mapping: {error}"
        raise SandboxError(message) from error


def read_mapping(files: Path, module: str | None) -> MappingInput | None:
    if module is None:
        return None
    descriptor = f"server/{module.replace('.', '/')}.sandbox.toml"
    try:
        current = files
        for part in PurePosixPath(descriptor).parts:
            current /= part
            try:
                info = current.lstat()
            except FileNotFoundError:
                return None
            if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 0x400:
                message = "fixture descriptor cannot traverse links"
                raise SandboxError(message)
        settings = tomllib.loads(
            declared_file(files, descriptor).read_text(encoding="utf-8")
        )
        if set(settings) != {"provenance_mapping_file"}:
            message = "fixture descriptor accepts only provenance_mapping_file"
            raise SandboxError(message)
        name = settings["provenance_mapping_file"]
        if not isinstance(name, str) or not name:
            message = "fixture provenance mapping must name a file"
            raise SandboxError(message)
        return MappingInput(name, declared_file(files, name).read_bytes())
    except (OSError, ValueError) as error:
        message = f"invalid fixture provenance mapping: {error}"
        raise SandboxError(message) from error
