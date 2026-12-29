"""`search_memories`, `read_memories` and `save_memory` (memory.md MEM-4): agents find and
read their host's memories, and save one for the host in the turn with the passages it
rests on.

Every memory is its owner's alone (J-01 (a)): a turn sees only its host's. What a save
becomes, active or proposed, is the host's own setting.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Annotated, ClassVar, override

from pydantic import Field

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.kernel.ids import MemoryId
from dmw.kernel.refs import ThreadEntryRef
from dmw.threads import MemoryAttachment, MemoryDraft, SourceDraft

if TYPE_CHECKING:
    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.kernel.ids import ProjectId

SNIPPET_CHARACTERS = 200
MAXIMUM_SEARCH_RESULTS = 20
MAXIMUM_READ = 10


def _project(context: ToolContext) -> ProjectId:
    return context.loaded.thread.project_id


class SearchMemoriesInput(McpToolSchema):
    query: Annotated[str, Field(min_length=1, max_length=480)]
    limit: Annotated[int, Field(ge=1, le=MAXIMUM_SEARCH_RESULTS)] = 10


class MemoryHit(McpToolSchema):
    memory_id: str
    title: str
    note: str | None
    """The note's first 200 characters."""
    last_used_at: str | None


class SearchMemoriesOutput(McpToolSchema):
    hits: list[MemoryHit]


class SearchMemories(TypedTool[SearchMemoriesInput]):
    name: ClassVar[str] = "search_memories"
    title: ClassVar[ToolTitle] = ToolTitle("Search memories", "Erinnerungen durchsuchen")
    description: ClassVar[str] = (
        "Search the titles and notes of your host's memories in this project: notes and exact "
        "Thread passages they or their agents kept. Cheaper than search_threads; read a hit "
        "with read_memories."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en='Searched memories for "{query}" → {hits:match|matches}',
        de="Erinnerungen nach „{query}“ durchsucht → {hits} Treffer",
    )

    @property
    @override
    def input_model(self) -> type[SearchMemoriesInput]:
        return SearchMemoriesInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SearchMemoriesOutput

    @override
    async def run(self, context: ToolContext, arguments: SearchMemoriesInput) -> ToolResult:
        found = await context.threads.memories.memories.search(
            _project(context), context.principal.user_id, arguments.query, limit=arguments.limit
        )
        hits = [
            MemoryHit(
                memory_id=str(memory.memory_id),
                title=memory.title,
                note=memory.note[:SNIPPET_CHARACTERS] if memory.note else None,
                last_used_at=memory.last_used_at.isoformat() if memory.last_used_at else None,
            )
            for memory in found
        ]
        return ToolResult(
            output=SearchMemoriesOutput(hits=hits),
            recorded_arguments={"query": arguments.query, "limit": arguments.limit},
            result_summary={"hits": len(hits)},
            references_read=(),
        )


class ReadMemoriesInput(McpToolSchema):
    memory_ids: Annotated[list[str], Field(min_length=1, max_length=MAXIMUM_READ)]


class SourceCard(McpToolSchema):
    entry: str
    """`<thread id>#<entry number>`; read around it with read_thread_entries."""
    thread_title: str | None
    text: str | None
    """The passage, verbatim; null with the title when your host may not read it or it is gone."""


class MemoryCard(McpToolSchema):
    memory_id: str
    title: str
    note: str | None
    sources: list[SourceCard]


class ReadMemoriesOutput(McpToolSchema):
    memories: list[MemoryCard]


