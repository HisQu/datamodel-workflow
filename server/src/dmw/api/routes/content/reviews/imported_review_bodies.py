"""Response bodies of a seed's historical reviews as a review shows them (ADR-0027): evidence
that never counts as a local approval."""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Self

from pydantic import BaseModel, ConfigDict, Field

from dmw.content.public.reviews import ActorMapping, ReviewDecisionKind

if TYPE_CHECKING:
    from dmw.content.public.reviews import HistoricalActor, ReviewHistory


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ImportedActorBody(_Body):
    display_name: str
    email: str | None = Field(default=None, description="Administrators only.")
    account_id: str | None = Field(
        default=None, description="Administrators only: the account here it maps to."
    )
    mapping: ActorMapping | None = Field(default=None, description="Administrators only.")

    @classmethod
    def of(cls, actor: HistoricalActor, *, with_accounts: bool) -> Self:
        """Others see the display name only: historical actors need not be members here."""
        if not with_accounts:
            return cls(display_name=actor.display_name)
        return cls(
            display_name=actor.display_name,
            email=actor.email,
            account_id=actor.account_id,
            mapping=actor.mapping,
        )


class ImportedDecisionBody(_Body):
    decision_id: str
    kind: ReviewDecisionKind
    reviewer: ImportedActorBody
    reviewed_head: str = Field(description="The original head, from the seed's source.")
    comment: str
    at: datetime


class ImportedReviewBody(_Body):
    """A seed's historical review evidence; it never counts as a local approval."""

    author: ImportedActorBody
    decisions: list[ImportedDecisionBody]

    @classmethod
    def of(cls, history: ReviewHistory, *, with_accounts: bool) -> Self:
        return cls(
            author=ImportedActorBody.of(history.author, with_accounts=with_accounts),
            decisions=[
                ImportedDecisionBody(
                    decision_id=decision.decision_id,
                    kind=decision.kind,
                    reviewer=ImportedActorBody.of(decision.reviewer, with_accounts=with_accounts),
                    reviewed_head=decision.reviewed_head,
                    comment=decision.comment,
                    at=decision.at,
                )
                for decision in history.decisions
            ],
        )
