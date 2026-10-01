"""In-memory results shared by the modelling engine and durable output codec."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from gta.completion import Message, Usage

from datamodel_workflow.generation.context import AnnotationDraft, GenerationTurn
from datamodel_workflow.core.reports import StageReport
from .modelling_checks import CandidateCheck
from .modelling_inputs import StageProposal


@dataclass(frozen=True)
class ModellingStageResult:
    stage_id: str
    proposal: StageProposal | AnnotationDraft | None
    report: StageReport
    turns: tuple[GenerationTurn, ...]
    transcript: tuple[Message, ...]
    usage_by_call: tuple[Usage, ...]
    candidate: CandidateCheck | None = None
    source_id: str | None = None


@dataclass(frozen=True)
class ModellingResult:
    status: Literal["proposed", "needs_review", "paused"]
    stages: tuple[ModellingStageResult, ...]