class ReadMemories(TypedTool[ReadMemoriesInput]):
    name: ClassVar[str] = "read_memories"
    title: ClassVar[ToolTitle] = ToolTitle("Read memories", "Erinnerungen lesen")
    description: ClassVar[str] = (
        "Read your host's memories in this project by ID: each one's note and the exact "
        "Thread passages it rests on."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Read memories → {memories:memory|memories}",
        de="Erinnerungen gelesen → {memories:Erinnerung|Erinnerungen}",
    )

    @property
    @override
    def input_model(self) -> type[ReadMemoriesInput]:
        return ReadMemoriesInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return ReadMemoriesOutput

    @override
    async def run(self, context: ToolContext, arguments: ReadMemoriesInput) -> ToolResult:
        identifiers = [MemoryId.parse(text) for text in arguments.memory_ids]
        readings = await context.threads.memories.memories.read_for_turn(
            _project(context), context.principal.user_id, identifiers
        )
        cards = [
            MemoryCard(
                memory_id=str(reading.memory.memory_id),
                title=reading.memory.title,
                note=reading.memory.note,
                sources=[
                    SourceCard(
                        entry=str(source.entry),
                        thread_title=source.passage.thread_title if source.passage else None,
                        text=source.passage.text if source.passage else None,
                    )
                    for source in reading.sources
                ],
            )
            for reading in readings
        ]
        return ToolResult(
            output=ReadMemoriesOutput(memories=cards),
            recorded_arguments={"memory_ids": list(arguments.memory_ids)},
            result_summary={"memories": len(cards)},
            references_read=tuple(f"memory:{card.memory_id}" for card in cards),
        )


class SourceInput(McpToolSchema):
    entry: Annotated[str, Field(min_length=3, max_length=100)]
    """`<thread id>#<entry number>` of a message, an agent answer or a comment."""
    quote: Annotated[str, Field(min_length=1, max_length=4000)]
    """Exact text from that entry."""
    occurrence: Annotated[int, Field(ge=1)] = 1


class SaveMemoryInput(McpToolSchema):
    title: Annotated[str, Field(min_length=1, max_length=120)]
    note: Annotated[str | None, Field(max_length=1000)] = None
    """What to remember, in your words; leave it out when the passage says it all."""
    reason: Annotated[str, Field(min_length=1, max_length=300)]
    """Why your host needs this again."""
    sources: Annotated[list[SourceInput], Field(min_length=1, max_length=5)]
    replaces: str | None = None
    """A memory this one corrects; it is retired when this one is active."""


class SaveMemoryOutput(McpToolSchema):
    memory_id: str
    state: str
    """`active`, or `proposed` until a person confirms it."""


class SaveMemory(TypedTool[SaveMemoryInput]):
    name: ClassVar[str] = "save_memory"
    title: ClassVar[ToolTitle] = ToolTitle("Save a memory", "Erinnerung speichern")
    description: ClassVar[str] = (
        "Save a memory for your host's later turns: a title, an optional note, and the exact "
        "Thread passages it rests on, quoted from their entries. Only your host and their "
        "agents read it. Save only what they need again, never secrets. Depending on their "
        "setting it is kept at once or waits for them."
    )
    action: ClassVar[Action | None] = Action.READ_PROJECT
    call_line: ClassVar[CallLine | None] = CallLine(
        en="Saved a memory → {state:status}",
        de="Erinnerung gespeichert → {state:status}",
    )

    @property
    @override
    def input_model(self) -> type[SaveMemoryInput]:
        return SaveMemoryInput

    @property
    @override
    def output_model(self) -> type[McpToolSchema]:
        return SaveMemoryOutput

    @override
    async def run(self, context: ToolContext, arguments: SaveMemoryInput) -> ToolResult:
        memory = await context.threads.memories.memories.save_from_turn(
            project_id=_project(context),
            turn_id=context.active.turn.turn_id,
            host=context.principal.user_id,
            draft=MemoryDraft(
                title=arguments.title,
                note=arguments.note,
                sources=tuple(
                    SourceDraft(
                        entry=ThreadEntryRef.parse(source.entry),
                        quote=source.quote,
                        occurrence=source.occurrence,
                    )
                    for source in arguments.sources
                ),
            ),
            reason=arguments.reason,
            replaces=MemoryId.parse(arguments.replaces) if arguments.replaces else None,
            attached_to=MemoryAttachment(
                thread_id=context.loaded.thread.thread_id,
                step_key=context.active.request.step_key,
            ),
        )
        # Its own small Thread: a proposal waits there for a person (ADR-0031 D5).
        memory = await context.threads.memory_threads.ensure_keep_thread(memory)
        return ToolResult(
            output=SaveMemoryOutput(memory_id=str(memory.memory_id), state=memory.state.value),
            recorded_arguments={
                # The memory is its host's: its title stays out of the Thread others read.
                "sources": [source.entry for source in arguments.sources],
                "replaces": arguments.replaces,
            },
            result_summary={"memory_id": str(memory.memory_id), "state": memory.state.value},
            references_read=tuple(source.entry for source in arguments.sources),
        )
