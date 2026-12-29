"""`search_threads` and `read_thread_entries` (mcp-endpoint.md, Tools; threads.md T-13):
agents find and quote Threads of the same project. A card is a short overview of an entry;
every value it shortens is named with its length, and an agent reads any value whole, in
pieces, so nothing a Run holds is out of its reach."""

from __future__ import annotations

from itertools import islice
from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Self, override

from pydantic import Field, model_validator

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, ToolTitle, TypedTool
from dmw.api.mcp.tools.thread_entry_values import (
    MAXIMUM_ESCAPED_CHARACTER,
    SUMMARY_CHARACTERS,
    TEXT_VALUE,
    VALUE_PIECE_CHARACTERS,
    answer_length,
    entry_values,
    fitting_count,
    fitting_text,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.json_forms import compact_json_text
from dmw.kernel.refs import ThreadEntryRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.threads import ThreadEntry

MAXIMUM_NEIGHBOURS = 20
MINIMUM_CARD_TEXT: Final = 120
"""The least room a card's text gets, however small its share: about one short value."""
REFUSAL_NAMES_CHARACTERS: Final = 300
"""The room a refusal gives the names of the values an entry has; the problem it sends takes
about 400 more, so it fits the smallest answer cap (1,000), and `more_values` counts the rest,
which the entry's card names."""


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
    title: ClassVar[ToolTitle] = ToolTitle("Search Runs", "Durchläufe durchsuchen")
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
        reads = context.threads.reads
        page = await reads.search_page(
            await reads.visibility.scope(
                context.principal.user_id, (context.loaded.thread.project_id,)
            ),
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
    """Read one value of this one entry whole instead of the cards: `@text` for its text,
    `@output` for its structured output, or the name of one of its input values, as a card's
    `shortened` names it."""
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
    """`@text`, `@output` or the input value's name: pass it as `value` to read it whole."""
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
    """The entry and its neighbours that fit the answer, in order; empty when a `value` is
    read."""
    piece: ValuePiece | None
    """The piece of the `value` asked for; `None` for cards."""
    note: str | None = None
    """How many entries were left out to fit the answer and how to read them; `None` when
    none were."""


class ReadThreadEntries(TypedTool[ReadEntriesInput]):
    name: ClassVar[str] = "read_thread_entries"
    title: ClassVar[ToolTitle] = ToolTitle(
        "Read a Run's entries", "Einträge eines Durchlaufs lesen"
    )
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
        if record.project_id != ProjectId.parse(
            str(context.loaded.thread.project_id)
        ) or not await context.threads.reads.visibility.sees(context.principal.user_id, record):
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
            piece = value_piece(
                reference,
                next((each for each in entries if each.number == reference.entry_number), None),
                arguments.value,
                arguments.offset,
                # One answer, so a piece never comes in parts itself.
                maximum_characters=context.settings.maximum_inline_result_characters,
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
        if all(each.number != reference.entry_number for each in entries):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This Thread has no entry with this number.",
                details={"resource_kind": "entry"},
            )
        cards, note = _cards_within(
            reference, entries, context.settings.maximum_tool_result_characters
        )
        return ToolResult(
            output=ReadEntriesOutput(entries=cards, piece=None, note=note),
            recorded_arguments=recorded,
            result_summary={"entries": len(cards)},
            references_read=tuple(card.entry for card in cards),
        )


def _answer_size(model: McpToolSchema) -> int:
    """How many characters `model` takes in an answer."""
    return len(compact_json_text(model.model_dump(mode="json")))


def _cards_within(
    reference: ThreadEntryRef, entries: Sequence[ThreadEntry], maximum_characters: int
) -> tuple[list[EntryCard], str | None]:
    """The entries' cards that fit an answer of `maximum_characters`, each within an equal
    share: the asked entry, then those after it, then those before it, shown in path order;
    and a fixed-size note counting the entries left out, if any were."""
    asked = next(
        index for index, each in enumerate(entries) if each.number == reference.entry_number
    )
    order = [*range(asked, len(entries)), *reversed(range(asked))]
    budget = maximum_characters - _answer_size(ReadEntriesOutput(entries=[], piece=None))
    reserve = answer_length(_left_out_line(99, 99)) + 2 - len("null")
    share = (budget - reserve - len(entries) + 1) // len(entries)
    cards = [
        entry_card(
            ThreadEntryRef(thread_id=reference.thread_id, entry_number=each.number),
            each,
            share=share,
        )
        for each in entries
    ]
    kept = fitting_count([_answer_size(cards[index]) + 1 for index in order], budget + 1, reserve)
    shown = [cards[index] for index in sorted(order[:kept])]
    return shown, None if kept == len(cards) else _left_out_line(len(cards) - kept, len(cards))


def _left_out_line(left_out: int, asked: int) -> str:
    return (
        f"{left_out} of {asked} entries were left out to fit the answer; read them a few at a "
        "time, with smaller `before` and `after`."
    )


def entry_card(reference: ThreadEntryRef, entry: ThreadEntry, *, share: int) -> EntryCard:
    """The entry as a short card that takes at most `share` characters of the answer, or its
    smallest form if that is larger: each value by name, its text last with the room the
    others leave, each cut to its room, the text to `SUMMARY_CHARACTERS` and to two thirds of
    what the fields and the count line leave; `shortened` names the values it cuts while they
    fit, and a last line counts the rest."""
    card = EntryCard(
        entry=str(reference),
        kind=entry.kind.value,
        author_label=_author_label(entry),
        at=entry.at.isoformat(),
        text=f"({entry.kind.value})",
        shortened=[],
    )
    fields = _answer_size(card)
    share = max(share, fields + MORE_LINE_CHARACTERS + 2 + MINIMUM_CARD_TEXT)
    lines, shortened = _card_lines(
        entry, min(SUMMARY_CHARACTERS, (share - fields - MORE_LINE_CHARACTERS - 2) * 2 // 3)
    )
    used = fields + answer_length("\n".join(lines))
    costs = [_answer_size(each) + 1 for each in shortened]
    named = shortened[: fitting_count(costs, share - used + 1, MORE_LINE_CHARACTERS + 2)]
    if len(named) < len(shortened):
        lines.append(_more_line(len(shortened) - len(named)))
    return card.model_copy(update={"text": "\n".join(lines) or card.text, "shortened": named})


def _more_line(count: int) -> str:
    return (
        f"{count} more cut values are not named here; read this entry alone, or with a larger "
        "answer limit, to name them all."
    )


MORE_LINE_CHARACTERS: Final = len(_more_line(999))
"""The count line's room: fixed, for up to 999 values."""


def _card_lines(entry: ThreadEntry, room: int) -> tuple[list[str], list[ShortenedValue]]:
    """The card's text lines within `room`, and every value it cuts."""
    lines: list[str] = []
    shortened: list[ShortenedValue] = []
    values = entry_values(entry)
    for name, value in sorted(values.items(), key=lambda named: named[0] == TEXT_VALUE):
        label = "" if name == TEXT_VALUE else f"{name}: "
        shown_room = min(value.room, room - answer_length(label) - 2)
        whole = answer_length(value.whole) <= shown_room
        if not whole:
            shortened.append(ShortenedValue(value=name, total_characters=len(value.whole)))
        if whole or shown_room >= MAXIMUM_ESCAPED_CHARACTER + 1:
            shown = value.whole if whole else fitting_text(value.whole, 0, shown_room - 1) + "…"
            lines.append(label + shown)
            room -= answer_length(lines[-1]) + 2
    return lines, shortened


def value_piece(
    reference: ThreadEntryRef,
    entry: ThreadEntry | None,
    value: str,
    offset: int,
    *,
    maximum_characters: int,
) -> ValuePiece:
    """The piece of one value of the entry that starts at `offset`: as much as
    `VALUE_PIECE_CHARACTERS` and an answer of `maximum_characters` allow, never nothing while
    the value goes on."""
    if entry is None:
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This Thread has no entry with this number.",
            details={"resource_kind": "entry"},
        )
    values = entry_values(entry)
    if value not in values:
        costs = [answer_length(name) + 3 for name in values]
        names: list[JsonValue] = [
            *islice(values, fitting_count(costs, REFUSAL_NAMES_CHARACTERS, 0))
        ]
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This entry has no value with this name.",
            details={
                "resource_kind": "value",
                "values": names,
                "more_values": len(values) - len(names),
            },
        )
    whole = values[value].whole
    if offset > len(whole):
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "The offset is past the end of the value.",
            details={"field": "offset", "total_characters": len(whole)},
        )
    piece = ValuePiece(
        entry=str(reference),
        value=value,
        text="",
        offset=offset,
        total_characters=len(whole),
        next_offset=None,
    )
    envelope = max(
        len(compact_json_text(ReadEntriesOutput(entries=[], piece=form).model_dump(mode="json")))
        for form in (piece, piece.model_copy(update={"next_offset": len(whole)}))
    )
    room = min(VALUE_PIECE_CHARACTERS, maximum_characters - envelope)
    if room < MAXIMUM_ESCAPED_CHARACTER and offset < len(whole):
        raise DmwError(
            ErrorCode.CONTENT_LIMIT_EXCEEDED,
            "The answer has no room for a piece of this value.",
            details={"setting": "threads.mcp_endpoint.maximum_inline_result_characters"},
        )
    text = fitting_text(whole, offset, room)
    end = offset + len(text)
    return piece.model_copy(update={"text": text, "next_offset": end if end < len(whole) else None})


def _author_label(entry: ThreadEntry) -> str:
    author = entry.author
    if author.kind == "user":
        return f"user {author.user_id}"
    return author.kind
