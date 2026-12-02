"""The memory index a turn is offered (memory.md MEM-3): one line per memory, most used and
most recently used first, cut at a token budget. Pure: the caller passes the memories."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

from dmw.threads.preparation.step_catalogue.catalogue import MEMORY_READS

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.threads.memories.domain.memory import Memory

_NEVER: Final = datetime.min.replace(tzinfo=UTC)

MEMORY_REPLY_TOOLS: Final = MEMORY_READS
"""Reading tools a new Thread's reply settings get, as the step catalogue names them. Saving
follows the host's current personal preference (D-4), independently of these frozen reading
tools."""

READ_ONLY_HEADING: Final = (
    "DMW memories you may read (read one with read_memories before you rely on it):"
)
READ_AND_SAVE_HEADING: Final = (
    "DMW memories you may read (read one with read_memories before you rely on it; save "
    "what your host needs again with save_memory, never in your own memory):"
)


def index_heading(*, can_save: bool) -> str:
    """The heading names only what the turn is offered: saving is a tool of its own."""
    return READ_AND_SAVE_HEADING if can_save else READ_ONLY_HEADING


def memory_index_lines(
    memories: Sequence[Memory], *, can_save: bool, budget_tokens: int, characters_per_token: int
) -> tuple[str, ...]:
    """`<id> · <title>` lines that fit the budget, the heading included; empty when no
    memory fits. `can_save`: the turn is offered `save_memory`."""
    heading = index_heading(can_save=can_save)
    ranked = sorted(
        memories,
        key=lambda memory: (memory.use_count, memory.last_used_at or _NEVER, memory.created_at),
        reverse=True,
    )
    budget = budget_tokens * characters_per_token - len(heading) - 1
    lines: list[str] = []
    for memory in ranked:
        line = f"- {memory.memory_id} · {memory.title}"
        if len(line) + 1 > budget:
            break
        budget -= len(line) + 1
        lines.append(line)
    return (heading, *lines) if lines else ()
