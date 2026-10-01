"""Bounded, review-only extraction draft stored in thread history."""

from __future__ import annotations

from typing import Literal

from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.generation.context import GenerationTurn
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.text_references import TextSha256
from datamodel_workflow.validation.models import DatasetCheckReport as ContractReport
from .models import ExtractionProposal, ExtractionResult
from .prepared import PreparedExtractionRun


class ExtractionOutput(FrozenModel):
    kind: Literal["extraction"] = "extraction"
    schema_version: Literal[1] = 1
    status: Literal["proposed", "needs_review"]
    candidate_sha256: TextSha256
    run_input_sha256: TextSha256
    proposal: ExtractionProposal | None
    report: StageReport
    checker_report: ContractReport | None
    unassessed_cqs: tuple[str, ...]
    interpretation_present: bool
    turns: tuple[GenerationTurn, ...]


def encode_extraction_result(
    prepared: PreparedExtractionRun,
    result: ExtractionResult,
) -> ExtractionOutput:
    if (
        result.candidate_sha256 != prepared.candidate.candidate_sha256
        or result.run_input_sha256 != prepared.input_sha256
    ):
        raise IntegrityViolation("extraction result belongs to another frozen run")
    output = ExtractionOutput(
        status="proposed" if result.report.valid else "needs_review",
        candidate_sha256=result.candidate_sha256,
        run_input_sha256=result.run_input_sha256,
        proposal=result.proposal,
        report=result.report,
        checker_report=result.checker_report,
        unassessed_cqs=result.unassessed_cqs,
        interpretation_present=result.interpretation_present,
        turns=result.turns,
    )
    if len(output.model_dump_json().encode("utf-8")) > 7 * 1024 * 1024:
        raise IntegrityViolation("extraction draft exceeds the 7 MiB storage budget")
    return output
