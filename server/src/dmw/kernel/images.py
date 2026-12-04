"""The one rule for a picture people upload: a person's picture (F14) and a problem report's
pictures (F13).

A picture is PNG, JPEG or WebP, told apart by its first bytes and never by what the client
claims (no SVG, which can carry script), and at most 2 MB. The browser shrinks before it
uploads, so the rule only refuses what no shrink would send.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

PICTURE_MAXIMUM_BYTES: Final = 2 * 1024 * 1024
PICTURE_LIMIT_TEXT: Final = f"{PICTURE_MAXIMUM_BYTES // (1024 * 1024)} MB"


class PictureMediaType(StrEnum):
    PNG = "image/png"
    JPEG = "image/jpeg"
    WEBP = "image/webp"

    @property
    def extension(self) -> str:
        """The file extension a download of it carries."""
        return {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[self.value]


def picture_media_type(content: bytes) -> PictureMediaType:
    """What `content` is. Raises `CONTENT_LIMIT_EXCEEDED` above the limit and
    `INVALID_VALUE` for anything but PNG, JPEG or WebP."""
    if len(content) > PICTURE_MAXIMUM_BYTES:
        raise picture_too_large()
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return PictureMediaType.PNG
    if content.startswith(b"\xff\xd8\xff"):
        return PictureMediaType.JPEG
    if content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return PictureMediaType.WEBP
    raise DmwError(
        ErrorCode.INVALID_VALUE,
        "A picture is a PNG, JPEG or WebP image.",
        details={"field": "picture", "rule": "image_type"},
    )


def picture_too_large() -> DmwError:
    """The refusal of a picture above the limit; also raised while it still arrives."""
    return DmwError(
        ErrorCode.CONTENT_LIMIT_EXCEEDED,
        f"A picture is at most {PICTURE_LIMIT_TEXT}.",
        details={"field": "picture", "maximum_bytes": PICTURE_MAXIMUM_BYTES},
    )
