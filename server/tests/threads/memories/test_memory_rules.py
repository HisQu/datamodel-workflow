"""The pure rules of memories (memory.md MEM-1, MEM-3, MEM-5): the state machine, anchoring a
quote, and the budgeted index. No database. Fictional texts only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import MemoryId, ProjectId, ThreadId, UserId
from dmw.kernel.refs import ThreadEntryRef
from dmw.kernel.state_machine import IllegalStateTransitionError
from dmw.threads.memories.domain.index import (
    READ_AND_SAVE_HEADING,
    READ_ONLY_HEADING,
    index_heading,
    memory_index_lines,
)
from dmw.threads.memories.domain.memory import (
    Memory,
    MemoryOrigin,
    MemoryScope,
    MemorySource,
    OriginKind,
)
from dmw.threads.memories.domain.sources import anchor_quote
from dmw.threads.memories.domain.states import MEMORY_STATE_MACHINE, MemoryEvent, MemoryState

LEGAL = {
    (MemoryState.PROPOSED, MemoryEvent.CONFIRM): MemoryState.ACTIVE,
    (MemoryState.PROPOSED, MemoryEvent.DISCARD): MemoryState.DISCARDED,
    (MemoryState.PROPOSED, MemoryEvent.EXPIRE): MemoryState.DISCARDED,
    (MemoryState.ACTIVE, MemoryEvent.FLAG_STALE): MemoryState.STALE,
    (MemoryState.STALE, MemoryEvent.KEEP): MemoryState.ACTIVE,
    (MemoryState.STALE, MemoryEvent.USE): MemoryState.ACTIVE,
    (MemoryState.ACTIVE, MemoryEvent.RETIRE): MemoryState.RETIRED,
    (MemoryState.STALE, MemoryEvent.RETIRE): MemoryState.RETIRED,
    (MemoryState.ACTIVE, MemoryEvent.REPLACE): MemoryState.RETIRED,
    (MemoryState.STALE, MemoryEvent.REPLACE): MemoryState.RETIRED,
    (MemoryState.RETIRED, MemoryEvent.RESTORE): MemoryState.ACTIVE,
    # An edit changes the wording, never the state (ADR-0031 D5).
    (MemoryState.PROPOSED, MemoryEvent.EDIT): MemoryState.PROPOSED,
    (MemoryState.ACTIVE, MemoryEvent.EDIT): MemoryState.ACTIVE,
    (MemoryState.STALE, MemoryEvent.EDIT): MemoryState.STALE,
}


@pytest.mark.parametrize("state", list(MemoryState))
@pytest.mark.parametrize("event", list(MemoryEvent))
def test_every_state_and_event_pair_is_listed_or_illegal(
    state: MemoryState, event: MemoryEvent
) -> None:
    expected = LEGAL.get((state, event))
    if expected is None:
        with pytest.raises(IllegalStateTransitionError):
            MEMORY_STATE_MACHINE.apply(state, event)
    else:
        assert MEMORY_STATE_MACHINE.apply(state, event) is expected


def test_only_active_and_stale_memories_are_offered_to_agents() -> None:
    assert {state for state in MemoryState if state.is_offered} == {
        MemoryState.ACTIVE,
        MemoryState.STALE,
    }


def test_a_quote_is_anchored_at_the_asked_occurrence() -> None:
    text = "the petitioner, then the petitioner again"
    assert anchor_quote(text, "petitioner", 1, maximum_characters=100) == 4
    assert anchor_quote(text, "petitioner", 2, maximum_characters=100) == 25


@pytest.mark.parametrize(
    ("quote", "occurrence"), [("not in the text", 1), ("petitioner", 3), ("", 1), ("x" * 11, 1)]
)
def test_a_quote_that_is_not_there_or_too_long_is_refused(quote: str, occurrence: int) -> None:
    with pytest.raises(DmwError) as raised:
        anchor_quote("the petitioner and the petitioner", quote, occurrence, maximum_characters=10)
    assert raised.value.code is ErrorCode.INVALID_VALUE


def _memory(title: str, *, uses: int, last_used: datetime | None) -> Memory:
    created = datetime(2026, 10, 1, tzinfo=UTC)
    user = UserId.generate()
    return Memory(
        memory_id=MemoryId.generate(),
        project_id=ProjectId.generate(),
        scope=MemoryScope.PROJECT,
        owner_user_id=user,
        title=title,
        note=None,
        reason=None,
        sources=(
            MemorySource(
                entry=ThreadEntryRef(thread_id=ThreadId.generate(), entry_number=1), start=0, end=4
            ),
        ),
        origin=MemoryOrigin(kind=OriginKind.PERSON, user_id=user, turn_id=None),
        state=MemoryState.ACTIVE,
        confirmed_by=None,
        replaces=None,
        created_at=created,
        updated_at=created,
        last_used_at=last_used,
        use_count=uses,
        stale_since=None,
        retired_at=None,
    )


def test_the_index_puts_the_most_used_first_and_stops_at_its_budget() -> None:
    recent = datetime(2026, 10, 20, tzinfo=UTC)
    memories = [
        _memory("Rarely used", uses=1, last_used=recent),
        _memory("Used most", uses=9, last_used=recent - timedelta(days=5)),
        _memory("Used as often, more recently", uses=9, last_used=recent),
        _memory("Never used", uses=0, last_used=None),
    ]
    everything = memory_index_lines(
        memories, can_save=True, budget_tokens=1000, characters_per_token=4
    )
    assert everything[0] == READ_AND_SAVE_HEADING
    assert [line.rsplit(" · ", 2)[1] for line in everything[1:]] == [
        "Used as often, more recently",
        "Used most",
        "Rarely used",
        "Never used",
    ]
    line_length = len(everything[1]) + 1
    budget_characters = len(READ_AND_SAVE_HEADING) + 1 + line_length + 5
    cut = memory_index_lines(
        memories, can_save=True, budget_tokens=budget_characters, characters_per_token=1
    )
    assert cut == everything[:2]


def test_no_memory_that_fits_means_no_index() -> None:
    memory = _memory("A fictional memory", uses=1, last_used=None)
    assert (
        memory_index_lines([memory], can_save=True, budget_tokens=10, characters_per_token=1) == ()
    )
    assert memory_index_lines([], can_save=False, budget_tokens=1000, characters_per_token=4) == ()


def test_the_heading_names_saving_only_when_the_turn_is_offered_save_memory() -> None:
    assert index_heading(can_save=True) == READ_AND_SAVE_HEADING
    assert "save_memory" in READ_AND_SAVE_HEADING
    assert index_heading(can_save=False) == READ_ONLY_HEADING
    assert "save_memory" not in READ_ONLY_HEADING
    assert "read_memories" in READ_ONLY_HEADING
