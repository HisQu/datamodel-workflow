"""Pure sourced extraction proposal and checked-result contracts."""

from __future__ import annotations

from dataclasses import dataclass

from gta.completion import Message, Usage
from pydantic import Field

from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.generation.context import GenerationTurn
from datamodel_workflow.core.reports import StageReport
from ..generation.stages.modelling import AssertionEvidence
from datamodel_workflow.validation.models import DatasetCheckReport as ContractReport


class ExtractionProposal(FrozenModel):
    """A sourced draft contains instance assertions and proof only."""

    summary: str = Field(min_length=1, max_length=20_000)
    abox: str = Field(max_length=200_000)
    evidence: tuple[AssertionEvidence, ...] = Field(max_length=1_000)


@dataclass(frozen=True)
class ExtractionResult:
    candidate_sha256: str
    run_input_sha256: str
    proposal: ExtractionProposal | None
    report: StageReport
    checker_report: ContractReport | None
    unassessed_cqs: tuple[str, ...]
    interpretation_present: bool
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...]
    usage_by_call: tuple[Usage, ...]
