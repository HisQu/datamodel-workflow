"""Strict annotation parsing and exact-span checks; invalid work remains visible."""

from __future__ import annotations

import re
import json
from collections.abc import Mapping
from typing import Literal, Any, Protocol

from datamodel_workflow.annotation.spans import (
    has_valid_annotation_span,
    infer_annotation_spans,
)
from datamodel_workflow.annotation.models import AnnotationDraft, AnnotationEntity
from datamodel_workflow.core.reports import Issue, StageReport

from datamodel_workflow.core.errors import InvalidRequest


class Example(Protocol):
    """The reviewed fields an accepted example contributes to a prompt."""

    @property
    def source_text(self) -> str: ...

    @property
    def accepted_output(self) -> Mapping[str, Any]: ...


_ENTITY = re.compile(
    r'\[\s*(?:Type:\s*)?(?P<type>[^:\[\]",]+?)\s*'
    r'(?:,\s*Value\s*:|:)\s*"(?P<value>[^"]+)"\s*\]',
    re.IGNORECASE,
)
_SUBENTRY = re.compile(r"Subentry\s+(\d+)\s*:\s*$", re.IGNORECASE)


def _parse_entities_line(
    remainder: str,
    line_number: int,
) -> tuple[list[AnnotationEntity], list[Issue]]:
    """Report residue before preserving the recognized entities in source order."""
    issues: list[Issue] = []
    matches = list(_ENTITY.finditer(remainder))
    entities: list[AnnotationEntity] = []
    residue = _ENTITY.sub("", remainder).strip(" ,\t")
    if residue:
        issues.append(
            Issue(
                code="malformed_entity",
                location=f"line {line_number}",
                message=residue,
            )
        )
    for entity in matches:
        entities.append(
            AnnotationEntity(
                type=entity.group("type").strip(),
                value=entity.group("value"),
            )
        )

    return entities, issues


def _missing_annotation_sections(
    subentry_count: int,
    seen: set[int],
    entities_seen: set[int],
    subentries_heading_seen: bool,
) -> list[Issue]:
    issues: list[Issue] = []
    if not subentries_heading_seen:
        issues.append(
            Issue(
                code="missing_section",
                location="subentries",
                message="expected Subentries heading is absent",
            )
        )
    for section in range(subentry_count + 1):
        if section not in seen:
            issues.append(
                Issue(
                    code="missing_section",
                    location="header" if section == 0 else f"subentry_{section}",
                    message="expected output section is absent",
                )
            )
        elif section not in entities_seen:
            issues.append(
                Issue(
                    code="missing_entities",
                    location="header" if section == 0 else f"subentry_{section}",
                    message="expected Entities line is absent",
                )
            )
    return issues


def _annotation_section(line: str) -> tuple[Literal["header", "subentry"], int] | None:
    """Recognize a source section heading without granting its position validity."""
    if line.lower() == "header:":
        return "header", 0
    match = _SUBENTRY.fullmatch(line)
    return ("subentry", int(match.group(1))) if match is not None else None


