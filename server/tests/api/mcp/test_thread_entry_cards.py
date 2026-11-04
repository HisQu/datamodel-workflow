"""What `read_thread_entries` shows an agent of a Run's start (mcp-endpoint.md, Tools;
threads.md T-13): the values the person gave the start form, which the start records on
`thread_started` (ADR-0032 D7), each by its input with a short value. An agent drafting
from the Run's history must find the research intent the person typed: the demos are to be
"intuitive to use … everything just exactly right and in place" (Johannes, 22:02 before
the 4 Nov demo Runs). Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.api.mcp.tools.threads import _summary
from dmw.kernel.ids import ItemId
from tests.threads.log_builder import LogBuilder

if TYPE_CHECKING:
    from pydantic import JsonValue

INTENT: Final = "We want to know who the register names and what they asked for."
DOCUMENTS: Final[list[JsonValue]] = [f"{ItemId.generate()}@{'a' * 40}" for _ in range(30)]


def _start_card(values: dict[str, JsonValue]) -> str:
    return _summary(LogBuilder().started(workflow=True, input_values=values).entries[0])


def test_a_start_card_names_each_start_value_by_its_input() -> None:
    """The person's research intent, as typed, and the input it went to."""
    card = _start_card({"ask_intent.research_intent": INTENT, "draft.rounds": 2})

    assert card.splitlines() == ["ask_intent.research_intent: " + INTENT, "draft.rounds: 2"]


def test_a_start_card_cuts_a_long_or_structured_value_short() -> None:
    """A document selection names its first document and is cut, never dumped whole; a
    long text is cut too, so one value can't fill the card."""
    card = _start_card({"draft.documents": DOCUMENTS, "ask_intent.notes": "word " * 1000})

    lines = card.splitlines()
    assert [line.split(": ", 1)[0] for line in lines] == ["draft.documents", "ask_intent.notes"]
    documents, notes = lines
    assert str(DOCUMENTS[0]) in documents
    assert str(DOCUMENTS[-1]) not in documents
    assert documents.endswith("…")
    assert notes.startswith("ask_intent.notes: word word")
    assert len(notes) < len("word " * 1000)
    assert notes.endswith("…")
