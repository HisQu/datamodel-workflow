from __future__ import annotations

from typing import Any

# TODO: later this should also move to mongodbapi

GENERATION_PLACEHOLDER_TYPE = "__GENERATION_PLACEHOLDER__"
GENERATION_PLACEHOLDER_VALUE = "pending_or_stale"


def generation_placeholder_fields() -> dict[str, str]:
    return {
        "type": GENERATION_PLACEHOLDER_TYPE,
        "value": GENERATION_PLACEHOLDER_VALUE,
    }


def clear_generation_placeholder_fields() -> dict[str, None]:
    return {
        "type": None,
        "value": None,
    }


def is_generation_placeholder_entry(entry: Any) -> bool:
    if not entry:
        return False
    if isinstance(entry, dict):
        return (
            entry.get("type") == GENERATION_PLACEHOLDER_TYPE
            and entry.get("value") == GENERATION_PLACEHOLDER_VALUE
        )
    return (
        getattr(entry, "type", None) == GENERATION_PLACEHOLDER_TYPE
        and getattr(entry, "value", None) == GENERATION_PLACEHOLDER_VALUE
    )


def generation_placeholder_projection() -> dict[str, Any]:
    return {
        "$and": [
            {"$eq": ["$type", GENERATION_PLACEHOLDER_TYPE]},
            {"$eq": ["$value", GENERATION_PLACEHOLDER_VALUE]},
        ]
    }
