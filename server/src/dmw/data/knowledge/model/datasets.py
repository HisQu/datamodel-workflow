"""Datasets and their immutable versions (K-5)."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Final

from pydantic import Field, StringConstraints

from dmw.data.knowledge.graphs.mapping import ProvenanceMapping
from dmw.data.knowledge.model.curation import CurationDecision
from dmw.data.knowledge.model.values import (
    CurationDecisionIdText,
    DatasetIdText,
    Digest,
    KnowledgeModel,
)
from dmw.kernel.reference_texts import ProjectIdText, ThreadEntryRefText, UserIdText

SPDX_LICENCE_BASE: Final = "https://spdx.org/licenses/"
_LICENCE_PATTERN: Final = r"^(?:[A-Za-z0-9][A-Za-z0-9.+-]{0,63}|https?://[^\s<>\"{}|\\^`]{1,500})$"

Licence = Annotated[str, StringConstraints(pattern=_LICENCE_PATTERN)]
"""An SPDX licence identifier, such as `CC-BY-4.0`, or the IRI of a licence (NFR-2)."""
Keyword = Annotated[str, StringConstraints(min_length=1, max_length=100, strip_whitespace=True)]


def licence_iri(licence: str) -> str:
    """The IRI a licence is named by in RDF: SPDX's page for an SPDX identifier."""
    return licence if licence.startswith(("http://", "https://")) else SPDX_LICENCE_BASE + licence


class DatasetMetadata(KnowledgeModel):
    title: Annotated[str, StringConstraints(min_length=1, max_length=200, strip_whitespace=True)]
    description: Annotated[str, StringConstraints(max_length=20_000)]
    licence: Licence
    keywords: tuple[Keyword, ...] = Field(max_length=50)


class DatasetRecord(KnowledgeModel):
    """A dataset: the metadata its next version will carry, and how far it has come."""

    dataset_id: DatasetIdText
    project_id: ProjectIdText
    metadata: DatasetMetadata
    created_by: UserIdText
    created_at: datetime
    updated_at: datetime
    latest_version: Annotated[int, Field(ge=0)]
    """0 until the first version."""


class DatasetMember(KnowledgeModel):
    extraction: ThreadEntryRefText
    assertion_digest: Digest
    provenance_digest: Digest
    accepted_by: CurationDecisionIdText
    """The curation decision that accepted it."""


class DatasetRelease(KnowledgeModel):
    """What a dataset version holds: everything its package is built from."""

    dataset_id: DatasetIdText
    number: Annotated[int, Field(ge=1)]
    project_id: ProjectIdText
    metadata: DatasetMetadata
    members: tuple[DatasetMember, ...]
    """Sorted by extraction reference."""
    decisions: tuple[CurationDecision, ...]
    """The decisions that accepted the members, in member order."""
    mapping: ProvenanceMapping
    iri_base: str
    created_by: UserIdText
    created_at: datetime


class DatasetVersion(KnowledgeModel):
    """An immutable release (invariant 4): nothing here ever changes."""

    release: DatasetRelease
    package_digest: Digest
    """Of the canonical N-Quads package."""
    package_quads: Annotated[int, Field(ge=0)]
