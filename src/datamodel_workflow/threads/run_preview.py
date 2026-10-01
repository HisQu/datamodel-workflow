"""Read-only projection of exact prepared thread inputs before provider execution."""

from __future__ import annotations

import json
from fastapi.encoders import jsonable_encoder

from datamodel_workflow.core.errors import IntegrityViolation, InvalidRequest

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from gta.completion import Message, estimate_tokens

from datamodel_workflow.core.content_hash import json_sha256
from ..generation.context import (
    CompletionSelection,
    PreparedExampleSource,
    PreparedRun,
    prepared_example_sources,
)
from ..generation.applicability import RecipeApplicability
from datamodel_workflow.generation.prompts import PromptSource
from datamodel_workflow.core.result_kinds import SavedArtifactKind
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from ..generation.stages.modelling import ProposedQuestion
from datamodel_workflow.core.text_references import DocumentRef
from ..generation.execution import estimated_request_tokens
from ..generation.token_accounting import output_reservation_tokens
from ..generation.modelling_inputs import prepared_prompt_set
from ..generation.modelling import (
    PreparedModellingRun,
    renderable_modelling_stage_messages,
)
from ..generation.modelling_inputs import evidence_sources
from ..generation.request_tools import tool_definitions
from .prepared import PreparedWork, prepared_payload
from ..corpus.config import CorpusSearchPolicy


class PreviewModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="ignore", from_attributes=True)


class PreviewMessage(PreviewModel):
    role: str
    content: str


class PreviewCall(PreviewModel):
    source_id: str | None = None
    messages: list[PreviewMessage]
    estimated_prompt_tokens: int
    estimated_request_tokens: int


class PreviewStage(PreviewModel):
    stage_id: str
    parser: str
    depends_on: list[str]
    inputs: dict[str, str] = Field(default_factory=dict)
    status: Literal["ready", "awaiting_output"]
    messages: list[PreviewMessage] | None = None
    estimated_prompt_tokens: int | None = None
    estimated_request_tokens: int | None = None
    source_id: str | None = None
    sources: list[PreviewCall] | None = None
    tools: list[str] | None = None


class PreviewPrompt(PreviewModel):
    source: PromptSource
    sha256: str
    set_id: str


class PreviewContext(PreviewModel):
    identity_sha256: str | None
    knowledge_mode: Literal["full", "ranked"]
    interpretation_allowed: bool | None


class PreviewMaterial(PreviewModel):
    alias: str
    document: DocumentRef
    source_id: str
    role: Literal["primary", "reference"]


class PreviewExampleGroup(PreviewModel):
    task: Literal["annotation", "datamodel"]
    examples: list[DocumentRef]
    example_sources: list[PreparedExampleSource]
    requested_count: int | None
    actual_count: int
    selection_reason: str
    selection_warnings: list[str]


class SelectedCQPreview(PreviewModel):
    thread_id: str
    decision_item_id: str
    result_sha256: str
    questions: list[ProposedQuestion]
    unresolved: list[str]


class SelectedArtifactPreview(PreviewModel):
    alias: str
    kind: SavedArtifactKind
    origin: SavedArtifactOrigin


class SelectedAnnotationPreview(PreviewModel):
    source_id: str
    document: DocumentRef
    snapshot_sha256: str
    accepted_revision: int
    content_sha256: str


class PreviewSearchPolicy(PreviewModel):
    query_mode: Literal["terms_any"]
    ranking: Literal["text_score_desc"]
    policy: CorpusSearchPolicy


class WorkflowPreview(PreviewModel):
    task: Literal["annotation", "datamodel"]
    prepared_input_sha256: str
    applicability: RecipeApplicability | None = None
    prompt: PreviewPrompt
    selection: CompletionSelection
    sources: list[DocumentRef]
    reference_materials: list[DocumentRef] = Field(default_factory=list)
    materials: list[PreviewMaterial] = Field(default_factory=list)
    examples: list[DocumentRef]
    example_groups: list[PreviewExampleGroup] = Field(default_factory=list)
    example_requested_count: int | None = None
    example_actual_count: int
    example_sources: list[PreparedExampleSource]
    example_selection_reason: str | None
    example_selection_warnings: list[str]
    context: PreviewContext
    stages: list[PreviewStage]
    selected_cqs: SelectedCQPreview | None = None
    selected_annotations: list[SelectedAnnotationPreview] = Field(default_factory=list)
    selected_artifacts: list[SelectedArtifactPreview] = Field(default_factory=list)
    corpus_search: PreviewSearchPolicy | None = None


