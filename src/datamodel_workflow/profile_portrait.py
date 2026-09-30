"""Validate one personal portrait and discard source image metadata."""

from __future__ import annotations

import base64
from io import BytesIO

from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, ConfigDict, Field


class PortraitPolicy(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    max_upload_bytes: int = Field(default=1_000_000, gt=0)
    max_multipart_overhead_bytes: int = Field(default=65_536, gt=0)
    max_source_pixels: int = Field(default=4_000_000, gt=0)
    side_pixels: int = Field(default=192, gt=0)
    jpeg_quality: int = Field(default=85, ge=1, le=95)
    max_stored_bytes: int = Field(default=65_536, gt=0)


class PortraitInputError(ValueError):
    """An explicitly authored portrait rejection safe for the client."""


class PortraitLimitExceeded(PortraitInputError):
    """The source or normalized thumbnail exceeds the profile policy."""


def normalize_portrait(raw: bytes, policy: PortraitPolicy) -> bytes:
    if not raw:
        raise PortraitInputError("portrait_image_invalid")
    if len(raw) > policy.max_upload_bytes:
        raise PortraitLimitExceeded("portrait_upload_too_large")
    try:
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as source:
            if source.width * source.height > policy.max_source_pixels:
                raise PortraitLimitExceeded("portrait_dimensions_too_large")
            source.load()
            thumbnail = ImageOps.fit(
                ImageOps.exif_transpose(source).convert("RGBA"),
                (policy.side_pixels, policy.side_pixels),
            )
            portrait = Image.new("RGB", thumbnail.size, "white")
            portrait.paste(thumbnail, mask=thumbnail.getchannel("A"))
            output = BytesIO()
            portrait.save(output, format="JPEG", quality=policy.jpeg_quality)
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise PortraitInputError("portrait_image_invalid") from None
    encoded = output.getvalue()
    if len(encoded) > policy.max_stored_bytes:
        raise PortraitLimitExceeded("portrait_thumbnail_too_large")
    return encoded


def portrait_data_url(image: bytes | None) -> str | None:
    if image is None:
        return None
    return "data:image/jpeg;base64," + base64.b64encode(image).decode("ascii")
