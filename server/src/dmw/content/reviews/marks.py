"""Review marks: a reviewer's verdict on one unit at one head (curation-ui.md CU-5).

A mark never counts as approval; R-1's decisions do. It names the head and the unit's
digest there, and still counts at a later head where the unit's digest is the same, so
only units that really changed lose their marks.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Mapping, Sequence
    from datetime import datetime

    from dmw.content.discussions.model import CommentId
    from dmw.content.reviews.units import ReviewUnit
    from dmw.kernel.ids import ChangeSetId, UserId
    from dmw.kernel.refs import GitObjectId


class MarkVerdict(StrEnum):
    OK = "ok"
    NEEDS_CHANGE = "needs_change"


@dataclass(frozen=True, slots=True)
class MarkHistoryEntry:
    verdict: MarkVerdict | None
    """`None`: the mark was cleared."""
    head: GitObjectId
    at: datetime


@dataclass(frozen=True, slots=True)
class ReviewMark:
    """`content_review_marks`: one per change set, reviewer and unit, with its history."""

    change_set_id: ChangeSetId
    reviewer: UserId
    unit_key: str
    verdict: MarkVerdict | None
    """`None` once cleared; the history keeps what it was."""
    comment_id: CommentId | None
    """For `needs_change`: the note, as a comment on the unit's subject (R-7)."""
    head: GitObjectId
    unit_digest: str
    at: datetime
    history: tuple[MarkHistoryEntry, ...]


@dataclass(frozen=True, slots=True)
class MarkView:
    mark: ReviewMark
    current: bool
    """It counts at the shown head: made there, or the unit's digest is the same."""


def current_marks(
    marks: Sequence[ReviewMark], units: Mapping[str, ReviewUnit], head: GitObjectId
) -> tuple[MarkView, ...]:
    """The set marks, each with whether it still counts at `head`."""
    views = []
    for mark in marks:
        if mark.verdict is None:
            continue
        unit = units.get(mark.unit_key)
        current = unit is not None and (mark.head == head or mark.unit_digest == unit.digest)
        views.append(MarkView(mark=mark, current=current))
    return tuple(views)
