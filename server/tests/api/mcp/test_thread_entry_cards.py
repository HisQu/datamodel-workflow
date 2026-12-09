"""What `read_thread_entries` shows an agent of a Run (mcp-endpoint.md, Tools; threads.md
T-13): short cards by default, the start's values each by its input (ADR-0032 D7), and every
value a card shortens named with its length, so the agent can read it whole, piece by
piece. A Run of 19 Nov drafted from a research intent cut after 800 characters, with no
way to read the rest. Fictional data only."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from dmw.api.mcp.endpoint import _tool_error
from dmw.api.mcp.tools.threads import (
    EntryCard,
    ReadEntriesInput,
    ReadEntriesOutput,
    ReadThreadEntries,
    SearchThreads,
    SearchThreadsInput,
    ShortenedValue,
    ValuePiece,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, TurnId, UserId
from dmw.kernel.json_forms import compact_json_text
from dmw.threads.domain.entries import HumanInputPayload
from dmw.threads.domain.run_scope import RunScope
from dmw.threads.domain.turn_entries import ChangeSetResult, StepOutputPayload
from dmw.threads.services.thread_reads.read_values import ThreadSearchPage
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext
    from dmw.threads import ThreadEntry

pytestmark = pytest.mark.asyncio

INTENT: Final = "We want to know who the register names and what they asked for."
LONG_INTENT: Final = " ".join(
    f"Wir wollen wissen, wer im {number}. Eintrag „genannt“ wird und was er erbat."
    for number in range(50)
)[:3000]
"""A research intent of 3,000 characters, as a person types a long one."""
DOCUMENTS: Final[list[JsonValue]] = [f"{ItemId.generate()}@{'a' * 40}" for _ in range(30)]
ANSWER_CHARACTERS: Final = 100_000
"""The endpoint's cap on one answer (`maximum_tool_result_characters`'s default)."""
PIECE_CHARACTERS: Final = 20_000
"""The most of one value a read gives, a small share of an agent step's context."""


def _context(
    entries: list[ThreadEntry],
    *,
    answer_characters: int = ANSWER_CHARACTERS,
    host_reads_it: bool = True,
) -> ToolContext:
    project = ProjectId.generate()
    thread = SimpleNamespace(thread_id=entries[0].thread_id, project_id=project)

    async def read(_thread: object, *, after: int, limit: int) -> list[ThreadEntry]:
        return [entry for entry in entries if after < entry.number <= after + limit]

    reads = SimpleNamespace(
        record=AsyncMock(return_value=SimpleNamespace(project_id=project)),
        entries=read,
        visibility=SimpleNamespace(sees=AsyncMock(return_value=host_reads_it)),
    )
    return cast(
        "ToolContext",
        SimpleNamespace(
            loaded=SimpleNamespace(thread=thread),
            threads=SimpleNamespace(reads=reads),
            principal=SimpleNamespace(user_id=UserId.generate()),
            settings=SimpleNamespace(
                maximum_tool_result_characters=answer_characters,
                maximum_inline_result_characters=answer_characters,
            ),
        ),
    )


def _started(values: dict[str, JsonValue]) -> list[ThreadEntry]:
    return LogBuilder().started(workflow=True, input_values=values).entries


async def _answer(context: ToolContext, arguments: dict[str, JsonValue]) -> ReadEntriesOutput:
    """The tool's answer as the agent gets it, which fits the endpoint's cap."""
    result = await ReadThreadEntries().run(context, ReadEntriesInput.model_validate(arguments))
    sent = compact_json_text(result.output.model_dump(mode="json"))
    assert len(sent) <= context.settings.maximum_tool_result_characters
    return ReadEntriesOutput.model_validate_json(sent)


async def _card(context: ToolContext, entry: str) -> EntryCard:
    return (await _answer(context, {"entry": entry})).entries[0]


async def _piece(context: ToolContext, entry: str, value: str, offset: int) -> ValuePiece:
    piece = (await _answer(context, {"entry": entry, "value": value, "offset": offset})).piece
    assert piece is not None
    return piece


