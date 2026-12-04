"""What one search request asks of the one search, checked before anything is read
(content.md D-16): its page, its hit unit (#218) and its scoring."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from dmw.content.search.ports import SearchScoring, SearchTarget
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.content.search.ports import DocumentMatch


@dataclass(frozen=True, slots=True)
class SearchPage:
    """The hits asked for, `limit` after the first `offset`, within the first `reach`."""

    offset: int
    limit: int
    reach: int

    @property
    def end(self) -> int:
        return self.offset + self.limit

    def next_offset(self, listed: int, total: int) -> int | None:
        """Where the next page starts, or `None` when none can be listed: every hit is,
        or the next lies beyond the search's reach (`content.maximum_listed_items`)."""
        after = self.offset + listed
        return after if listed and after < min(total, self.reach) else None


@dataclass(frozen=True, slots=True)
class FoundPage:
    matches: list[DocumentMatch]
    total: int


def check_unit(
    unit_type: str | None,
    segment_type: str | None,
    target: SearchTarget,
    *,
    labels_alone: bool,
) -> None:
    """A hit unit is found by the words in its text and its context: no other kind of
    segment narrows it, and statements and labels alone find documents (#218)."""
    if unit_type is None:
        return
    if segment_type is not None:
        reason = "A search for one kind of segment finds whole documents; choose one or the other."
    elif target is SearchTarget.STATEMENTS:
        reason = "A search in what the statements say finds whole documents."
    elif labels_alone:
        reason = "A search by labels alone finds whole documents; add words to find units."
    else:
        return
    raise DmwError(ErrorCode.INVALID_VALUE, reason, details={"field": "unit"})


def chosen_scoring(
    requested: SearchScoring | None, commanded: SearchScoring | None
) -> SearchScoring:
    """The request's scoring or the field's `/scoring:`, BM25 if neither names one."""
    if requested is not None and commanded is not None and requested is not commanded:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The search asks for {requested.value} scoring and its field for "
            f"{commanded.value}; name one.",
            details={"field": "scoring"},
        )
    return requested or commanded or SearchScoring.BM25
