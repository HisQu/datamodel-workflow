"""Current corpus reads shared by preparation and accepted-example eligibility."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.core.text_references import DocumentRef, document_reference
from datamodel_workflow.core.source import SourceDocument
from .models import valid_id


@dataclass(frozen=True)
class SourceRecord:
    document_id: str
    revision: str
    sections: tuple[str, ...]


class CorpusSource(Protocol):
    async def read_current_many(
        self,
        document_ids: Sequence[str],
    ) -> dict[str, SourceRecord]: ...


def _resolved(
    record: SourceRecord,
    *,
    project_id: str,
    corpus_id: str,
    max_characters: int | None,
) -> tuple[DocumentRef, tuple[str, ...]]:
    try:
        valid_id(record.revision, "revision")
    except ValueError:
        raise IntegrityViolation("corpus returned an invalid source record") from None
    if not record.sections or any(
        not isinstance(part, str) for part in record.sections
    ):
        raise IntegrityViolation("corpus returned an invalid source record")
    text = "\n".join(record.sections)
    if max_characters is not None and len(text) > max_characters:
        raise InvalidRequest(
            "Selected source exceeds the configured size limit; choose a smaller source.",
            code="corpus.source.size_limit",
        )
    with stored_data_errors():
        return document_reference(
            project_id=project_id,
            corpus_id=corpus_id,
            document_id=record.document_id,
            revision=record.revision,
            text=text,
        ), record.sections


async def load_current_documents(
    source: CorpusSource,
    document_ids: Sequence[str],
    *,
    project_id: str,
    corpus_id: str,
    max_characters: int | None,
) -> dict[str, tuple[DocumentRef, tuple[str, ...]]]:
    """Read bounded current records once; never silently accept extra source IDs."""
    if not 1 <= len(document_ids) <= 10000:
        raise InvalidRequest(
            "select one to 10000 distinct source documents",
            code="corpus.source.selection_count",
        )
    try:
        for identifier in document_ids:
            valid_id(identifier, "document ID")
    except ValueError:
        raise InvalidRequest(
            "select one to 10000 distinct source documents",
            code="corpus.source.invalid_id",
        ) from None
    if len(set(document_ids)) != len(document_ids):
        raise InvalidRequest(
            "select one to 10000 distinct source documents",
            code="corpus.source.duplicate_id",
        )
    records = await source.read_current_many(document_ids)
    if set(records) - set(document_ids):
        raise IntegrityViolation("corpus returned an unrequested source")
    if any(identifier != record.document_id for identifier, record in records.items()):
        raise IntegrityViolation("corpus returned a mismatched source ID")
    return {
        identifier: _resolved(
            record,
            project_id=project_id,
            corpus_id=corpus_id,
            max_characters=max_characters,
        )
        for identifier, record in records.items()
    }


async def accepted_current_texts(
    source: CorpusSource,
    accepted: Sequence[DocumentRef],
    *,
    project_id: str,
    corpus_id: str,
) -> dict[DocumentRef, str]:
    """Only currently matching accepted revisions are eligible as examples."""
    if len(accepted) > 10000:
        raise InvalidRequest(
            "accepted source batch exceeds 10000 documents",
            code="corpus.source.accepted_batch_limit",
        )
    scoped = tuple(
        reference
        for reference in accepted
        if reference.project_id == project_id and reference.corpus_id == corpus_id
    )
    if not scoped:
        return {}
    current = await load_current_documents(
        source,
        sorted({reference.document_id for reference in scoped}),
        project_id=project_id,
        corpus_id=corpus_id,
        max_characters=None,
    )
    expected = set(scoped)
    return {
        document: "\n".join(sections)
        for document, sections in current.values()
        if document in expected
    }


def literal_document_id(document_id: str) -> str:
    """Preserve source IDs for adapters with no aliases."""
    return document_id


def merge_evidence_sources(
    prepared: tuple[SourceDocument, ...],
    discovered: tuple[SourceDocument, ...],
) -> tuple[SourceDocument, ...]:
    """Deduplicate exact rediscovery without changing primary-source ownership."""
    by_id: dict[str, SourceDocument] = {}
    by_document: dict[DocumentRef, SourceDocument] = {}
    result: list[SourceDocument] = []
    for source in (*prepared, *discovered):
        existing = by_id.get(source.source_id) or by_document.get(source.document)
        if existing is not None:
            if existing != source:
                raise IntegrityViolation(
                    "search source alias or exact revision conflicts"
                )
            continue
        by_id[source.source_id] = source
        by_document[source.document] = source
        result.append(source)
    return tuple(result)
