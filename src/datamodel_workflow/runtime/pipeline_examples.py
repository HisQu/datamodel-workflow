"""Rank generic accepted results against current authorized source revisions."""

from __future__ import annotations
from datamodel_workflow.runtime.example_index import load_document_index

import asyncio
import contextlib
import functools
import json
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from pydantic import JsonValue

from datamodel_workflow.application_settings import (
    ApplicationSettings,
    load_database_settings,
)
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.runtime.snapshot_content_cache import AsyncSnapshotBlobs
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.knowledge.examples import (
    EXAMPLE_TASKS,
    AcceptedExampleGroup,
    AcceptedResultRevision,
    Example,
    ExampleTask,
    document_vector_id,
)
from datamodel_workflow.generation.prompts import placeholders
from datamodel_workflow.pipeline.context import ContextRequest
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepResult
from .corpus.repository import CorpusRepository
from .inputs import CurrentCorpusAccess, source_document


def _annotation_output(result: StepResult, source: Any) -> dict[str, Any]:
    return {
        "draft": result.payload,
        "report": result.report.model_dump(mode="json"),
        "section_spans": [[segment.start, segment.end] for segment in source.segments],
    }


def _model_output(result: StepResult, source: Any) -> dict[str, Any]:
    return {
        "explanation": result.payload["summary"],
        "tbox": result.payload["tbox"],
        "abox": result.payload["abox"],
    }


def _cq_output(result: StepResult, source: Any) -> dict[str, Any]:
    return dict(result.payload)


_EXAMPLE_TYPES: dict[
    ExampleTask, tuple[str, Callable[[StepResult, Any], dict[str, Any]]]
] = {
    "annotation": ("annotations", _annotation_output),
    "datamodel": ("model", _model_output),
    "cq": ("cqs", _cq_output),
}


def _requested_counts(
    settings: ApplicationSettings,
    request: ContextRequest,
    context_choice: WorkflowContextChoice | None,
) -> dict[ExampleTask, int]:
    """Example markers in the frozen step decide which result types are ranked."""
    default = (
        context_choice.example_count
        if context_choice and context_choice.example_count is not None
        else settings.workflow.max_examples
    )
    counts: dict[ExampleTask, int] = {}
    for message in (
        *request.step.messages,
        *request.step.feedback,
        *request.step.finish,
    ):
        for marker, count in placeholders(message.template):
            if marker != "examples" and not marker.startswith("examples."):
                continue
            name = "annotation" if marker == "examples" else marker[9:]
            task = next((value for value in EXAMPLE_TASKS if value == name), None)
            if task is None:
                raise InvalidRequest(
                    "Unknown example result family", code="pipeline.example_type"
                )
            counts[task] = max(counts.get(task, 0), default if count is None else count)
    if sum(counts.values()) > settings.workflow.max_examples:
        raise InvalidRequest(
            "Example count exceeds configured limit", code="pipeline.example_limit"
        )
    return counts


@functools.lru_cache(maxsize=4)
def _cached_index(path: str, revision: str) -> Any:
    """One loaded index per process and revision; a missing file is not cached."""
    return load_document_index(path, revision)


async def _ranker(settings: ApplicationSettings) -> Any:
    if settings.workflow.index_path is None or settings.workflow.index_revision is None:
        return None
    with contextlib.suppress(FileNotFoundError):
        return await asyncio.to_thread(
            _cached_index,
            str(settings.workflow.index_path),
            settings.workflow.index_revision,
        )
    return None


