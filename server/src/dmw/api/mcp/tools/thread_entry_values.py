"""An entry's values an agent may read whole, and the room text takes in an answer
(`read_thread_entries`, threads.py)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.kernel.json_forms import compact_json_text

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.threads import ThreadEntry

SUMMARY_CHARACTERS: Final = 2000
"""A card's room: an overview of the entry, never all of a long value."""
TEXT_VALUE_CHARACTERS: Final = 800
"""A text input value's room in a card: a short research intent as typed fits whole."""
STRUCTURED_VALUE_CHARACTERS: Final = 120
"""Any other value's room: about its first reference (an item version takes 77)."""
VALUE_PIECE_CHARACTERS: Final = 20_000
"""At most this much of one value per read, about 5,000 tokens: a small share of an agent
step's context (the library's agent steps ask for 64,000 tokens and more), so reading a long
value piece by piece never crowds out the rest. What one answer gives
(`maximum_inline_result_characters`) bounds a piece too, so a piece never comes in parts."""
TEXT_VALUE: Final = "@text"
"""An entry's own text among its values; an input value's name never starts with `@`."""
OUTPUT_VALUE: Final = "@output"
"""The structured output an entry holds: a step's output or a person's result."""
CHOICE_VALUE: Final = "@choice"
"""The choice a person's answer made."""
MAXIMUM_ESCAPED_CHARACTER: Final = 6
"""The most one character takes in an answer: a control character as `\\u001f`."""


@dataclass(frozen=True, slots=True)
class EntryValue:
    whole: str
    room: int
    """Its room in a card."""


def fitting_count(costs: Sequence[int], budget: int, reserve: int) -> int:
    """How many of the leading items, each taking its cost in the answer, fit `budget` while
    `reserve` stays free for the line that counts the items left out, if any are."""
    used = 0
    for index, cost in enumerate(costs):
        left_out = index < len(costs) - 1
        if used + cost + (reserve if left_out else 0) > budget:
            return index
        used += cost
    return len(costs)


def fitting_text(whole: str, offset: int, room: int) -> str:
    """The longest part of `whole` from `offset` whose JSON form takes at most `room`
    characters: a quote, a backslash or a line break takes two, a control character six."""
    candidate = whole[offset : offset + max(room, 0)]
    if answer_length(candidate) <= room:
        return candidate
    used = 0
    for end, character in enumerate(candidate):
        used += answer_length(character)
        if used > room:
            return candidate[:end]
    return candidate


_ESCAPED_IN_TWO: Final = '"\\\b\f\n\r\t'
_ESCAPED_IN_SIX: Final = re.compile("[\x00-\x07\x0b\x0e-\x1f]")


def answer_length(text: str) -> int:
    """How many characters `text` takes inside a JSON string of an answer, as
    `compact_json_text` writes it: two for a quote, a backslash or a named control
    character, six for any other control character."""
    twice = sum(text.count(character) for character in _ESCAPED_IN_TWO)
    return len(text) + twice + 5 * len(_ESCAPED_IN_SIX.findall(text))


def entry_values(entry: ThreadEntry) -> dict[str, EntryValue]:
    """The entry's values an agent may read whole, by name: `@text`, the first of its text,
    instructions, comment and last agent message; `@output`, the structured output it holds,
    as compact JSON; `@choice`, a person's choice; and each of its input values by name (a
    start's or a run's typed values, the frozen inputs a person step shows by slot), a text as
    typed and anything else as compact JSON."""
    payload = entry.payload.model_dump(mode="json")
    values: dict[str, EntryValue] = {}
    messages = payload.get("agent_messages")
    texts = [payload.get(field) for field in ("text", "instructions", "comment")]
    if isinstance(messages, list) and messages:
        texts.append(messages[-1])
    text = next((each for each in texts if isinstance(each, str) and each), None)
    if text is not None:
        values[TEXT_VALUE] = EntryValue(text, SUMMARY_CHARACTERS)
    choice = payload.get("choice")
    if isinstance(choice, str):
        values[CHOICE_VALUE] = EntryValue(choice, STRUCTURED_VALUE_CHARACTERS)
    output = payload.get("output") or payload.get("result")
    if isinstance(output, dict):
        values[OUTPUT_VALUE] = EntryValue(compact_json_text(output), STRUCTURED_VALUE_CHARACTERS)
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
            EntryValue(value, TEXT_VALUE_CHARACTERS)
            if isinstance(value, str)
            else EntryValue(compact_json_text(value), STRUCTURED_VALUE_CHARACTERS)
        )
    return values
