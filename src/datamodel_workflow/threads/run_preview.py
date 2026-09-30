"""Read-only projection of exact prepared thread inputs before provider execution."""

from __future__ import annotations

from ..errors import IntegrityViolation, InvalidRequest

from typing import Any

from gta.completion import Message, estimate_tokens

from ..content_hash import json_sha256
from ..generation.context import PreparedRun, prepared_example_sources
from ..generation.execution import estimated_request_tokens
from ..generation.token_accounting import output_reservation_tokens
from ..generation.modelling_inputs import prepared_prompt_set
from ..generation.modelling import PreparedModellingRun, renderable_modelling_stage_messages
from ..generation.modelling_inputs import evidence_sources
from ..generation.request_tools import tool_definitions
from .prepared import PreparedWork, prepared_payload


def prepared_input_sha256(prepared: PreparedWork) -> str:
    """Fence all frozen inputs, including prompt bytes and correction, for run replay."""
    return json_sha256(prepared_payload(prepared))


def _messages(messages: tuple[Message, ...]) -> list[dict[str, str]]:
    if any(item.content is None for item in messages):
        raise IntegrityViolation("initial prompt message has no text content")
    return [{"role": item.role, "content": item.content or ""} for item in messages]


def _stage_previews(prepared: PreparedModellingRun) -> list[dict[str, Any]]:
    prompt_set = prepared_prompt_set(prepared)
    stages = prompt_set.stages
    by_id = {stage.id: stage for stage in stages}
    calls: dict[str, list[dict[str, Any]]] = {}
    for stage_id, source_id, messages in renderable_modelling_stage_messages(prepared):
        stage = by_id[stage_id]
        request_tokens = estimated_request_tokens(
            messages, tool_definitions(
                tuple(stage.tools), search_policy=prepared.inputs.corpus_search_policy,
            ),
        )
        if request_tokens + output_reservation_tokens(prepared.inputs.max_output_tokens,
                                                      prepared.inputs.estimated_output_tokens) > prepared.inputs.request_token_budget:
            raise InvalidRequest("prepared request exceeds estimated token budget before its first call", code="thread.preparation.token_budget")
        calls.setdefault(stage_id, []).append({
            "source_id": source_id, "messages": _messages(messages),
            "estimated_prompt_tokens": estimate_tokens(messages).tokens,
            "estimated_request_tokens": request_tokens,
        })
    previews: list[dict[str, Any]] = []
    for stage in stages:
        rendered = calls.get(stage.id, [])
        preview: dict[str, Any] = {
            "stage_id": stage.id, "parser": stage.parser,
            "depends_on": list(stage.depends_on), "inputs": dict(stage.inputs),
            "status": "ready" if rendered else "awaiting_output",
        }
        if rendered:
            preview.update({"sources": rendered} if stage.parser == "annotation" else rendered[0])
            preview["tools"] = list(stage.tools)
        previews.append(preview)
    return previews


