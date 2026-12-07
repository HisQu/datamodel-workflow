"""mcp-endpoint.md, Results in parts: a tool result too large for one answer reaches the agent
in parts it reads with `read_result_part`, each part within the answer's limit, the parts joined
in order are the result's JSON text, and the largest result takes at most half a turn's calls.
A part only the result's own turn may read; one no longer held is refused with "call the tool
again", never a failure."""

from __future__ import annotations

import json
from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast

import pytest
from pydantic import ValidationError

from dmw.api.mcp.tool_framework import ResultPart
from dmw.api.mcp.tools.result_parts import (
    ReadResultPart,
    ReadResultPartInput,
    first_part,
    part_answer,
)
from dmw.kernel.config import McpEndpointSettings, load_settings
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import TurnId
from dmw.kernel.json_forms import compact_json_text
from dmw.threads import ResultParts
from dmw.threads.services.mcp_calls.result_parts import HELD_RESULTS
from tests.support import at

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.api.mcp.tool_framework import ToolContext

WORKED_EXAMPLE: Final[dict[str, JsonValue]] = {
    "kind": "few_shot_example",
    "name": "A fictional worked entry",
    "input": "\n".join(f"Line {number}: Petrus Fictus, cler. Fictae." for number in range(900)),
    "output": [{"turtle": f'ex:p{number} rdfs:label "Fictus {number}" .'} for number in range(400)],
    "default": 9007199254740993,
}
"""Larger than one answer, with a multi-line text, quoted records and an integer above 2**53,
which no JSON layout but the transport's keeps exact."""
WHOLE: Final = compact_json_text(WORKED_EXAMPLE)


def _defaults() -> McpEndpointSettings:
    return load_settings(local_configuration_file=None).threads.mcp_endpoint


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


async def _every_part(store: ResultParts, turn: TurnId, first: ResultPart) -> list[ResultPart]:
    """What an agent gets by following the answers to the last part."""
    parts = [first]
    while parts[-1].part < parts[-1].parts:
        parts.append(await _read(store, turn, first.result, parts[-1].part + 1))
    return parts


def _sent(part: ResultPart) -> tuple[str, str]:
    """The answer's text the agent reads, and its structured content as sent."""
    answer = part_answer(part)
    return str(at(answer, "content", 0, "text")), compact_json_text(answer["structuredContent"])


@pytest.mark.asyncio
async def test_a_result_over_the_limit_is_read_to_the_end_in_parts_that_join_to_its_json() -> None:
    limit = _defaults().maximum_inline_result_characters
    store, turn = ResultParts(), TurnId.generate()
    parts = await _every_part(
        store, turn, first_part(store, turn, "read_process_item", WHOLE, limit=limit)
    )

    assert len(parts) > 1
    joined = "".join(each.text for each in parts)
    assert joined == WHOLE, "the parts joined in order are the result's JSON text"
    assert json.loads(joined) == WORKED_EXAMPLE
    for each in parts:
        text, structured = _sent(each)
        assert len(text) <= limit
        assert len(structured) <= limit
        sentence = text.split("\n\n", 1)[0]
        assert "together they are one JSON text, a part alone is not" in sentence
        assert "shell" not in sentence.lower()
        assert "file" not in sentence.lower()
    assert f'with result "{parts[0].result}" and part 2 next.' in _sent(parts[0])[0]
    assert "This is the last part." in _sent(parts[-1])[0]


@pytest.mark.asyncio
async def test_the_largest_result_is_read_in_half_of_a_turns_calls() -> None:
    """Even made of characters that escaping doubles, a result at the endpoint's cap."""
    settings = _defaults()
    whole = compact_json_text('"' * (settings.maximum_tool_result_characters // 2 - 2))
    assert len(whole) <= settings.maximum_tool_result_characters
    store, turn = ResultParts(), TurnId.generate()
    held = first_part(
        store, turn, "read_source_text", whole, limit=settings.maximum_inline_result_characters
    )
    assert held.parts <= settings.maximum_tool_calls_per_turn // 2


def test_settings_whose_largest_result_needs_more_than_half_a_turns_calls_are_refused() -> None:
    fields = _defaults().model_dump()
    with pytest.raises(ValidationError, match="half of maximum_tool_calls_per_turn"):
        McpEndpointSettings.model_validate({**fields, "maximum_inline_result_characters": 1200})


@pytest.mark.asyncio
async def test_a_part_of_a_result_not_held_for_this_turn_says_to_call_the_tool_again() -> None:
    store, turn = ResultParts(), TurnId.generate()
    held = first_part(store, turn, "read_process_item", WHOLE, limit=20_000)

    for asking, result in (
        (TurnId.generate(), held.result),  # another turn
        (turn, "0" * 32),  # never held, or held by a server process since restarted
    ):
        with pytest.raises(DmwError) as refused:
            await _read(store, asking, result, 2)
        assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND
        assert "call the tool that gave it again" in refused.value.message

    for _ in range(HELD_RESULTS):
        first_part(store, turn, "read_source_text", WHOLE, limit=20_000)
    with pytest.raises(DmwError) as evicted:
        await _read(store, turn, held.result, 2)
    assert evicted.value.code is ErrorCode.RESOURCE_NOT_FOUND


@pytest.mark.asyncio
async def test_a_part_past_the_last_is_refused_with_the_number_of_parts() -> None:
    store, turn = ResultParts(), TurnId.generate()
    held = first_part(store, turn, "read_process_item", WHOLE, limit=20_000)
    with pytest.raises(DmwError) as refused:
        await _read(store, turn, held.result, held.parts + 1)
    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details == {"field": "part", "parts": held.parts}
