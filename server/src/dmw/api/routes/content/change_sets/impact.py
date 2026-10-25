"""The impact report of a corpus change set: what rests on the documents it changes
(Q-115 (b), M3-3). Reading needs `read_project` in the corpus's project, like the change set.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from datetime import datetime
from typing import Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import (
    CONTENT_READ_RESPONSES,
    CONTENT_WRITE_RESPONSES,
    Caller,
)
from dmw.content.public.reviews import ImpactDecision, ImpactDecisionKind, ImpactDecisionRequest
from dmw.content.public.services import ImpactReport
from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.ids import ChangeSetId

impact_router = APIRouter(tags=["corpus change sets"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ImpactDecisionBody(_Body):
    change_set_id: str
    module: str
    kind: str
    identifier: str
    anchor: str
    impact: AnchorImpact
    decision: ImpactDecisionKind
    new_anchor: str | None
    new_span: tuple[int, int] | None
    decided_by: str
    decided_at: datetime
    note: str

    @classmethod
    def of(cls, decision: ImpactDecision) -> Self:
        return cls(
            change_set_id=str(decision.change_set_id),
            module=decision.module,
            kind=decision.kind,
            identifier=decision.identifier,
            anchor=decision.anchor,
            impact=decision.impact,
            decision=decision.decision,
            new_anchor=decision.new_anchor,
            new_span=decision.new_span,
            decided_by=str(decision.decided_by),
            decided_at=decision.decided_at,
            note=decision.note,
        )


class ImpactDecisionInput(_Body):
    identifier: str = Field(min_length=1)
    decision: ImpactDecisionKind
    note: str = Field(default="", max_length=2000)


class ImpactDecisionsBody(_Body):
    decisions: list[ImpactDecisionInput] = Field(min_length=1)


class ImpactFindingBody(_Body):
    module: str
    kind: str
    identifier: str
    anchor: str
    quote: str | None
    impact: AnchorImpact
    new_span: tuple[int, int] | None
    decision: ImpactDecisionBody | None
    bulk_carry_forward_eligible: bool


class ImpactReportBody(_Body):
    change_set_id: str
    head: str
    documents_changed: int
    counts: dict[AnchorImpact, int]
    findings: list[ImpactFindingBody]
    undecided: int

    @classmethod
    def of(cls, report: ImpactReport) -> Self:
        eligible = {
            (f.dependent.module, f.dependent.kind, f.dependent.identifier)
            for f in report.bulk_carry_forward
        }
        return cls(
            change_set_id=str(report.change_set_id),
            head=str(report.head),
            documents_changed=report.documents_changed,
            counts=report.counts,
            undecided=report.undecided,
            findings=[
                ImpactFindingBody(
                    module=finding.dependent.module,
                    kind=finding.dependent.kind,
                    identifier=finding.dependent.identifier,
                    anchor=str(finding.dependent.anchor),
                    quote=finding.dependent.quote,
                    impact=finding.impact,
                    new_span=finding.new_span,
                    decision=ImpactDecisionBody.of(finding.decision) if finding.decision else None,
                    bulk_carry_forward_eligible=(
                        finding.dependent.module,
                        finding.dependent.kind,
                        finding.dependent.identifier,
                    )
                    in eligible,
                )
                for finding in report.findings
            ],
        )


@impact_router.get(
    "/content/corpus-change-sets/{change_set_id}/impact",
    summary="What rests on the changed documents: unchanged, moved, changed or removed",
    responses=CONTENT_READ_RESPONSES,
)
async def read_impact(change_set_id: str, caller: Caller) -> ImpactReportBody:
    change_set = ChangeSetId.parse(change_set_id)
    record, corpus = await caller.content.corpus_change_sets.corpus_change_set(change_set)
    await caller.require(Action.READ_PROJECT, corpus.project_id)
    return ImpactReportBody.of(await caller.content.impact.report(record.change_set_id))


@impact_router.post(
    "/content/corpus-change-sets/{change_set_id}/impact/decisions",
    summary="Record a curator's decisions on the merged import's impact",
    responses=CONTENT_WRITE_RESPONSES,
)
async def decide_impact(
    change_set_id: str, body: ImpactDecisionsBody, caller: Caller
) -> list[ImpactDecisionBody]:
    """Curators decide; built provisionally, awaiting acceptance."""
    change_set = ChangeSetId.parse(change_set_id)
    _, corpus = await caller.content.corpus_change_sets.corpus_change_set(change_set)
    await caller.require_corpus_curation(corpus.project_id, corpus.collection_id)
    recorded = await caller.content.impact.decide(
        change_set,
        [ImpactDecisionRequest(d.identifier, d.decision, d.note) for d in body.decisions],
        caller.principal.user_id,
    )
    return [ImpactDecisionBody.of(d) for d in recorded]


@impact_router.post(
    "/content/corpus-change-sets/{change_set_id}/impact/carry-forward",
    summary="Carry forward every undecided unchanged or moved anchor",
    responses=CONTENT_WRITE_RESPONSES,
)
async def carry_forward_impact(change_set_id: str, caller: Caller) -> list[ImpactDecisionBody]:
    """The one bulk curator decision; built provisionally, awaiting acceptance."""
    change_set = ChangeSetId.parse(change_set_id)
    _, corpus = await caller.content.corpus_change_sets.corpus_change_set(change_set)
    await caller.require_corpus_curation(corpus.project_id, corpus.collection_id)
    recorded = await caller.content.impact.carry_forward_easy(change_set, caller.principal.user_id)
    return [ImpactDecisionBody.of(d) for d in recorded]
