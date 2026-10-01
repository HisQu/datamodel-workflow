from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from datamodel_workflow.core.text_references import validate_text_span


@dataclass(frozen=True)
class AnnotationSpanInferenceResult:
    spanned: list[dict[str, Any]]
    omitted: list[dict[str, Any]]


def _entity_dict(entity: Any) -> dict[str, Any]:
    if hasattr(entity, "model_dump"):
        return dict(entity.model_dump())
    if hasattr(entity, "dict"):
        return dict(entity.dict())
    if isinstance(entity, dict):
        return dict(entity)
    return dict(getattr(entity, "__dict__", {}))


def _integer_span_value(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value


def has_valid_annotation_span(text: str, entity: Any) -> bool:
    entity_dict = _entity_dict(entity)
    start = _integer_span_value(entity_dict.get("start"))
    end = _integer_span_value(entity_dict.get("end"))
    if start is None or end is None:
        return False

    try:
        validate_text_span(text, start, end)
    except ValueError:
        return False

    value = str(entity_dict.get("value") or "")
    return text[start:end] == value


def infer_annotation_spans(
    text: str, entities: list[Any]
) -> AnnotationSpanInferenceResult:
    spanned: list[dict[str, Any]] = []
    omitted: list[dict[str, Any]] = []
    cursor = 0

    for entity in entities:
        entity_dict = _entity_dict(entity)
        if has_valid_annotation_span(text, entity_dict):
            spanned.append(entity_dict)
            cursor = max(cursor, int(entity_dict["start"]) + 1)
            continue

        value = str(entity_dict.get("value") or "")
        if not value:
            omitted.append(entity_dict)
            continue

        start = text.find(value, cursor)
        if start == -1:
            omitted.append(entity_dict)
            continue

        end = start + len(value)
        spanned.append(
            {
                **entity_dict,
                "start": start,
                "end": end,
            }
        )
        cursor = start + 1

    return AnnotationSpanInferenceResult(spanned=spanned, omitted=omitted)


def infer_regest_annotation_spans(
    *,
    header_text: str,
    subentry_texts: list[str],
    header_entities: list[Any],
    subentry_entities: list[Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    header_result = infer_annotation_spans(header_text, header_entities)
    spanned_subentries: list[dict[str, Any]] = []
    omitted_subentries: list[dict[str, Any]] = []

    entities_by_subentry: dict[int, list[dict[str, Any]]] = {}
    for entity in subentry_entities:
        entity_dict = _entity_dict(entity)
        raw_index = entity_dict.get("subentry_index")
        if isinstance(raw_index, bool) or not isinstance(raw_index, int):
            omitted_subentries.append(entity_dict)
            continue
        if raw_index < 0 or raw_index >= len(subentry_texts):
            omitted_subentries.append(entity_dict)
            continue
        entities_by_subentry.setdefault(raw_index, []).append(entity_dict)

    for subentry_index in sorted(entities_by_subentry):
        result = infer_annotation_spans(
            subentry_texts[subentry_index],
            entities_by_subentry[subentry_index],
        )
        spanned_subentries.extend(result.spanned)
        omitted_subentries.extend(result.omitted)

    return (
        header_result.spanned,
        spanned_subentries,
        [
            *header_result.omitted,
            *omitted_subentries,
        ],
    )
