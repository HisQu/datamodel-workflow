"""The change sets of Runs being erased, and what keeps each (F158 part 3; the erasure of a
Run's scrapped proposals, design note of 4 Nov 08:42). Pure types."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal


class ChangeSetKeep(StrEnum):
    """What keeps a change set, and so the Runs it names, from their erasure."""

    STATE = "state"
    """Not scrapped: open, sent back or merged."""
    REVIEWED_ONLY = "reviewed_only"
    """The Runs only reviewed it."""
    PROPOSED_WITH_OTHERS = "proposed_with_others"
    """Its origin names no entry, or an entry of a Thread outside the Runs."""
    REVIEWED_ELSEWHERE = "reviewed_elsewhere"
    """A Thread outside the Runs claimed its review."""
    DISCUSSED = "discussed"
    """Comments or issues were written in its review: people's words."""
    NOTICES_PENDING = "notices_pending"
    """Its outbox still holds decisions or notices for its Threads."""


@dataclass(frozen=True, slots=True)
class RunChangeSet:
    change_set_id: str
    state: str
    via: Literal["proposed", "reviewed"]
    """Proposed from one of the Runs' entries, or decided by one of their review steps."""
    keeps: tuple[ChangeSetKeep, ...]
    """Empty: module B erases it with the Runs."""
