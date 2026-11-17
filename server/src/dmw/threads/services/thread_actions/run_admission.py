"""Who may set a Run going and keep it going (F17; Johannes, 17 Nov 09:07, IM-DATA-MODEL: "only
people who may release may start and answer a release Run; nobody finds out at its end").

A Run's Workflow needs what any of its built-in steps runs under (`WorkflowOutline.needs`, the
union over the flattened process schema, fixed when the Run starts; built provisionally, awaiting
acceptance). This is the one admission for it: every start, fork and switch, and every answer to
a person step, asks it before any work, and module A decides (`RunPermissions`). An automatic
start runs as the person it stands for, so it is refused here the same way, and its automation
records the refusal where it already reports. The built-in step still checks afresh when it runs
(`require_tool_permission`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, final

from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from collections.abc import Collection

    from dmw.kernel.ids import ProjectId, UserId
    from dmw.threads.domain.path_types import WorkflowOutline
    from dmw.threads.ports import RunPermission, RunPermissions
    from dmw.threads.services.turns.runner_parts import LoadedThread


@final
class RunAdmission:
    __slots__ = ("_permissions",)

    def __init__(self, permissions: RunPermissions | None) -> None:
        self._permissions = permissions

    async def require_start(
        self, project_id: ProjectId, outline: WorkflowOutline | None, actor: UserId
    ) -> None:
        """Before a Run of `outline`'s Workflow starts, is forked or is switched to: the person it
        runs for holds what the Workflow needs."""
        await self._require(project_id, actor, () if outline is None else outline.needs)

    async def require_answer(self, loaded: LoadedThread, actor: UserId) -> None:
        """Before a person answers one of the Run's steps, beside the answer's own rules."""
        outline = loaded.outline
        await self._require(
            loaded.thread.project_id, actor, () if outline is None else outline.needs
        )

    async def _require(
        self, project_id: ProjectId, actor: UserId, needs: Collection[RunPermission]
    ) -> None:
        if not needs:
            return
        refusal = (
            {"action": min(needs).value}
            if self._permissions is None
            else await self._permissions.refusal(project_id, actor, needs)
        )
        if refusal is not None:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                "This Run's Workflow has a step you may not do in this project.",
                details=dict(refusal),
            )
