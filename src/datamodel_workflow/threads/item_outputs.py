"""Concrete thread draft outputs, shared by stored bodies and public schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from ..extraction.output import ExtractionOutput
from datamodel_workflow.generation.context import AnnotationDraft, GenerationTurn
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.reports import StageReport
from ..generation.modelling_output import ModellingOutput
from datamodel_workflow.core.text_references import ReferenceId


class AnnotationOutput(FrozenModel):
    draft: AnnotationDraft | None
    report: StageReport
    section_spans: tuple[tuple[int, int], ...] = Field(min_length=1)
    status: Literal["valid", "needs_review"] | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    turns: tuple[GenerationTurn, ...] = Field(
        default=(), exclude_if=lambda value: not value
    )
    copied_from: ReferenceId | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

    @property
    def kind(self) -> Literal["annotation"]:
        return "annotation"


DraftContent = AnnotationOutput | ModellingOutput | ExtractionOutput
