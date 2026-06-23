from __future__ import annotations

from typing import Optional


def transform_pipeline_result_to_entities(
    generated_entry: dict,
) -> tuple[list[dict], list[dict]]:
    header_entities = generated_entry.get("header", {}).get("entities", [])

    subentry_entities = []
    for subentry_key, subentry_data in generated_entry.get("subentries", {}).items():
        subentry_index = int(subentry_key.split("_")[-1])
        entities = subentry_data.get("entities", [])
        for entity in entities:
            entity_with_index = entity.copy()
            entity_with_index["subentry_index"] = subentry_index
            subentry_entities.append(entity_with_index)

    return header_entities, subentry_entities


def coerce_subentry_index(value) -> Optional[int]:
    try:
        if value is None:
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def infer_subentry_index_base(
    indices: list[int], total_subentries: Optional[int] = None
) -> int:
    if not indices:
        return 0
    if any(idx == 0 for idx in indices):
        return 0
    if (
        total_subentries is not None
        and total_subentries > 0
        and any(idx >= total_subentries for idx in indices)
    ):
        return 1
    return 1


def normalize_subentry_entities(
    subentry_entities, target_base: int, total_subentries: Optional[int] = None
) -> list[dict]:
    if not isinstance(subentry_entities, list):
        return []

    normalized_entities: list[dict] = []
    indices: list[int] = []

    for entity in subentry_entities:
        if hasattr(entity, "model_dump"):
            entity_dict = entity.model_dump()
        elif hasattr(entity, "dict"):
            entity_dict = entity.dict()
        elif isinstance(entity, dict):
            entity_dict = dict(entity)
        else:
            entity_dict = dict(getattr(entity, "__dict__", {}))

        idx = coerce_subentry_index(entity_dict.get("subentry_index"))
        if idx is not None and idx >= 0:
            indices.append(idx)
        normalized_entities.append(entity_dict)

    source_base = infer_subentry_index_base(indices, total_subentries=total_subentries)
    shift = target_base - source_base

    for entity_dict in normalized_entities:
        idx = coerce_subentry_index(entity_dict.get("subentry_index"))
        if idx is None:
            continue
        normalized_idx = idx + shift
        if normalized_idx < 0:
            normalized_idx = 0
        entity_dict["subentry_index"] = normalized_idx

    return normalized_entities