def prepared_input_sha256(prepared: PreparedWork) -> str:
    """Fence all frozen inputs, including prompt bytes and correction, for run replay."""
    return json_sha256(prepared_payload(prepared))


def _messages(messages: tuple[Message, ...]) -> list[PreviewMessage]:
    if any(item.content is None for item in messages):
        raise IntegrityViolation("initial prompt message has no text content")
    return [
        PreviewMessage(role=item.role, content=item.content or "") for item in messages
    ]


def _stage_previews(prepared: PreparedModellingRun) -> list[PreviewStage]:
    prompt_set = prepared_prompt_set(prepared)
    request_budget = prepared.inputs.execution.limits.request_token_budget
    assert (
        request_budget is not None
    )  # ModellingExecution validates the narrower policy.
    stages = prompt_set.stages
    by_id = {stage.id: stage for stage in stages}
    calls: dict[str, list[dict[str, Any]]] = {}
    for stage_id, source_id, messages in renderable_modelling_stage_messages(prepared):
        stage = by_id[stage_id]
        request_tokens = estimated_request_tokens(
            messages,
            tool_definitions(
                tuple(stage.tools),
                search_policy=prepared.inputs.evidence.corpus_search_policy,
            ),
        )
        if (
            request_tokens
            + output_reservation_tokens(
                prepared.inputs.execution.limits.max_output_tokens,
                prepared.inputs.execution.limits.estimated_output_tokens,
            )
            > request_budget
        ):
            raise InvalidRequest(
                "prepared request exceeds estimated token budget before its first call",
                code="thread.preparation.token_budget",
            )
        calls.setdefault(stage_id, []).append(
            {
                "source_id": source_id,
                "messages": _messages(messages),
                "estimated_prompt_tokens": estimate_tokens(messages).tokens,
                "estimated_request_tokens": request_tokens,
            }
        )
    previews: list[PreviewStage] = []
    for stage in stages:
        rendered = calls.get(stage.id, [])
        preview: dict[str, Any] = {
            "stage_id": stage.id,
            "parser": stage.parser,
            "depends_on": list(stage.depends_on),
            "inputs": dict(stage.inputs),
            "status": "ready" if rendered else "awaiting_output",
        }
        if rendered:
            preview.update(
                {"sources": rendered} if stage.parser == "annotation" else rendered[0]
            )
            preview["tools"] = list(stage.tools)
        previews.append(PreviewStage.model_validate(preview))
    return previews


