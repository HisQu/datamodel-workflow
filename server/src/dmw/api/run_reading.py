"""`readable_run`: the one check before the API reads a single Run for someone, in a route, the
live socket or an agent tool. Module A says whether they may read its project; module C's
`RunVisibility` whether they read the Run there (See others' Runs, PRV-141). `made_under` asks
both for the Workflows behind an item's versions."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts import Action, ProjectResource
from dmw.threads import thread_not_found

if TYPE_CHECKING:
    from collections.abc import Collection, Mapping

    from dmw.accounts import AccountsModule, Principal
    from dmw.kernel.ids import ProjectId, ThreadId
    from dmw.kernel.refs import ThreadEntryRef
    from dmw.threads import ThreadRecord, ThreadsModule


async def readable_run(
    accounts: AccountsModule, threads: ThreadsModule, principal: Principal, thread_id: ThreadId
) -> ThreadRecord:
    """The Run, if the person may read it; otherwise reported as not found."""
    record = await threads.reads.record(thread_id)
    if not await accounts.access.can(
        principal, Action.READ_PROJECT, ProjectResource(record.project_id)
    ) or not await threads.reads.visibility.sees(principal.user_id, record):
        raise thread_not_found(thread_id)
    return record


async def made_under(
    accounts: AccountsModule,
    threads: ThreadsModule,
    principal: Principal,
    project_id: ProjectId,
    origins: Collection[ThreadEntryRef],
) -> Mapping[ThreadEntryRef, str]:
    """The Workflow version each producing entry's Run followed there, where the person reads
    that Run; nothing for any other entry. `project_id` holds the items, which a project that
    pins them shows too: whoever may not read the holder is told no Workflow."""
    if not origins or not await accounts.access.can(
        principal, Action.READ_PROJECT, ProjectResource(project_id)
    ):
        return {}
    return await threads.reads.workflows_at(project_id, origins, principal.user_id)
