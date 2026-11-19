"""`search_threads` and `read_thread_entries` (mcp-endpoint.md, Tools; threads.md T-13):
agents find and quote Threads of the same project. A card is a short overview of an entry;
every value it shortens is named with its length, and an agent reads any value whole, in
pieces, so nothing a Run holds is out of its reach."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Self, override

from pydantic import Field, model_validator

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, TypedTool
from dmw.api.mcp.tools.change_set_digest import excerpt
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.threads import ThreadEntry

MAXIMUM_NEIGHBOURS = 20
SUMMARY_CHARACTERS: Final = 2000
"""A card's room: an overview of the entry, never all of a long value."""
TEXT_VALUE_CHARACTERS: Final = 800
"""A text input value's room in a card: a short research intent as typed fits whole."""
STRUCTURED_VALUE_CHARACTERS: Final = 120
"""Any other value's room: about its first reference (an item version takes 77)."""
VALUE_PIECE_CHARACTERS: Final = 20_000
"""At most this much of one value per read, about 5,000 tokens: a small share of an agent
step's context (the library's agent steps ask for 64,000 tokens and more), so reading a long
value piece by piece never crowds out the rest. The endpoint's cap on one answer
(`maximum_tool_result_characters`) bounds a piece too."""
TEXT_VALUE: Final = "@text"
"""An entry's own text among its values; an input value's name never starts with `@`."""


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
    value: Annotated[str, Field(min_length=1, max_length=700)] | None = None
    """Read one value of this one entry whole instead of the cards: `@text` for its text, or
    the name of one of its input values, as a card's `shortened` names it."""
    offset: Annotated[int, Field(ge=0)] = 0
    """Where the piece of `value` starts, in characters: the `next_offset` of the piece
    before."""

    @model_validator(mode="after")
    def _a_value_is_read_from_one_entry(self) -> Self:
        if self.value is None and self.offset:
            message = "`offset` reads on in a `value`: name the value"
            raise ValueError(message)
        if self.value is not None and (self.before or self.after):
            message = "a `value` is read from one entry: leave out `before` and `after`"
            raise ValueError(message)
        return self


class ShortenedValue(McpToolSchema):
    value: str
    """`@text`, or the input value's name: pass it as `value` to read it whole."""
    total_characters: int


class EntryCard(McpToolSchema):
    entry: str
    kind: str
    author_label: str
    at: str
    text: str
    shortened: list[ShortenedValue]
    """The values `text` shows only in part, each cut with "…"; empty when it shows all."""


class ValuePiece(McpToolSchema):
    entry: str
    value: str
    text: str
    offset: int
    total_characters: int
    next_offset: int | None
    """Pass as `offset` for the next piece; `None` when this piece ends the value."""


class ReadEntriesOutput(McpToolSchema):
    entries: list[EntryCard]
    """The entry and its neighbours; empty when a `value` is read."""
    piece: ValuePiece | None
    """The piece of the `value` asked for; `None` for cards."""


