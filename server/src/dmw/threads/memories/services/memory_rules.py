"""The pure rules the memories service applies (memory.md MEM-1, MEM-2, MEM-5; ADR-0031
D5, built provisionally, awaiting acceptance): who may change and confirm a memory, from
module A's answers, and the problems the service raises."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.memories.domain.memory import MemoryScope
from dmw.threads.memories.domain.states import MemoryState

if TYPE_CHECKING:
    from dmw.kernel.ids import MemoryId, UserId
    from dmw.threads.memories.domain.memory import Memory
    from dmw.threads.ports import MemoryRights


def check_text(text: str | None, field: str, maximum: int, *, required: bool) -> None:
    stripped = (text or "").strip()
    if (required and not stripped) or len(stripped) > maximum:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The {field} has {'1' if required else '0'} to {maximum} characters.",
            details={"field": field},
        )


def may_change(memory: Memory, user: UserId, rights: MemoryRights) -> bool:
    """Whether `user` may edit, keep, retire, restore and delete the memory: its owner, or
    for a project memory whoever the project's edit rule names."""
    if memory.owner_user_id == user:
        return True
    return memory.scope is MemoryScope.PROJECT and rights.edit


def may_confirm(memory: Memory, user: UserId, rights: MemoryRights) -> bool:
    """Whether the memory is proposed and `user` may confirm or discard it."""
    return memory.state is MemoryState.PROPOSED and may_review(memory, user, rights)


def may_review(memory: Memory, user: UserId, rights: MemoryRights) -> bool:
    if memory.scope is MemoryScope.PERSONAL:
        return memory.owner_user_id == user
    return rights.approve


def denied(*, message: str, rule: str = "memory_owner_only") -> DmwError:
    return DmwError(
        ErrorCode.PERMISSION_DENIED, message, details={"resource_kind": "memory", "rule": rule}
    )


def not_found(memory_id: MemoryId) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No memory has this ID.",
        details={"resource_kind": "memory", "memory_id": str(memory_id)},
    )
