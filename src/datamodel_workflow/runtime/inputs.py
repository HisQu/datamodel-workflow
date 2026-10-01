"""Authorized current sources and accepted examples for prepared thread runs."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.generation.examples import ExampleSelectionRequest

import asyncio
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from typing import Any

from fastapi import HTTPException
from pydantic import ValidationError
from pydantic_settings import SettingsError

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.source import SourceDocument
from ..application_settings import ApplicationSettings, load_database_settings
from ..corpus.models import CorpusReadAccessDenied, CorpusScope
from ..corpus.config import CorpusPolicy
from ..corpus.config import CorpusSearchPolicy
from ..corpus.search import CurrentSearchPage
from ..corpus.service import CorpusService
from ..runtime.corpus.repository import CorpusRepository
from ..generation.examples import (
    Example,
    ExampleSelection,
    ExampleTask,
    load_document_index,
    require_example_query_text,
    select_examples,
)
from ..corpus.sources import accepted_current_texts, load_current_documents
from ..runtime.corpus.sources import (
    installed_corpus_source,
    normalize_source_document_id,
)
from ..projects.config import ProjectConfig
from datamodel_workflow.core.text_references import DocumentRef, segment_reference
from ..threads.acceptance import AcceptanceService
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope


@dataclass(frozen=True)
class CurrentCorpusAccess:
    """Re-read only the current grant from the approved pre-bootstrap settings source."""

    settings: ApplicationSettings
    database: Any | None = None

    @property
    def installed(self) -> ProjectConfig:
        return self.settings.project

    def current_policy(self) -> CorpusPolicy:
        try:
            current = self.settings.current().project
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

    def require_read(self, owner_id: str, project_id: str, corpus_id: str) -> None:
        if (project_id, corpus_id) != (
            self.installed.project_id,
            self.installed.corpus_id,
        ) or not self.current_policy().allows_read(owner_id):
            raise CorpusReadAccessDenied("corpus read access denied")

    def allows_read(self, owner_id: str) -> bool:
        try:
            self.require_read(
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
        self.require_read(owner_id, self.installed.project_id, self.installed.corpus_id)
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
        self.require_read(owner_id, self.installed.project_id, self.installed.corpus_id)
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
        self.require_read(owner_id, self.installed.project_id, self.installed.corpus_id)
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


async def load_thread_document(
    document_id: str, scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, tuple[str, ...]]:
    """Resolve one current source through the installed corpus boundary."""
    return (await load_thread_documents((document_id,), scope, settings))[0]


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
    if not 1 <= len(document_ids) <= 20:
        raise InvalidRequest(
            "select one to twenty source documents", code="workflow.sources.count"
        )
    if len(set(document_ids)) != len(document_ids):
        raise InvalidRequest(
            "select distinct source documents", code="thread.sources.id_duplicate"
        )
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    if not settings.project.corpus_policy.allows_read(scope.owner_id):
        raise HTTPException(403, "Corpus read access denied")
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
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


async def load_thread_references(
    document_ids: list[str], scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, ...]:
    """Resolve bounded linked documents through the same source path as generation."""
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    if not document_ids:
        return ()
    found = await load_thread_documents(document_ids, scope, settings)
    return tuple(document for document, _ in found)


async def load_reference_materials(
    references: Mapping[str, DocumentRef],
    primary: Sequence[SourceDocument],
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> tuple[SourceDocument, ...]:
    """Freeze only extra published exact revisions named by the pinned recipe."""
    if not references:
        return ()
    if (
        scope.project_id != settings.project.project_id
        or not settings.project.corpus_policy.allows_read(scope.owner_id)
    ):
        raise HTTPException(403, "Corpus read access denied")
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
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


@dataclass(frozen=True)
class WorkflowExampleRequest:
    task: ExampleTask
    count: int
    validate_example: Callable[[Example], None] | None = None


def _merge_example_selections(
    selections: Sequence[ExampleSelection],
    selected_sources: set[DocumentRef],
    count: int,
) -> ExampleSelection:
    """Keep the best accepted revision once across source-specific rankings."""
    best: dict[DocumentRef, Example] = {}
    for selection in selections:
        for example in selection.examples:
            if example.document not in selected_sources and (
                example.document not in best
                or example.score > best[example.document].score
            ):
                best[example.document] = example
    chosen = tuple(
        sorted(
            best.values(),
            key=lambda item: (
                -item.score,
                item.document.document_id,
                item.document.revision,
            ),
        )[:count]
    )
    reasons = tuple(dict.fromkeys(item.reason for item in selections if item.reason))
    warnings = tuple(warning for item in selections for warning in item.warnings)
    return ExampleSelection(
        chosen,
        None if chosen else "; ".join(reasons) or "no_accepted_examples",
        warnings,
        count,
    )


def _require_example_queries(
    queries: tuple[tuple[DocumentRef, str], ...],
    requests: tuple[WorkflowExampleRequest, ...],
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> None:
    """Validate bounded example requests and their exact corpus evidence before retrieval."""
    if not 1 <= len(queries) <= 20:
        raise InvalidRequest(
            "select one to twenty example queries",
            code="annotation.example_queries.count",
        )
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    if (
        not requests
        or len({request.task for request in requests}) != len(requests)
        or sum(request.count for request in requests) > settings.workflow.max_examples
        or any(
            not 1 <= request.count <= settings.workflow.max_examples
            for request in requests
        )
    ):
        raise InvalidRequest(
            "example count exceeds installed workflow limit",
            code="annotation.examples.limit",
        )
    for document, text in queries:
        if (
            document.project_id != scope.project_id
            or document.corpus_id != settings.project.corpus_id
        ):
            raise HTTPException(403, "Example query is outside the project corpus")
        require_example_query_text(document, text)
    if not settings.project.corpus_policy.allows_read(scope.owner_id):
        raise HTTPException(403, "Corpus read access denied")


async def load_workflow_examples(
    *,
    queries: tuple[tuple[DocumentRef, str], ...],
    branch: str,
    requests: tuple[WorkflowExampleRequest, ...],
    snapshot_sha256: str,
    scope: ThreadScope,
    settings: ApplicationSettings,
) -> dict[ExampleTask, ExampleSelection]:
    """Select requested task groups with one index, store, and current-source cache."""
    _require_example_queries(queries, requests, scope, settings)
    # Re-read the live grant before any accepted record or index is exposed.
    access = CurrentCorpusAccess(settings)
    access.require_read(scope.owner_id, scope.project_id, settings.project.corpus_id)
    index_path, index_revision = (
        settings.workflow.index_path,
        settings.workflow.index_revision,
    )
    if (index_path is None) != (index_revision is None):
        raise HTTPException(409, "Configure both example index path and revision.")
    ranker = None
    configured_index_missing = False
    if index_path is not None and index_revision is not None:
        try:
            ranker = await asyncio.to_thread(
                load_document_index, index_path, index_revision
            )
        except FileNotFoundError:
            configured_index_missing = True
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
    accepted = AcceptanceService(database, bounded_executor=run_bounded)
    access = replace(access, database=database)

    class CachedAccepted:
        def __init__(self) -> None:
            self.eligible: dict[str, list[DocumentRef]] = {}

        async def eligible_document_refs(
            self,
            *,
            project_id: str,
            branch: str,
            task: str,
            snapshot_sha256: str,
            corpus_id: str,
            limit: int,
        ) -> list[DocumentRef]:
            if task not in self.eligible:
                self.eligible[task] = await accepted.eligible_document_refs(
                    project_id=project_id,
                    branch=branch,
                    task=task,
                    snapshot_sha256=snapshot_sha256,
                    corpus_id=corpus_id,
                    limit=limit,
                )
            return self.eligible[task]

        async def accepted_many(
            self,
            scopes: Sequence[AcceptedScope],
        ) -> list[dict[str, Any] | None]:
            return await accepted.accepted_many(scopes)

    source = _runtime_corpus_source(settings, database)
    current: dict[DocumentRef, str] = {}
    checked: set[DocumentRef] = set()

    async def current_sources(
        references: Sequence[DocumentRef],
    ) -> dict[DocumentRef, str]:
        missing = [reference for reference in references if reference not in checked]
        if missing:
            current.update(
                await accepted_current_texts(
                    source,
                    missing,
                    project_id=scope.project_id,
                    corpus_id=settings.project.corpus_id,
                )
            )
            checked.update(missing)
        return {
            reference: current[reference]
            for reference in references
            if reference in current
        }

    cached = CachedAccepted()
    selected_sources = {document for document, _ in queries}
    results: dict[ExampleTask, ExampleSelection] = {}
    for request in requests:
        selections = []
        for document, text in queries:
            selected = await select_examples(
                accepted=cached,
                ranker=ranker,
                current_loader=current_sources,
                validate_example=request.validate_example,
                check_evidence=(
                    lambda references: access.visible_frozen_sources(
                        scope.owner_id,
                        references,
                    )
                )
                if request.task in {"datamodel", "cq"}
                else None,
                request=ExampleSelectionRequest(
                    query=document,
                    query_text=text,
                    branch=branch,
                    task=request.task,
                    snapshot_sha256=snapshot_sha256,
                    max_examples=request.count,
                    candidate_limit=settings.workflow.example_candidate_limit,
                ),
            )
            if configured_index_missing and selected.reason == "missing_index":
                selected = replace(selected, reason="configured_index_missing")
            selections.append(selected)
        results[request.task] = _merge_example_selections(
            selections,
            selected_sources,
            request.count,
        )
    return results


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
