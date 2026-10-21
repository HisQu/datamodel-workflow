"""The impact report of a corpus change set: what rests on the documents it changes
(Q-115 (b), M3-3). Reading needs `read_project` in the corpus's project, like the change set.

No `from __future__ import annotations`: FastAPI reads route annotations at runtime.
"""

from typing import Self

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from dmw.accounts import Action
from dmw.api.routes.content.dependencies import CONTENT_READ_RESPONSES, Caller
from dmw.content import ImpactReport
from dmw.kernel.anchor_impact import AnchorImpact
from dmw.kernel.ids import ChangeSetId

impact_router = APIRouter(tags=["corpus change sets"])


class _Body(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class ImpactFindingBody(_Body):
    module: str
    kind: str
    identifier: str
    anchor: str
    quote: str | None
    impact: AnchorImpact
    new_span: tuple[int, int] | None


class ImpactReportBody(_Body):
    change_set_id: str
    head: str
    documents_changed: int
    counts: dict[AnchorImpact, int]
    findings: list[ImpactFindingBody]

    @classmethod
    def of(cls, report: ImpactReport) -> Self:
        return cls(
            change_set_id=str(report.change_set_id),
            head=str(report.head),
            documents_changed=report.documents_changed,
            counts=report.counts,
            findings=[
                ImpactFindingBody(
                    module=finding.dependent.module,
                    kind=finding.dependent.kind,
                    identifier=finding.dependent.identifier,
                    anchor=str(finding.dependent.anchor),
                    quote=finding.dependent.quote,
                    impact=finding.impact,
                    new_span=finding.new_span,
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
