"""The picture rule (F14): PNG, JPEG or WebP by their first bytes, at most 2 MB."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from dmw.accounts.domain.avatars import avatar_picture
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import UserId
from dmw.kernel.images import PictureMediaType

AT = datetime(2026, 10, 27, tzinfo=UTC)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 32
WEBP = b"RIFF\x24\x00\x00\x00WEBPVP8 " + b"\x00" * 32
TWO_MEGABYTES = 2_097_152  # F14's "at most 2 MB", in binary megabytes


@pytest.mark.parametrize(
    ("content", "media_type"),
    [(PNG, PictureMediaType.PNG), (JPEG, PictureMediaType.JPEG), (WEBP, PictureMediaType.WEBP)],
)
def test_the_type_comes_from_the_first_bytes(content: bytes, media_type: PictureMediaType) -> None:
    assert avatar_picture(UserId.generate(), content, at=AT).media_type is media_type


@pytest.mark.parametrize(
    "content",
    [b"", b"<svg xmlns='http://www.w3.org/2000/svg'/>", b"GIF89a" + b"\x00" * 32, b"RIFF0000WAVE"],
)
def test_anything_else_is_refused(content: bytes) -> None:
    with pytest.raises(DmwError) as refused:
        avatar_picture(UserId.generate(), content, at=AT)
    assert refused.value.code is ErrorCode.INVALID_VALUE


def test_two_megabytes_pass_and_one_byte_more_is_refused() -> None:
    padding = TWO_MEGABYTES - len(PNG)
    assert avatar_picture(UserId.generate(), PNG + b"\x00" * padding, at=AT).content
    with pytest.raises(DmwError) as refused:
        avatar_picture(UserId.generate(), PNG + b"\x00" * (padding + 1), at=AT)
    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED


def test_the_version_follows_the_content() -> None:
    user_id = UserId.generate()
    first = avatar_picture(user_id, PNG, at=AT)
    assert avatar_picture(user_id, PNG, at=AT).version == first.version
    assert avatar_picture(user_id, JPEG, at=AT).version != first.version
