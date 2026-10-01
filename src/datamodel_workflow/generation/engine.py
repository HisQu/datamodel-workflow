"""Pure annotation preparation and bounded GTA execution without persistence."""

from __future__ import annotations

from datamodel_workflow.generation.execution import ProviderExecution

from datamodel_workflow.core.errors import InvalidRequest

import hashlib
import json
from collections.abc import Callable, Mapping
from typing import Any

from gta.completion import (
    CompletionService,
    Credentials,
    Message,
    estimate_tokens,
)

from .token_accounting import output_reservation_tokens
from .applicability import require_applicable_sources
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    AnnotationInput,
    PreparedRun,
    StageResult,
    prepared_example_sources,
)
from datamodel_workflow.core.reports import StageReport
from .prompts import PromptSource
from .examples import Example
from .execution import run_stage
from .pipelines import resolve_installed_pipeline
from .prompts import (
    expanded_stage_messages,
    prepare_prompt,
    render_messages,
    render_followup_messages,
    validate_followup_messages,
)
from .stages.annotate import parse_annotation, validate_annotation


def _headings(markdown: str, prefix: str) -> tuple[str, ...]:
    values: list[str] = []
    for line in markdown.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith(prefix.lower()):
            value = stripped[len(prefix) :].strip()
            if value and value not in values:
                values.append(value)
    return tuple(values)


