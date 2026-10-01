"""Public source revisions and reviewed derivative projections."""

from pydantic import BaseModel

from ..corpus.derivatives import (
    LINES_RECIPE,
    DerivativeSummary,
    ReviewedDerivative,
    SegmentationProposal,
    SegmentationRecipe,
)
from ..corpus.models import SourceRevision, SourceRevisionSummary
from datamodel_workflow.core.text_references import DocumentRef


class SourceView(BaseModel):
    revision: SourceRevision
    current: DocumentRef
    original: DocumentRef
    can_edit: bool
    activated: bool
    derivative_recipes: tuple[SegmentationRecipe, ...] = (LINES_RECIPE,)


class SourceHistory(BaseModel):
    items: list[SourceRevisionSummary]
    next_before: str | None


class SourcePreview(BaseModel):
    diff: str
    current: DocumentRef | None


class DerivativePreview(BaseModel):
    proposal: SegmentationProposal
    current: DocumentRef


class DerivativeView(BaseModel):
    derivative: ReviewedDerivative
    current_source: bool


class DerivativeSummaryView(BaseModel):
    derivative: DerivativeSummary
    current_source: bool


class DerivativePage(BaseModel):
    items: list[DerivativeSummaryView]
    next_before: str | None
