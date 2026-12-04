"""Reading a blob a tree names: a missing one means the stored content is invalid."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.refs import GitObjectId


def required_blob(store: VersionStore, blob: GitObjectId) -> bytes:
    content = store.read_blob(blob)
    if content is None:
        raise DmwError(
            ErrorCode.STORED_CONTENT_INVALID,
            "A tree names a blob the repository does not have.",
            details={"blob": str(blob)},
        )
    return content