def parse_annotation_guidelines(
    markdown: str,
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Return permitted labels and category names from the installed headings."""
    labels = _headings(markdown, "#### Label:")
    if not labels:
        raise ValueError("annotation guidelines contain no label headings")
    return labels, _headings(markdown, "### Kategorie:")


def _entities_text(entities: Any) -> str:
    if not isinstance(entities, (list, tuple)):
        raise InvalidRequest(
            "accepted example entities must be a sequence",
            code="annotation.example_entities_sequence_required",
        )
    parts = []
    for entity in entities:
        if not isinstance(entity, Mapping):
            raise InvalidRequest(
                "accepted example entity must be a mapping",
                code="annotation.example_entity_mapping_required",
            )
        label, value = entity.get("type"), entity.get("value")
        if not isinstance(label, str) or not isinstance(value, str):
            raise InvalidRequest(
                "accepted example entity needs type and value",
                code="annotation.example_entity_fields_required",
            )
        parts.append(f'[{label}: "{value}"]')
    return ", ".join(parts)


def _accepted_sections(
    source_text: str, accepted_output: Mapping[str, Any]
) -> tuple[str, ...]:
    """Recover exact sections from accepted offset layout, never split text heuristically."""
    raw_spans = accepted_output.get("section_spans")
    if not isinstance(raw_spans, (list, tuple)) or not raw_spans:
        raise InvalidRequest(
            "accepted annotation needs section spans",
            code="annotation.section_spans_required",
        )
    sections: list[str] = []
    end = -1
    for raw in raw_spans:
        if (
            not isinstance(raw, (list, tuple))
            or len(raw) != 2
            or any(type(value) is not int for value in raw)
        ):
            raise InvalidRequest(
                "accepted annotation section span is malformed",
                code="annotation.section_span_malformed",
            )
        start, stop = raw
        if not 0 <= start <= stop <= len(source_text):
            raise InvalidRequest(
                "accepted annotation section span is out of bounds",
                code="annotation.section_span_out_of_bounds",
            )
        if (end == -1 and start != 0) or (end != -1 and source_text[end:start] != "\n"):
            raise InvalidRequest(
                "accepted annotation sections do not recompose source text",
                code="annotation.sections_not_contiguous",
            )
        sections.append(source_text[start:stop])
        end = stop
    if end != len(source_text):
        raise InvalidRequest(
            "accepted annotation sections leave source text unmatched",
            code="annotation.source_text_unmatched",
        )
    return tuple(sections)


def validate_reviewed_annotation_content(
    source_text: str,
    accepted_output: Mapping[str, Any],
    allowed_labels: tuple[str, ...],
) -> None:
    """Check reviewed annotation bytes against exact source sections and current labels."""
    fields = set(accepted_output)
    if fields not in (
        {"draft", "report", "section_spans"},
        {"draft", "report", "section_spans", "status", "turns"},
    ):
        raise InvalidRequest(
            "accepted annotation has an unknown output shape",
            code="annotation.output_shape_invalid",
        )
    sections = _accepted_sections(source_text, accepted_output)
    draft = AnnotationDraft.model_validate_json(
        json.dumps(accepted_output.get("draft"), ensure_ascii=False)
    )
    if len(draft.subentries) != len(sections) - 1:
        raise InvalidRequest(
            "accepted annotation section count differs from draft",
            code="annotation.section_count_mismatch",
        )
    checked, report = validate_annotation(
        draft,
        header_text=sections[0],
        subentry_texts=sections[1:],
        allowed_labels=allowed_labels,
    )
    if not report.valid or checked != draft:
        raise InvalidRequest(
            "accepted annotation is invalid for current guidelines or source",
            code="annotation.reviewed_content_invalid",
        )
    accepted_report = StageReport.model_validate_json(
        json.dumps(accepted_output.get("report"), ensure_ascii=False)
    )
    if not accepted_report.valid or accepted_report.issues:
        raise InvalidRequest(
            "accepted annotation has no valid reviewed report",
            code="annotation.reviewed_report_invalid",
        )


def validate_annotation_example(
    example: Example, allowed_labels: tuple[str, ...]
) -> None:
    """Keep accepted few-shot examples on the same reviewed-content rule."""
    validate_reviewed_annotation_content(
        example.source_text,
        example.accepted_output,
        allowed_labels,
    )


def format_annotation_example(index: int, example: Example) -> str:
    """Render one reviewed annotation draft with the pinned NER example format."""
    sections = _accepted_sections(example.source_text, example.accepted_output)
    draft = example.accepted_output.get("draft")
    if not isinstance(draft, Mapping):
        raise InvalidRequest(
            "accepted annotation example needs a draft",
            code="annotation.example_draft_required",
        )
    header = draft.get("header")
    subentries = draft.get("subentries")
    if not isinstance(header, (list, tuple)) or not isinstance(
        subentries, (list, tuple)
    ):
        raise InvalidRequest(
            "accepted annotation example needs header and subentries",
            code="annotation.example_sections_required",
        )
    if len(subentries) != len(sections) - 1:
        raise InvalidRequest(
            "accepted annotation example section count differs from draft",
            code="annotation.example_section_count_mismatch",
        )
    lines = [
        f"--- ANNOTATION EXAMPLE {index} ---",
        "[INPUT TEXT]",
        f'Header: "{sections[0]}"',
    ]
    sub_text: list[str] = []
    sub_output: list[str] = []
    for number, entities in enumerate(subentries, start=1):
        sub_text.append(f'Subentry {number}: "{sections[number]}"')
        sub_output.append(f"Subentry {number}:\nEntities: {_entities_text(entities)}")
    lines.append("Subentries:")
    if sub_text:
        lines.extend(sub_text)
    else:
        lines[-1] = "Subentries: (None)"
    lines.extend(
        [
            "",
            "[REQUIRED OUTPUT FOR THIS EXAMPLE]",
            "Header:",
            f"Entities: {_entities_text(header)}",
            "",
            "Subentries:",
        ]
    )
    if sub_output:
        lines[-1] += "\n" + "\n".join(sub_output)
    lines.append(f"--- END EXAMPLE {index} ---")
    return "\n".join(lines)


def prepare_annotation(
    inputs: AnnotationInput,
    *,
    prompt_yaml: str,
    source: PromptSource,
    reader: Callable[[PromptSource], str] | None = None,
) -> PreparedRun:
    """Preview entrypoint; loads no data and makes no provider call."""
    prompt_set = prepare_prompt(prompt_yaml, source, reader=reader)
    require_applicable_sources(prompt_set.applicability, (inputs.document,))
    validate_followup_messages(prompt_set, feedback_limit=inputs.feedback_limit)
    resolve_installed_pipeline(prompt_set, "annotation")
    allowed, categories = parse_annotation_guidelines(inputs.guidelines)
    for example in inputs.examples:
        validate_annotation_example(example, allowed)
    target_subentries = (
        "\n".join(
            f'Subentry {index}: "{section.text}"'
            for index, section in enumerate(inputs.subentries, start=1)
        )
        or "(No subentries)"
    )
    values = {
        "intent": inputs.intent,
        "allowed_labels": ", ".join(allowed),
        "category_names": ", ".join(categories) if categories else "(none)",
        "guidelines": inputs.guidelines,
        "document.header": inputs.header.text,
        "document.subentries": target_subentries,
        "datamodel.relevant": (
            "\n\n--- RELEVANT DATAMODEL ---\n"
            + inputs.context_text
            + "\n--- END RELEVANT DATAMODEL ---"
            if inputs.context_text
            else ""
        ),
    }
    examples = tuple(
        format_annotation_example(index, example)
        for index, example in enumerate(inputs.examples, start=1)
    )
    rendered = render_messages(prompt_set, "annotate", values, examples=examples)
    if inputs.context_text and not any(
        "{datamodel.relevant}" in message.template
        for stage in prompt_set.stages
        for message in stage.messages
    ):
        raise InvalidRequest(
            "selected datamodel context is absent from this prompt set",
            code="annotation.context_marker_required",
        )
    messages = tuple(Message(role=role, content=content) for role, content in rendered)
    estimate = estimate_tokens(messages).tokens
    output_reserve = output_reservation_tokens(
        inputs.max_output_tokens, inputs.estimated_output_tokens
    )
    if (
        inputs.request_token_budget is not None
        and estimate + output_reserve > inputs.request_token_budget
    ):
        raise InvalidRequest(
            f"estimated prompt ({estimate}) plus output reserve "
            f"({output_reserve}) exceeds request token budget "
            f"({inputs.request_token_budget}); estimate is not provider-reported",
            code="generation.request_token_budget_exceeded",
        )
    return PreparedRun(
        document=inputs.document,
        intent=inputs.intent,
        header=inputs.header,
        subentries=inputs.subentries,
        snapshot=inputs.snapshot,
        selection=inputs.selection,
        configuration_sha256=inputs.configuration_sha256,
        prompt_source=source,
        prompt_set_id=prompt_set.id,
        prompt_id="annotate",
        prompt_sha256=hashlib.sha256(prompt_yaml.encode("utf-8")).hexdigest(),
        applicability=prompt_set.applicability,
        messages=messages,
        feedback=expanded_stage_messages(prompt_set, "annotate", kind="feedback"),
        resolved_block_sources=prompt_set.resolved_block_sources,
        finish=tuple(
            Message(role=role, content=content)
            for role, content in render_followup_messages(
                expanded_stage_messages(prompt_set, "annotate", kind="finish"),
            )
        ),
        allowed_labels=allowed,
        context_identity_sha256=inputs.context_identity_sha256,
        example_documents=tuple(example.document for example in inputs.examples),
        example_selection_reason=inputs.example_selection_reason,
        example_requested_count=inputs.example_requested_count,
        example_selection_warnings=inputs.example_selection_warnings,
        example_sources=(
            prepared_example_sources(inputs.examples)
            if inputs.examples
            and all(example.accepted is not None for example in inputs.examples)
            else None
        ),
        context_choice=inputs.context_choice,
        feedback_limit=inputs.feedback_limit,
        max_output_tokens=inputs.max_output_tokens,
        estimated_output_tokens=(
            inputs.estimated_output_tokens if inputs.max_output_tokens is None else None
        ),
        request_token_budget=inputs.request_token_budget,
        estimated_prompt_tokens=estimate,
        temperature=inputs.temperature,
    )


async def run_annotation(
    prepared: PreparedRun,
    *,
    service: CompletionService,
    credentials: Credentials | None = None,
) -> StageResult:
    """Use GTA for calls/retries/rate limits; retain every invalid response."""
    if prepared.feedback_limit > 0 and not prepared.feedback:
        from datamodel_workflow.core.errors import InvalidRequest

        raise InvalidRequest(
            "This recipe needs validation feedback messages. Edit the recipe and save an upgraded revision before running.",
            code="recipe.feedback_messages_required",
        )

    async def evaluate(raw: str) -> tuple[AnnotationDraft, StageReport]:
        draft, parse_issues = parse_annotation(
            raw, subentry_count=len(prepared.subentries)
        )
        return validate_annotation(
            draft,
            header_text=prepared.header.text,
            subentry_texts=tuple(section.text for section in prepared.subentries),
            allowed_labels=prepared.allowed_labels,
            parse_issues=parse_issues,
        )

    result = await run_stage(
        prepared,
        evaluate=evaluate,
        feedback=lambda issues: tuple(
            Message(role=role, content=content)
            for role, content in render_followup_messages(prepared.feedback, issues)
        ),
        finish=prepared.finish,
        execution=ProviderExecution(service, credentials=credentials),
    )
    return StageResult(
        status="valid" if result.report.valid else "needs_review",
        draft=result.output,
        report=result.report,
        section_spans=(
            (prepared.header.start, prepared.header.end),
            *((section.start, section.end) for section in prepared.subentries),
        ),
        turns=result.turns,
    )
