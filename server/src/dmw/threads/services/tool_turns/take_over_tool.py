"""Runs `builtin:take_over_versions@1` (his 19 Dec 12:20 word): module B plans the moves around
the item at the Run's model version (`ItemUsageService.take_over`, the one planner), and the
output stages them as a new change set, which `ToolProposals.revise` opens under this Run's
key, so a run after a stop finds the same one. It reads only; nothing is applied without the
review step after it."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.content.public.project import ReplaceItemBody, StagedChangeSetValue, fitted_name
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.preparation.step_catalogue.take_over_catalogue import (
    ITEM_INPUT,
    TAKEN_OVER_CHANGE_SET,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.services import TakenOver
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord


async def take_over_outputs(
    content: ContentModule, _turn: TurnRecord, request: ToolTurnRequestedPayload
) -> dict[str, ToolValue]:
    version = CollectionVersionRef.parse(request.versions_used.content_version)
    taken = await content.item_usage.take_over(version, _item_id(request))
    if not taken.moves.edits:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "This item and what pins it already use the versions the project holds; nothing "
            "to take over.",
            details={"field": ITEM_INPUT},
        )
    value = staged_take_over(taken)
    return {
        TAKEN_OVER_CHANGE_SET: ToolValue(
            kind=ValueKind.CHANGE_SET, value=value, digest=tool_value_digest(value)
        )
    }


def staged_take_over(taken: TakenOver) -> JsonValue:
    """The moves as a staged new change set, titled after the item, in the form a tool's
    `change_set` output takes."""
    staged = StagedChangeSetValue(
        title=fitted_name(f"Take over new versions: {taken.name}"),
        edits=tuple(
            ReplaceItemBody(
                operation="replace",
                item_id=str(edit.item_id),
                content=edit.content,
                based_on=None if edit.based_on is None else str(edit.based_on),
            )
            for edit in taken.moves.edits
        ),
    )
    # Only the change set it does not name is left out: an item's own nulls (a Workflow's
    # `derived_from`) are part of its content.
    return staged.model_dump(mode="json", by_alias=True, exclude={"change_set_id", "head"})


def _item_id(request: ToolTurnRequestedPayload) -> ItemId:
    given = request.run.inputs.get(ITEM_INPUT)
    text = given.value.strip() if given is not None and isinstance(given.value, str) else ""
    return VersionRef.parse(text).item_id if "@" in text else ItemId.parse(text)
