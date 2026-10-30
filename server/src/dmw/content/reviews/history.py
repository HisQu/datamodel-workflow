"""Portable historical review evidence. Imported evidence grants no local approval.

Built provisionally, awaiting acceptance (ADR-0027). Account IDs are target mappings;
email and display name remain the recorded attribution, with explicit source proof.
"""

from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue

from dmw.content.domain.change_sets import ChangeSetEvent, ChangeSetState
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.reviews.model import ReviewDecisionKind
from dmw.content.versions.semantic_versions import VersionBump

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.reviews.model import MergeAcknowledgement, ReviewDecision

type ActorMapping = Literal["matched", "invited", "unmatched"]
"""How a recorded actor maps to an account here: a verified match, a passwordless
placeholder still awaiting its owner's proof, or no account."""


class _Model(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class HistoricalActor(_Model):
    display_name: str = Field(min_length=1)
    email: str = Field(min_length=1)
    email_verified: bool = False
    account_id: str | None = None
    mapping: ActorMapping | None = None

    @property
    def normalised_email(self) -> str:
        """Spelling-normalised, without provider-specific alias assumptions."""
        return self.email.strip().lower()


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

    @classmethod
    def of(cls, decision: ReviewDecision, reviewer: HistoricalActor) -> HistoricalDecision:
        """A local decision as portable evidence, attributed to `reviewer`."""
        return cls(
            decision_id=str(decision.decision_id),
            kind=decision.kind,
            reviewer=reviewer,
            reviewed_head=str(decision.reviewed_head),
            covered_items=tuple(
                HistoricalItem(kind=item.kind, item_id=str(item.item_id))
                for item in sorted(
                    decision.covered_items, key=lambda item: (item.kind.value, str(item.item_id))
                )
            ),
            comment=decision.comment,
            at=decision.at,
            reviewer_grants=decision.reviewer_grants,
            acknowledgement=(
                None
                if decision.acknowledgement is None
                else _acknowledgement(decision.acknowledgement)
            ),
            release_note=decision.release.note if decision.release is not None else "",
            version_bump=decision.release.version_bump if decision.release is not None else None,
        )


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

    def actors(self) -> tuple[HistoricalActor, ...]:
        """Every attribution: author, transition actors and reviewers."""
        return (
            self.author,
            *(t.actor for t in self.transitions),
            *(d.reviewer for d in self.decisions),
        )

    def with_actors(self, actor: Callable[[HistoricalActor], HistoricalActor]) -> ReviewHistory:
        """The same evidence with every attribution replaced by `actor(attribution)`."""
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

    def portable(self) -> ReviewHistory:
        """Drop target IDs when exporting; preserve original attribution and heads."""
        return self.with_actors(
            lambda actor: actor.model_copy(update={"account_id": None, "mapping": None})
        )


def _acknowledgement(acknowledgement: MergeAcknowledgement) -> dict[str, JsonValue]:
    findings = acknowledgement.open_findings
    return {
        "check_run_id": (
            None if acknowledgement.check_run_id is None else str(acknowledgement.check_run_id)
        ),
        "conflict_check_id": (
            None
            if acknowledgement.conflict_check_id is None
            else str(acknowledgement.conflict_check_id)
        ),
        "note": acknowledgement.note,
        "open_findings": {
            "check_run_missing": findings.check_run_missing,
            "failing_check_ids": list(findings.failing_check_ids),
            "not_runnable_check_ids": list(findings.not_runnable_check_ids),
            "conflict_check_missing": findings.conflict_check_missing,
            "conflict_finding_count": findings.conflict_finding_count,
            "open_candidate_count": findings.open_candidate_count,
            "unchecked_question_ids": list(findings.unchecked_question_ids),
            "needs_acknowledgement": findings.any,
        },
    }
