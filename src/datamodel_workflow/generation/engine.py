"""Pure annotation preparation and bounded GTA execution without persistence."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

from gta.completion import (
    CompletionRequest,
    CompletionService,
    Credentials,
    Message,
    estimate_tokens,
)

from .context import (
    AnnotationInput,
    AnnotationIssue,
    GenerationTurn,
    PreparedRun,
    PromptSource,
    StageResult,
)
from .examples import Example
from .prompts import parse_prompt_set, personal_prompt_path, render_messages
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


def _entities_text(entities: Any) -> str:
    if not isinstance(entities, (list, tuple)):
        raise ValueError("accepted example entities must be a sequence")
    parts = []
    for entity in entities:
        if not isinstance(entity, Mapping):
            raise ValueError("accepted example entity must be a mapping")
        label, value = entity.get("type"), entity.get("value")
        if not isinstance(label, str) or not isinstance(value, str):
            raise ValueError("accepted example entity needs type and value")
        parts.append(f'[{label}: "{value}"]')
    return ", ".join(parts)


def _example_sections(example: Example) -> tuple[str, ...]:
    """Recover exact sections from accepted offset layout, never split text heuristically."""
    raw_spans = example.accepted_output.get("section_spans")
    if not isinstance(raw_spans, (list, tuple)) or not raw_spans:
        raise ValueError("accepted annotation example needs section spans")
    sections: list[str] = []
    end = -1
    for raw in raw_spans:
        if (
            not isinstance(raw, (list, tuple))
            or len(raw) != 2
            or any(type(value) is not int for value in raw)
        ):
            raise ValueError("accepted annotation section span is malformed")
        start, stop = raw
        if not 0 <= start <= stop <= len(example.source_text):
            raise ValueError("accepted annotation section span is out of bounds")
        if (end == -1 and start != 0) or (
            end != -1 and example.source_text[end:start] != "\n"
        ):
            raise ValueError(
                "accepted annotation sections do not recompose source text"
            )
        sections.append(example.source_text[start:stop])
        end = stop
    if end != len(example.source_text):
        raise ValueError("accepted annotation sections leave source text unmatched")
    return tuple(sections)


def _example_block(index: int, example: Example) -> str:
    """Render one reviewed WP8 draft with the pinned NER example format."""
    sections = _example_sections(example)
    draft = example.accepted_output.get("draft")
    if not isinstance(draft, Mapping):
        raise ValueError("accepted annotation example needs a draft")
    header = draft.get("header")
    subentries = draft.get("subentries")
    if not isinstance(header, (list, tuple)) or not isinstance(
        subentries, (list, tuple)
    ):
        raise ValueError("accepted annotation example needs header and subentries")
    if len(subentries) != len(sections) - 1:
        raise ValueError("accepted annotation example section count differs from draft")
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
) -> PreparedRun:
    """Preview entrypoint; loads no data and makes no provider call."""
    prompt_set = parse_prompt_set(prompt_yaml)
    if (
        len(prompt_set.stages) != 1
        or prompt_set.stages[0].id != "annotate"
        or prompt_set.stages[0].tools
        or prompt_set.stages[0].depends_on
    ):
        raise ValueError(
            "annotation engine supports one annotate stage without tools or dependencies"
        )
    if source.scope == "personal" and source.path != personal_prompt_path(
        source.owner_id or "", prompt_set.id
    ):
        raise ValueError("selected personal prompt path differs from its set ID")
    allowed = _headings(inputs.guidelines, "#### Label:")
    if not allowed:
        raise ValueError("annotation guidelines contain no label headings")
    categories = _headings(inputs.guidelines, "### Kategorie:")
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
        _example_block(index, example)
        for index, example in enumerate(inputs.examples, start=1)
    )
    rendered = render_messages(prompt_set, "annotate", values, examples=examples)
    if inputs.context_text and not any(
        "{datamodel.relevant}" in message.template
        for stage in prompt_set.stages
        for message in stage.messages
    ):
        raise ValueError("selected datamodel context is absent from this prompt set")
    messages = tuple(Message(role=role, content=content) for role, content in rendered)
    estimate = estimate_tokens(messages).tokens
    if (
        inputs.request_token_budget is not None
        and estimate + (inputs.max_output_tokens or 0) > inputs.request_token_budget
    ):
        raise ValueError(
            f"estimated prompt ({estimate}) plus output reserve "
            f"({inputs.max_output_tokens or 0}) exceeds request token budget "
            f"({inputs.request_token_budget}); estimate is not provider-reported"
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
        messages=messages,
        allowed_labels=allowed,
        context_identity_sha256=inputs.context_identity_sha256,
        example_documents=tuple(example.document for example in inputs.examples),
        example_selection_reason=inputs.example_selection_reason,
        feedback_limit=inputs.feedback_limit,
        max_output_tokens=inputs.max_output_tokens,
        request_token_budget=inputs.request_token_budget,
        estimated_prompt_tokens=estimate,
        temperature=inputs.temperature,
    )


def _feedback(issues: tuple[AnnotationIssue, ...]) -> str:
    numbered = "\n".join(
        f"{index}. {issue.location}: {issue.code} — {issue.message}"
        for index, issue in enumerate(issues, start=1)
    )
    return (
        "Your previous annotation output failed validation. Correct every issue "
        "and return the complete Header/Subentries output again, without prose.\n"
        f"{numbered}"
    )


async def run_annotation(
    prepared: PreparedRun,
    *,
    service: CompletionService,
    credentials: Credentials | None = None,
) -> StageResult:
    """Use GTA for calls/retries/rate limits; retain every invalid response."""
    messages = prepared.messages
    turns: list[GenerationTurn] = []
    final_draft = None
    final_report = None
    for attempt in range(prepared.feedback_limit + 1):
        estimated = estimate_tokens(messages).tokens
        if (
            prepared.request_token_budget is not None
            and estimated + (prepared.max_output_tokens or 0)
            > prepared.request_token_budget
        ):
            if final_draft is None or final_report is None:
                raise ValueError(
                    "prepared request exceeds estimated token budget before its first call"
                )
            final_report = final_report.model_copy(
                update={
                    "valid": False,
                    "issues": (
                        *final_report.issues,
                        AnnotationIssue(
                            code="feedback_budget_exceeded",
                            location="request",
                            message="estimated feedback request exceeds token budget; estimate is not provider-reported",
                        ),
                    ),
                }
            )
            break
        request = CompletionRequest(
            provider=prepared.selection.provider,
            model=prepared.selection.model,
            messages=messages,
            connection_mode="mock" if prepared.selection.provider == "test" else "api",
            max_output_tokens=prepared.max_output_tokens,
            temperature=prepared.temperature,
        )
        response = await service.complete(request, credentials=credentials)
        raw = response.message.content or ""
        draft, parse_issues = parse_annotation(
            raw, subentry_count=len(prepared.subentries)
        )
        final_draft, final_report = validate_annotation(
            draft,
            header_text=prepared.header.text,
            subentry_texts=tuple(section.text for section in prepared.subentries),
            allowed_labels=prepared.allowed_labels,
            parse_issues=parse_issues,
        )
        turns.append(
            GenerationTurn(
                messages=messages,
                raw_response=raw,
                usage=response.usage,
                report=final_report,
            )
        )
        if final_report.valid:
            break
        if attempt < prepared.feedback_limit:
            messages = (
                *messages,
                Message(role="assistant", content=raw),
                Message(role="user", content=_feedback(final_report.issues)),
            )
    if final_draft is None or final_report is None:
        raise RuntimeError("annotation run ended without a provider response")
    return StageResult(
        status="valid" if final_report.valid else "needs_review",
        draft=final_draft,
        report=final_report,
        section_spans=(
            (prepared.header.start, prepared.header.end),
            *((section.start, section.end) for section in prepared.subentries),
        ),
        turns=tuple(turns),
    )
