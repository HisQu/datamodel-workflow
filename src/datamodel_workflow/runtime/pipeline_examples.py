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

from datamodel_workflow.annotation.guidelines import GuidelinesContext
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.settings.deployment import load_database_settings
from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest
from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.runtime.snapshot_content_cache import AsyncSnapshotBlobs
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.knowledge.examples import (
    EXAMPLE_TYPES,
    AcceptedExampleGroup,
    AcceptedResultRevision,
    Example,
    ExampleResultType,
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


_EXAMPLE_OUTPUTS: dict[
    ExampleResultType, Callable[[StepResult, Any], dict[str, Any]]
] = {
    "annotations": _annotation_output,
    "model": _model_output,
    "cqs": _cq_output,
}


def _requested_counts(
    settings: ApplicationSettings,
    request: ContextRequest,
    context_choice: WorkflowContextChoice | None,
) -> dict[str, int]:
    """Example markers in the frozen step decide which result types are ranked."""
    default = (
        context_choice.example_count
        if context_choice and context_choice.example_count is not None
        else settings.workflow.max_examples
    )
    counts: dict[str, int] = {}
    for message in (
        *request.step.messages,
        *request.step.feedback,
        *request.step.finish,
    ):
        for marker, count in placeholders(message.template):
            if marker != "examples" and not marker.startswith("examples."):
                continue
            name = (
                REGISTRY.get(request.step.kind).output.name
                if marker == "examples"
                else marker[9:]
            )
            rule = request.step.example_slots.get(name)
            if name not in EXAMPLE_TYPES and rule is None:
                raise InvalidRequest(
                    "Unknown example result type", code="pipeline.example_type"
                )
            requested = (
                (rule.max_count if rule else default) if count is None else count
            )
            if rule and count is not None:
                raise InvalidRequest(
                    "Named example slot owns its count",
                    code="recipe.example_slot_count",
                )
            counts[name] = max(counts.get(name, 0), requested)
    if sum(counts.values()) > settings.workflow.max_examples:
        raise InvalidRequest(
            "Example count exceeds configured limit", code="pipeline.example_limit"
        )
    return counts


def _require_guideline_revision(guidelines: GuidelinesContext | None) -> str:
    revision = guidelines.revision_sha256 if guidelines is not None else None
    if revision is None:
        raise InvalidRequest(
            "Consumed guideline revision is unavailable",
            code="pipeline.example_guidelines_unavailable",
        )
    return revision


def _resolved_slots(
    request: ContextRequest, guidelines: GuidelinesContext | None
) -> dict[str, str]:
    """Strict selectors can only name revisions actually frozen for this run."""
    pins = {}
    for alias, rule in request.step.example_slots.items():
        ontology = request.snapshot.closure_sha256
        if rule.ontology_revision not in ("run", ontology):
            raise InvalidRequest(
                "Example ontology revision differs from run",
                code="pipeline.example_ontology_revision",
            )
        revision = _require_guideline_revision(guidelines)
        if rule.guideline_revision not in ("run", revision):
            raise InvalidRequest(
                "Example guideline revision differs from run",
                code="pipeline.example_guideline_revision",
            )
        pins[alias] = revision
    return pins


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
        self, result_type: str, guideline_revision: str | None = None
    ) -> tuple[dict[DocumentRef, tuple[Any, tuple[DocumentRef, ...]]], dict[str, Any]]:
        scope, corpus_id = self.request.scope, self.settings.project.corpus_id
        limit = self.settings.workflow.example_candidate_limit
        query = {
            "project_id": scope.project_id,
            "snapshot_sha256": self.request.snapshot.closure_sha256,
            "branch": self.branch,
            "result_type": result_type,
            "$or": [{"owner_id": scope.owner_id}, {"shared": True}],
        }
        if guideline_revision is not None:
            query["guideline_revision_sha256"] = guideline_revision
        cursor = self.database["accepted_results"].find(query)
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
    ) -> tuple[list[tuple[str, float]], tuple[str, ...], tuple[str, ...]]:
        scores: dict[str, float] = {}
        reasons: set[str] = set()
        warnings: list[str] = []
        for query in self.request.documents:
            ranked = await asyncio.to_thread(
                self.ranker.similar,
                document_vector_id(query.document),
                query.document.text_sha256,
                {key: reference.text_sha256 for key, reference in eligible.items()},
                count,
            )
            if ranked.reason:
                reasons.add(ranked.reason)
                warnings.append(
                    f"{document_vector_id(query.document)}: {ranked.reason}"
                )
            for hit in ranked.hits:
                if hit.document_id in eligible:
                    scores[hit.document_id] = max(
                        scores.get(hit.document_id, float("-inf")), hit.score
                    )
        return (
            sorted(scores.items(), key=lambda item: (-item[1], item[0]))[:count],
            tuple(sorted(reasons)),
            tuple(warnings),
        )

    async def example(
        self,
        result_type: ExampleResultType,
        reference: DocumentRef,
        row: Any,
        evidence: tuple[DocumentRef, ...],
        sections: tuple[str, ...],
        score: float,
    ) -> Example:
        project = _EXAMPLE_OUTPUTS[result_type]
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
                guideline_revision_sha256=row.get("guideline_revision_sha256"),
            ),
            evidence_documents=tuple(item for item in evidence if item != reference),
        )

    async def group(
        self,
        result_type: ExampleResultType,
        count: int,
        guideline_revision: str | None = None,
    ) -> AcceptedExampleGroup:
        examples: list[Example] = []
        warnings: tuple[str, ...] = ()
        if not count:
            reason = "examples_disabled"
        elif self.ranker is None:
            reason = "missing_index"
        else:
            by_reference, current = await self.candidates(
                result_type, guideline_revision
            )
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
            ranked, reasons, warnings = await self.ranked(eligible, count)
            for key, score in ranked:
                reference = eligible[key]
                row, evidence = by_reference[reference]
                examples.append(
                    await self.example(
                        result_type,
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
                if not eligible
                else ", ".join(reasons) or "no_ranked_accepted_examples"
            )
        return AcceptedExampleGroup(
            result_type=result_type,
            examples=tuple(examples),
            requested_count=count,
            selection_reason=reason,
            selection_warnings=warnings,
        )


async def _groups(
    selection: _Selection, counts: Mapping[str, int], pins: Mapping[str, str]
) -> list[JsonValue]:
    """Equivalent selectors share candidate retrieval, ranking and frozen bytes."""
    selectors = {}
    maxima: dict[tuple[ExampleResultType, str | None], int] = {}
    for alias, count in counts.items():
        rule = selection.request.step.example_slots.get(alias)
        result_type = rule.result_type if rule is not None else alias
        if result_type not in EXAMPLE_TYPES:
            raise InvalidRequest(
                "Unknown example result type", code="pipeline.example_type"
            )
        key = (result_type, pins.get(alias))
        selectors[alias] = key
        maxima[key] = max(maxima.get(key, 0), count)
    selected = {
        key: await selection.group(key[0], count, key[1])
        for key, count in maxima.items()
    }
    groups: list[JsonValue] = []
    for alias, count in counts.items():
        base = selected[selectors[alias]]
        groups.append(_group_view(selection.request, alias, count, pins, base))
    return groups


def _group_view(
    request: ContextRequest,
    alias: str,
    count: int,
    pins: Mapping[str, str],
    base: AcceptedExampleGroup,
) -> JsonValue:
    """Freeze the same selector metadata for enabled and disabled example groups."""
    updates: dict[str, Any] = {
        "examples": base.examples[:count],
        "requested_count": count,
    }
    if count == 0:
        updates["selection_reason"] = "examples_disabled"
        updates["selection_warnings"] = ()
    rule = request.step.example_slots.get(alias)
    if rule is not None:
        updates.update(
            slot_id=alias,
            rule=rule,
            ontology_revision_sha256=request.snapshot.closure_sha256,
            guideline_revision_sha256=pins[alias],
        )
    return base.model_copy(update=updates).model_dump(mode="json")


def _disabled_groups(
    request: ContextRequest, counts: Mapping[str, int], pins: Mapping[str, str]
) -> list[JsonValue]:
    groups = []
    for alias in counts:
        rule = request.step.example_slots.get(alias)
        result_type = rule.result_type if rule is not None else alias
        if result_type not in EXAMPLE_TYPES:
            raise InvalidRequest(
                "Unknown example result type", code="pipeline.example_type"
            )
        base = AcceptedExampleGroup.model_validate(
            {
                "result_type": result_type,
                "examples": (),
                "requested_count": 0,
                "selection_reason": "examples_disabled",
            }
        )
        groups.append(_group_view(request, alias, 0, pins, base))
    return groups


async def load_example_context(
    settings: ApplicationSettings,
    request: ContextRequest,
    *,
    branch: str,
    context_choice: WorkflowContextChoice | None = None,
    guidelines: GuidelinesContext | None = None,
) -> JsonValue:
    counts = _requested_counts(settings, request, context_choice)
    pins = _resolved_slots(request, guidelines)
    if counts.get("annotations", 0) and "annotations" not in pins:
        pins["annotations"] = _require_guideline_revision(guidelines)
    if not counts:
        return {"groups": []}
    if not any(counts.values()):
        return {"groups": _disabled_groups(request, counts, pins)}
    from MongoDBAPI.database_connector import get_db

    database = await get_db(load_database_settings().name)
    access = CurrentCorpusAccess(settings, database)
    await access.require_read(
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
    return {"groups": await _groups(selection, counts, pins)}
