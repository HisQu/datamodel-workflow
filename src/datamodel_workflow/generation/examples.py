"""Accepted-only example selection shared by annotation and modelling."""

from __future__ import annotations

import asyncio
import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass as standard_dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Awaitable, Callable, Literal, Mapping, Protocol, Self, Sequence, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.dataclasses import dataclass

from ..text_references import DocumentRef, require_document_text
from ..threads.models import AcceptedScope

ExampleTask = Literal["annotation", "datamodel"]
EXAMPLE_TASKS: tuple[ExampleTask, ...] = ("annotation", "datamodel")
MAX_ACCEPTED_EXAMPLES = 20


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
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(), exclude_if=lambda value: not value,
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


class AcceptedExampleGroup(BaseModel):
    """One task's accepted examples, selection receipt and frozen output bytes."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    task: ExampleTask
    examples: tuple[Example, ...] = Field(max_length=MAX_ACCEPTED_EXAMPLES)
    requested_count: int | None = Field(default=None, ge=0, le=MAX_ACCEPTED_EXAMPLES)
    selection_reason: str = Field(min_length=1, max_length=500)
    selection_warnings: tuple[str, ...] = ()

    @model_validator(mode="after")
    def within_requested_count(self) -> Self:
        if (self.requested_count is not None
                and len(self.examples) > self.requested_count):
            raise ValueError("accepted examples exceed the requested task count")
        return self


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
EvidenceChecker = Callable[[Sequence[DocumentRef]], Awaitable[set[DocumentRef]]]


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


def validate_model_example(example: Example) -> None:
    """Accept only the curated, bounded research-example projection."""
    output = example.accepted_output
    if set(output) != {"explanation", "tbox", "abox"} or any(
        not isinstance(output[field], str) or not output[field].strip()
        for field in ("explanation", "tbox", "abox")
    ):
        raise ValueError("accepted model example needs explanation, TBox and ABox")
    if example.accepted is None:
        raise ValueError("accepted model example needs a shared revision")


def format_model_example(index: int, example: Example) -> str:
    """Render only public model research evidence, never a producer transcript."""
    validate_model_example(example)
    output = example.accepted_output
    return (
        f"--- MODEL EXAMPLE {index} ---\n"
        f"[SOURCE TEXT]\n{example.source_text}\n\n"
        f"[REVIEWED RESEARCH EXAMPLE]\n"
        f"Explanation:\n{output['explanation']}\n\n"
        f"TBox (Turtle):\n```ttl\n{output['tbox']}\n```\n\n"
        f"ABox (Turtle):\n```ttl\n{output['abox']}\n```\n"
        f"--- END MODEL EXAMPLE {index} ---"
    )


def _model_evidence(record: Mapping[str, Any], primary: DocumentRef) -> tuple[DocumentRef, ...]:
    provenance = record.get("provenance")
    raw = provenance.get("evidence_documents") if isinstance(provenance, Mapping) else None
    if not isinstance(raw, (list, tuple)) or not raw:
        raise ValueError("accepted model example has no exact evidence closure")
    references = tuple(DocumentRef.model_validate(value) for value in raw)
    if primary not in references:
        raise ValueError("accepted model example omits its primary source")
    if any((ref.project_id, ref.corpus_id) != (primary.project_id, primary.corpus_id)
           for ref in references):
        raise ValueError("accepted model example evidence is outside the source corpus")
    return tuple(dict.fromkeys(ref for ref in references if ref != primary))


async def select_examples(
    *,
    accepted: AcceptedExamples,
    ranker: ExampleRanker | None,
    query: DocumentRef,
    query_text: str,
    branch: str,
    task: ExampleTask,
    snapshot_sha256: str,
    max_examples: int = 5,
    candidate_limit: int = 1000,
    current_documents: Sequence[DocumentRef] | None = None,
    text_loader: TextLoader | None = None,
    current_loader: CurrentLoader | None = None,
    validate_example: ExampleValidator | None = None,
    check_evidence: EvidenceChecker | None = None,
) -> ExampleSelection:
    """Rank one authorized accepted set, then load only selected records/texts."""
    if not 1 <= max_examples <= MAX_ACCEPTED_EXAMPLES:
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
    model_evidence: dict[int, tuple[DocumentRef, ...]] = {}
    incompatible: dict[int, str] = {}
    if task == "datamodel":
        for index, ((_, document), record) in enumerate(zip(selected, records)):
            if not isinstance(record, Mapping):
                continue
            try:
                model_evidence[index] = _model_evidence(record, document)
            except (TypeError, ValueError) as error:
                incompatible[index] = str(error)
        references = tuple(dict.fromkeys(
            reference for values in model_evidence.values() for reference in values
        ))
        visible_evidence: set[DocumentRef] = set()
        if references:
            if check_evidence is None:
                raise ValueError("model examples require current evidence access")
            visible_evidence = await check_evidence(references)
    else:
        visible_evidence = set()
    examples: list[Example] = []
    warnings: list[str] = []
    for index, ((hit, document), record) in enumerate(zip(selected, records)):
        if not isinstance(record, dict):
            warnings.append(f"accepted record unavailable: {document.document_id}")
            continue
        if index in incompatible:
            warnings.append(f"accepted example incompatible: {document.document_id}: {incompatible[index]}")
            continue
        provenance = record.get("provenance") or {}
        snapshot = provenance.get("snapshot") if isinstance(provenance, dict) else None
        if (
            not isinstance(snapshot, dict)
            or snapshot.get("closure_sha256") != snapshot_sha256
        ):
            warnings.append(f"accepted snapshot changed: {document.document_id}")
            continue
        content = record.get("content")
        expected_fields = ({"draft", "report", "section_spans"} if task == "annotation"
                           else {"explanation", "tbox", "abox"})
        if not isinstance(content, dict) or set(content) != expected_fields:
            warnings.append(f"accepted {task} output unavailable: {document.document_id}")
            continue
        auxiliary = model_evidence.get(index, ())
        if any(reference not in visible_evidence for reference in auxiliary):
            warnings.append(f"accepted example evidence unavailable: {document.document_id}")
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
                evidence_documents=auxiliary,
            )
            if task == "datamodel":
                validate_model_example(example)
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
