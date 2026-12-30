"""What a tool on the host's PC reads of a change set it is given (workflow-design-proposal.md
0.4, "Draft the questions", G-C1).

A `change_set` value names a change set and a head. A tool that runs on the connector cannot
ask DMW for more, so its input carries the items the change set changes at that head too:
each by item ID, kind and change, its version at the head (none once removed) and its
content as `read_process_item` shows it, a removed item's as it was before. An input that
declares which item classes its change set holds (`holds`) gets items of those kinds only,
so a Modelling change set's whole ontology modules stay out of a questions tool's input.
The change set is one of the Run's project (`ContentModule.reads_for`).
The head must still be the change set's, so a tool never stages edits on a head it did not
read (they would be refused at commit anyway). Built-in tools read module B directly and
keep the plain value. Corpus change sets are left as they are.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import PinnedItemSelector
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.threads.domain.turn_entries import ChangeSetResult

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ItemDiff, ProjectItemKind
    from dmw.kernel.ids import ProjectId
    from dmw.kernel.refs import CollectionVersionRef


async def change_set_with_items(
    content: ContentModule,
    version: CollectionVersionRef,
    value: JsonValue,
    *,
    project_id: ProjectId,
    kinds: frozenset[ProjectItemKind] | None,
) -> JsonValue:
    """`value` with `items`: what the change set changes at the head `value` names, of
    `kinds` only unless `None`."""
    given = ChangeSetResult.model_validate({**_object(value), "output_kind": "change_set"})
    if given.collection != "project_content":
        return value
    reads = content.reads_for(project_id)
    view = await reads.change_set(ChangeSetId.parse(given.change_set_id))
    if str(view.diff.head) != given.head:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The change set has a newer head than the one this step was given; run the step "
            "before it again.",
            details={"change_set_id": given.change_set_id, "head": given.head},
        )
    return {
        **_object(value),
        "items": [
            await _item(content, version, item)
            for item in view.diff.items
            if kinds is None or item.kind in kinds
        ],
    }


async def _item(content: ContentModule, version: CollectionVersionRef, item: ItemDiff) -> JsonValue:
    shown = item.new or item.old
    item_content: JsonValue = None
    if shown is not None:
        read = await content.process_items.item_value(
            version, PinnedItemSelector(version=str(shown))
        )
        item_content = read.content
    return {
        "item_id": str(item.item_id),
        "kind": item.kind.value,
        "change": item.change.value,
        "ref": None if item.new is None else str(item.new),
        "content": item_content,
    }


def _object(value: JsonValue) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise DmwError(ErrorCode.OUTPUT_INVALID, "A change set input holds no change set.")
    return value
