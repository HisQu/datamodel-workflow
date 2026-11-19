"""Pictures over HTTP, one way for every picture DMW takes and serves: a person's (F14) and a
problem report's (F13).

A picture arrives as the request's body, its bytes alone, read only up to the kernel's limit
(`dmw.kernel.images`), which then says what it is from its first bytes. It goes out with its
own media type, as an image and never as a page: `security_headers` adds `nosniff` and the
API's content policy to every response.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.api.problem_responses import problem_response_documentation
from dmw.api.request_body import bounded_body
from dmw.kernel.images import (
    PICTURE_LIMIT_TEXT,
    PICTURE_MAXIMUM_BYTES,
    PictureMediaType,
    picture_too_large,
)

if TYPE_CHECKING:
    from starlette.requests import Request

KEPT_FOR_GOOD: Final = "private, max-age=31536000, immutable"
"""For a picture whose address names exactly its content."""
PICTURE_REQUEST_BODY: Final[dict[str, object]] = {
    "required": True,
    "content": {
        media_type.value: {"schema": {"type": "string", "format": "binary"}}
        for media_type in PictureMediaType
    },
}
PICTURE_UPLOAD_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    413: problem_response_documentation(f"`content_limit_exceeded`: above {PICTURE_LIMIT_TEXT}."),
    422: problem_response_documentation("`invalid_value`: not a PNG, JPEG or WebP image."),
}
PICTURE_RESPONSE: Final[dict[str, object]] = {
    "content": {media_type.value: {} for media_type in PictureMediaType},
    "description": "The picture.",
}


async def picture_body(request: Request) -> bytes:
    """The request's body, refused as soon as it passes the limit, so a large upload is never
    held in memory whole."""
    content = await bounded_body(request, PICTURE_MAXIMUM_BYTES)
    if content is None:
        raise picture_too_large()
    return content
