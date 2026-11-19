"""Curation of extraction results (K-1): a curator accepts a proposal into the knowledge
data or rejects it. Decisions are append-only; the state follows the machine.

A curator decides in the result's acceptance step, "Accept the knowledge data" (ADR-0026
slice 3a, D3): exactly one Thread step decides a result, the first one asked for it, and
each decision carries the key of the Thread answer that made it, so an answer repeated
after a stop decides once."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum, unique
from typing import Annotated, Final, Self

from pydantic import Field, StringConstraints, model_validator

from dmw.data.knowledge.domain.facts import ExtractionFacts
from dmw.data.knowledge.domain.values import (
    CurationDecisionIdText,
    Digest,
    KnowledgeModel,
    ShortText,
)
from dmw.kernel.reference_texts import ResultKeyText, ThreadIdText, UserIdText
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


class BulkMark(KnowledgeModel):
    """One decision a curator gave several results together (#100): each result's own
    decision carries it, so the group is told apart from single decisions, also after a
    retry. Decided by the orchestrator on Johannes's delegation of 19 Nov; built
    provisionally, awaiting acceptance. Read since the skip record's first cut, before any
    server writes it, so a rollback to that cut still reads it."""

    bulk_id: ShortText
    """The key of the one request that gave the decision, as its client sent it; a retry
    sends it again. Its format is the request's, checked where the request arrives."""
    size: Annotated[int, Field(ge=2)]
    """How many results the decision was given to."""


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
    answer_key: str | None = Field(default=None, exclude_if=lambda value: value is None)
    """The key of the Thread answer that made it; `None` for a decision no step answered
    (a supersede, or one recorded before the acceptance step)."""
    bulk: BulkMark | None = Field(default=None, exclude_if=lambda value: value is None)
    """Given to several results together (#100); absent on a single decision."""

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


class AcceptanceSubject(KnowledgeModel):
    """The one Thread step that decides a result (ADR-0026-D3): the first acceptance step
    asked for it claims it; any other Thread, a fork included, shows the result read-only.
    Module C names the Thread and step; D stores them without reading."""

    thread_id: ThreadIdText
    step_key: str
    claimed_at: datetime

    def is_step(self, thread_id: str, step_key: str) -> bool:
        return self.thread_id == thread_id and self.step_key == step_key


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
    acceptance_subject: AcceptanceSubject | None = None
    """The step that decides it, once one was asked for it."""

    def decision_of_answer(self, answer_key: str) -> CurationDecision | None:
        """The decision a Thread answer already made, if it made one."""
        return next((d for d in self.decisions if d.answer_key == answer_key), None)

    @property
    def acceptance(self) -> CurationDecision | None:
        """The decision that accepted it, while it is accepted."""
        if self.state is not CurationState.ACCEPTED:
            return None
        return next(d for d in reversed(self.decisions) if d.kind is CurationDecisionKind.ACCEPT)
