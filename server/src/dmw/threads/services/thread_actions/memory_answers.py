"""What the Thread's conversation asks of memories when a person answers a memory step of
"Keep a memory" or "Review memories" (ADR-0031 D5, built provisionally, awaiting
acceptance). The memories package answers it (`memories.services.step_answers`), the one
write path for memories; this layer only names the shapes, so it never imports memories.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, Literal, Protocol

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads.domain.entries import HumanStepRequestedPayload
    from dmw.threads.domain.turn_entries import ToolValueOutput
    from dmw.threads.services.turns.runner_parts import LoadedThread

KEEP_MEMORY_RESPONSE: Final = "keep_memory"
REVIEW_MEMORY_RESPONSE: Final = "review_memory"


@dataclass(frozen=True, slots=True)
class PassageAnswer:
    """One passage as MEM-1 takes it: the entry, the exact text, which occurrence."""

    entry: ThreadEntryRef
    quote: str
    occurrence: int


@dataclass(frozen=True, slots=True, kw_only=True)
class KeepMemoryAnswer:
    """What a person keeps in the keep step's view: MEM-1's memory, without its origin."""

    scope: Literal["project", "personal"]
    title: str
    note: str | None
    passages: tuple[PassageAnswer, ...]


@dataclass(frozen=True, slots=True)
class KeptMemory:
    result: ToolValueOutput
    """The step's `result`: the memory's ID."""
    ends_workflow: bool
    """It is active at once: no review step follows."""


class MemoryAnswering(Protocol):
    async def keep(
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        answer: KeepMemoryAnswer | None,
        actor: UserId,
    ) -> KeptMemory:
        """Keep the passages as a memory whose Thread is this one."""
        ...

    async def review(
        self,
        loaded: LoadedThread,
        request: HumanStepRequestedPayload,
        choice: str | None,
        actor: UserId,
    ) -> None:
        """Confirm or discard the memory the step's input names."""
        ...

    async def reviewers_among(
        self, project_id: ProjectId, request: HumanStepRequestedPayload, people: Collection[UserId]
    ) -> frozenset[UserId]:
        """Who among `people` may confirm or discard the memory a review step shows."""
        ...
