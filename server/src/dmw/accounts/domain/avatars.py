"""A person's picture (F14), shown wherever their avatar is.

What a picture may be is the kernel's one rule (`dmw.kernel.images`); this module adds what
makes it a person's picture: one per account, named by a version of its content.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.images import PictureMediaType, picture_media_type

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.kernel.ids import UserId

_VERSION_HEX_CHARACTERS: Final = 16


@dataclass(frozen=True, slots=True, kw_only=True)
class AvatarPicture:
    user_id: UserId
    media_type: PictureMediaType
    content: bytes
    version: str
    """Names this content: it changes with every new picture, so a URL with it can be
    cached for good."""
    updated_at: datetime


def avatar_picture(user_id: UserId, content: bytes, *, at: datetime) -> AvatarPicture:
    """The picture `content` would be; refused as `picture_media_type` refuses."""
    return AvatarPicture(
        user_id=user_id,
        media_type=picture_media_type(content),
        content=content,
        version=hashlib.sha256(content).hexdigest()[:_VERSION_HEX_CHARACTERS],
        updated_at=at,
    )
