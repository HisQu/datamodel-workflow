"""Curation of extraction results (K-1): a curator accepts a proposal into the knowledge
data or rejects it. Decisions are append-only; the state follows the machine."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum, unique
from typing import Annotated, Final, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.data.knowledge.domain.facts import ExtractionFacts
from dmw.data.knowledge.domain.result_keys import ResultKeyText
from dmw.data.knowledge.domain.values import CurationDecisionIdText, Digest, KnowledgeModel
from dmw.kernel.reference_texts import UserIdText
from dmw.kernel.state_machine import StateMachine, Transition

MAXIMUM_CURATION_COMMENT: Final = 10_000


@unique
class CurationState(StrEnum):
    PROPOSED = "proposed"
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    SUPERSEDED = "superseded"
    WITHDRAWN = "withdrawn"


@unique
class CurationDecisionKind(StrEnum):
    ACCEPT = "accept"
    REJECT = "reject"
    SUPERSEDE = "supersede"
    WITHDRAW = "withdraw"


CURATION_STATE_MACHINE: Final = StateMachine(
    name="extraction_curation",
    transitions=[
        Transition(CurationState.ACCEPTED, CurationDecisionKind.WITHDRAW, CurationState.WITHDRAWN),
        Transition(CurationState.PROPOSED, CurationDecisionKind.ACCEPT, CurationState.ACCEPTED),
        Transition(CurationState.PROPOSED, CurationDecisionKind.REJECT, CurationState.REJECTED),
        Transition(
            CurationState.PROPOSED, CurationDecisionKind.SUPERSEDE, CurationState.SUPERSEDED
        ),
    ],
)


class CurationDecision(KnowledgeModel):
    decision_id: CurationDecisionIdText
    extraction: ResultKeyText
    kind: CurationDecisionKind
    curator: UserIdText
    comment: Annotated[str, StringConstraints(max_length=MAXIMUM_CURATION_COMMENT)]
    """Markdown; required to reject or withdraw, so the decision always says why."""
    at: datetime
    superseded_by: ResultKeyText | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @model_validator(mode="after")
    def _decision_is_complete(self) -> Self:
        if (
            self.kind in {CurationDecisionKind.REJECT, CurationDecisionKind.WITHDRAW}
            and not self.comment.strip()
        ):
            message = "rejecting or withdrawing needs a comment"
            raise ValueError(message)
        if self.kind is CurationDecisionKind.SUPERSEDE and (
            self.superseded_by is None or not self.comment.strip()
        ):
            message = "superseding needs a reason and the result merged instead"
            raise ValueError(message)
        return self


class GraphDigests(KnowledgeModel):
    """The digests of a result's two graphs under one mapping and IRI base."""

    mapping_version: str
    assertion: Digest
    provenance: Digest
    quads: int


class ExtractionRecord(KnowledgeModel):
    """One extraction result: its facts, never changed, its curation state and the
    decisions that moved it. A decision and its state change are one write."""

    facts: ExtractionFacts
    state: CurationState
    digests: GraphDigests
    """As recorded, with the mapping and IRI base then in force."""
    recorded_at: datetime
    """When module D recorded it."""
    decisions: tuple[CurationDecision, ...]
    """Append-only, oldest first."""

    @property
    def acceptance(self) -> CurationDecision | None:
        """The decision that accepted it, while it is accepted."""
        if self.state is not CurationState.ACCEPTED:
            return None
        return next(d for d in reversed(self.decisions) if d.kind is CurationDecisionKind.ACCEPT)
