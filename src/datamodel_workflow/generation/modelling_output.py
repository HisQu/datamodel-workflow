from __future__ import annotations
from typing import Literal
from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport as ContractReport,
)
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.design.proposals import ProposedQuestion


class DurableRdfFile(FrozenModel):
    path: str
    format: Literal["turtle", "nt"]
    sha256: str
    content: str


class DurablePatch(FrozenModel):
    additions_nt: str
    removals_nt: str


class DurableCandidate(FrozenModel):
    modules: tuple[DurableRdfFile, ...]
    shape_modules: tuple[DurableRdfFile, ...]
    shapes: DurableRdfFile | None
    tbox_patch: DurablePatch | None
    shape_patch: DurablePatch | None
    contract_report: ContractReport | None
    evidence_coverage_assessed: bool
    warnings: tuple[str, ...]


class DurableRound(FrozenModel):
    response_index: int
    report: StageReport


class AssistantSummary(FrozenModel):
    stage_id: str
    source_id: str | None
    provider: str
    model: str
    text: str
    text_origin: Literal["proposal_summary", "raw_response"]
    truncated: bool = False


class CQChange(FrozenModel):
    kind: Literal["added", "revised", "dropped"]
    question_id: str
    previous: ProposedQuestion | None = None
    current: ProposedQuestion | None = None
    rationale: str | None = None
    rationale_source: Literal["proposal", "none"] = "none"
