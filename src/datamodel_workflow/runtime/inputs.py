"""Authorized current sources and accepted examples for prepared thread runs."""

from __future__ import annotations


from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError
from pydantic_settings import SettingsError

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.settings.deployment import load_database_settings
from ..corpus.models import CorpusReadAccessDenied, CorpusScope
from ..corpus.config import CorpusPolicy
from ..corpus.config import CorpusSearchPolicy
from ..corpus.search import CurrentSearchPage
from ..corpus.service import CorpusService
from ..runtime.corpus.repository import CorpusRepository
from ..corpus.sources import load_current_documents
from ..runtime.corpus.sources import (
    installed_corpus_source,
    normalize_source_document_id,
)
from ..projects.config import ProjectConfig
from .project_settings import load_current_project
from datamodel_workflow.core.text_references import DocumentRef, segment_reference
from datamodel_workflow.core.scopes import ThreadScope


@dataclass(frozen=True)
class CurrentCorpusAccess:
    """Re-read the persisted grant against the trusted installation identity."""

    settings: ApplicationSettings
    database: Any | None = None

    @property
    def installed(self) -> ProjectConfig:
        return self.settings.installation.project

    async def current_policy(self) -> CorpusPolicy:
        database = self.database
        if database is None:
            from MongoDBAPI.database_connector import get_db

            database = await get_db(load_database_settings().name)
        try:
            current = await load_current_project(self.settings, database)
        except (SettingsError, ValidationError) as error:
            raise CorpusReadAccessDenied(
                "current corpus read policy is unavailable"
            ) from error
        if (current.project_id, current.corpus_id, current.corpus_adapter) != (
            self.installed.project_id,
            self.installed.corpus_id,
            self.installed.corpus_adapter,
        ):
            raise CorpusReadAccessDenied("corpus read access denied")
        return current.corpus_policy

    async def require_read(
        self, owner_id: str, project_id: str, corpus_id: str
    ) -> None:
        if (project_id, corpus_id) != (
            self.installed.project_id,
            self.installed.corpus_id,
        ) or not (await self.current_policy()).allows_read(owner_id):
            raise CorpusReadAccessDenied("corpus read access denied")

    async def allows_read(self, owner_id: str) -> bool:
        try:
            await self.require_read(
                owner_id, self.installed.project_id, self.installed.corpus_id
            )
        except CorpusReadAccessDenied:
            return False
        return True

    async def visible_frozen_sources(
        self,
        owner_id: str,
        references: Sequence[DocumentRef],
    ) -> set[DocumentRef]:
        """Return exact visible revisions in one batch under the current grant."""
        await self.require_read(
            owner_id, self.installed.project_id, self.installed.corpus_id
        )
        from .corpus.repository import CorpusRepository

        if self.database is None:
            raise RuntimeError("current corpus access has no source repository")
        scope = CorpusScope(self.installed.project_id, self.installed.corpus_id)
        repository = CorpusRepository(self.database)
        sources = tuple(
            dict.fromkeys(
                reference
                for reference in references
                if (reference.project_id, reference.corpus_id)
                == (scope.project_id, scope.corpus_id)
            )
        )
        current = await repository.current_many(
            scope, tuple(dict.fromkeys(reference.document_id for reference in sources))
        )
        visible_refs: set[DocumentRef] = set()
        for reference in sources:
            visible = current.get(reference.document_id)
            if visible is None:
                continue
            if visible.document == reference:
                visible_refs.add(reference)
                continue
            try:
                selected, _current, _original, activated = await repository.source_view(
                    scope,
                    reference.document_id,
                    reference.revision,
                )
            except ResourceNotFound:
                continue
            if activated and selected.document == reference:
                visible_refs.add(reference)
        return visible_refs

    async def require_frozen_sources(
        self,
        owner_id: str,
        references: Sequence[DocumentRef],
    ) -> None:
        selected = tuple(dict.fromkeys(references))
        if len(await self.visible_frozen_sources(owner_id, selected)) != len(selected):
            raise CorpusReadAccessDenied("frozen source is no longer visible")

    async def require_readonly_sources(
        self,
        owner_id: str,
        references: Sequence[DocumentRef],
    ) -> None:
        """Check the same live grant and published pins without source recovery writes."""
        await self.require_read(
            owner_id, self.installed.project_id, self.installed.corpus_id
        )
        from .corpus.repository import CorpusRepository

        if self.database is None:
            raise RuntimeError("current corpus access has no source repository")
        selected = tuple(dict.fromkeys(references))
        if any(
            (reference.project_id, reference.corpus_id)
            != (self.installed.project_id, self.installed.corpus_id)
            for reference in selected
        ):
            raise CorpusReadAccessDenied("frozen source is no longer visible")
        visible = await CorpusRepository(self.database).visible_references(
            CorpusScope(self.installed.project_id, self.installed.corpus_id), selected
        )
        if len(visible) != len(selected):
            raise CorpusReadAccessDenied("frozen source is no longer visible")

    async def search_current(
        self,
        owner_id: str,
        query: str,
        *,
        limit: int,
        policy: CorpusSearchPolicy,
    ) -> CurrentSearchPage:
        """Search only the installed corpus under a freshly checked read grant."""
        await self.require_read(
            owner_id, self.installed.project_id, self.installed.corpus_id
        )
        if self.database is None:
            raise RuntimeError("current corpus access has no source repository")
        source = installed_corpus_source(self.installed, self.database)
        page = await source.search_current(query, limit=limit, policy=policy)
        await self.require_frozen_sources(
            owner_id,
            tuple(hit.source.document for hit in page.hits),
        )
        return page


