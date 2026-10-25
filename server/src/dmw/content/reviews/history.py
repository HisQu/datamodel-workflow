"""Portable historical review evidence. Imported evidence grants no local approval.

Built provisionally, awaiting acceptance (ADR-0027). Account IDs are target mappings;
email and display name remain the recorded attribution, with explicit source proof.
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.content.domain.change_sets import ChangeSetEvent, ChangeSetState
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.reviews.model import ReviewDecisionKind, VersionBump


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class HistoricalActor(_Model):
    display_name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    email_verified: bool = False
    account_id: str | None = None
    mapping: Literal["matched", "invited", "unmatched"] | None = None


class HistoricalItem(_Model):
    kind: ProjectItemKind
    item_id: str


class HistoricalDecision(_Model):
    decision_id: str
    kind: ReviewDecisionKind
    reviewer: HistoricalActor
    reviewed_head: str = Field(pattern=r"^[0-9a-f]{40}$")
    covered_items: tuple[HistoricalItem, ...]
    comment: str
    at: datetime
    reviewer_grants: tuple[str, ...] = ()
    acknowledgement: dict[str, JsonValue] | None = None
    release_note: str = ""
    version_bump: VersionBump | None = None


class HistoricalTransition(_Model):
    event: ChangeSetEvent
    actor: HistoricalActor
    at: datetime
    reason: str


class ReviewHistory(_Model):
    source_change_set_id: str
    reviewed_head: str = Field(pattern=r"^[0-9a-f]{40}$")
    state: ChangeSetState
    author: HistoricalActor
    opened_at: datetime
    transitions: tuple[HistoricalTransition, ...]
    decisions: tuple[HistoricalDecision, ...]

    def portable(self) -> ReviewHistory:
        """Drop target IDs when exporting; preserve original attribution and heads."""

        def actor(value: HistoricalActor) -> HistoricalActor:
            return value.model_copy(update={"account_id": None, "mapping": None})

        return self.model_copy(
            update={
                "author": actor(self.author),
                "transitions": tuple(
                    t.model_copy(update={"actor": actor(t.actor)}) for t in self.transitions
                ),
                "decisions": tuple(
                    d.model_copy(update={"reviewer": actor(d.reviewer)}) for d in self.decisions
                ),
            }
        )
