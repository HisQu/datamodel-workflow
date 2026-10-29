"""`search_threads` and `read_thread_entries` (mcp-endpoint.md, Tools; threads.md T-13):
agents find and quote Threads of the same project."""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, TypedTool
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.threads import ThreadEntry

MAXIMUM_NEIGHBOURS = 20
SUMMARY_CHARACTERS = 2000


class SearchThreadsInput(McpToolSchema):
    query: Annotated[str, Field(min_length=1, max_length=480)]
    limit: Annotated[int, Field(ge=1)] = 10
    offset: Annotated[int, Field(ge=0)] = 0
    """Where the page starts: the `next_offset` of the page before."""
    include_this_thread: bool = False


class ThreadHit(McpToolSchema):
    entry: str | None
    thread_title: str
    author_label: str | None
    at: str
    snippet: str


class SearchThreadsOutput(McpToolSchema):
    hits: list[ThreadHit]
    next_offset: int | None
    """Pass as `offset` for the next page; `None` when there is none."""


class SearchThreads(TypedTool[SearchThreadsInput]):
    name: ClassVar[str] = "search_threads"
    description: ClassVar[str] = (
        "Search the messages, answers and titles of this project's Threads."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Searched Threads for "{query}" → {hits:match|matches}',
        de="Threads nach „{query}“ durchsucht → {hits} Treffer",
    )

    @property
    @override
    def input_model(self) -> type[SearchThreadsInput]:
        return SearchThreadsInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SearchThreadsOutput

    @override
    async def run(self, context: ToolContext, arguments: SearchThreadsInput) -> ToolResult:
        page = await context.threads.reads.search_page(
            [context.loaded.thread.project_id],
            arguments.query,
            limit=min(arguments.limit, context.settings.maximum_search_results),
            offset=arguments.offset,
            exclude_thread=(
                None if arguments.include_this_thread else context.loaded.thread.thread_id
            ),
        )
        kept = page.hits
        return ToolResult(
            output=SearchThreadsOutput(
                next_offset=page.next_offset,
                hits=[
                    ThreadHit(
                        entry=str(hit.entry) if hit.entry is not None else None,
                        thread_title=hit.thread_title,
                        author_label=hit.author_user_id,
                        at=hit.at,
                        snippet=hit.snippet,
                    )
                    for hit in kept
                ],
            ),
            recorded_arguments={"query": arguments.query, "offset": arguments.offset},
            result_summary={"hits": len(kept)},
            references_read=tuple(str(hit.entry) for hit in kept if hit.entry is not None),
        )


class ReadEntriesInput(McpToolSchema):
    entry: Annotated[str, Field(min_length=2, max_length=100)]
    """`#<entry number>` on this Thread's path, or `<thread id>#<entry number>`."""
    before: Annotated[int, Field(ge=0, le=MAXIMUM_NEIGHBOURS)] = 0
    after: Annotated[int, Field(ge=0, le=MAXIMUM_NEIGHBOURS)] = 0


class EntryCard(McpToolSchema):
    entry: str
    kind: str
    author_label: str
    at: str
    text: str


class ReadEntriesOutput(McpToolSchema):
    entries: list[EntryCard]


class ReadThreadEntries(TypedTool[ReadEntriesInput]):
    name: ClassVar[str] = "read_thread_entries"
    description: ClassVar[str] = (
        "Read a Thread entry of this project and its neighbours on that entry's path."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read Thread around {entry} → {entries:entry|entries}",
        de="Thread um {entry} gelesen → {entries:Eintrag|Einträge}",
    )

    @property
    @override
    def input_model(self) -> type[ReadEntriesInput]:
        return ReadEntriesInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadEntriesOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadEntriesInput) -> ToolResult:
        reference = ThreadEntryRef.parse_on(arguments.entry, context.loaded.thread.thread_id)
        record = await context.threads.reads.record(reference.thread_id)
        if record.project_id != ProjectId.parse(str(context.loaded.thread.project_id)):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This project has no Thread entry with this reference.",
                details={"resource_kind": "entry"},
            )
        start = max(reference.entry_number - arguments.before, 1)
        entries = await context.threads.reads.entries(
            reference.thread_id,
            after=start - 1,
            limit=reference.entry_number + arguments.after - start + 1,
        )
        cards = [
            EntryCard(
                entry=str(ThreadEntryRef(thread_id=reference.thread_id, entry_number=entry.number)),
                kind=entry.kind.value,
                author_label=_author_label(entry),
                at=entry.at.isoformat(),
                text=_summary(entry)[:SUMMARY_CHARACTERS],
            )
            for entry in entries
        ]
        return ToolResult(
            output=ReadEntriesOutput(entries=cards),
            recorded_arguments={
                "entry": arguments.entry,
                "before": arguments.before,
                "after": arguments.after,
            },
            result_summary={"entries": len(cards)},
            references_read=tuple(card.entry for card in cards),
        )


def _author_label(entry: ThreadEntry) -> str:
    author = entry.author
    if author.kind == "user":
        return f"user {author.user_id}"
    return author.kind


def _summary(entry: ThreadEntry) -> str:
    payload = entry.payload.model_dump(mode="json")
    for field in ("text", "instructions", "comment"):
        value = payload.get(field)
        if isinstance(value, str) and value:
            return value
    messages = payload.get("agent_messages")
    if isinstance(messages, list) and messages and isinstance(messages[-1], str):
        return messages[-1]
    return f"({entry.kind.value})"
