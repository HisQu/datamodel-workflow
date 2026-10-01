"""Accepted-only example selection shared by annotation and modelling."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

import asyncio
import hashlib
import json
from copy import deepcopy
from dataclasses import dataclass as standard_dataclass
from importlib import import_module
from pathlib import Path
from typing import Any, Literal, Protocol, Self, cast
from collections.abc import Awaitable, Callable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.dataclasses import dataclass

from datamodel_workflow.core.text_references import DocumentRef, document_text_matches
from datamodel_workflow.core.scopes import AcceptedScope
from .limits import MAX_ACCEPTED_EXAMPLES

ExampleTask = Literal["annotation", "datamodel", "cq"]
EXAMPLE_TASKS: tuple[ExampleTask, ...] = ("annotation", "datamodel", "cq")


@dataclass(frozen=True)
class Example:
    document: DocumentRef
    source_text: str
    accepted_output: Mapping[str, Any]
    snapshot_sha256: str
    score: float
    explanation: str | None = None
    accepted: AcceptedExampleRevision | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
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
        if (
            self.requested_count is not None
            and len(self.examples) > self.requested_count
        ):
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


@standard_dataclass(frozen=True)
class ExampleSelectionRequest:
    """Exact query scope and ranked selection bounds for one accepted task."""

    query: DocumentRef
    query_text: str
    branch: str
    task: ExampleTask
    snapshot_sha256: str
    max_examples: int = 5
    candidate_limit: int = 1000


@standard_dataclass(frozen=True)
class RankedAcceptedExample:
    """One selected record with its authorized current text and evidence closure."""

    record: dict[str, Any]
    document: DocumentRef
    text: str
    content: dict[str, Any]
    auxiliary: tuple[DocumentRef, ...]
    score: float


def _accepted_revision(record: Mapping[str, Any]) -> AcceptedExampleRevision:
    provenance = record.get("provenance")
    if not isinstance(provenance, Mapping):
        raise IntegrityViolation("accepted record has no producer provenance")
    fields = (
        "thread_id",
        "attempt_id",
        "draft_item_id",
        "draft_revision",
        "operation_id",
    )
    return AcceptedExampleRevision.model_validate(
        {
            "revision": record.get("revision"),
            **{field: provenance.get(field) for field in fields},
        }
    )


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
    index = index_type.load(path, revision)
    for reference in index.references.values():
        mapped = reference.document
        document = DocumentRef(
            project_id=mapped.project_id,
            corpus_id=mapped.corpus_id,
            document_id=mapped.document_id,
            revision=mapped.revision,
            text_sha256=mapped.text_sha256,
        )
        if mapped.document_key != document_vector_id(document):
            raise IntegrityViolation(
                "example index document key differs from its exact source mapping"
            )
    return cast(ExampleRanker, index)


def validate_model_example(example: Example) -> None:
    """Accept only the curated, bounded research-example projection."""
    output = example.accepted_output
    if set(output) != {"explanation", "tbox", "abox"} or any(
        not isinstance(output[field], str) or not output[field].strip()
        for field in ("explanation", "tbox", "abox")
    ):
        raise InvalidRequest(
            "accepted model example needs explanation, TBox and ABox",
            code="examples.model_content_invalid",
        )
    if example.accepted is None:
        raise InvalidRequest(
            "accepted model example needs a shared revision",
            code="examples.model_revision_required",
        )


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


def validate_cq_example(example: Example) -> None:
    """Reviewed proposed questions carry no executable query or expected answer."""
    from .stages.modelling import CQProposal

    if (
        set(example.accepted_output) != {"questions", "unresolved"}
        or example.accepted is None
    ):
        raise InvalidRequest(
            "accepted CQ example needs reviewed questions and a shared revision",
            code="examples.cq_content_or_revision_invalid",
        )
    CQProposal.model_validate_json(json.dumps(dict(example.accepted_output)))


def format_cq_example(index: int, example: Example) -> str:
    validate_cq_example(example)
    return (
        f"--- CQ EXAMPLE {index} ---\n"
        f"[SOURCE TEXT]\n{example.source_text}\n\n"
        f"[REVIEWED PROPOSED QUESTIONS]\n{json.dumps(dict(example.accepted_output), ensure_ascii=False)}\n"
        f"--- END CQ EXAMPLE {index} ---"
    )


def format_example(task: ExampleTask, index: int, example: Example) -> str:
    """One public-content renderer for frozen markers and preparation validation."""
    if task == "annotation":
        from .engine import format_annotation_example

        return format_annotation_example(index, example)
    return {"datamodel": format_model_example, "cq": format_cq_example}[task](
        index, example
    )


def _example_evidence(
    record: Mapping[str, Any], primary: DocumentRef
) -> tuple[DocumentRef, ...]:
    provenance = record.get("provenance")
    raw = (
        provenance.get("evidence_documents")
        if isinstance(provenance, Mapping)
        else None
    )
    if not isinstance(raw, (list, tuple)) or not raw:
        raise InvalidRequest(
            "accepted research example has no exact evidence closure",
            code="examples.evidence_required",
        )
    references = tuple(DocumentRef.model_validate(value) for value in raw)
    if primary not in references:
        raise InvalidRequest(
            "accepted research example omits its primary source",
            code="examples.primary_evidence_required",
        )
    if any(
        (ref.project_id, ref.corpus_id) != (primary.project_id, primary.corpus_id)
        for ref in references
    ):
        raise InvalidRequest(
            "accepted research example evidence is outside the source corpus",
            code="examples.evidence_corpus_mismatch",
        )
    return tuple(dict.fromkeys(ref for ref in references if ref != primary))


async def _visible_example_evidence(
    selected: Sequence[tuple[RankedHit, DocumentRef]],
    records: Sequence[dict[str, Any] | None],
    task: ExampleTask,
    check_evidence: EvidenceChecker | None,
) -> tuple[dict[int, tuple[DocumentRef, ...]], dict[int, str], set[DocumentRef]]:
    evidence: dict[int, tuple[DocumentRef, ...]] = {}
    incompatible: dict[int, str] = {}
    if task in {"datamodel", "cq"}:
        for index, ((_, document), record) in enumerate(
            zip(selected, records, strict=True)
        ):
            if not isinstance(record, Mapping):
                continue
            try:
                evidence[index] = _example_evidence(record, document)
            except (TypeError, ValueError, InvalidRequest) as error:
                incompatible[index] = str(error)
        references = tuple(
            dict.fromkeys(
                reference for values in evidence.values() for reference in values
            )
        )
        visible_evidence: set[DocumentRef] = set()
        if references:
            if check_evidence is None:
                raise InvalidRequest(
                    "research examples require current evidence access",
                    code="examples.evidence_access_required",
                )
            visible_evidence = await check_evidence(references)
    else:
        visible_evidence = set()
    return evidence, incompatible, visible_evidence


def _accepted_content(
    record: dict[str, Any],
    document: DocumentRef,
    task: ExampleTask,
    snapshot_sha256: str,
) -> tuple[dict[str, Any] | None, str | None]:
    provenance = record.get("provenance") or {}
    snapshot = provenance.get("snapshot") if isinstance(provenance, dict) else None
    if (
        not isinstance(snapshot, dict)
        or snapshot.get("closure_sha256") != snapshot_sha256
    ):
        return None, f"accepted snapshot changed: {document.document_id}"
    content = record.get("content")
    expected_fields = {
        "annotation": {"draft", "report", "section_spans"},
        "datamodel": {"explanation", "tbox", "abox"},
        "cq": {"questions", "unresolved"},
    }[task]
    if not isinstance(content, dict) or set(content) != expected_fields:
        return None, f"accepted {task} output unavailable: {document.document_id}"
    return content, None


async def _current_example_text(
    document: DocumentRef,
    current_texts: Mapping[DocumentRef, str] | None,
    text_loader: TextLoader | None,
) -> str | None:
    if current_texts is not None:
        return current_texts.get(document)
    return await text_loader(document) if text_loader is not None else None


def require_example_query_text(document: DocumentRef, text: str) -> None:
    """Reject a caller query whose text differs from its exact revision."""
    if not document_text_matches(document, text):
        raise InvalidRequest(
            "Document text does not match the reference text_sha256.",
            code="examples.query.text_mismatch",
        )


def _validate_selection_request(
    request: ExampleSelectionRequest,
    current_loader: CurrentLoader | None,
    current_documents: Sequence[DocumentRef] | None,
    text_loader: TextLoader | None,
) -> None:
    if not 1 <= request.max_examples <= MAX_ACCEPTED_EXAMPLES:
        raise InvalidRequest(
            f"max_examples must be between 1 and {MAX_ACCEPTED_EXAMPLES}",
            code="examples.requested_count_out_of_range",
        )
    if not 1 <= request.candidate_limit <= 10000:
        raise InvalidRequest(
            "candidate_limit must be between 1 and 10000",
            code="examples.candidate_limit_out_of_range",
        )
    if (current_loader is None) == (current_documents is None or text_loader is None):
        raise InvalidRequest(
            "supply either a current batch loader or current refs/text loader",
            code="examples.current_loader_selection_invalid",
        )
    require_example_query_text(request.query, request.query_text)


def _validated_example(
    selected: RankedAcceptedExample,
    *,
    snapshot_sha256: str,
    task: ExampleTask,
    validate_example: ExampleValidator | None,
) -> tuple[Example | None, str | None]:
    if not document_text_matches(selected.document, selected.text):
        return None, f"source text revision changed: {selected.document.document_id}"
    explanation = selected.record.get("reviewed_explanation")
    try:
        example = Example(
            document=selected.document,
            source_text=selected.text,
            accepted_output=deepcopy(selected.content),
            snapshot_sha256=snapshot_sha256,
            score=selected.score,
            explanation=explanation if isinstance(explanation, str) else None,
            accepted=_accepted_revision(selected.record),
            evidence_documents=selected.auxiliary,
        )
        if task == "datamodel":
            validate_model_example(example)
        elif task == "cq":
            validate_cq_example(example)
        if validate_example is not None:
            validate_example(example)
    except (TypeError, ValueError, InvalidRequest) as exc:
        return (
            None,
            f"accepted example incompatible: {selected.document.document_id}: {exc}",
        )
    return example, None


async def select_examples(
    *,
    accepted: AcceptedExamples,
    ranker: ExampleRanker | None,
    request: ExampleSelectionRequest,
    current_documents: Sequence[DocumentRef] | None = None,
    text_loader: TextLoader | None = None,
    current_loader: CurrentLoader | None = None,
    validate_example: ExampleValidator | None = None,
    check_evidence: EvidenceChecker | None = None,
) -> ExampleSelection:
    """Rank one authorized accepted set, then load only selected records/texts."""
    _validate_selection_request(
        request,
        current_loader,
        current_documents,
        text_loader,
    )
    eligible = await accepted.eligible_document_refs(
        project_id=request.query.project_id,
        branch=request.branch,
        task=request.task,
        snapshot_sha256=request.snapshot_sha256,
        corpus_id=request.query.corpus_id,
        limit=request.candidate_limit,
    )
    if not eligible:
        return ExampleSelection(
            (), "no_accepted_examples", requested_count=request.max_examples
        )
    current_texts = (
        await current_loader(eligible) if current_loader is not None else None
    )
    authorized = set(
        current_texts if current_texts is not None else current_documents or ()
    )
    candidates = {
        document_vector_id(document): document
        for document in eligible
        if document in authorized and document != request.query
    }
    if not candidates:
        return ExampleSelection(
            (), "no_current_accepted_examples", requested_count=request.max_examples
        )
    if ranker is None:
        return ExampleSelection(
            (), "missing_index", requested_count=request.max_examples
        )
    ranked = await asyncio.to_thread(
        ranker.similar,
        document_vector_id(request.query),
        request.query.text_sha256,
        {key: document.text_sha256 for key, document in candidates.items()},
        request.max_examples,
    )
    if not ranked.hits:
        return ExampleSelection(
            (),
            ranked.reason or "no_candidate_vectors",
            requested_count=request.max_examples,
        )
    selected = [
        (hit, candidates[hit.document_id])
        for hit in ranked.hits[: request.max_examples]
        if hit.document_id in candidates
    ]
    scopes = [
        AcceptedScope(
            project_id=request.query.project_id,
            branch=request.branch,
            task=request.task,
            snapshot_sha256=request.snapshot_sha256,
            document=document,
        )
        for _, document in selected
    ]
    records = await accepted.accepted_many(scopes)
    if len(records) != len(selected):
        raise IntegrityViolation("accepted store returned an incomplete batch")
    evidence, incompatible, visible_evidence = await _visible_example_evidence(
        selected,
        records,
        request.task,
        check_evidence,
    )
    examples: list[Example] = []
    warnings: list[str] = []
    for index, ((hit, document), record) in enumerate(
        zip(selected, records, strict=True)
    ):
        if not isinstance(record, dict):
            warnings.append(f"accepted record unavailable: {document.document_id}")
            continue
        if index in incompatible:
            warnings.append(
                f"accepted example incompatible: {document.document_id}: {incompatible[index]}"
            )
            continue
        content, warning = _accepted_content(
            record, document, request.task, request.snapshot_sha256
        )
        if warning is not None:
            warnings.append(warning)
            continue
        assert content is not None
        auxiliary = evidence.get(index, ())
        if any(reference not in visible_evidence for reference in auxiliary):
            warnings.append(
                f"accepted example evidence unavailable: {document.document_id}"
            )
            continue
        text = await _current_example_text(document, current_texts, text_loader)
        if text is None:
            warnings.append(f"source text unavailable: {document.document_id}")
            continue
        example, warning = _validated_example(
            RankedAcceptedExample(
                record, document, text, content, auxiliary, hit.score
            ),
            snapshot_sha256=request.snapshot_sha256,
            task=request.task,
            validate_example=validate_example,
        )
        if warning is not None:
            warnings.append(warning)
            continue
        assert example is not None
        examples.append(example)
    return ExampleSelection(
        tuple(examples),
        None if examples else "selected_examples_unavailable",
        tuple(warnings),
        request.max_examples,
    )
