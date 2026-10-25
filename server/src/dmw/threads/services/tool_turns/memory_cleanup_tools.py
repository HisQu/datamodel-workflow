"""Running the memory cleanup's built-in tools (memory.md MEM-6).

Each tool is one stateless operation of `MemoryCleanup` over the project of the Thread the
Workflow runs in, with the period the step passed. The result is a sentence in the step's
`report` output. Built provisionally, awaiting acceptance.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.public.process import BuiltinToolRef, ValueKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.threads.preparation.step_catalogue.memory_cleanup_catalogue import (
    CLEANUP_TOOLS,
    EXPIRE_MEMORY_PROPOSALS,
    FLAG_UNUSED_MEMORIES,
    PURGE_MEMORIES,
    REPORT_OUTPUT,
    RETIRE_STALE_MEMORIES,
)
from dmw.threads.protocol.tool_turns import ToolValue, tool_value_digest

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Mapping

    from pydantic import JsonValue

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.memories import MemoryCleanup
    from dmw.threads.ports import MemoryCleanupPermission

_REPORT_SENTENCES: Final[Mapping[BuiltinToolRef, str]] = {
    FLAG_UNUSED_MEMORIES.reference: "{count} unused memories flagged as stale.",
    RETIRE_STALE_MEMORIES.reference: "{count} stale memories retired.",
    EXPIRE_MEMORY_PROPOSALS.reference: "{count} unanswered memory proposals discarded.",
    PURGE_MEMORIES.reference: "{count} retired and discarded memories deleted.",
}


def is_cleanup_tool(reference: BuiltinToolRef) -> bool:
    return reference in CLEANUP_TOOLS


@final
class MemoryCleanupTools:
    __slots__ = ("_cleanup", "_permission")

    def __init__(self, cleanup: MemoryCleanup, permission: MemoryCleanupPermission | None) -> None:
        self._cleanup = cleanup
        self._permission = permission

    async def run(
        self,
        reference: BuiltinToolRef,
        project_id: ProjectId,
        parameters: Mapping[str, JsonValue],
        *,
        actor: UserId,
    ) -> dict[str, ToolValue]:
        """The `report` output of one cleanup step."""
        if self._permission is None or not await self._permission.may_run_cleanup(
            project_id, actor
        ):
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "Memory cleanup requires a project administrator (manage_members) "
                "in the Thread's project.",
                details={"action": "manage_members", "resource_kind": "project"},
            )
        tool = CLEANUP_TOOLS[reference]
        days = parameters.get(tool.parameter)
        if not isinstance(days, int) or isinstance(days, bool):
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "A memory cleanup tool needs its period in days.",
                details={"parameter": tool.parameter},
            )
        count = await self._operation(reference)(project_id, days)
        report = _REPORT_SENTENCES[reference].format(count=count)
        return {
            REPORT_OUTPUT: ToolValue(
                kind=ValueKind.TEXT, value=report, digest=tool_value_digest(report)
            )
        }

    def _operation(self, reference: BuiltinToolRef) -> Callable[[ProjectId, int], Awaitable[int]]:
        cleanup = self._cleanup
        operations: Mapping[BuiltinToolRef, Callable[[ProjectId, int], Awaitable[int]]] = {
            FLAG_UNUSED_MEMORIES.reference: lambda project, days: cleanup.flag_unused(
                project, stale_after_days=days
            ),
            RETIRE_STALE_MEMORIES.reference: lambda project, days: cleanup.retire_stale(
                project, grace_days=days
            ),
            EXPIRE_MEMORY_PROPOSALS.reference: lambda project, days: cleanup.expire_proposals(
                project, proposal_expiry_days=days
            ),
            PURGE_MEMORIES.reference: lambda project, days: cleanup.purge(
                project, retention_days=days
            ),
        }
        return operations[reference]
