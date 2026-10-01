"""Bounded lexical discovery over immutable revisions and effective current heads."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

from .config import CorpusSearchPolicy
from .models import CorpusScope, SourceRevision

OmissionReason = Literal[
    "candidate_cap",
    "source_limit",
    "segment_limit",
    "total_limit",
    "result_limit",
]


@dataclass(frozen=True)
class CurrentSearchHit:
    source: SourceRevision
    score: float


@dataclass(frozen=True)
class CurrentSearchPage:
    """Count only effective-current matches considered inside the bounded index scan."""

    hits: tuple[CurrentSearchHit, ...]
    visibility_version: int
    candidate_count: int
    candidate_cap: int
    incomplete: bool
    omission_reasons: tuple[OmissionReason, ...]


def _omission(
    source: SourceRevision,
    policy: CorpusSearchPolicy,
    *,
    total_characters: int,
    result_count: int,
    limit: int,
) -> OmissionReason | None:
    characters = len(source.text)
    if characters > policy.max_source_characters:
        return "source_limit"
    if (
        sum(bool(section) for section in source.sections)
        > policy.max_segments_per_result
    ):
        return "segment_limit"
    if total_characters + characters > policy.max_total_discovered_characters:
        return "total_limit"
    if result_count >= limit:
        return "result_limit"
    return None


class CurrentCorpusSearch(Protocol):
    async def __call__(
        self,
        scope: CorpusScope,
        query: str,
        *,
        limit: int,
        policy: CorpusSearchPolicy,
    ) -> CurrentSearchPage: ...
