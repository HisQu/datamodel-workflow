"""Runs `builtin:import_upstream_modules@1` (open work E3): module B reads the pinned files at
the version the person named and proposes the changed modules and the pins as one change set,
by the path the background check takes (`UpstreamImports.proposed_update`); with a skill
folder named, it adopts that folder as a pinned skill instead (`proposed_adoption`); files to
pin and items to retire go into the same change set as the moved pins (`upstream_changes`,
built provisionally 2026-12-09). A private
repository the project does not bind is read through the GitHub connection of the person who
asked for the run, else the host's, and the change set is stored while that connection's
grant holds (built provisionally, awaiting acceptance). It is keyed by the repository and the
commit, so a run after a stop, the background check and another person's Run all find the
same one (built provisionally 2026-12-02); the output names it for `ToolProposals.revise`,
which takes a change set a built-in tool names without edits."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import ValueKind
from dmw.content.public.project import StagedChangeSetValue
from dmw.content.public.reviews import ADDED_INPUT, RETIRED_INPUT, pin_changes
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import UserId
from dmw.kernel.refs import CollectionVersionRef
from dmw.threads.preparation.step_catalogue.upstream_import_catalogue import (
    FOLDER_INPUT,
    IMPORTED_CHANGE_SET,
    VERSION_INPUT,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest
from dmw.threads.services.tool_turns.tool_proposals import run_origin

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload
    from dmw.threads.domain.turn_record import TurnRecord


async def upstream_import_outputs(
    content: ContentModule, turn: TurnRecord, request: ToolTurnRequestedPayload
) -> dict[str, ToolValue]:
    named, folder = (_text(request, name) for name in (VERSION_INPUT, FOLDER_INPUT))
    changes = pin_changes(_text(request, ADDED_INPUT), _text(request, RETIRED_INPUT))
    if folder and changes:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Adopt a skill folder in a Run of its own: files to pin and items to retire go "
            "with an import of the pinned files.",
            details={"field": FOLDER_INPUT},
        )
    person = UserId.parse(request.requested_by) if request.requested_by else turn.host
    version = CollectionVersionRef.parse(request.versions_used.content_version)
    corpus = request.versions_used.corpus_version
    origin = run_origin(turn.thread_id, request)
    imports = content.upstream_imports
    view = (
        await imports.proposed_adoption(
            turn.project_id, version, named, folder, actor=person, person=person, origin=origin
        )
        if folder
        else await imports.proposed_update(
            turn.project_id,
            version,
            named,
            actor=person,
            person=person,
            origin=origin,
            changes=changes,
            corpus=None if corpus is None else CollectionVersionRef.parse(corpus),
        )
    )
    if view is None:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The pins already name this version and follow its branch or tag; nothing to import.",
            details={"field": VERSION_INPUT},
        )
    if not view.record.open_for_commits:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "This version was proposed before and its change set was merged or scrapped, so "
            "it is not proposed again.",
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


def _text(request: ToolTurnRequestedPayload, name: str) -> str:
    given = request.run.inputs.get(name)
    return given.value.strip() if given is not None and isinstance(given.value, str) else ""
