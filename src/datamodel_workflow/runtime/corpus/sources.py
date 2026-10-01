"""Installed source adapters and corpus service composition."""

from __future__ import annotations

from collections.abc import Sequence
from functools import partial
import re
from typing import TYPE_CHECKING, Any

from datamodel_workflow.core.content_hash import utf8_sha256
from ...corpus.sources import SourceRecord
from .repository import CorpusRepository
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from ...projects.config import ProjectConfig

if TYPE_CHECKING:
    from ...threads.batches import BatchService
    from ...corpus.service import CorpusService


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


def installed_corpus_source(
    config: ProjectConfig, database: Any
) -> CorpusService[CorpusRepository]:
    """Compose managed revisions with an explicitly installed seed adapter."""
    from ...application_settings import load_database_settings
    from ...corpus.models import CorpusScope
    from ...corpus.service import CorpusService
    from .search import search_current

    fallback = None
    if config.corpus_adapter == "rg":
        if config.project_id != "rg" or config.corpus_id != "rg":
            raise IntegrityViolation(
                "corpus adapter is not installed for runtime reads"
            )
        fallback = RgCorpusSource(database[load_database_settings().raw_collection])
    elif config.corpus_adapter != "versioned":
        raise IntegrityViolation("corpus adapter is not installed for runtime reads")
    repository = CorpusRepository(
        database,
        max_characters=config.corpus_policy.max_characters,
        max_sections=config.corpus_policy.max_sections,
    )
    return CorpusService(
        repository,
        CorpusScope(config.project_id, config.corpus_id),
        fallback,
        search=partial(search_current, repository),
        normalize_document_id=partial(normalize_source_document_id, config),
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


def reprocessing_source_references(batch: BatchService) -> CorpusRepository:
    return CorpusRepository(batch.service.repository.threads.database)
