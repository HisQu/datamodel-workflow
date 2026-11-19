"""`search_threads` and `read_thread_entries` (mcp-endpoint.md, Tools; threads.md T-13):
agents find and quote Threads of the same project. A card is a short overview of an entry;
every value it shortens is named with its length, and an agent reads any value whole, in
pieces, so nothing a Run holds is out of its reach."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated, ClassVar, Final, Self, override

from pydantic import Field, model_validator

from dmw.accounts import Action
from dmw.api.mcp.tool_framework import CallLine, McpToolSchema, ToolResult, TypedTool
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
OUTPUT_VALUE: Final = "@output"
"""The structured output an entry holds: a step's output or a person's result."""
CHOICE_VALUE: Final = "@choice"
"""The choice a person's answer made."""
MAXIMUM_ESCAPED_CHARACTER: Final = 6
"""The most one character takes in an answer: a control character as `\\u001f`."""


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
            piece = value_piece(
                reference,
                next((each for each in entries if each.number == reference.entry_number), None),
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
        if all(each.number != reference.entry_number for each in entries):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This Thread has no entry with this number.",
                details={"resource_kind": "entry"},
            )
        empty = len(compact_json_text(ReadEntriesOutput(entries=[], piece=None).model_dump()))
        share = (context.settings.maximum_tool_result_characters - empty - len(entries) + 1) // len(
            entries
        )
        cards = [
            entry_card(
                ThreadEntryRef(thread_id=reference.thread_id, entry_number=entry.number),
                entry,
                share=share,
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


def entry_card(reference: ThreadEntryRef, entry: ThreadEntry, *, share: int) -> EntryCard:
    """The entry as a short card that takes at most `share` characters of the answer: each
    value by name, its text last with the room the others leave, each cut to its room, the
    text to `SUMMARY_CHARACTERS` and to two thirds of what the fields and the count line leave;
    `shortened` names the values it cuts while they fit, and a last line counts the rest."""
    card = EntryCard(
        entry=str(reference),
        kind=entry.kind.value,
        author_label=_author_label(entry),
        at=entry.at.isoformat(),
        text=f"({entry.kind.value})",
        shortened=[],
    )
    fields = len(compact_json_text(card.model_dump(mode="json")))
    lines, shortened = _card_lines(
        entry, min(SUMMARY_CHARACTERS, max(share - fields - MORE_LINE_CHARACTERS - 2, 0) * 2 // 3)
    )
    used = fields + _answer_length("\n".join(lines))
    named: list[ShortenedValue] = []
    for each in shortened:
        cost = len(compact_json_text(each.model_dump(mode="json"))) + (1 if named else 0)
        rest = len(shortened) - len(named) - 1
        if used + cost + (MORE_LINE_CHARACTERS + 2 if rest else 0) > share:
            break
        named.append(each)
        used += cost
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
    values = _values(entry)
    for name, value in sorted(values.items(), key=lambda named: named[0] == TEXT_VALUE):
        label = "" if name == TEXT_VALUE else f"{name}: "
        shown_room = min(value.room, room - _answer_length(label) - 2)
        whole = _answer_length(value.whole) <= shown_room
        if not whole:
            shortened.append(ShortenedValue(value=name, total_characters=len(value.whole)))
        if whole or shown_room >= MAXIMUM_ESCAPED_CHARACTER + 1:
            shown = value.whole if whole else _fitting(value.whole, 0, shown_room - 1) + "…"
            lines.append(label + shown)
            room -= _answer_length(lines[-1]) + 2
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
    values = _values(entry)
    if value not in values:
        names: list[JsonValue] = [*values]
        raise DmwError(
            ErrorCode.RESOURCE_NOT_FOUND,
            "This entry has no value with this name.",
            details={"resource_kind": "value", "values": names},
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
            details={"setting": "threads.mcp_endpoint.maximum_tool_result_characters"},
        )
    text = _fitting(whole, offset, room)
    end = offset + len(text)
    return piece.model_copy(update={"text": text, "next_offset": end if end < len(whole) else None})


def _fitting(whole: str, offset: int, room: int) -> str:
    """The longest part of `whole` from `offset` whose JSON form takes at most `room`
    characters: a quote, a backslash or a line break takes two, a control character six."""
    candidate = whole[offset : offset + max(room, 0)]
    if _answer_length(candidate) <= room:
        return candidate
    used = 0
    for end, character in enumerate(candidate):
        used += _answer_length(character)
        if used > room:
            return candidate[:end]
    return candidate


_ESCAPED_IN_TWO: Final = '"\\\b\f\n\r\t'
_ESCAPED_IN_SIX: Final = re.compile("[\x00-\x07\x0b\x0e-\x1f]")


def _answer_length(text: str) -> int:
    """How many characters `text` takes inside a JSON string of an answer, as
    `compact_json_text` writes it: two for a quote, a backslash or a named control
    character, six for any other control character."""
    twice = sum(text.count(character) for character in _ESCAPED_IN_TWO)
    return len(text) + twice + 5 * len(_ESCAPED_IN_SIX.findall(text))


def _author_label(entry: ThreadEntry) -> str:
    author = entry.author
    if author.kind == "user":
        return f"user {author.user_id}"
    return author.kind


def _values(entry: ThreadEntry) -> dict[str, _Value]:
    """The entry's values an agent may read whole, by name: `@text`, the first of its text,
    instructions, comment and last agent message; `@output`, the structured output it holds,
    as compact JSON; `@choice`, a person's choice; and each of its input values by name (a
    start's or a run's typed values, the frozen inputs a person step shows by slot), a text as
    typed and anything else as compact JSON."""
    payload = entry.payload.model_dump(mode="json")
    values: dict[str, _Value] = {}
    messages = payload.get("agent_messages")
    texts = [payload.get(field) for field in ("text", "instructions", "comment")]
    if isinstance(messages, list) and messages:
        texts.append(messages[-1])
    text = next((each for each in texts if isinstance(each, str) and each), None)
    if text is not None:
        values[TEXT_VALUE] = _Value(text, SUMMARY_CHARACTERS)
    choice = payload.get("choice")
    if isinstance(choice, str):
        values[CHOICE_VALUE] = _Value(choice, STRUCTURED_VALUE_CHARACTERS)
    output = payload.get("output") or payload.get("result")
    if isinstance(output, dict):
        values[OUTPUT_VALUE] = _Value(compact_json_text(output), STRUCTURED_VALUE_CHARACTERS)
    given = payload.get("input_values")
    inputs: dict[str, JsonValue] = dict(given) if isinstance(given, dict) else {}
    typed = payload.get("run_values")
    if isinstance(typed, dict) and isinstance(typed.get("values"), dict):
        inputs |= {f"{typed['step_key']}.{name}": each for name, each in typed["values"].items()}
    shown = payload.get("inputs")
    for each in shown if isinstance(shown, list) else []:
        if isinstance(each, dict) and isinstance(each.get("slot"), str):
            inputs[each["slot"]] = each["value"] if each.get("value") is not None else each["text"]
    for name, value in inputs.items():
        values[name] = (
            _Value(value, TEXT_VALUE_CHARACTERS)
            if isinstance(value, str)
            else _Value(compact_json_text(value), STRUCTURED_VALUE_CHARACTERS)
        )
    return values
