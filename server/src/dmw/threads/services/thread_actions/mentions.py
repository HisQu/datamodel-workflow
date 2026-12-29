"""What a message may mention (threads.md T-6, T-13; W2-6): an entry of a Thread of the
same project that the writer reads (`RunVisibility`), and a tool version of the project or a
library its `main` pins. Anything else reads as missing, so a mention confirms nothing outside
the project or in others' Runs (security review L-5, M-3)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import ThreadEntryRef, VersionRef
from dmw.threads.domain.message_entries import EntryMention, ToolMention

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.message_entries import Mention
    from dmw.threads.services.dependencies import ServiceContext
    from dmw.threads.services.run_visibility import RunVisibility


async def check_mentions(
    context: ServiceContext,
    visibility: RunVisibility,
    project_id: ProjectId,
    mentions: Sequence[Mention],
    *,
    reader: UserId,
) -> None:
    for mention in mentions:
        if isinstance(mention, EntryMention):
            reference = ThreadEntryRef.parse(mention.entry)
            thread = await context.storage.threads.find(reference.thread_id)
            if (
                thread is None
                or not await visibility.sees_in(reader, project_id, thread)
                or await context.log.entry_on_path(thread, reference.entry_number) is None
            ):
                raise DmwError(
                    ErrorCode.RESOURCE_NOT_FOUND,
                    "A mentioned Thread entry does not exist.",
                    details={"resource_kind": "entry", "reference": str(reference)},
                )
        elif isinstance(mention, ToolMention):
            tool = VersionRef.parse(mention.tool)
            await context.content.collection_versions.require_in_project(project_id, tool)
            await context.content.process_items.open_tool(tool)
