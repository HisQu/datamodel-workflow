"""Names in recorded process-item summaries, including a step's nested definition."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pydantic import JsonValue


def item_name(content: JsonValue) -> str | None:
    if not isinstance(content, dict):
        return None
    definition = content.get("definition")
    name = definition.get("name") if isinstance(definition, dict) else content.get("name")
    return name if isinstance(name, str) else None
