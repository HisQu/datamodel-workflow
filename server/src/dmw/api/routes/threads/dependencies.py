"""FastAPI dependencies of the Thread routes, and their permission checks (Q-42 option
(a), the proposal in threads.md, Provided interface).

Module C checks only its own rules (the host, live and saved); the project actions are
module A's, asked here first. No `from __future__ import annotations`: FastAPI reads these
annotations at runtime.
"""

from collections.abc import Collection
from dataclasses import dataclass
from typing import Annotated, Final

from fastapi import Depends, Request

from dmw.accounts import AccessAction, AccountsModule, Action, Principal, ProjectResource
from dmw.api.problem_responses import problem_response_documentation
from dmw.api.resources import application_resources
from dmw.api.routes.accounts.dependencies import (
    AUTHENTICATED_ROUTE_RESPONSES,
    Accounts,
    CurrentPrincipal,
)
from dmw.api.run_reading import readable_run
from dmw.api.threads_people import RUN_ERASURE_NEEDS, AccountsRunPermissions, run_actions
from dmw.kernel.action_decisions import AccessRemedy
from dmw.kernel.ids import ProjectId, ThreadId, UserId
from dmw.threads import (
    HostLacking,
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

    async def readable_projects(self, project_ids: Collection[ProjectId]) -> frozenset[ProjectId]:
        """Which of these projects the caller may read now, for a list of their own things
        across projects: the decision `require` refuses on, so a lost or deleted one is out."""
        access = self.accounts.access
        return frozenset(
            [
                project_id
                for project_id in set(project_ids)
                if await access.can(
                    self.principal, Action.READ_PROJECT, ProjectResource(project_id)
                )
            ]
        )

    async def thread(self, thread_id: ThreadId, action: Action) -> ThreadRecord:
        """The Thread, if the caller may take `action` in its project. A Thread the
        caller may not read (`readable_run`) is reported as not found."""
        record = await readable_run(self.accounts, self.threads, self.principal, thread_id)
        await self.require(action, record.project_id)
        return record

    async def viewer(self, overview: ThreadOverview) -> ThreadViewer:
        """What the caller may do in the Run now (W-22 slices 2 and 4), by its rules and the
        caller's COMMENT, PROPOSE_CHANGE and erasure (`RUN_ERASURE_NEEDS`) permissions; built
        for this caller only."""
        project = ProjectResource(overview.loaded.thread.project_id)
        outline = overview.loaded.outline
        running = run_actions(() if outline is None else outline.needs)
        commenting, proposing, *others = await self.accounts.access.served_decisions(
            self.principal,
            project,
            (Action.COMMENT, Action.PROPOSE_CHANGE, *RUN_ERASURE_NEEDS, *running),
        )
        erasing = others[: len(RUN_ERASURE_NEEDS)]
        refused_erasing = next((decision for decision in erasing if not decision.allowed), None)
        refused_running = next(
            (decision for decision in others[len(RUN_ERASURE_NEEDS) :] if not decision.allowed),
            None,
        )
        host = UserId.parse(overview.loaded.view.host)
        host_refused = (
            None
            if outline is None or not outline.needs or host == self.principal.user_id
            else await AccountsRunPermissions(self.accounts).refusal(
                overview.loaded.thread.project_id, host, outline.needs
            )
        )
        host_remedy = None if host_refused is None else host_refused.get("remedy")
        host_lacking = (
            None
            if host_refused is None
            else HostLacking(
                None if host_remedy is None else AccessRemedy.model_validate(host_remedy)
            )
        )
        return thread_viewer(
            overview.loaded.view,
            str(self.principal.user_id),
            overview.loaded.outline,
            permissions=ViewerPermissions(
                may_comment=commenting.allowed,
                may_propose=proposing.allowed,
                may_remove=refused_erasing is None,
                comment_remedy=commenting.remedy,
                propose_remedy=proposing.remedy,
                remove_remedy=None if refused_erasing is None else refused_erasing.remedy,
                may_run=refused_running is None,
                run_remedy=None if refused_running is None else refused_running.remedy,
                host_lacking=host_lacking,
            ),
            serves_participants=overview.serves_participants,
            needed_steps=overview.loaded.needed_steps,
            offers_a_save=overview.offers_a_save,
        )

    async def refused(
        self, project_id: ProjectId, actions: tuple[Action, ...]
    ) -> AccessAction | None:
        """Module A's refusal of the first of `actions` the caller may not take; None when they
        may take every one, or none is asked."""
        if not actions:
            return None
        decisions = await self.accounts.access.served_decisions(
            self.principal, ProjectResource(project_id), actions
        )
        return next((decision for decision in decisions if not decision.allowed), None)

    async def decision(self, project_id: ProjectId, actions: tuple[Action, ...]) -> AccessAction:
        """Module A's decision on taking every one of `actions`: the first refused, else the
        first allowed."""
        decisions = await self.accounts.access.served_decisions(
            self.principal, ProjectResource(project_id), actions
        )
        return next((decision for decision in decisions if not decision.allowed), decisions[0])

    async def require_erasing_runs(self, project_id: ProjectId) -> None:
        """The erasure route's guard (F158 part 3): module A's refusal of the first action of
        `RUN_ERASURE_NEEDS` the caller lacks; the Run's viewer offers Remove by the same."""
        for action in RUN_ERASURE_NEEDS:
            await self.require(action, project_id)

    async def administers(self, project_id: ProjectId) -> bool:
        return await self.accounts.access.can(
            self.principal, Action.MANAGE_MEMBERS, ProjectResource(project_id)
        )


async def thread_caller(
    principal: CurrentPrincipal, accounts: Accounts, threads: Threads
) -> ThreadCaller:
    return ThreadCaller(principal=principal, accounts=accounts, threads=threads)


Caller = Annotated[ThreadCaller, Depends(thread_caller)]