class ReadThreadEntries(TypedTool[ReadEntriesInput]):
    name: ClassVar[str] = "read_thread_entries"
    description: ClassVar[str] = (
        "Read a Thread entry of this project and its neighbours on that entry's path, as short "
        "cards. A card lists each value it shortens in `shortened`; read one whole with "
        "`value`, and on with `offset`."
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
        recorded: dict[str, JsonValue] = {
            "entry": arguments.entry,
            "before": arguments.before,
            "after": arguments.after,
        }
        if arguments.value is not None:
            entry = next((each for each in entries if each.number == reference.entry_number), None)
            piece = value_piece(
                reference,
                entry,
                arguments.value,
                arguments.offset,
                maximum_characters=context.settings.maximum_tool_result_characters,
            )
            return ToolResult(
                output=ReadEntriesOutput(entries=[], piece=piece),
                recorded_arguments={
                    **recorded,
                    "value": arguments.value,
                    "offset": arguments.offset,
                },
                result_summary={"entries": 1},
                references_read=(str(reference),),
            )
        cards = [
            entry_card(
                ThreadEntryRef(thread_id=reference.thread_id, entry_number=entry.number), entry
            )
            for entry in entries
        ]
        return ToolResult(
            output=ReadEntriesOutput(entries=cards, piece=None),
            recorded_arguments=recorded,
            result_summary={"entries": len(cards)},
            references_read=tuple(card.entry for card in cards),
        )


@dataclass(frozen=True, slots=True)
class _Value:
    whole: str
    room: int
    """Its room in a card."""


def entry_card(reference: ThreadEntryRef, entry: ThreadEntry) -> EntryCard:
    """The entry as a short card: its text, or each input value by name, each cut to its room
    and the card to about `SUMMARY_CHARACTERS`; every value it cuts is listed with its length."""
    values = _values(entry)
    lines: list[str] = []
    shortened: list[ShortenedValue] = []
    room = SUMMARY_CHARACTERS
    for name, value in values.items():
        label = "" if name == TEXT_VALUE else f"{name}: "
        shown = excerpt(value.whole, max(min(value.room, room - len(label)), 1))
        if shown != value.whole:
            shortened.append(ShortenedValue(value=name, total_characters=len(value.whole)))
        lines.append(label + shown)
        room -= len(lines[-1]) + 1
    return EntryCard(
        entry=str(reference),
        kind=entry.kind.value,
        author_label=_author_label(entry),
        at=entry.at.isoformat(),
        text="\n".join(lines) or f"({entry.kind.value})",
        shortened=shortened,
    )


def value_piece(
    reference: ThreadEntryRef,
    entry: ThreadEntry | None,
    value: str,
    offset: int,
    *,
    maximum_characters: int,
) -> ValuePiece:
    """The piece of one value of the entry that starts at `offset`, as long as
    `VALUE_PIECE_CHARACTERS` and an answer of `maximum_characters` allow."""
    values = _values(entry) if entry is not None else {}
    if value not in values:
        names: list[JsonValue] = [*sorted(values)]
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This entry has no value with this name.",
            details={"resource_kind": "value", "values": names},
        )
    whole = values[value].whole
    empty = ValuePiece(
        entry=str(reference),
        value=value,
        text="",
        offset=offset,
        total_characters=len(whole),
        next_offset=len(whole),
    )
    envelope = len(compact_json_text(ReadEntriesOutput(entries=[], piece=empty).model_dump()))
    text = _fitting(whole[offset:], min(VALUE_PIECE_CHARACTERS, maximum_characters - envelope))
    end = offset + len(text)
    return empty.model_copy(update={"text": text, "next_offset": end if end < len(whole) else None})


def _fitting(text: str, room: int) -> str:
    """The longest start of `text` whose JSON form takes at most `room` characters, as an
    escaped quote or line break takes two."""
    piece = text[: max(room, 0)]
    while (excess := len(compact_json_text(piece)) - 2 - room) > 0:
        piece = piece[: len(piece) - excess]
    return piece


def _author_label(entry: ThreadEntry) -> str:
    author = entry.author
    if author.kind == "user":
        return f"user {author.user_id}"
    return author.kind


def _values(entry: ThreadEntry) -> dict[str, _Value]:
    """The entry's values an agent may read whole, by name: its own text as `@text` (the
    first of its text, instructions, comment and last agent message), or else its input
    values, a text as typed and anything else as compact JSON."""
    payload = entry.payload.model_dump(mode="json")
    for field in ("text", "instructions", "comment"):
        value = payload.get(field)
        if isinstance(value, str) and value:
            return {TEXT_VALUE: _Value(value, SUMMARY_CHARACTERS)}
    messages = payload.get("agent_messages")
    if isinstance(messages, list) and messages and isinstance(messages[-1], str):
        return {TEXT_VALUE: _Value(messages[-1], SUMMARY_CHARACTERS)}
    values = payload.get("input_values")
    if not isinstance(values, dict):
        return {}
    return {
        str(name): (
            _Value(value, TEXT_VALUE_CHARACTERS)
            if isinstance(value, str)
            else _Value(compact_json_text(value), STRUCTURED_VALUE_CHARACTERS)
        )
        for name, value in values.items()
    }
