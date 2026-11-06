"""Choosing a representation from an `Accept` header (RFC 9110 §12.5.1), and a language from
an `Accept-Language` header (§12.5.4): ranges with q-values. The most specific range that
matches a media type gives its quality (`type/subtype` before `type/*` before `*/*`); `q=0`
excludes it. No library the server already ships offers this (Starlette has no negotiation),
so the parser `prefers_html` used is the one place.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated

from fastapi import Depends, Header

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


def preferred_language(accept_language: str | None) -> str | None:
    """The language an `Accept-Language` header (RFC 9110 §12.5.4) asks for first: its range
    of the highest quality above 0, the first on a tie, lower case, such as `de` or `de-at`;
    `None` without a header, or for `*` alone. Its ranges read as `media_ranges` reads them."""
    if not accept_language:
        return None
    ranges = [r for r in media_ranges(accept_language) if r.quality > 0 and r.media_type != "*"]
    best = max(ranges, key=lambda r: r.quality, default=None)
    return None if best is None else best.media_type


def request_language(accept_language: Annotated[str | None, Header()] = None) -> str | None:
    """The person's language, as the request's `Accept-Language` asks for it first: what a
    content read gives names and descriptions in (processes.md P-21)."""
    return preferred_language(accept_language)


RequestLanguage = Annotated[str | None, Depends(request_language)]
