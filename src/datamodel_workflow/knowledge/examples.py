"""Accepted-only example selection shared by annotation and modelling."""

from __future__ import annotations

from datamodel_workflow.core.artifacts import ArtifactRef

from datamodel_workflow.core.errors import InvalidRequest

import hashlib
import json
from typing import Any, Literal, Protocol, Self
from collections.abc import Awaitable, Callable, Mapping, Sequence

from pydantic import BaseModel, ConfigDict, Field, model_validator
from pydantic.dataclasses import dataclass

from datamodel_workflow.core.text_references import DocumentRef
from datamodel_workflow.core.text_references import TextSha256
from datamodel_workflow.core.models import FrozenModel
from datamodel_workflow.core.limits import MAX_ACCEPTED_EXAMPLES

ExampleTask = Literal["annotation", "datamodel", "cq"]
EXAMPLE_TASKS: tuple[ExampleTask, ...] = ("annotation", "datamodel", "cq")
EXAMPLE_RESULT_TYPES: dict[ExampleTask, str] = {
    "annotation": "annotations",
    "datamodel": "model",
    "cq": "cqs",
}


class ExampleSlot(FrozenModel):
    """Accepted, similarity-ranked examples under the selected run's exact revisions."""

    result_type: Literal["annotations", "model", "cqs"]
    ontology_revision: Literal["run"] | TextSha256 = "run"
    guideline_revision: Literal["run"] | TextSha256 = "run"
    max_count: int = Field(ge=0, le=MAX_ACCEPTED_EXAMPLES)


@dataclass(frozen=True)
class Example:
    document: DocumentRef
    source_text: str
    accepted_output: Mapping[str, Any]
    snapshot_sha256: str
    score: float
    explanation: str | None = None
    accepted: AcceptedResultRevision | None = Field(
        default=None,
        exclude_if=lambda value: value is None,
    )
    evidence_documents: tuple[DocumentRef, ...] = Field(
        default=(),
        exclude_if=lambda value: not value,
    )


class AcceptedResultRevision(BaseModel):
    """Existing accepted slot and producer identity, frozen with selected bytes."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    operation_id: str = Field(min_length=1)
    run_id: str = Field(min_length=1)
    actor_id: str = Field(min_length=1)
    reference: ArtifactRef
    guideline_revision_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )


class AcceptedExampleGroup(BaseModel):
    """One task's accepted examples, selection receipt and frozen output bytes."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    task: ExampleTask
    examples: tuple[Example, ...] = Field(max_length=MAX_ACCEPTED_EXAMPLES)
    requested_count: int | None = Field(default=None, ge=0, le=MAX_ACCEPTED_EXAMPLES)
    selection_reason: str = Field(min_length=1, max_length=500)
    selection_warnings: tuple[str, ...] = ()
    slot_id: str | None = Field(default=None, exclude_if=lambda value: value is None)
    rule: ExampleSlot | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    ontology_revision_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )
    guideline_revision_sha256: TextSha256 | None = Field(
        default=None, exclude_if=lambda value: value is None
    )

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


TextLoader = Callable[[DocumentRef], Awaitable[str | None]]
CurrentLoader = Callable[[Sequence[DocumentRef]], Awaitable[Mapping[DocumentRef, str]]]
ExampleValidator = Callable[[Example], None]
EvidenceChecker = Callable[[Sequence[DocumentRef]], Awaitable[set[DocumentRef]]]


def document_vector_id(document: DocumentRef) -> str:
    """Opaque exact-revision key; isolates RG numeric vector conventions."""
    payload = json.dumps(
        document.model_dump(mode="json"),
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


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
    from datamodel_workflow.ontology_design.proposals import CQProposal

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
        from datamodel_workflow.annotation.parsing import format_annotation_example

        return format_annotation_example(index, example)
    return {"datamodel": format_model_example, "cq": format_cq_example}[task](
        index, example
    )
