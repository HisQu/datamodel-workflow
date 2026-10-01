"""Current corpus reads shared by preparation and accepted-example eligibility.

Adapters supply source revisions and ordered text sections. The installed service
owns persistence; callers check project/corpus permission before reading.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
import re
from typing import TYPE_CHECKING, Any, Protocol

from datamodel_workflow.core.content_hash import utf8_sha256
from ..corpus.models import valid_id
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    stored_data_errors,
)
from datamodel_workflow.core.text_references import DocumentRef, document_reference
from .config import ProjectConfig

if TYPE_CHECKING:
    from ..corpus.service import CorpusService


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


class RgCorpusSource:
    """Seed adapter for reconstructed RG_raw text, kept outside the managed store."""

    def __init__(self, collection: Any) -> None:
        self.collection = collection

    @staticmethod
    def normalize_document_id(document_id: str) -> str:
        """Accept RG short IDs at lookup; preserve canonical and other literal IDs."""
        value = document_id.strip()
        if re.fullmatch(r"1[0-9]{7}", value):
            return value
        match = re.fullmatch(r"([0-9]{1,2})\s*/\s*([0-9]{1,5})", value)
        if match is None:
            return document_id
        return f"1{int(match[1]):02d}{int(match[2]):05d}"

    async def read_current_many(
        self,
        document_ids: Sequence[str],
    ) -> dict[str, SourceRecord]:
        identifiers = sorted(set(document_ids))
        requested = set(identifiers)
        if len(identifiers) > 10000:
            raise InvalidRequest(
                "RG source batch exceeds 10000 documents",
                code="corpus.source.rg_batch_limit",
            )
        if not identifiers:
            return {}
        rows = (
            await self.collection.find(
                {"id": {"$in": identifiers}},
                {"id": 1, "header": 1, "subentries": 1},
            )
            .limit(len(identifiers) + 1)
            .to_list(len(identifiers) + 1)
        )
        if len(rows) > len(identifiers):
            raise IntegrityViolation("raw corpus contains duplicate document IDs")
        records: dict[str, SourceRecord] = {}
        for row in rows:
            identifier, header, subentries = (
                row.get("id"),
                row.get("header"),
                row.get("subentries"),
            )
            if (
                not isinstance(identifier, str)
                or identifier not in requested
                or identifier in records
                or not isinstance(header, str)
                or not isinstance(subentries, list)
                or not all(isinstance(part, str) for part in subentries)
            ):
                raise IntegrityViolation(
                    "raw corpus returned an invalid or duplicate source"
                )
            sections = (header, *subentries)
            records[identifier] = SourceRecord(
                identifier,
                utf8_sha256("\n".join(sections)),
                sections,
            )
        return records


def installed_corpus_source(config: ProjectConfig, database: Any) -> CorpusService:
    """Compose managed revisions with an explicitly installed seed adapter."""
    from ..application_settings import load_database_settings
    from ..corpus.models import CorpusScope
    from ..corpus.repository import CorpusRepository
    from ..corpus.service import CorpusService

    fallback = None
    if config.corpus_adapter == "rg":
        if config.project_id != "rg" or config.corpus_id != "rg":
            raise IntegrityViolation(
                "corpus adapter is not installed for runtime reads"
            )
        fallback = RgCorpusSource(database[load_database_settings().raw_collection])
    elif config.corpus_adapter != "versioned":
        raise IntegrityViolation("corpus adapter is not installed for runtime reads")
    return CorpusService(
        CorpusRepository(
            database,
            max_characters=config.corpus_policy.max_characters,
            max_sections=config.corpus_policy.max_sections,
        ),
        CorpusScope(config.project_id, config.corpus_id),
        fallback,
    )


def normalize_source_document_id(config: ProjectConfig, document_id: str) -> str:
    """Use aliases only for the explicitly installed RG project/corpus adapter."""
    if (
        config.corpus_adapter == "rg"
        and config.project_id == "rg"
        and config.corpus_id == "rg"
    ):
        return RgCorpusSource.normalize_document_id(document_id)
    return document_id
