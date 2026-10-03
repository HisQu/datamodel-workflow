"""Snapshot rejection, frozen integrity and upstream verification failures."""

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest


class SnapshotBuildError(InvalidRequest):
    """A supplied ontology composition violates a snapshot rule."""


class SnapshotIntegrityError(IntegrityViolation):
    """Frozen content or identity disagrees with its owning contract."""


class SnapshotSourceError(RuntimeError):
    """An upstream response or freshness check failed verification."""

    def __init__(self, message: str, *, code: str) -> None:
        super().__init__(message)
        self.code = code


class StaleSnapshotError(SnapshotSourceError):
    """Current head was not verified for an operation requiring freshness."""


class MovedTagError(StaleSnapshotError):
    """A release tag no longer points at its first observed commit."""


class LinkedDataRetrievalError(ValueError):
    """A document was unavailable or unsafe to retrieve; not an ontology defect."""
