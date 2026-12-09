"""`readable_run`: the one check before the API reads a single Run for someone, in a route, the
live socket or an agent tool. Module A says whether they may read its project; module C's
`RunVisibility` whether they read the Run there (See others' Runs, built provisionally,
awaiting acceptance)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.accounts import Action, ProjectResource
from dmw.threads import thread_not_found

if TYPE_CHECKING:
    from dmw.accounts import AccountsModule, Principal
    from dmw.kernel.ids import ThreadId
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
