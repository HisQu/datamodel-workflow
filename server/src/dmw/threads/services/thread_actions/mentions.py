"""What a message may mention (threads.md T-6, T-13; W2-6): an entry of a Thread of the
same project, and a tool version of the project or a library its `main` pins. Anything
else reads as missing, so a mention confirms nothing outside the project (security review
L-5, M-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.message_entries import EntryMention, ToolMention

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId
    from dmw.threads.domain.message_entries import Mention
    from dmw.threads.services.dependencies import ServiceContext


async def check_mentions(
    context: ServiceContext, project_id: ProjectId, mentions: Sequence[Mention]
) -> None:
    for mention in mentions:
        if isinstance(mention, EntryMention):
            await _check_entry(context, ThreadEntryRef.parse(mention.entry), project_id)
        elif isinstance(mention, ToolMention):
            tool = VersionRef.parse(mention.tool)
            await context.content.collection_versions.require_in_project(project_id, tool)
            await context.content.process_items.open_tool(tool)


async def _check_entry(
    context: ServiceContext, reference: ThreadEntryRef, project_id: ProjectId
) -> None:
    thread = await context.storage.threads.find(reference.thread_id)
    found = (
        await context.log.entry_on_path(thread, reference.entry_number)
        if thread is not None and thread.project_id == project_id
        else None
    )
    if found is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "A mentioned Thread entry does not exist.",
            details={"resource_kind": "entry", "reference": str(reference)},
        )
