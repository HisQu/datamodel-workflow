"""FastAPI dependencies of the Thread routes, and their permission checks (Q-42 option
(a), the proposal in threads.md, Provided interface).

Module C checks only its own rules (the host, live and saved); the project actions are
module A's, asked here first. No `from __future__ import annotations`: FastAPI reads these
annotations at runtime.
"""

from dataclasses import dataclass
from typing import Annotated, Final

from fastapi import Depends, Request

from dmw.accounts import AccountsModule, Action, Principal, ProjectResource
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, ThreadId
from dmw.threads import (
    ThreadOverview,
    ThreadRecord,
    ThreadsModule,
    ThreadViewer,
    ViewerPermissions,
    thread_viewer,
)

THREAD_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **AUTHENTICATED_ROUTE_RESPONSES,
    404: problem_response_documentation("`resource_not_found`: Thread, entry, turn or offer."),
}
THREAD_WRITE_CONFLICTS: Final = (
    "`thread_log_conflict` (with `details.last_entry_number`), `idempotency_key_conflict`, "
    "`thread_not_live`, `thread_busy`, `invalid_fork_point`, `connector_offline` or "
    "`illegal_state_transition`"
)
"""The 409 codes of every Thread write, for a route that adds its own to them."""
RUN_ERASURE_NEEDS: Final = (Action.MANAGE_MEMBERS, Action.DELETE_PROJECT)
"""Who may erase Runs with everything they wrote (F158 part 3): who manages the project's people
and may delete the project."""
THREAD_WRITE_RESPONSES: Final[dict[int | str, dict[str, object]]] = {
    **THREAD_RESPONSES,
    409: problem_response_documentation(f"{THREAD_WRITE_CONFLICTS}."),
    413: problem_response_documentation("`content_limit_exceeded`."),
    422: problem_response_documentation(
        "`request_validation_failed`, `invalid_value`, `secret_detected`, "
        "`capability_mismatch`, `context_limit_exceeded` or `output_invalid`."
    ),
}


async def threads_module(request: Request) -> ThreadsModule:
    threads = application_resources(request).threads
    await threads.ensure_storage_ready()
    return threads


Threads = Annotated[ThreadsModule, Depends(threads_module)]


@dataclass(frozen=True, slots=True)
class ThreadCaller:
    """Who calls, and the modules they call."""

    principal: Principal
    accounts: AccountsModule
    threads: ThreadsModule

    async def require(self, action: Action, project_id: ProjectId) -> None:
        await self.accounts.access.require(self.principal, action, ProjectResource(project_id))

    async def thread(self, thread_id: ThreadId, action: Action) -> ThreadRecord:
        """The Thread, if the caller may take `action` in its project. A Thread the
        caller may not read is reported as not found."""
        record = await self.threads.reads.record(thread_id)
        resource = ProjectResource(record.project_id)
        if not await self.accounts.access.can(self.principal, Action.READ_PROJECT, resource):
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No Thread has this ID.",
                details={"resource_kind": "thread", "thread_id": str(thread_id)},
            )
        await self.accounts.access.require(self.principal, action, resource)
        return record

    async def viewer(self, overview: ThreadOverview) -> ThreadViewer:
        """What the caller may do in the Run now (W-22 slices 2 and 4), by its rules and the
        caller's COMMENT and PROPOSE_CHANGE permissions; built for this caller only."""
        project = ProjectResource(overview.loaded.thread.project_id)
        commenting, proposing = await self.accounts.access.served_decisions(
            self.principal, project, (Action.COMMENT, Action.PROPOSE_CHANGE)
        )
        return thread_viewer(
            overview.loaded.view,
            str(self.principal.user_id),
            overview.loaded.outline,
            permissions=ViewerPermissions(
                may_comment=commenting.allowed,
                may_propose=proposing.allowed,
                comment_remedy=commenting.remedy,
                propose_remedy=proposing.remedy,
            ),
            serves_participants=overview.serves_participants,
        )

    async def require_erasing_runs(self, project_id: ProjectId) -> None:
        """The erasure route's guard (F158 part 3): module A's refusal of the first action of
        `RUN_ERASURE_NEEDS` the caller lacks."""
        for action in RUN_ERASURE_NEEDS:
            await self.require(action, project_id)

    async def may_erase_runs(self, project_id: ProjectId) -> bool:
        """Whether `require_erasing_runs` admits the caller: what a Run's overview offers
        Remove by, so the offer and the route never disagree."""
        decisions = await self.accounts.access.served_decisions(
            self.principal, ProjectResource(project_id), RUN_ERASURE_NEEDS
        )
        return all(decision.allowed for decision in decisions)

    async def administers(self, project_id: ProjectId) -> bool:
        return await self.accounts.access.can(
            self.principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
        )


async def thread_caller(
    principal: CurrentPrincipal, accounts: Accounts, threads: Threads
) -> ThreadCaller:
    return ThreadCaller(principal=principal, accounts=accounts, threads=threads)


Caller = Annotated[ThreadCaller, Depends(thread_caller)]
