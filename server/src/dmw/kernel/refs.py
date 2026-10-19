"""Version references: an item at one exact version (NFR-16, architecture §7).

A `VersionRef` is the only way one record links to versioned content. Following it always
gives the exact version it pointed to when the link was made. Its canonical text form is

    <item id>@<git object id>

for example `0192f0c1-7a3e-7c4d-9b1a-3f5e6d7c8b9a@3b18e512dba79e4c8300dd08aeb37f8e728b8dad`.
Each reference has exactly one text form, so text equality is reference equality.

Content versions are Git object IDs, because project content lives in Git repositories
(ADR-0003). Whether a reference names the commit or the blob of an item is decided by the
project content specification; this type accepts any Git object ID.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Final, Self, override

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

VERSION_SEPARATOR: Final = "@"

_GIT_OBJECT_ID_PATTERN: Final = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
"""SHA-1 (40 hex characters) or SHA-256 (64) object IDs, lowercase."""

_VERSION_REFERENCE_FORM: Final = "<item id>@<git object id>"


@dataclass(frozen=True, slots=True)
class GitObjectId:
    """A Git object ID (commit or blob) in lowercase hexadecimal.

    The all-zero ID is rejected: Git uses it for "no object", and a reference must name one.
    """

    hexadecimal: str

    def __post_init__(self) -> None:
        if _GIT_OBJECT_ID_PATTERN.fullmatch(self.hexadecimal) is None:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "A Git object ID must be 40 or 64 lowercase hexadecimal characters.",
            )
        if self.hexadecimal.strip("0") == "":
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                "The all-zero Git object ID names no object.",
            )

    @classmethod
    def parse(cls, text: str) -> Self:
        return cls(text)

    @override
    def __str__(self) -> str:
        return self.hexadecimal


@dataclass(frozen=True, slots=True)
class VersionRef:
    """An item at one exact version. Immutable and hashable."""

    item_id: ItemId
    version: GitObjectId

    @classmethod
    def parse(cls, text: str) -> Self:
        """Parse the canonical form `<item id>@<git object id>`; anything else is rejected."""
        item_text, separator, version_text = text.partition(VERSION_SEPARATOR)
        if separator == "" or VERSION_SEPARATOR in version_text:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"A version reference must have the form '{_VERSION_REFERENCE_FORM}' "
                f"with exactly one '{VERSION_SEPARATOR}'.",
                details={"expected_form": _VERSION_REFERENCE_FORM},
            )
        try:
            item_id = ItemId.parse(item_text)
        except DmwError as error:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"The item ID of a version reference is invalid: {error.message}",
                details={"expected_form": _VERSION_REFERENCE_FORM, "invalid_part": "item_id"},
                cause=error,
            ) from error
        try:
            version = GitObjectId.parse(version_text)
        except DmwError as error:
            raise DmwError(
                ErrorCode.INVALID_VERSION_REFERENCE,
                f"The version of a version reference is invalid: {error.message}",
                details={"expected_form": _VERSION_REFERENCE_FORM, "invalid_part": "version"},
                cause=error,
            ) from error
        return cls(item_id=item_id, version=version)

    @override
    def __str__(self) -> str:
        return f"{self.item_id}{VERSION_SEPARATOR}{self.version}"
