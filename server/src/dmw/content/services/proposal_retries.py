"""Reserve a proposal's retry key before creating its Git branch.

The unique record owns the ID and base even after a process stops. Git's compare-and-swap
then lets only one initial commit win. Callers retry with the same proposal payload.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.domain.change_sets import ChangeSetRecord, ChangeSetState
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.ports import ReferenceUpdate
from dmw.content.versioning.repository_layout import change_set_branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId

if TYPE_CHECKING:
    from dmw.content.domain.change_sets import ChangeSetOrigin
    from dmw.content.services.context import ContentContext
    from dmw.kernel.ids import CollectionId, UserId
    from dmw.kernel.refs import GitObjectId


async def reserve_proposal(  # noqa: PLR0913 - one proposal's persisted facts
    context: ContentContext,
    *,
    collection_id: CollectionId,
    base: GitObjectId,
    actor: UserId,
    client_key: str,
    title: str,
    description: str,
    origin: ChangeSetOrigin | None,
) -> ChangeSetRecord:
    record = ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=collection_id,
        title=title,
        description=description,
        origin=origin,
        client_key=client_key,
        proposal_ready=False,
        target_branch_name=context.main_branch_name,
        base_commit=base,
        state=ChangeSetState.OPEN,
        revision=1,
        opened_by=actor,
        opened_at=context.now(),
        merge=None,
        history=(),
    )
    try:
        await context.records.change_sets.insert(record)
    except DmwError as error:
        if error.code is not ErrorCode.RESOURCE_ALREADY_EXISTS:
            raise
        existing = await context.records.change_sets.find_by_client_key(
            collection_id, actor, client_key
        )
        if existing is None:
            raise
        record = existing
    await ensure_proposal_branch(context, record)
    return record


async def ensure_proposal_branch(context: ContentContext, record: ChangeSetRecord) -> None:
    if record.proposal_ready or record.state is not ChangeSetState.OPEN:
        return

    def create_branch() -> None:
        store = context.open_store(record.collection_id)
        branch = change_set_branch_reference(record.change_set_id)
        if store.read_reference(branch) is not None:
            return
        try:
            store.update_references(
                [ReferenceUpdate(name=branch, expected=None, new=record.base_commit)]
            )
        except DmwError as error:
            if (
                error.code is not ErrorCode.CONTENT_VERSION_CONFLICT
                or store.read_reference(branch) is None
            ):
                raise

    for attempt in range(10):
        try:
            await in_worker_thread(create_branch)
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT or attempt == 9:
                raise
            await asyncio.sleep(0.01)
        else:
            return


async def complete_proposal(context: ContentContext, record: ChangeSetRecord) -> None:
    for attempt in range(3):
        if record.proposal_ready:
            return
        try:
            await context.records.change_sets.replace(
                replace(record, proposal_ready=True, revision=record.revision + 1)
            )
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT or attempt == 2:
                raise
            current = await context.records.change_sets.find(record.change_set_id)
            if current is None:
                raise
            record = current
        else:
            return
