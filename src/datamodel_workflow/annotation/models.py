"""Immutable labelled source annotation results."""

from datamodel_workflow.core.models import FrozenModel


class AnnotationEntity(FrozenModel):
    type: str
    value: str
    start: int | None = None
    end: int | None = None


class AnnotationDraft(FrozenModel):
    header: tuple[AnnotationEntity, ...]
    subentries: tuple[tuple[AnnotationEntity, ...], ...]