def parse_annotation(
    raw: str,
    *,
    subentry_count: int,
) -> tuple[AnnotationDraft, tuple[Issue, ...]]:
    """Parse full legacy output, reporting every unrecognized nonempty line."""
    buckets: list[list[AnnotationEntity]] = [[] for _ in range(subentry_count + 1)]
    issues: list[Issue] = []
    seen: set[int] = set()
    entities_seen: set[int] = set()
    subentries_heading_seen = False
    current: int | None = None
    for line_number, line in enumerate(raw.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower() == "subentries:":
            if subentries_heading_seen:
                issues.append(
                    Issue(
                        code="duplicate_section",
                        location=f"line {line_number}",
                        message=stripped,
                    )
                )
            subentries_heading_seen = True
            current = None
            continue
        section = _annotation_section(stripped)
        if section is not None:
            kind, number = section
            if (kind == "header" and subentries_heading_seen) or (
                kind == "subentry" and not subentries_heading_seen
            ):
                issues.append(
                    Issue(
                        code="unexpected_section",
                        location=f"line {line_number}",
                        message="Header follows Subentries"
                        if kind == "header"
                        else "Subentry precedes Subentries",
                    )
                )
            if kind == "subentry" and not 1 <= number <= subentry_count:
                current = None
                issues.append(
                    Issue(
                        code="unexpected_section",
                        location=f"line {line_number}",
                        message=stripped,
                    )
                )
                continue
            current = number
            if number in seen:
                issues.append(
                    Issue(
                        code="duplicate_section",
                        location=f"line {line_number}",
                        message=stripped,
                    )
                )
            seen.add(number)
            continue
        if stripped.lower().startswith("entities:") and current is not None:
            if current in entities_seen:
                issues.append(
                    Issue(
                        code="duplicate_entities",
                        location=f"line {line_number}",
                        message="repeated Entities line",
                    )
                )
            entities_seen.add(current)
            remainder = stripped.split(":", 1)[1].strip()
            entities, entity_issues = _parse_entities_line(remainder, line_number)
            issues.extend(entity_issues)
            buckets[current].extend(entities)
            continue
        issues.append(
            Issue(
                code="unexpected_text", location=f"line {line_number}", message=stripped
            )
        )
    issues.extend(
        _missing_annotation_sections(
            subentry_count,
            seen,
            entities_seen,
            subentries_heading_seen,
        )
    )
    draft = AnnotationDraft(
        header=tuple(buckets[0]),
        subentries=tuple(tuple(bucket) for bucket in buckets[1:]),
    )
    return draft, tuple(issues)


def _section_spans(
    text: str, entities: tuple[AnnotationEntity, ...]
) -> dict[int, dict[str, Any]]:
    values = [
        {**entity.model_dump(), "_source_index": index}
        for index, entity in enumerate(entities)
    ]
    inferred = infer_annotation_spans(
        text,
        [
            value
            for value in values
            if (value["start"] is None and value["end"] is None)
            or has_valid_annotation_span(text, value)
        ],
    )
    spans = {item["_source_index"]: item for item in inferred.spanned}
    for index, entity in enumerate(entities):
        if entity.start is not None or entity.end is not None:
            spans[index] = values[index]
    return spans


def validate_annotation(
    draft: AnnotationDraft,
    *,
    header_text: str,
    subentry_texts: tuple[str, ...],
    allowed_labels: tuple[str, ...],
    parse_issues: tuple[Issue, ...] = (),
) -> tuple[AnnotationDraft, StageReport]:
    """Assign stable code-point spans and report labels, boundaries and overlaps."""
    issues = list(parse_issues)
    sections = (
        ("header", header_text, draft.header),
        *(
            (f"subentry_{index + 1}", text, draft.subentries[index])
            for index, text in enumerate(subentry_texts)
        ),
    )
    checked: list[tuple[AnnotationEntity, ...]] = []
    for name, text, entities in sections:
        spans = _section_spans(text, entities)
        farthest_end = 0
        section_entities: list[AnnotationEntity] = []
        for index, entity in enumerate(entities):
            location = f"{name}.entity_{index + 1}"
            if entity.type not in allowed_labels:
                issues.append(
                    Issue(
                        code="invalid_label",
                        location=location,
                        message=f"unknown label: {entity.type}",
                    )
                )
            span = spans.get(index)
            if span is None or not has_valid_annotation_span(text, span):
                issues.append(
                    Issue(
                        code="missing_exact_span",
                        location=location,
                        message="value has no exact source span",
                    )
                )
                section_entities.append(entity)
                continue
            start, end = span["start"], span["end"]
            before = text[start - 1] if start else ""
            after = text[end] if end < len(text) else ""
            if (before and (before.isalnum() or before == "_")) or (
                after and (after.isalnum() or after == "_")
            ):
                issues.append(
                    Issue(
                        code="not_standalone",
                        location=location,
                        message="value is inside a larger token",
                    )
                )
            # Inference scans forward from the last start, so one high-water
            # mark detects every overlap without quadratic pairwise checks.
            if start < farthest_end:
                issues.append(
                    Issue(
                        code="overlapping_span",
                        location=location,
                        message="annotation overlaps a previous span",
                    )
                )
            farthest_end = max(farthest_end, end)
            section_entities.append(
                entity.model_copy(update={"start": start, "end": end})
            )
        checked.append(tuple(section_entities))
    annotated = AnnotationDraft(header=checked[0], subentries=tuple(checked[1:]))
    return annotated, StageReport(valid=not issues, issues=tuple(issues))


def guideline_heading(line: str, prefix: str) -> str | None:
    stripped = line.strip()
    if stripped.lower().startswith(prefix.lower()):
        return stripped[len(prefix) :].strip() or None
    return None


def _headings(markdown: str, prefix: str) -> tuple[str, ...]:
    values: list[str] = []
    for line in markdown.splitlines():
        value = guideline_heading(line, prefix)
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
