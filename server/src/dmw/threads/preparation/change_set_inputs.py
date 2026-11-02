"""What a tool on the host's PC reads of a change set it is given (workflow-design-proposal.md
0.4, "Draft the questions", G-C1).

A `change_set` value names a change set and a head. A tool that runs on the connector cannot
ask DMW for more, so its input carries the items the change set changes at that head too:
each by item ID, kind and change, and, unless removed, its version and its content as
`read_process_item` shows it. The head must still be the change set's, so a tool never
stages edits on a head it did not read (they would be refused at commit anyway). Built-in
tools read module B directly and keep the plain value. Corpus change sets are left as they
are.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import PinnedItemSelector
from dmw.content.public.versioning import FileChangeKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId
from dmw.threads.domain.turn_entries import ChangeSetResult

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule
    from dmw.content.public.project import ItemDiff
    from dmw.kernel.refs import CollectionVersionRef


async def change_set_with_items(
    content: ContentModule, version: CollectionVersionRef, value: JsonValue
) -> JsonValue:
    """`value` with `items`: what the change set changes at the head `value` names."""
    given = ChangeSetResult.model_validate({**_object(value), "output_kind": "change_set"})
    if given.collection != "project_content":
        return value
    view = await content.project_change_sets.change_set_view(ChangeSetId.parse(given.change_set_id))
    if str(view.diff.head) != given.head:
        raise DmwError(
            ErrorCode.CONTENT_VERSION_CONFLICT,
            "The change set has a newer head than the one this step was given; run the step "
            "before it again.",
            details={"change_set_id": given.change_set_id, "head": given.head},
        )
    return {
        **_object(value),
        "items": [await _item(content, version, item) for item in view.diff.items],
    }


async def _item(content: ContentModule, version: CollectionVersionRef, item: ItemDiff) -> JsonValue:
    if item.change is FileChangeKind.REMOVED or item.new is None:
        reference, item_content = None, None
    else:
        read = await content.process_items.item_value(
            version, PinnedItemSelector(version=str(item.new))
        )
        reference, item_content = read.ref, read.content
    return {
        "item_id": str(item.item_id),
        "kind": item.kind.value,
        "change": item.change.value,
        "ref": reference,
        "content": item_content,
    }


def _object(value: JsonValue) -> dict[str, JsonValue]:
    if not isinstance(value, dict):
        raise DmwError(ErrorCode.OUTPUT_INVALID, "A change set input holds no change set.")
    return value
