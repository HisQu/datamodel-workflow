"""A person's picture (F14), shown wherever their avatar is.

This module owns the product rule: a picture is PNG, JPEG or WebP, told apart by its first
bytes and never by what the client claims, and at most 2 MB. The browser crops and scales
before it uploads, so the rule only refuses what no crop would send.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING, Final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import UserId

AVATAR_MAXIMUM_BYTES: Final = 2 * 1024 * 1024
AVATAR_LIMIT_TEXT: Final = f"{AVATAR_MAXIMUM_BYTES // (1024 * 1024)} MB"
_VERSION_HEX_CHARACTERS: Final = 16


class AvatarMediaType(StrEnum):
    PNG = "image/png"
    JPEG = "image/jpeg"
    WEBP = "image/webp"


@dataclass(frozen=True, slots=True, kw_only=True)
class AvatarPicture:
    user_id: UserId
    media_type: AvatarMediaType
    content: bytes
    version: str
    """Names this content: it changes with every new picture, so a URL with it can be
    cached for good."""
    updated_at: datetime


def avatar_picture(user_id: UserId, content: bytes, *, at: datetime) -> AvatarPicture:
    """The picture `content` would be. Raises `CONTENT_LIMIT_EXCEEDED` above the limit and
    `INVALID_VALUE` for anything but PNG, JPEG or WebP."""
    if len(content) > AVATAR_MAXIMUM_BYTES:
        raise avatar_too_large()
    return AvatarPicture(
        user_id=user_id,
        media_type=_media_type_of(content),
        content=content,
        version=hashlib.sha256(content).hexdigest()[:_VERSION_HEX_CHARACTERS],
        updated_at=at,
    )


def avatar_too_large() -> DmwError:
    """The refusal of a picture above the limit; also raised while it still arrives."""
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"A picture is at most {AVATAR_LIMIT_TEXT}.",
        details={"field": "picture", "maximum_bytes": AVATAR_MAXIMUM_BYTES},
    )


def _media_type_of(content: bytes) -> AvatarMediaType:
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return AvatarMediaType.PNG
    if content.startswith(b"\xff\xd8\xff"):
        return AvatarMediaType.JPEG
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return AvatarMediaType.WEBP
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        "A picture is a PNG, JPEG or WebP image.",
        details={"field": "picture", "rule": "image_type"},
    )
