"""Reserve a proposal's retry key before creating its Git branch, keep the head of each
keyed write, and close a just opened proposal that `main` made empty.

The unique record owns the ID and base even after a process stops. Git's compare-and-swap
then lets only one initial commit win. Callers retry with the same proposal payload. The
record keeps the last keyed write with the head it left, so a caller resuming its own
commits knows whether anyone else committed since.
"""

from __future__ import annotations

import asyncio
from dataclasses import replace
from typing import TYPE_CHECKING

from dmw.content.domain.change_sets import ChangeSetRecord, ChangeSetState, KeyedCommit
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import first_commit_after
from dmw.content.versioning.ports import ReferenceUpdate
from dmw.content.versioning.repository_layout import change_set_branch_reference
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.domain.change_sets import ChangeSetOrigin
    from dmw.content.domain.corpus_imports import CorpusImportProvenance
    from dmw.content.services.change_sets.change_sets import ChangeSetService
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
    corpus_import: CorpusImportProvenance | None = None,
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
        corpus_import=corpus_import,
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


async def commit_initial(
    context: ContentContext, record: ChangeSetRecord, commit: Callable[[], GitObjectId] | None
) -> None:
    """Make the proposal's first commit with `commit` while its branch is at its base,
    unless an earlier call made it before a stop, or a concurrent one makes it first (it
    holds the branch's lock meanwhile, so this tries again); then mark the proposal ready."""
    store = context.open_store(record.collection_id)
    branch = change_set_branch_reference(record.change_set_id)

    def commit_or_find() -> GitObjectId | None:
        head = store.read_reference(branch)
        return commit() if head == record.base_commit and commit is not None else head

    for attempt in range(10):
        try:
            head = await in_worker_thread(commit_or_find)
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT or attempt == 9:
                raise
            await asyncio.sleep(0.01)
        else:
            if head is not None:
                await complete_proposal(context, record, own_head=None, head=head)
            return


async def complete_proposal(
    context: ContentContext,
    record: ChangeSetRecord,
    *,
    own_head: GitObjectId | None,
    head: GitObjectId,
) -> None:
    """Mark the proposal ready. Its key's first keyed write is `own_head`, the commit the
    caller made; if an earlier or a concurrent call made it, the first commit after the
    base on `head`'s line, never a head someone committed since."""
    if own_head is None:
        own_head = await in_worker_thread(
            lambda: first_commit_after(
                context.open_store(record.collection_id), base=record.base_commit, head=head
            )
        )
    keyed = None if record.client_key is None else KeyedCommit(record.client_key, own_head)
    await _rewrite(
        context,
        record,
        lambda current: (
            None
            if current.proposal_ready
            else replace(current, proposal_ready=True, last_keyed_commit=keyed)
        ),
    )


async def scrap_unchanged(
    change_sets: ChangeSetService, record: ChangeSetRecord, actor: UserId
) -> bool:
    """Scrap a change set just opened whose edits `main` took meanwhile, so none stays open
    with nothing; only on its base, so a commit someone made to it since stays. False then."""
    try:
        await change_sets.scrap_change_set(
            record.change_set_id,
            actor=actor,
            reason="Nothing to change.",
            reviewed_head=record.base_commit,
        )
    except DmwError as error:
        if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT:
            raise
        return False
    return True


async def record_keyed_commit(
    context: ContentContext, record: ChangeSetRecord, client_key: str | None, head: GitObjectId
) -> None:
    """Keep the write of `client_key` as the change set's last keyed one, with the `head`
    it left. A write without a key leaves the record as it is."""
    if client_key is None:
        return
    commit = KeyedCommit(client_key, head)
    await _rewrite(context, record, lambda current: replace(current, last_keyed_commit=commit))


async def _rewrite(
    context: ContentContext,
    record: ChangeSetRecord,
    change: Callable[[ChangeSetRecord], ChangeSetRecord | None],
) -> None:
    """Store `change` of the record (`None`: nothing to store). If another write came
    first, apply it to the record as it is now."""
    for attempt in range(3):
        changed = change(record)
        if changed is None:
            return
        try:
            await context.records.change_sets.replace(
                replace(changed, revision=record.revision + 1)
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
