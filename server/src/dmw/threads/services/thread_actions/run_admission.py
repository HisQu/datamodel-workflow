"""Who may set a Run going and keep it going (F17; Johannes, 17 Nov 09:07, IM-DATA-MODEL: "only
people who may release may start and answer a release Run; nobody finds out at its end").

A Run's Workflow needs what any of its built-in steps runs under (`WorkflowOutline.needs`, the
union over the flattened process schema, fixed when the Run starts; built provisionally, awaiting
acceptance). This is the one admission for it: every start, fork and switch, every answer to a
person step, and every way a person becomes a Run's host (asking for the role, accepting an
offer of it, the host approving a request) asks it before any work, and module A decides
(`RunPermissions`); a host who may not answer is never made. A fork is admitted by the one
fork rule (`fork_refusal`): the right to open it, then what its own plan's Workflow needs. An
automatic start runs as the person it stands for, so it is refused here the same way, and its
automation records the refusal where it already reports. The built-in step still checks afresh
when it runs (`require_tool_permission`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.threads.domain.fork_admission import PermissionSource, fork_refusal

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from pydantic import JsonValue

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
        """Before a Run of `outline`'s Workflow starts or is switched to: the person it runs for
        holds what the Workflow needs."""
        await self._require(project_id, actor, () if outline is None else outline.needs)

    async def require_fork(
        self, project_id: ProjectId, outline: WorkflowOutline | None, actor: UserId
    ) -> None:
        """Before a fork of `outline`'s Workflow is made, by the one fork rule (`fork_refusal`):
        refused with module A's details and whose need it is (`permission_source`)."""
        proposing = (
            None
            if self._permissions is None
            else await self._permissions.proposal_refusal(project_id, actor)
        )
        running = await self._refusal(project_id, actor, () if outline is None else outline.needs)
        refused = fork_refusal(proposing, running)
        if refused is not None:
            raise DmwError(
                ErrorCode.PERMISSION_DENIED,
                _FORK_REFUSED[refused.source],
                details={**refused.refusal, "permission_source": refused.source.value},
            )

    async def require_taking_part(self, loaded: LoadedThread, actor: UserId) -> None:
        """Before a person answers one of the Run's steps, or asks for its host role, beside
        those actions' own rules."""
        await self._require(loaded.thread.project_id, actor, _needs(loaded))

    async def host_refusal(
        self, loaded: LoadedThread, taker: UserId
    ) -> Mapping[str, JsonValue] | None:
        """Module A's refusal of `taker` as the Run's host, which `require_host` raises: served
        to the host beside a request for their role, before they hand it over."""
        return await self._refusal(loaded.thread.project_id, taker, _needs(loaded))

    async def require_host(self, loaded: LoadedThread, taker: UserId) -> None:
        """Before the host role passes to `taker`, whoever decides it."""
        await self._require(
            loaded.thread.project_id,
            taker,
            _needs(loaded),
            "The person who would host this Run may not do a step its Workflow has here.",
        )

    async def _require(
        self,
        project_id: ProjectId,
        actor: UserId,
        needs: Collection[RunPermission],
        message: str = "This Run's Workflow has a step you may not do in this project.",
    ) -> None:
        refusal = await self._refusal(project_id, actor, needs)
        if refusal is not None:
            raise DmwError(ErrorCode.PERMISSION_DENIED, message, details=dict(refusal))

    async def _refusal(
        self, project_id: ProjectId, actor: UserId, needs: Collection[RunPermission]
    ) -> Mapping[str, JsonValue] | None:
        if not needs:
            return None
        if self._permissions is None:
            return {"action": min(needs).value}
        return await self._permissions.refusal(project_id, actor, needs)


_FORK_REFUSED: Final = {
    PermissionSource.ACTION: "You may not propose changes in this project, which a fork needs.",
    PermissionSource.PROCESS_SCHEMA: "This fork's Workflow has a step you may not do here.",
}


def _needs(loaded: LoadedThread) -> Collection[RunPermission]:
    outline = loaded.outline
    return () if outline is None else outline.needs