@dataclass(frozen=True)
class _Selection:
    """Accepted results of one type, ranked against the run's documents."""

    settings: ApplicationSettings
    request: ContextRequest
    branch: str
    database: Any
    access: CurrentCorpusAccess
    blobs: AsyncSnapshotBlobs
    ranker: Any

    async def candidates(
        self, result_type: str
    ) -> tuple[dict[DocumentRef, tuple[Any, tuple[DocumentRef, ...]]], dict[str, Any]]:
        scope, corpus_id = self.request.scope, self.settings.project.corpus_id
        limit = self.settings.workflow.example_candidate_limit
        cursor = self.database["accepted_results"].find(
            {
                "project_id": scope.project_id,
                "snapshot_sha256": self.request.snapshot.closure_sha256,
                "branch": self.branch,
                "result_type": result_type,
                "$or": [{"owner_id": scope.owner_id}, {"shared": True}],
            }
        )
        rows = await cursor.sort("_id", 1).limit(limit).to_list(length=limit)
        selected = {document.document for document in self.request.documents}
        by_reference = {}
        for row in rows:
            references = tuple(
                DocumentRef.model_validate_json(json.dumps(value))
                for value in row["documents"]
            )
            for reference in references:
                if reference not in selected and reference.corpus_id == corpus_id:
                    by_reference[reference] = (row, references)
        current = await CorpusRepository(self.database).current_many(
            CorpusScope(scope.project_id, corpus_id),
            tuple(dict.fromkeys(reference.document_id for reference in by_reference)),
        )
        return by_reference, current

    async def ranked(
        self, eligible: Mapping[str, DocumentRef], count: int
    ) -> list[tuple[str, float]]:
        scores: dict[str, float] = {}
        for query in self.request.documents:
            ranked = await asyncio.to_thread(
                self.ranker.similar,
                document_vector_id(query.document),
                query.document.text_sha256,
                {key: reference.text_sha256 for key, reference in eligible.items()},
                count,
            )
            for hit in ranked.hits:
                if hit.document_id in eligible:
                    scores[hit.document_id] = max(
                        scores.get(hit.document_id, float("-inf")), hit.score
                    )
        return sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:count]

    async def example(
        self,
        task: ExampleTask,
        reference: DocumentRef,
        row: Any,
        evidence: tuple[DocumentRef, ...],
        sections: tuple[str, ...],
        score: float,
    ) -> Example:
        result_type, project = _EXAMPLE_TYPES[task]
        content = await self.blobs.get_blob(row["payload_sha256"])
        if content is None:
            raise IntegrityViolation("Accepted example bytes are missing")
        result = StepResult.model_validate_json(content)
        REGISTRY.codec(result_type).decode(result)
        if (
            result.reference.model_dump(mode="json") != row["reference"]
            or not result.report.valid
            or result.report.issues
        ):
            raise IntegrityViolation("Accepted example differs from its stored receipt")
        source = source_document(reference, sections)
        return Example(
            document=reference,
            source_text=source.text,
            accepted_output=project(result, source),
            snapshot_sha256=self.request.snapshot.closure_sha256,
            score=score,
            accepted=AcceptedResultRevision(
                operation_id=row["receipt"]["operation_id"],
                actor_id=row["receipt"]["actor_id"],
                run_id=row["run_id"],
                reference=result.reference,
            ),
            evidence_documents=tuple(item for item in evidence if item != reference),
        )

    async def group(self, task: ExampleTask, count: int) -> AcceptedExampleGroup:
        examples: list[Example] = []
        if not count:
            reason = "examples_disabled"
        elif self.ranker is None:
            reason = "missing_index"
        else:
            by_reference, current = await self.candidates(_EXAMPLE_TYPES[task][0])
            # Only current results whose evidence the owner can still read compete.
            visible = set(
                await self.access.visible_frozen_sources(
                    self.request.scope.owner_id,
                    tuple(
                        dict.fromkeys(
                            item
                            for _, evidence in by_reference.values()
                            for item in evidence
                        )
                    ),
                )
            )
            eligible = {
                document_vector_id(reference): reference
                for reference, (_, evidence) in by_reference.items()
                if reference.document_id in current
                and current[reference.document_id].document == reference
                and visible.issuperset(evidence)
            }
            for key, score in await self.ranked(eligible, count):
                reference = eligible[key]
                row, evidence = by_reference[reference]
                examples.append(
                    await self.example(
                        task,
                        reference,
                        row,
                        evidence,
                        current[reference.document_id].sections,
                        score,
                    )
                )
            reason = (
                "ranked_accepted_results"
                if examples
                else "no_current_accepted_examples"
            )
        return AcceptedExampleGroup(
            task=task,
            examples=tuple(examples),
            requested_count=count,
            selection_reason=reason,
        )


async def load_example_context(
    settings: ApplicationSettings,
    request: ContextRequest,
    *,
    branch: str,
    context_choice: WorkflowContextChoice | None = None,
) -> JsonValue:
    counts = _requested_counts(settings, request, context_choice)
    if not counts:
        return {"groups": []}
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
    access = CurrentCorpusAccess(settings, database)
    access.require_read(
        request.scope.owner_id, request.scope.project_id, settings.project.corpus_id
    )
    selection = _Selection(
        settings,
        request,
        branch,
        database,
        access,
        AsyncSnapshotBlobs(database),
        await _ranker(settings),
    )
    groups: list[JsonValue] = [
        (await selection.group(task, count)).model_dump(mode="json")
        for task, count in counts.items()
    ]
    return {"groups": groups}
