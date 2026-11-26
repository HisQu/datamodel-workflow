"""Runs `builtin:import_upstream_modules@1` (open work E3): module B reads the pinned files at
the version the person named and proposes the changed modules and the pins as one change set
(`UpstreamImports`). A private repository the project does not bind is read through the
GitHub connection of the person who asked for the run, else the host's, and the change set is
stored while that connection's grant holds (built provisionally, awaiting acceptance). It is
proposed under the key a tool turn opens a change set by (`opened_change_set_key`), so a run
after a stop finds the same one, and the output names it for `ToolProposals.revise`."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.content.public.project import StagedChangeSetValue
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import (
    IMPORTED_CHANGE_SET,
    VERSION_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.change_set_keys import opened_change_set_key
from dmw.threads.services.tool_turns.tool_proposals import run_origin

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
    view = await content.upstream_imports.proposed(
        turn.project_id,
        CollectionVersionRef.parse(request.versions_used.content_version),
        named,
        person=UserId.parse(request.requested_by) if request.requested_by else turn.host,
        origin=run_origin(turn.thread_id, request),
        client_key=opened_change_set_key(
            turn.thread_id, request.step_key, IMPORTED_CHANGE_SET, turn.turn_id
        ),
    )
    if not view.record.open_for_commits:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "This step's change set was merged or scrapped, so it takes no more edits; start "
            "a new Run to import again.",
            details={"output": IMPORTED_CHANGE_SET},
        )
    named_change_set = StagedChangeSetValue(
        change_set_id=str(view.record.change_set_id), head=str(view.diff.head), edits=()
    )
    value: JsonValue = named_change_set.model_dump(mode="json", by_alias=True, exclude_none=True)
    return {
        IMPORTED_CHANGE_SET: ToolValue(
            kind=ValueKind.CHANGE_SET, value=value, digest=tool_value_digest(value)
        )
    }
