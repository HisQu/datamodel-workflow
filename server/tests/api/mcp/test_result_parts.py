"""mcp-endpoint.md, Results in parts: a tool result too large for one answer reaches the agent
in parts it reads with `read_result_part`, each part within the answer's limit, and the parts
joined in order are the result's JSON. A part only the result's own turn may read; one no
longer held is refused with "call the tool again", never a failure."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.api.mcp.tool_framework import ResultPart
from dmw.api.mcp.tools.result_parts import (
    ReadResultPart,
    ReadResultPartInput,
    first_part,
    part_answer,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import ResultParts
from dmw.threads.services.mcp_calls.result_parts import HELD_RESULTS
from tests.support import at

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext

LIMIT: Final = 20_000
"""`maximum_inline_result_characters`' default."""
WORKED_EXAMPLE: Final[dict[str, JsonValue]] = {
    "kind": "few_shot_example",
    "name": "A fictional worked entry",
    "input": "\n".join(f"Line {number}: Petrus Fictus, cler. Fictae." for number in range(900)),
    "output": [{"turtle": f'ex:p{number} rdfs:label "Fictus {number}" .'} for number in range(400)],
    "note": "x" * 30_000,
}
"""Larger than one answer, with a multi-line text, many small records and one line longer
than a part."""


def _context(store: ResultParts, turn_id: TurnId) -> ToolContext:
    return cast(
        "ToolContext",
        SimpleNamespace(
            threads=SimpleNamespace(tool_support=SimpleNamespace(result_parts=store)),
            active=SimpleNamespace(turn=SimpleNamespace(turn_id=turn_id)),
        ),
    )


async def _read(store: ResultParts, turn_id: TurnId, result: str, part: int) -> ResultPart:
    answer = await ReadResultPart().run(
        _context(store, turn_id), ReadResultPartInput(result=result, part=part)
    )
    assert isinstance(answer.output, ResultPart)
    return answer.output


def _sent(part: ResultPart) -> tuple[str, str]:
    """The answer's text the agent reads, and its structured content as sent."""
    answer = part_answer(part)
    return str(at(answer, "content", 0, "text")), compact_json_text(answer["structuredContent"])


async def test_a_result_over_the_limit_is_read_to_the_end_in_parts_that_join_to_its_json() -> None:
    store, turn = ResultParts(), TurnId.generate()
    part = first_part(store, turn, "read_process_item", WORKED_EXAMPLE, limit=LIMIT)
    parts = [part]
    while part.part < part.parts:
        part = await _read(store, turn, part.result, part.part + 1)
        parts.append(part)

    assert len(parts) > 3
    joined = "".join(each.text for each in parts)
    assert json.loads(joined) == WORKED_EXAMPLE, "the parts joined in order are the result"
    for each in parts:
        text, structured = _sent(each)
        assert len(text) <= LIMIT
        assert len(structured) <= LIMIT
        sentence = text.split("\n\n", 1)[0]
        assert "together they are one JSON text, a part alone is not" in sentence
        assert "shell" not in sentence.lower()
        assert "file" not in sentence.lower()
    first_text, _ = _sent(parts[0])
    assert f'Call read_result_part with result "{part.result}" and part 2 next.' in first_text
    assert "This is the last part." in _sent(parts[-1])[0]
    # A part ends at a line end where that leaves it at least half full, so no part is a
    # sliver before a long line, and a long line is cut inside.
    assert all(len(each.text) >= LIMIT // 4 for each in parts[:-1])
    assert any(not each.text.endswith("\n") for each in parts[:-1]), "a long line is cut"
    assert any(each.text.endswith("\n") for each in parts[:-1]), "records end at line ends"


async def test_a_part_of_a_result_not_held_for_this_turn_says_to_call_the_tool_again() -> None:
    store, turn = ResultParts(), TurnId.generate()
    held = first_part(store, turn, "read_process_item", WORKED_EXAMPLE, limit=LIMIT)

    for asking, result in (
        (TurnId.generate(), held.result),  # another turn
        (turn, "0" * 32),  # never held, or held by a server process since restarted
    ):
        with pytest.raises(DmwError) as refused:
            await _read(store, asking, result, 2)
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
        assert "call the tool that gave it again" in refused.value.message

    for _ in range(HELD_RESULTS):
        first_part(store, turn, "read_source_text", WORKED_EXAMPLE, limit=LIMIT)
    with pytest.raises(DmwError) as evicted:
        await _read(store, turn, held.result, 2)
    assert evicted.value.code is ErrorCode.RESOURCE_NOT_FOUND


async def test_a_part_past_the_last_is_refused_with_the_number_of_parts() -> None:
    store, turn = ResultParts(), TurnId.generate()
    held = first_part(store, turn, "read_process_item", WORKED_EXAMPLE, limit=LIMIT)
    with pytest.raises(DmwError) as refused:
        await _read(store, turn, held.result, held.parts + 1)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details == {"field": "part", "parts": held.parts}
