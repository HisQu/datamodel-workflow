"""Proposing a tool step's output as a change set (processes.md P-7, Q-43).

When a proposing tool run completes, the server opens a change set in project content with
one create or replace edit: author the host, origin the `step_output` entry of the
proposed value (reviews.md R-8). The proposal goes where its kind says
(`OUTPUT_DESTINATIONS`): an `item` value is proposed as the item it holds; content
annotations are proposed as an artifact (`dmw-annotation-set/1`). A proposed artifact's
`derived_from` is set to the versions the run read, so it is bound to the content version
it was made from. A rerun whose item equals what `main` already holds proposes nothing.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from pydantic import TypeAdapter, ValidationError

from dmw.content import (
    ArtifactContent,
    ArtifactMediaType,
    ChangeSetOrigin,
    CreateItem,
    FloatingItemSelector,
    ItemContent,
    ItemValue,
    ProjectItemKind,
    ReplaceItem,
    ValueKind,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.content import ContentModule, ItemEdit, ProposeOutput
    from dmw.kernel.ids import ItemId, ProjectId, UserId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.domain.tool_turn_entries import ToolTurnRequestedPayload

ANNOTATION_SET_SCHEMA: Final = "dmw-annotation-set/1"
_ITEM_CONTENT: Final = TypeAdapter[ItemContent](ItemContent)


@final
class ToolProposals:
    __slots__ = ("_content",)

    def __init__(self, content: ContentModule) -> None:
        self._content = content

    async def propose(  # noqa: PLR0913 - keyword-only facts of one proposal
        self,
        *,
        project_id: ProjectId,
        host: UserId,
        request: ToolTurnRequestedPayload,
        propose: ProposeOutput,
        kind: ValueKind,
        value: JsonValue,
        origin: ThreadEntryRef,
    ) -> tuple[str, str] | None:
        """Open the change set; its (ID, head), or `None` if `main` holds it already."""
        content = _proposed_content(propose, kind, value, _derivation_sources(request))
        target = propose.target
        if target.item == "new":
            edit: ItemEdit = CreateItem(content=content, item_id=None)
        else:
            item_id = target.item.item_id
            if await self._unchanged(project_id, item_id, target.kind, content):
                return None
            edit = ReplaceItem(item_id=item_id, content=content, based_on=None)
        view = await self._content.project_change_sets.propose_change_set(
            project_id=project_id,
            title=propose.title,
            edits=(edit,),
            actor=host,
            origin=ChangeSetOrigin(thread_entries=(origin,)),
        )
        return str(view.record.change_set_id), str(view.diff.head)

    async def _unchanged(
        self, project_id: ProjectId, item_id: ItemId, kind: ProjectItemKind, content: ItemContent
    ) -> bool:
        process_items = self._content.process_items
        proposed = await process_items.reference_for(project_id, item_id, content)
        latest = await self._content.project_content.latest_version(project_id)
        try:
            current = await process_items.resolve_item(
                latest, FloatingItemSelector(item=str(item_id)), kind
            )
        except DmwError as error:
            if error.code is ErrorCode.RESOURCE_NOT_FOUND:
                return False
            raise
        return current == proposed


def _proposed_content(
    propose: ProposeOutput, kind: ValueKind, value: JsonValue, sources: tuple[str, ...]
) -> ItemContent:
    target = propose.target
    try:
        if kind is ValueKind.ANNOTATIONS:
            return ArtifactContent(
                kind="artifact",
                name=target.name,
                media_type=ArtifactMediaType.JSON,
                schema=ANNOTATION_SET_SCHEMA,
                derived_from=sources,
                content=value,
            )
        item = ItemValue.model_validate(value)
        content = _ITEM_CONTENT.validate_python(item.content)
    except ValidationError as error:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            "The proposed output is not a valid item.",
            details={"output": propose.output, "problems": str(error.error_count())},
            cause=error,
        ) from error
    if content.item_kind is not target.kind:
        raise DmwError(
            ErrorCode.OUTPUT_INVALID,
            f"The proposed output holds a {content.item_kind.value}, not a {target.kind.value}.",
            details={"output": propose.output},
        )
    if isinstance(content, ArtifactContent):
        return content.model_copy(update={"derived_from": sources, "name": target.name})
    return content


def _derivation_sources(request: ToolTurnRequestedPayload) -> tuple[str, ...]:
    """The content version and every item version the run read."""
    sources = [request.versions_used.content_version]
    for use in request.versions_used.inputs:
        for reference in use.references_read:
            for parse in (VersionRef.parse, CollectionVersionRef.parse):
                try:
                    parse(reference)
                except DmwError:
                    continue
                sources.append(reference)
                break
    return tuple(dict.fromkeys(sources))
