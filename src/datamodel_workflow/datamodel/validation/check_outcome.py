"""Typed evidence retained beside a step's technical validity summary."""

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.datamodel.validation.models import DatasetCheckReport


class CheckEvidence(FrozenModel):
    dataset_report: DatasetCheckReport | None = None
    evidence_coverage_assessed: bool | None = None
    interpretation_present: bool | None = None
    warnings: tuple[str, ...] = ()


class CheckOutcome(StageReport):
    check_evidence: CheckEvidence | None = None
