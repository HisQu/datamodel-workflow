"""Runs `builtin:import_upstream_modules@1` (open work E3): module B reads the pinned files at
the version the person named, through their own GitHub connection for a private repository
the project does not bind, and stages the changed modules and the pins as a new change set
(`UpstreamImports`), which `ToolProposals.revise` proposes under this Run's step key. It
writes nothing itself, so it is run again safely after a stop."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import (
    IMPORTED_CHANGE_SET,
    VERSION_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord


async def upstream_import_outputs(
    content: ContentModule, turn: TurnRecord, request: ToolTurnRequestedPayload
) -> dict[str, ToolValue]:
    given = request.run.inputs.get(VERSION_INPUT)
    named = given.value if given is not None and isinstance(given.value, str) else ""
    staged = await content.upstream_imports.staged(
        turn.project_id,
        CollectionVersionRef.parse(request.versions_used.content_version),
        named,
        person=turn.host,
    )
    value: JsonValue = staged.model_dump(mode="json", by_alias=True, exclude_none=True)
    return {
        IMPORTED_CHANGE_SET: ToolValue(
            kind=ValueKind.CHANGE_SET, value=value, digest=tool_value_digest(value)
        )
    }