async def _pieces(context: ToolContext, entry: str, value: str) -> list[str]:
    """Every piece the tool offers of one value, in order; each moves the cursor on."""
    pieces: list[str] = []
    offset: int | None = 0
    while offset is not None:
        piece = await _piece(context, entry, value, offset)
        assert 0 < len(piece.text) <= PIECE_CHARACTERS, "every piece moves on, within its bound"
        assert piece.next_offset is None or piece.next_offset == offset + len(piece.text)
        pieces.append(piece.text)
        offset = piece.next_offset
    return pieces


async def _read_as_told(context: ToolContext, entry: str, value: str) -> str:
    """What an agent gets of one value by following the answers: the card's text where the
    card shows it all, else every piece the tool offers, in order."""
    card = await _card(context, entry)
    if all(shortened.value != value for shortened in card.shortened):
        return card.text.removeprefix(f"{value}: ")
    return "".join(await _pieces(context, entry, value))


async def test_an_agent_reads_no_entry_of_a_run_its_host_does_not_read() -> None:
    """Brief of 9 Dec (run-visibility): the agent acts with its host's rights, so an entry of
    another member's Run is not found for it, as for the host."""
    context = _context(_started({"intent.comment": INTENT}), host_reads_it=False)
    with pytest.raises(DmwError) as refused:
        await _answer(context, {"entry": "#1"})
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_an_agent_searches_only_the_runs_its_host_reads() -> None:
    """The same brief: the agent's search covers the Runs its host reads in the project."""
    host, project = UserId.generate(), ProjectId.generate()
    runs = RunScope(frozenset(), frozenset())
    reads = SimpleNamespace(
        visibility=SimpleNamespace(scope=AsyncMock(return_value=runs)),
        search_page=AsyncMock(return_value=ThreadSearchPage((), None)),
    )
    context = cast(
        "ToolContext",
        SimpleNamespace(
            loaded=SimpleNamespace(thread=SimpleNamespace(thread_id=None, project_id=project)),
            threads=SimpleNamespace(reads=reads),
            principal=SimpleNamespace(user_id=host),
            settings=SimpleNamespace(maximum_search_results=10),
        ),
    )
    await SearchThreads().run(context, SearchThreadsInput(query="heron"))
    reads.visibility.scope.assert_awaited_once_with(host, (project,))
    assert reads.search_page.await_args.args[0] is runs


async def test_a_start_card_names_each_start_value_by_its_input() -> None:
    """The person's research intent, as typed, and the input it went to; nothing shortened."""
    card = await _card(_context(_started({"intent.comment": INTENT, "draft.rounds": 2})), "#1")

    assert card.text.splitlines() == ["intent.comment: " + INTENT, "draft.rounds: 2"]
    assert card.shortened == []


async def test_an_agent_reads_a_long_start_input_whole() -> None:
    """A 3,000-character research intent reaches the agent whole, not cut after 800."""
    context = _context(_started({"intent.comment": LONG_INTENT, "draft.rounds": 2}))

    assert await _read_as_told(context, "#1", "intent.comment") == LONG_INTENT


async def test_a_shortened_card_says_what_it_shortened_and_how_long_it_is() -> None:
    """A long text and a document selection are cut in the card, marked "…", and each is
    named with its whole length; the short value is not."""
    entries = _started(
        {"draft.documents": DOCUMENTS, "intent.comment": LONG_INTENT, "draft.rounds": 2}
    )

    card = await _card(_context(entries), "#1")

    documents, intent, _rounds = card.text.splitlines()
    assert str(DOCUMENTS[0]) in documents
    assert str(DOCUMENTS[-1]) not in documents
    assert documents.endswith("…")
    assert intent.endswith("…")
    assert card.shortened == [
        ShortenedValue(value="draft.documents", total_characters=len(compact_json_text(DOCUMENTS))),
        ShortenedValue(value="intent.comment", total_characters=3000),
    ]


async def test_a_value_longer_than_a_piece_is_read_whole_in_pieces_that_fit_the_answer() -> None:
    """Quotes and line breaks take more room in an answer than in the text: each piece still
    fits a small answer cap, and the pieces make up the value exactly."""
    text = '"Zeile"\n' * 9000
    context = _context(_started({"intent.comment": text}), answer_characters=5000)

    assert await _read_as_told(context, "#1", "intent.comment") == text


