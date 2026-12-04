"""The pure rules the memories service applies (memory.md MEM-1, MEM-2, MEM-5): a memory
is its owner's alone (J-01 (a), 29 Oct), so only its owner changes, confirms or deletes it;
and the problems the service raises."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.memories.domain.states import MemoryState

if TYPE_CHECKING:
    from dmw.kernel.ids import MemoryId, UserId
    from dmw.threads.memories.domain.memory import Memory


def check_text(text: str | None, field: str, maximum: int, *, required: bool) -> None:
    stripped = (text or "").strip()
    if (required and not stripped) or len(stripped) > maximum:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            f"The {field} has {'1' if required else '0'} to {maximum} characters.",
            details={"field": field},
        )


def may_change(memory: Memory, user: UserId) -> bool:
    """Whether `user` may edit, keep, retire, restore, confirm, discard and delete the
    memory: whoever may see it, its owner alone (J-01 (a), `Memory.visible_to`)."""
    return memory.visible_to(user)


def may_confirm(memory: Memory, user: UserId) -> bool:
    """Whether the memory is proposed and `user`, its owner, may confirm or discard it."""
    return memory.state is MemoryState.PROPOSED and may_change(memory, user)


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
