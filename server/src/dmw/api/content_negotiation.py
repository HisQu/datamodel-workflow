"""Choosing a representation from an `Accept` header (RFC 9110 §12.5.1): media ranges with
q-values. The most specific range that matches a media type gives its quality (`type/subtype`
before `type/*` before `*/*`); `q=0` excludes it. No library the server already ships offers
this (Starlette has no negotiation), so the parser `prefers_html` used is the one place.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True, slots=True)
class MediaRange:
    media_type: str
    """Lower case, such as `application/trig`, `application/*` or `*/*`."""
    quality: float


def media_ranges(accept: str) -> tuple[MediaRange, ...]:
    """The ranges of an `Accept` header in their order; a malformed q-value counts as 0."""
    ranges: list[MediaRange] = []
    for entry in accept.split(","):
        media, *parameters = entry.strip().lower().split(";")
        if not media.strip():
            continue
        quality = 1.0
        for parameter in parameters:
            name, _, value = parameter.strip().partition("=")
            if name.strip() == "q":
                try:
                    quality = min(max(float(value), 0.0), 1.0)
                except ValueError:
                    quality = 0.0
        ranges.append(MediaRange(media.strip(), quality))
    return tuple(ranges)


def explicit_quality(ranges: Sequence[MediaRange], media_type: str) -> float:
    """The quality of `media_type` named exactly, ignoring wildcards; 0 if not named."""
    return max((r.quality for r in ranges if r.media_type == media_type), default=0.0)


def quality(ranges: Sequence[MediaRange], media_type: str) -> float | None:
    """The quality the most specific matching range gives `media_type`; `None` if no range
    matches it."""
    main = media_type.split("/", 1)[0]
    for candidate in (media_type, f"{main}/*", "*/*"):
        matching = [r.quality for r in ranges if r.media_type == candidate]
        if matching:
            return max(matching)
    return None


def preferred(accept: str, offered: Sequence[str]) -> str | None:
    """The offered media type the header prefers: the highest quality above 0, the first
    offered on a tie. Without a header, the first offered; `None` if it accepts none."""
    ranges = media_ranges(accept)
    if not ranges:
        return offered[0] if offered else None
    best: tuple[float, str] | None = None
    for media_type in offered:
        given = quality(ranges, media_type)
        if given is not None and given > 0 and (best is None or given > best[0]):
            best = (given, media_type)
    return best[1] if best is not None else None