def _runtime_corpus_source(
    settings: ApplicationSettings,
    database: Any,
) -> CorpusService[CorpusRepository]:
    return installed_corpus_source(settings.project, database)


async def load_thread_documents(
    document_ids: Sequence[str],
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> tuple[tuple[DocumentRef, tuple[str, ...]], ...]:
    """Resolve selected sources in one bounded query, preserving selection order."""
    document_ids = tuple(
        normalize_source_document_id(settings.project, identifier)
        for identifier in document_ids
    )
    if not 1 <= len(document_ids) <= settings.workflow.max_batch_documents:
        raise InvalidRequest(
            "source document count exceeds installed limit",
            code="workflow.sources.count",
        )
    if len(set(document_ids)) != len(document_ids):
        raise InvalidRequest(
            "select distinct source documents", code="thread.sources.id_duplicate"
        )
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
    await CurrentCorpusAccess(settings, database).require_read(
        scope.owner_id, scope.project_id, settings.project.corpus_id
    )
    source = _runtime_corpus_source(settings, database)
    loaded = await load_current_documents(
        source,
        document_ids,
        project_id=scope.project_id,
        corpus_id=settings.project.corpus_id,
        max_characters=settings.workflow.max_source_characters,
    )
    if len(loaded) != len(document_ids):
        raise ResourceNotFound("source document not found")
    return tuple(loaded[identifier] for identifier in document_ids)


async def load_reference_materials(
    references: Mapping[str, DocumentRef],
    primary: Sequence[SourceDocument],
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> tuple[SourceDocument, ...]:
    """Freeze only extra published exact revisions named by the pinned recipe."""
    if not references:
        return ()
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
    await CurrentCorpusAccess(settings, database).require_read(
        scope.owner_id, scope.project_id, settings.project.corpus_id
    )
    repository = _runtime_corpus_source(settings, database).repository
    corpus_scope = CorpusScope(scope.project_id, settings.project.corpus_id)
    selected = {item.document for item in primary}
    visible = await repository.current_many(
        corpus_scope,
        tuple(dict.fromkeys(ref.document_id for ref in references.values())),
    )
    extras: list[SourceDocument] = []
    for reference in dict.fromkeys(references.values()):
        if (reference.project_id, reference.corpus_id) != (
            corpus_scope.project_id,
            corpus_scope.corpus_id,
        ):
            raise InvalidRequest(
                "prompt material is outside the selected corpus",
                code="prompt.material.corpus_mismatch",
            )
        if reference in selected:
            continue
        if reference.document_id not in visible:
            raise InvalidRequest(
                "prompt material is no longer visible", code="prompt.material.hidden"
            )
        try:
            revision, _current, _original, activated = await repository.source_view(
                corpus_scope,
                reference.document_id,
                reference.revision,
            )
        except ResourceNotFound:
            raise InvalidRequest(
                "prompt material is not a visible source revision",
                code="prompt.material.revision_invalid",
            ) from None
        if (
            not activated
            or revision.document != reference
            or len(revision.text) > settings.workflow.max_source_characters
        ):
            raise InvalidRequest(
                "prompt material differs from its published exact revision",
                code="prompt.material.revision_mismatch",
            )
        extras.append(source_document(reference, revision.sections))
        selected.add(reference)
    return tuple(extras)


def source_document(
    document: DocumentRef,
    texts: tuple[str, ...],
) -> SourceDocument:
    """Build exact source sections and a stable evidence alias for a prepared run."""
    source_id = "source-" + utf8_sha256(document.model_dump_json())[:32]
    text = "\n".join(texts)
    segments = []
    offset = 0
    for index, part in enumerate(texts):
        if part:
            segments.append(
                segment_reference(
                    document=document,
                    segment_id="header" if index == 0 else f"subentry-{index}",
                    text=text,
                    start=offset,
                    end=offset + len(part),
                )
            )
        offset += len(part) + 1
    if not segments:
        raise InvalidRequest(
            f"selected source has no text: {document.document_id}",
            code="workflow.source.text_missing",
        )
    return SourceDocument(
        source_id=source_id,
        document=document,
        text=text,
        segments=tuple(segments),
    )