def prepared_preview(prepared: PreparedRun | PreparedModellingRun) -> WorkflowPreview:
    """Render available inputs; identify bindings that need earlier stage outputs."""
    if isinstance(prepared, PreparedRun):
        stage = {
            "stage_id": prepared.prompt_id,
            "parser": "annotation",
            "depends_on": [],
            "status": "ready",
            "messages": _messages(prepared.messages),
            "estimated_prompt_tokens": prepared.estimated_prompt_tokens,
            "estimated_request_tokens": prepared.estimated_prompt_tokens,
        }
        return WorkflowPreview.model_validate_json(
            json.dumps(
                jsonable_encoder(
                    {
                        "task": "annotation",
                        "prepared_input_sha256": prepared_input_sha256(prepared),
                        **(
                            {
                                "applicability": prepared.applicability.model_dump(
                                    mode="json"
                                )
                            }
                            if prepared.applicability is not None
                            else {}
                        ),
                        "prompt": {
                            "source": prepared.prompt_source.model_dump(mode="json"),
                            "sha256": prepared.prompt_sha256,
                            "set_id": prepared.prompt_set_id,
                        },
                        "selection": prepared.selection.model_dump(mode="json"),
                        "sources": [prepared.document.model_dump(mode="json")],
                        "examples": [
                            item.model_dump(mode="json")
                            for item in prepared.example_documents
                        ],
                        "example_requested_count": prepared.example_requested_count,
                        "example_actual_count": len(prepared.example_documents),
                        "example_sources": [
                            item.model_dump(mode="json")
                            for item in prepared.example_sources or ()
                        ],
                        "example_selection_reason": prepared.example_selection_reason,
                        "example_selection_warnings": list(
                            prepared.example_selection_warnings or ()
                        ),
                        "context": {
                            "identity_sha256": prepared.context_identity_sha256,
                            "knowledge_mode": (
                                prepared.context_choice.knowledge_mode
                                if prepared.context_choice
                                else "full"
                            ),
                            "interpretation_allowed": None,
                        },
                        "stages": [stage],
                    }
                )
            )
        )
    prompt_set = prepared_prompt_set(prepared)
    inputs = prepared.inputs
    groups = inputs.reuse.example_groups
    selected_examples = tuple(example for group in groups for example in group.examples)
    view = {
        "task": "datamodel",
        "prepared_input_sha256": prepared_input_sha256(prepared),
        **(
            {"applicability": prompt_set.applicability.model_dump(mode="json")}
            if prompt_set.applicability is not None
            else {}
        ),
        "prompt": {
            "source": prepared.prompt_source.model_dump(mode="json"),
            "sha256": prepared.prompt_sha256,
            "set_id": prompt_set.id,
        },
        "selection": inputs.execution.selection.model_dump(mode="json"),
        "sources": [
            source.document.model_dump(mode="json")
            for source in inputs.evidence.sources
        ],
        "reference_materials": [
            source.document.model_dump(mode="json")
            for source in inputs.evidence.reference_materials
        ],
        "materials": [
            {
                "alias": alias,
                "document": reference.model_dump(mode="json"),
                "source_id": next(
                    item.source_id
                    for item in evidence_sources(inputs)
                    if item.document == reference
                ),
                "role": "primary"
                if any(item.document == reference for item in inputs.evidence.sources)
                else "reference",
            }
            for alias, reference in prompt_set.materials.items()
        ],
        "examples": [
            item.document.model_dump(mode="json") for item in selected_examples
        ],
        "example_requested_count": (
            sum(group.requested_count or 0 for group in groups)
        ),
        "example_actual_count": len(selected_examples),
        "example_sources": [
            item.model_dump(mode="json")
            for item in prepared_example_sources(selected_examples)
        ],
        "example_selection_reason": "; ".join(
            f"{group.task}: {group.selection_reason}" for group in groups
        )
        or None,
        "example_selection_warnings": [
            warning for group in groups for warning in group.selection_warnings
        ],
        "context": {
            "identity_sha256": inputs.context.index_identity_sha256,
            "knowledge_mode": (
                inputs.context.context_choice.knowledge_mode
                if inputs.context.context_choice
                else "full"
            ),
            "interpretation_allowed": inputs.instruction.evidence.interpretation_allowed,
        },
        "stages": _stage_previews(prepared),
    }
    if inputs.reuse.example_groups:
        view["example_groups"] = [
            {
                "task": group.task,
                "examples": [
                    example.document.model_dump(mode="json")
                    for example in group.examples
                ],
                "example_sources": [
                    item.model_dump(mode="json")
                    for item in prepared_example_sources(group.examples)
                ],
                "requested_count": group.requested_count,
                "actual_count": len(group.examples),
                "selection_reason": group.selection_reason,
                "selection_warnings": list(group.selection_warnings),
            }
            for group in groups
        ]
    if inputs.reuse.selected_cqs is not None:
        view["selected_cqs"] = {
            "thread_id": inputs.reuse.selected_cqs.thread_id,
            "decision_item_id": inputs.reuse.selected_cqs.decision_item_id,
            "result_sha256": inputs.reuse.selected_cqs.result_sha256,
            "questions": [
                question.model_dump(mode="json")
                for question in inputs.reuse.selected_cqs.proposal.questions
            ],
            "unresolved": list(inputs.reuse.selected_cqs.proposal.unresolved),
        }
    if inputs.reuse.selected_annotations:
        view["selected_annotations"] = [
            {
                "source_id": item.source_id,
                "document": item.document.model_dump(mode="json"),
                "snapshot_sha256": item.snapshot_sha256,
                "accepted_revision": item.accepted_revision,
                "content_sha256": item.content_sha256,
            }
            for item in inputs.reuse.selected_annotations
        ]
    if inputs.reuse.selected_artifacts:
        view["selected_artifacts"] = [
            item.model_dump(
                mode="json",
                include={"alias", "kind", "origin"},
            )
            for item in inputs.reuse.selected_artifacts
        ]
    if inputs.evidence.corpus_search_policy is not None:
        view["corpus_search"] = {
            "query_mode": "terms_any",
            "ranking": "text_score_desc",
            "policy": inputs.evidence.corpus_search_policy.model_dump(mode="json"),
        }
    return WorkflowPreview.model_validate_json(
        json.dumps(jsonable_encoder(view, exclude_unset=True))
    )