async def test_an_entry_text_longer_than_a_card_is_read_whole() -> None:
    """An entry's own text, such as a person's message, is named `@text` when the card cuts
    it."""
    text = "Ein Satz über den genannten Propst und weitere Personen. " * 100
    log = LogBuilder().started(workflow=True)
    log.message(text)

    assert await _read_as_told(_context(log.entries), "#2", "@text") == text


async def test_control_characters_six_times_their_length_in_an_answer_are_read_whole() -> None:
    """A character an answer escapes as `\\u0001` takes six: the pieces still move on and fit."""
    text = "\x01" * 3000
    context = _context(_started({"intent.comment": text}), answer_characters=2000)

    assert await _read_as_told(context, "#1", "intent.comment") == text


@pytest.mark.parametrize("length", range(700, 1100, 23))
async def test_every_answer_fits_the_smallest_cap_whatever_the_value_length(length: int) -> None:
    """At the smallest answer cap a deployment may set, a card and every piece fit, the last
    one included, for values that end just before, at and after a piece's room; every escape
    an answer writes is among them."""
    escapes = "".join(chr(code) for code in range(32)) + '"\\ä'
    text = (escapes * (length // len(escapes) + 1))[:length]
    context = _context(_started({"intent.comment": text}), answer_characters=1000)

    assert await _read_as_told(context, "#1", "intent.comment") == text


async def test_a_long_value_comes_in_pieces_of_the_piece_bound() -> None:
    """With room to spare in the answer, the piece bound alone cuts: 20,000, 20,000, 10,000."""
    text = "Wort " * 10_000
    context = _context(_started({"intent.comment": text}))

    assert [len(piece) for piece in await _pieces(context, "#1", "intent.comment")] == [
        PIECE_CHARACTERS,
        PIECE_CHARACTERS,
        10_000,
    ]


async def test_a_card_at_the_smallest_cap_still_names_what_it_shortened() -> None:
    """A person's message of 2,001 characters at a 1,000-character answer cap: the card fits
    and names `@text`, which reads whole."""
    text = "x" * 2001
    log = LogBuilder().started(workflow=True)
    log.message(text)
    context = _context(log.entries, answer_characters=1000)

    card = await _card(context, "#2")

    assert card.shortened == [ShortenedValue(value="@text", total_characters=2001)]
    assert await _read_as_told(context, "#2", "@text") == text


async def test_a_card_with_more_cut_values_than_fit_names_some_and_counts_the_rest() -> None:
    """Forty long-named start values, each cut, at the smallest cap: the card stays within the
    answer, names what fits and says in its last line how many more it cut and how to name
    them all; read alone at the usual cap, the entry names every one."""
    names = [
        f"a_fictional_step_key_of_the_register_work.input_number_{index:02d}" for index in range(40)
    ]
    entries = _started(dict.fromkeys(names, "x" * 900))

    card = await _card(_context(entries, answer_characters=1000), "#1")
    alone = await _card(_context(entries), "#1")

    more = len(names) - len(card.shortened)
    assert more > 0
    assert card.text.splitlines()[-1].startswith(f"{more} more cut values are not named here")
    assert [shortened.value for shortened in alone.shortened] == names


async def test_an_unknown_value_is_refused_within_the_smallest_cap() -> None:
    """Asking for a value an entry of forty long-named values lacks: the refusal the endpoint
    sends fits the smallest cap, names the values that fit and counts the rest."""
    names = [
        f"a_fictional_step_key_of_the_register_work.input_number_{index:02d}" for index in range(40)
    ]
    context = _context(_started(dict.fromkeys(names, "x")), answer_characters=1000)

    with pytest.raises(DmwError) as refused:
        await _answer(context, {"entry": "#1", "value": "intent.notes"})
    sent = json.loads(bytes(_tool_error(1, refused.value).body))["result"]["content"][0]["text"]

    assert len(sent) <= 1000
    named = refused.value.details["values"]
    assert isinstance(named, list)
    assert named == names[: len(named)]
    assert refused.value.details["more_values"] == len(names) - len(named)


async def test_a_long_path_at_the_smallest_cap_keeps_whole_cards_and_counts_the_rest() -> None:
    """Twenty-one entries read at once at the smallest cap: the answer fits, holds whole cards
    in order from the asked entry, and says how many entries it left out."""
    log = LogBuilder().started(workflow=True)
    for number in range(20):
        log.message(f"Fictional message {number} about the register. " * 3)

    answer = await _answer(
        _context(log.entries, answer_characters=1000), {"entry": "#1", "after": 20}
    )

    shown = [int(card.entry.rsplit("#", 1)[1]) for card in answer.entries]
    assert shown == list(range(1, len(shown) + 1))
    assert answer.model_dump().get("note", "").startswith(f"{21 - len(shown)} of 21 entries")


async def test_a_step_output_is_read_whole_as_output() -> None:
    """A structured output a step submitted is a value of its entry, named `@output`."""
    log = LogBuilder().started(workflow=True)
    output = ChangeSetResult(
        output_kind="change_set", change_set_id=str(ChangeSetId.generate()), head="a" * 40
    )
    log.step_output(TurnId.generate(), output)

    read = await _read_as_told(_context(log.entries), "#2", "@output")

    assert ChangeSetResult.model_validate_json(read) == output


async def test_a_person_steps_inputs_and_the_answer_are_values_of_their_entries() -> None:
    """The input a person step shows, frozen when it asked, reads whole by its slot; the
    answer's choice is named `@choice` and its comment reads whole as `@text`."""
    log = LogBuilder().started(workflow=True)
    output = ChangeSetResult(
        output_kind="change_set", change_set_id=str(ChangeSetId.generate()), head="b" * 40
    )
    log.step_output(TurnId.generate(), output)
    submitted = log.entries[-1].payload
    assert isinstance(submitted, StepOutputPayload)
    request = log.human_step("review", reviews=submitted)
    comment = "Der genannte Propst fehlt noch. " * 100
    log.appended(
        HumanInputPayload(
            kind="human_input",
            answers_entry=request,
            comment=comment,
            choice="send_back",
            result=None,
        )
    )
    context = _context(log.entries)

    shown = await _read_as_told(context, f"#{request}", "annotations")
    answer = await _card(context, f"#{request + 1}")

    assert ChangeSetResult.model_validate_json(shown) == output
    assert "@choice: send_back" in answer.text.splitlines()
    assert "".join(await _pieces(context, f"#{request + 1}", "@text")) == comment


@pytest.mark.parametrize(
    ("entries", "arguments", "values"),
    [
        (
            _started({"intent.comment": INTENT}),
            {"entry": "#1", "value": "intent.notes"},
            ["intent.comment"],
        ),
        (
            LogBuilder().started(workflow=True).attached().entries,
            {"entry": "#2", "value": "@text"},
            [],
        ),
    ],
    ids=["another value", "no values"],
)
async def test_a_value_the_entry_lacks_is_refused_with_the_values_it_has(
    entries: list[ThreadEntry], arguments: dict[str, JsonValue], values: list[str]
) -> None:
    with pytest.raises(DmwError) as refused:
        await _answer(_context(entries), arguments)

    assert refused.value.details["values"] == values


@pytest.mark.parametrize(
    ("arguments", "refusal"),
    [
        ({"entry": "#1", "value": "intent.comment", "offset": len(INTENT) + 1}, "offset"),
        ({"entry": "#9", "value": "intent.comment"}, "entry"),
    ],
)
async def test_a_read_past_the_value_or_the_thread_is_refused(
    arguments: dict[str, JsonValue], refusal: str
) -> None:
    with pytest.raises(DmwError) as refused:
        await _answer(_context(_started({"intent.comment": INTENT})), arguments)

    assert refusal in (
        refused.value.details.get("field"),
        refused.value.details.get("resource_kind"),
    )


@pytest.mark.parametrize(
    "arguments",
    [{"entry": "#1", "offset": 5}, {"entry": "#1", "value": "intent.comment", "after": 1}],
)
async def test_an_offset_without_a_value_or_neighbours_with_one_are_refused(
    arguments: dict[str, JsonValue],
) -> None:
    with pytest.raises(ValidationError):
        ReadEntriesInput.model_validate(arguments)
