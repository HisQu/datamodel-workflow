"""Strict annotation parsing and exact-span checks; invalid work remains visible."""

from __future__ import annotations

import re

from ...annotation_spans import has_valid_annotation_span, infer_annotation_spans
from ..context import (
    AnnotationDraft,
    AnnotationEntity,
    AnnotationIssue,
    ValidationReport,
)

_ENTITY = re.compile(
    r'\[\s*(?:Type:\s*)?(?P<type>[^:\[\]",]+?)\s*'
    r'(?:,\s*Value\s*:|:)\s*"(?P<value>[^"]+)"\s*\]',
    re.IGNORECASE,
)
_SUBENTRY = re.compile(r"Subentry\s+(\d+)\s*:\s*$", re.IGNORECASE)


def _parse_entities_line(
    remainder: str, line_number: int,
) -> tuple[list[AnnotationEntity], list[AnnotationIssue]]:
    """Report residue before preserving the recognized entities in source order."""
    issues: list[AnnotationIssue] = []
    matches = list(_ENTITY.finditer(remainder))
    entities: list[AnnotationEntity] = []
    residue = _ENTITY.sub("", remainder).strip(" ,\t")
    if residue:
        issues.append(
            AnnotationIssue(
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
    subentry_count: int, seen: set[int], entities_seen: set[int],
    subentries_heading_seen: bool,
) -> list[AnnotationIssue]:
    issues: list[AnnotationIssue] = []
    if not subentries_heading_seen:
        issues.append(
            AnnotationIssue(
                code="missing_section",
                location="subentries",
                message="expected Subentries heading is absent",
            )
        )
    for section in range(subentry_count + 1):
        if section not in seen:
            issues.append(
                AnnotationIssue(
                    code="missing_section",
                    location="header" if section == 0 else f"subentry_{section}",
                    message="expected output section is absent",
                )
            )
        elif section not in entities_seen:
            issues.append(
                AnnotationIssue(
                    code="missing_entities",
                    location="header" if section == 0 else f"subentry_{section}",
                    message="expected Entities line is absent",
                )
            )
    return issues


def parse_annotation(
    raw: str,
    *,
    subentry_count: int,
) -> tuple[AnnotationDraft, tuple[AnnotationIssue, ...]]:
    """Parse full legacy output, reporting every unrecognized nonempty line."""
    buckets: list[list[AnnotationEntity]] = [[] for _ in range(subentry_count + 1)]
    issues: list[AnnotationIssue] = []
    seen: set[int] = set()
    entities_seen: set[int] = set()
    subentries_heading_seen = False
    current: int | None = None
    for line_number, line in enumerate(raw.splitlines(), start=1):
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.lower() == "header:":
            if subentries_heading_seen:
                issues.append(
                    AnnotationIssue(
                        code="unexpected_section",
                        location=f"line {line_number}",
                        message="Header follows Subentries",
                    )
                )
            if 0 in seen:
                issues.append(
                    AnnotationIssue(
                        code="duplicate_section",
                        location=f"line {line_number}",
                        message=stripped,
                    )
                )
            current = 0
            seen.add(0)
            continue
        if stripped.lower() == "subentries:":
            if subentries_heading_seen:
                issues.append(
                    AnnotationIssue(
                        code="duplicate_section",
                        location=f"line {line_number}",
                        message=stripped,
                    )
                )
            subentries_heading_seen = True
            current = None
            continue
        match = _SUBENTRY.fullmatch(stripped)
        if match:
            if not subentries_heading_seen:
                issues.append(
                    AnnotationIssue(
                        code="unexpected_section",
                        location=f"line {line_number}",
                        message="Subentry precedes Subentries",
                    )
                )
            number = int(match.group(1))
            if 1 <= number <= subentry_count:
                current = number
                if number in seen:
                    issues.append(
                        AnnotationIssue(
                            code="duplicate_section",
                            location=f"line {line_number}",
                            message=stripped,
                        )
                    )
                seen.add(number)
            else:
                current = None
                issues.append(
                    AnnotationIssue(
                        code="unexpected_section",
                        location=f"line {line_number}",
                        message=stripped,
                    )
                )
            continue
        if stripped.lower().startswith("entities:") and current is not None:
            if current in entities_seen:
                issues.append(
                    AnnotationIssue(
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
            AnnotationIssue(
                code="unexpected_text", location=f"line {line_number}", message=stripped
            )
        )
    issues.extend(_missing_annotation_sections(
        subentry_count, seen, entities_seen, subentries_heading_seen,
    ))
    draft = AnnotationDraft(
        header=tuple(buckets[0]),
        subentries=tuple(tuple(bucket) for bucket in buckets[1:]),
    )
    return draft, tuple(issues)


def validate_annotation(
    draft: AnnotationDraft,
    *,
    header_text: str,
    subentry_texts: tuple[str, ...],
    allowed_labels: tuple[str, ...],
    parse_issues: tuple[AnnotationIssue, ...] = (),
) -> tuple[AnnotationDraft, ValidationReport]:
    """Assign stable code-point spans and report labels, boundaries and overlaps."""
    issues = list(parse_issues)
    sections = (("header", header_text, draft.header),) + tuple(
        (f"subentry_{index + 1}", text, draft.subentries[index])
        for index, text in enumerate(subentry_texts)
    )
    checked: list[tuple[AnnotationEntity, ...]] = []
    for name, text, entities in sections:
        inferred = infer_annotation_spans(
            text,
            [
                {"type": entity.type, "value": entity.value, "_source_index": index}
                for index, entity in enumerate(entities)
            ],
        )
        spans = {item["_source_index"]: item for item in inferred.spanned}
        farthest_end = 0
        section_entities: list[AnnotationEntity] = []
        for index, entity in enumerate(entities):
            location = f"{name}.entity_{index + 1}"
            if entity.type not in allowed_labels:
                issues.append(
                    AnnotationIssue(
                        code="invalid_label",
                        location=location,
                        message=f"unknown label: {entity.type}",
                    )
                )
            span = spans.get(index)
            if span is None or not has_valid_annotation_span(text, span):
                issues.append(
                    AnnotationIssue(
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
                    AnnotationIssue(
                        code="not_standalone",
                        location=location,
                        message="value is inside a larger token",
                    )
                )
            # Inference scans forward from the last start, so one high-water
            # mark detects every overlap without quadratic pairwise checks.
            if start < farthest_end:
                issues.append(
                    AnnotationIssue(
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
    return annotated, ValidationReport(valid=not issues, issues=tuple(issues))
