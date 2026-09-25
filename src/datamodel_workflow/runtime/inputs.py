"""Authorized current sources and accepted examples for prepared thread runs."""

from __future__ import annotations

import asyncio
import os
from collections.abc import Sequence
from dataclasses import replace
from typing import Any

from fastapi import HTTPException

from ..content_hash import utf8_sha256
from ..generation.stages.modelling import SourceDocument
from ..application_settings import ApplicationSettings
from ..generation.examples import (
    Example, ExampleSelection, load_document_index, select_examples,
)
from ..projects.corpus_sources import (
    CorpusSource, accepted_current_texts, installed_corpus_source,
    load_current_documents, normalize_source_document_id,
)
from ..text_references import DocumentRef, require_document_text, segment_reference
from ..threads.acceptance import AcceptanceService
from ..threads.models import AcceptedScope, ThreadScope


def _runtime_corpus_source(
    settings: ApplicationSettings, database: Any,
) -> CorpusSource:
    try:
        return installed_corpus_source(settings.project, database)
    except ValueError as error:
        raise HTTPException(409, str(error)) from error


async def load_thread_document(
    document_id: str, scope: ThreadScope, settings: ApplicationSettings
) -> tuple[DocumentRef, tuple[str, ...]]:
    """Resolve one current source through the installed corpus boundary."""
    return (await load_thread_documents((document_id,), scope, settings))[0]


async def load_thread_documents(
    document_ids: Sequence[str], scope: ThreadScope, settings: ApplicationSettings,
) -> tuple[tuple[DocumentRef, tuple[str, ...]], ...]:
    """Resolve selected sources in one bounded query, preserving selection order."""
    document_ids = tuple(normalize_source_document_id(settings.project, identifier)
                         for identifier in document_ids)
    if not 1 <= len(document_ids) <= 20 or len(set(document_ids)) != len(document_ids):
        raise ValueError("select one to twenty distinct source documents")
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    if not settings.project.corpus_policy.allows_read(scope.owner_id):
        raise HTTPException(403, "Corpus read access denied")
    from MongoDBAPI.database_connector import get_db  # type: ignore[import-untyped]

    database = await get_db(os.environ.get("MONGO_DB", "UserData"))
    source = _runtime_corpus_source(settings, database)
    loaded = await load_current_documents(
        source, document_ids, project_id=scope.project_id,
        corpus_id=settings.project.corpus_id,
        max_characters=settings.workflow.max_source_characters,
    )
    if len(loaded) != len(document_ids):
        raise LookupError("source document not found")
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


async def load_workflow_examples(
    *,
    queries: tuple[tuple[DocumentRef, str], ...],
    branch: str,
    task: str,
    snapshot_sha256: str,
    scope: ThreadScope,
    settings: ApplicationSettings,
    max_examples: int | None = None,
) -> ExampleSelection:
    """Select a bounded accepted set for one or more exact source revisions."""
    if not 1 <= len(queries) <= 20:
        raise ValueError("select one to twenty example queries")
    if scope.project_id != settings.project.project_id:
        raise HTTPException(403, "Project access denied")
    selected_limit = settings.workflow.max_examples if max_examples is None else max_examples
    if not 1 <= selected_limit <= settings.workflow.max_examples:
        raise ValueError("example count exceeds installed workflow limit")
    for document, text in queries:
        if (document.project_id != scope.project_id
                or document.corpus_id != settings.project.corpus_id):
            raise HTTPException(403, "Example query is outside the project corpus")
        require_document_text(document, text)
    if not settings.project.corpus_policy.allows_read(scope.owner_id):
        raise HTTPException(403, "Corpus read access denied")
    index_path, index_revision = settings.workflow.index_path, settings.workflow.index_revision
    if (index_path is None) != (index_revision is None):
        raise HTTPException(409, "Configure both example index path and revision.")
    ranker = None
    configured_index_missing = False
    if index_path is not None and index_revision is not None:
        try:
            ranker = await asyncio.to_thread(load_document_index, index_path, index_revision)
        except FileNotFoundError:
            configured_index_missing = True
    from MongoDBAPI.database_connector import get_db

    database = await get_db(os.environ.get("MONGO_DB", "UserData"))
    accepted = AcceptanceService(database)

    class CachedAccepted:
        eligible: list[DocumentRef] | None = None

        async def eligible_document_refs(
            self, *, project_id: str, branch: str, task: str,
            snapshot_sha256: str, corpus_id: str, limit: int,
        ) -> list[DocumentRef]:
            if self.eligible is None:
                self.eligible = await accepted.eligible_document_refs(
                    project_id=project_id, branch=branch, task=task,
                    snapshot_sha256=snapshot_sha256, corpus_id=corpus_id, limit=limit,
                )
            return self.eligible

        async def accepted_many(
            self, scopes: Sequence[AcceptedScope],
        ) -> list[dict[str, Any] | None]:
            return await accepted.accepted_many(scopes)

    source = _runtime_corpus_source(settings, database)
    current: dict[DocumentRef, str] = {}
    checked: set[DocumentRef] = set()

    async def current_sources(references: Sequence[DocumentRef]) -> dict[DocumentRef, str]:
        missing = [reference for reference in references if reference not in checked]
        if missing:
            current.update(await accepted_current_texts(
                source, missing,
                project_id=scope.project_id, corpus_id=settings.project.corpus_id,
            ))
            checked.update(missing)
        return {reference: current[reference] for reference in references if reference in current}

    cached = CachedAccepted()
    selections = []
    for document, text in queries:
        selected = await select_examples(
            accepted=cached, ranker=ranker, current_loader=current_sources,
            query=document, query_text=text, branch=branch, task=task,
            snapshot_sha256=snapshot_sha256,
            max_examples=selected_limit,
            candidate_limit=settings.workflow.example_candidate_limit,
        )
        if configured_index_missing and selected.reason == "missing_index":
            selected = replace(selected, reason="configured_index_missing")
        selections.append(selected)
    selected_sources = {document for document, _ in queries}
    best: dict[DocumentRef, Example] = {}
    for selection in selections:
        for example in selection.examples:
            if example.document not in selected_sources and (
                example.document not in best or example.score > best[example.document].score
            ):
                best[example.document] = example
    chosen = tuple(sorted(
        best.values(), key=lambda item: (-item.score, item.document.document_id,
                                         item.document.revision),
    )[:selected_limit])
    reasons = tuple(dict.fromkeys(item.reason for item in selections if item.reason))
    warnings = tuple(warning for item in selections for warning in item.warnings)
    return ExampleSelection(chosen, None if chosen else "; ".join(reasons) or "no_accepted_examples", warnings)


def source_document(
    document: DocumentRef, texts: tuple[str, ...],
) -> SourceDocument:
    """Build exact source sections and a stable evidence alias for a prepared run."""
    source_id = "source-" + utf8_sha256(document.model_dump_json())[:32]
    text = "\n".join(texts)
    segments = []
    offset = 0
    for index, part in enumerate(texts):
        if part:
            segments.append(segment_reference(
                document=document,
                segment_id="header" if index == 0 else f"subentry-{index}",
                text=text, start=offset, end=offset + len(part),
            ))
        offset += len(part) + 1
    if not segments:
        raise ValueError(f"selected source has no text: {document.document_id}")
    return SourceDocument(
        source_id=source_id, document=document, text=text, segments=tuple(segments),
    )
