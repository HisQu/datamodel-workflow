"""Convert shared offline contract sections into proposal feedback."""

from __future__ import annotations

from datamodel_workflow.datamodel.validation.models import (
    DatasetCheckReport as ContractReport,
)
from datamodel_workflow.core.reports import Issue


def contract_issues(report: ContractReport) -> tuple[Issue, ...]:
    sections = {
        name: getattr(report, name)
        for name in (
            "syntax",
            "vocabulary",
            "shape_syntax",
            "shacl",
            "catalogue",
            "robot",
        )
    }
    for cq in report.cqs:
        sections[f"cq.{cq.cq_id}.execution"] = cq.execution
        sections[f"cq.{cq.cq_id}.comparison"] = cq.comparison
    for fixture in report.regressions:
        sections[f"regression.{fixture.fixture_id}.shacl"] = fixture.shacl
        for cq in fixture.cqs:
            sections[f"regression.{fixture.fixture_id}.{cq.cq_id}.execution"] = (
                cq.execution
            )
            sections[f"regression.{fixture.fixture_id}.{cq.cq_id}.comparison"] = (
                cq.comparison
            )
    issues = tuple(
        Issue(
            code="contract_check_failed",
            location=name,
            message="; ".join((section.detail, *section.issues)),
        )
        for name, section in sections.items()
        if section.status in {"failed", "unavailable"}
    )
    return issues + tuple(
        Issue(
            code=evidence.code or "contract_check_failed",
            location=f"store.{evidence.operation}.{index}",
            message="; ".join((evidence.outcome.detail, *evidence.outcome.issues)),
        )
        for index, evidence in enumerate(report.store_evidence)
        if evidence.outcome.blocking
    )
