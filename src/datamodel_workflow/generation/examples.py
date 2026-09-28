"""Accepted-only example selection shared by annotation and modelling."""

from __future__ import annotations

import asyncio
import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass as standard_dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Awaitable, Callable, Mapping, Protocol, Sequence, cast

from pydantic import BaseModel, ConfigDict, Field
from pydantic.dataclasses import dataclass

from ..text_references import DocumentRef, require_document_text
from ..threads.models import AcceptedScope, accepted_annotation_projection


@dataclass(frozen=True)
class Example:
    document: DocumentRef
    source_text: str
    accepted_output: Mapping[str, Any]
    snapshot_sha256: str
    score: float
    explanation: str | None = None
    accepted: AcceptedExampleRevision | None = Field(
        default=None, exclude_if=lambda value: value is None,
    )


class AcceptedExampleRevision(BaseModel):
    """Existing accepted slot and producer identity, frozen with selected bytes."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    revision: int = Field(ge=1, strict=True)
    thread_id: str = Field(min_length=1)
    attempt_id: str = Field(min_length=1)
    draft_item_id: str = Field(min_length=1)
    draft_revision: int = Field(ge=1, strict=True)
    operation_id: str = Field(min_length=1)


@standard_dataclass(frozen=True)
class ExampleSelection:
    examples: tuple[Example, ...]
    reason: str | None = None
    warnings: tuple[str, ...] = ()
    requested_count: int | None = None


class RankedHit(Protocol):
    document_id: str
    score: float


class RankedResult(Protocol):
    hits: tuple[RankedHit, ...]
    reason: str | None


class ExampleRanker(Protocol):
    def similar(
        self,
        query_id: str,
        query_text_sha256: str,
        eligible: Mapping[str, str],
        limit: int,
    ) -> RankedResult: ...


class AcceptedExamples(Protocol):
    async def eligible_document_refs(
        self,
        *,
        project_id: str,
        branch: str,
        task: str,
        snapshot_sha256: str,
        corpus_id: str,
        limit: int,
    ) -> list[DocumentRef]: ...

    async def accepted_many(
        self,
        scopes: Sequence[AcceptedScope],
    ) -> list[dict[str, Any] | None]: ...


TextLoader = Callable[[DocumentRef], Awaitable[str | None]]
CurrentLoader = Callable[[Sequence[DocumentRef]], Awaitable[Mapping[DocumentRef, str]]]
ExampleValidator = Callable[[Example], None]


def _accepted_revision(record: Mapping[str, Any]) -> AcceptedExampleRevision:
    provenance = record.get("provenance")
    if not isinstance(provenance, Mapping):
        raise ValueError("accepted record has no producer provenance")
    fields = ("thread_id", "attempt_id", "draft_item_id", "draft_revision", "operation_id")
    return AcceptedExampleRevision.model_validate({
        "revision": record.get("revision"),
        **{field: provenance.get(field) for field in fields},
    })


def document_vector_id(document: DocumentRef) -> str:
    """Opaque exact-revision key; isolates RG numeric vector conventions."""
    payload = json.dumps(
        document.model_dump(mode="json"),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def load_document_index(path: str | Path, revision: str) -> ExampleRanker:
    """Lazy query-only upstream dependency; caller may pass None on missing index."""
    index_type = import_module("embedding.document_index").DocumentIndex
    return cast(ExampleRanker, index_type.load(path, revision))


async def select_examples(
    *,
    accepted: AcceptedExamples,
    ranker: ExampleRanker | None,
    query: DocumentRef,
    query_text: str,
    branch: str,
    task: str,
    snapshot_sha256: str,
    max_examples: int = 5,
    candidate_limit: int = 1000,
    current_documents: Sequence[DocumentRef] | None = None,
    text_loader: TextLoader | None = None,
    current_loader: CurrentLoader | None = None,
    validate_example: ExampleValidator | None = None,
) -> ExampleSelection:
    """Rank one authorized accepted set, then load only selected records/texts."""
    if not 1 <= max_examples <= 20:
        raise ValueError("max_examples must be between 1 and 20")
    if not 1 <= candidate_limit <= 10000:
        raise ValueError("candidate_limit must be between 1 and 10000")
    if (current_loader is None) == (current_documents is None or text_loader is None):
        raise ValueError(
            "supply either a current batch loader or current refs/text loader"
        )
    require_document_text(query, query_text)
    eligible = await accepted.eligible_document_refs(
        project_id=query.project_id,
        branch=branch,
        task=task,
        snapshot_sha256=snapshot_sha256,
        corpus_id=query.corpus_id,
        limit=candidate_limit,
    )
    if not eligible:
        return ExampleSelection((), "no_accepted_examples", requested_count=max_examples)
    current_texts = (
        await current_loader(eligible) if current_loader is not None else None
    )
    authorized = set(
        current_texts if current_texts is not None else current_documents or ()
    )
    candidates = {
        document_vector_id(document): document
        for document in eligible
        if document in authorized and document != query
    }
    if not candidates:
        return ExampleSelection((), "no_current_accepted_examples", requested_count=max_examples)
    if ranker is None:
        return ExampleSelection((), "missing_index", requested_count=max_examples)
    ranked = await asyncio.to_thread(
        ranker.similar,
        document_vector_id(query),
        query.text_sha256,
        {key: document.text_sha256 for key, document in candidates.items()},
        max_examples,
    )
    if not ranked.hits:
        return ExampleSelection((), ranked.reason or "no_candidate_vectors", requested_count=max_examples)
    selected = [
        (hit, candidates[hit.document_id])
        for hit in ranked.hits[:max_examples]
        if hit.document_id in candidates
    ]
    scopes = [
        AcceptedScope(
            project_id=query.project_id,
            branch=branch,
            task=task,
            snapshot_sha256=snapshot_sha256,
            document=document,
        )
        for _, document in selected
    ]
    records = await accepted.accepted_many(scopes)
    if len(records) != len(selected):
        raise ValueError("accepted store returned an incomplete batch")
    examples: list[Example] = []
    warnings: list[str] = []
    for (hit, document), record in zip(selected, records):
        if not isinstance(record, dict):
            warnings.append(f"accepted record unavailable: {document.document_id}")
            continue
        record = accepted_annotation_projection(record)
        assert record is not None
        provenance = record.get("provenance") or {}
        snapshot = provenance.get("snapshot") if isinstance(provenance, dict) else None
        if (
            not isinstance(snapshot, dict)
            or snapshot.get("closure_sha256") != snapshot_sha256
        ):
            warnings.append(f"accepted snapshot changed: {document.document_id}")
            continue
        content = record.get("content")
        if not isinstance(content, dict) or set(content) != {
            "draft", "report", "section_spans",
        }:
            warnings.append(f"accepted annotation output unavailable: {document.document_id}")
            continue
        text = (
            current_texts.get(document)
            if current_texts is not None
            else await text_loader(document)
            if text_loader is not None
            else None
        )
        if text is None:
            warnings.append(f"source text unavailable: {document.document_id}")
            continue
        try:
            require_document_text(document, text)
        except ValueError:
            warnings.append(f"source text revision changed: {document.document_id}")
            continue
        explanation = record.get("reviewed_explanation")
        try:
            example = Example(
                document=document,
                source_text=text,
                accepted_output=deepcopy(content),
                snapshot_sha256=snapshot_sha256,
                score=hit.score,
                explanation=explanation if isinstance(explanation, str) else None,
                accepted=_accepted_revision(record),
            )
            if validate_example is not None:
                validate_example(example)
        except (TypeError, ValueError) as exc:
            warnings.append(f"accepted example incompatible: {document.document_id}: {exc}")
            continue
        examples.append(example)
    return ExampleSelection(
        tuple(examples),
        None if examples else "selected_examples_unavailable",
        tuple(warnings),
        max_examples,
    )