def prepared_preview(prepared: PreparedRun | PreparedModellingRun) -> dict[str, Any]:
    """Render available inputs; identify bindings that need earlier stage outputs."""
    if isinstance(prepared, PreparedRun):
        stage = {
            "stage_id": prepared.prompt_id, "parser": "annotation",
            "depends_on": [], "status": "ready",
            "messages": _messages(prepared.messages),
            "estimated_prompt_tokens": prepared.estimated_prompt_tokens,
            "estimated_request_tokens": prepared.estimated_prompt_tokens,
        }
        return {
            "task": "annotation", "prepared_input_sha256": prepared_input_sha256(prepared),
            **({"applicability": prepared.applicability.model_dump(mode="json")}
               if prepared.applicability is not None else {}),
            "prompt": {"source": prepared.prompt_source.model_dump(mode="json"),
                       "sha256": prepared.prompt_sha256, "set_id": prepared.prompt_set_id},
            "selection": prepared.selection.model_dump(mode="json"),
            "sources": [prepared.document.model_dump(mode="json")],
            "examples": [item.model_dump(mode="json") for item in prepared.example_documents],
            "example_requested_count": prepared.example_requested_count,
            "example_actual_count": len(prepared.example_documents),
            "example_sources": [item.model_dump(mode="json")
                                for item in prepared.example_sources or ()],
            "example_selection_reason": prepared.example_selection_reason,
            "example_selection_warnings": list(prepared.example_selection_warnings or ()),
            "context": {
                "identity_sha256": prepared.context_identity_sha256,
                "knowledge_mode": (prepared.context_choice.knowledge_mode
                                   if prepared.context_choice else "full"),
                "interpretation_allowed": None,
            },
            "stages": [stage],
        }
    prompt_set = prepared_prompt_set(prepared)
    inputs = prepared.inputs
    groups = inputs.example_groups
    selected_examples = tuple(example for group in groups for example in group.examples)
    view = {
        "task": "datamodel", "prepared_input_sha256": prepared_input_sha256(prepared),
        **({"applicability": prompt_set.applicability.model_dump(mode="json")}
           if prompt_set.applicability is not None else {}),
        "prompt": {"source": prepared.prompt_source.model_dump(mode="json"),
                   "sha256": prepared.prompt_sha256, "set_id": prompt_set.id},
        "selection": inputs.selection.model_dump(mode="json"),
        "sources": [source.document.model_dump(mode="json") for source in inputs.sources],
        "reference_materials": [source.document.model_dump(mode="json")
                                for source in inputs.reference_materials],
        "materials": [{"alias": alias, "document": reference.model_dump(mode="json"),
                       "source_id": next(item.source_id for item in evidence_sources(inputs)
                                         if item.document == reference),
                       "role": "primary" if any(item.document == reference
                                                for item in inputs.sources) else "reference"}
                      for alias, reference in prompt_set.materials.items()],
        "examples": [item.document.model_dump(mode="json") for item in selected_examples],
        "example_requested_count": (
            sum(group.requested_count or 0 for group in groups)
        ),
        "example_actual_count": len(selected_examples),
        "example_sources": [item.model_dump(mode="json") for item in
                            prepared_example_sources(selected_examples)],
        "example_selection_reason": "; ".join(f"{group.task}: {group.selection_reason}" for group in groups) or None,
        "example_selection_warnings": [warning for group in groups for warning in group.selection_warnings],
        "context": {
            "identity_sha256": inputs.index_identity_sha256,
            "knowledge_mode": (inputs.context_choice.knowledge_mode
                               if inputs.context_choice else "full"),
            "interpretation_allowed": inputs.interpretation_allowed,
        },
        "stages": _stage_previews(prepared),
    }
    if inputs.example_groups:
        view["example_groups"] = [{
            "task": group.task,
            "examples": [example.document.model_dump(mode="json")
                         for example in group.examples],
            "example_sources": [item.model_dump(mode="json") for item in
                                prepared_example_sources(group.examples)],
            "requested_count": group.requested_count,
            "actual_count": len(group.examples),
            "selection_reason": group.selection_reason,
            "selection_warnings": list(group.selection_warnings),
        } for group in groups]
    if inputs.selected_cqs is not None:
        view["selected_cqs"] = {
            "thread_id": inputs.selected_cqs.thread_id,
            "decision_item_id": inputs.selected_cqs.decision_item_id,
            "result_sha256": inputs.selected_cqs.result_sha256,
            "questions": [question.model_dump(mode="json")
                          for question in inputs.selected_cqs.proposal.questions],
            "unresolved": list(inputs.selected_cqs.proposal.unresolved),
        }
    if inputs.selected_annotations:
        view["selected_annotations"] = [{
            "source_id": item.source_id,
            "document": item.document.model_dump(mode="json"),
            "snapshot_sha256": item.snapshot_sha256,
            "accepted_revision": item.accepted_revision,
            "content_sha256": item.content_sha256,
        } for item in inputs.selected_annotations]
    if inputs.selected_artifacts:
        view["selected_artifacts"] = [item.model_dump(
            mode="json", include={"alias", "kind", "origin"},
        ) for item in inputs.selected_artifacts]
    if inputs.corpus_search_policy is not None:
        view["corpus_search"] = {
            "query_mode": "terms_any", "ranking": "text_score_desc",
            "policy": inputs.corpus_search_policy.model_dump(mode="json"),
        }
    return view
