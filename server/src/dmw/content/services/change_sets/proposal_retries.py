"""Reserve a proposal's retry key before creating its Git branch, keep the head of each
keyed write, and close a just opened proposal that `main` made empty.

The unique record owns the ID and base even after a process stops. Git's compare-and-swap
then lets only one initial commit win. Callers retry with the same proposal payload. The
record keeps the last keyed write with the head it left, so a caller resuming its own
commits knows whether anyone else committed since.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, Final

from dmw.content.domain.change_sets import ChangeSetRecord, ChangeSetState, KeyedCommit
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import commit_on_branch, first_commit_after
from dmw.content.versioning.ports import ReferenceUpdate
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from dmw.content.domain.change_sets import ChangeSetOrigin
    from dmw.content.domain.corpus_imports import CorpusImportProvenance
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import CommitDescription, TreeChange
    from dmw.kernel.ids import CollectionId, UserId
    from dmw.kernel.refs import GitObjectId

_LOCKED_ATTEMPTS: Final = 10
_LOCKED_RETRY_SECONDS: Final = 0.01


async def keyed_proposal(
    context: ContentContext,
    collection_id: CollectionId,
    actor: UserId,
    client_key: str,
    *,
    key_shared: bool,
) -> ChangeSetRecord | None:
    """The change set proposed under `client_key` already: anyone's for a key module B shares
    (`key_shared`), else `actor`'s own, which stands for a shared key too: B proposed under
    its keys as the asker's own before it shared them (2 Dec)."""
    records = context.records.change_sets
    shared = await records.find_by_shared_key(collection_id, client_key) if key_shared else None
    return shared or await records.find_by_client_key(collection_id, actor, client_key)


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
    key_shared: bool = False,
) -> ChangeSetRecord:
    """The change set reserved under `client_key`: this one, or the one that holds the key
    already, the author's own or, for a key module B shares (`key_shared`), anyone's: the
    store's unique index decides which reservation was first."""
    record = ChangeSetRecord(
        change_set_id=ChangeSetId.generate(),
        collection_id=collection_id,
        title=title,
        description=description,
        origin=origin,
        client_key=client_key,
        key_shared=key_shared,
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
        existing = await keyed_proposal(
            context, collection_id, actor, client_key, key_shared=key_shared
        )
        if existing is None:
            raise
        record = existing
    await ensure_proposal_branch(context, record)
    return record


async def ensure_proposal_branch(context: ContentContext, record: ChangeSetRecord) -> None:
    """Make a pending proposal's branch at its base unless it exists or was closed: scrap
    and merge close it in Git, leaving an archive ref, before they write the record. The
    ref transaction that makes it holds both archive refs absent, so no close comes between."""
    current = await _open_for_commits(context, record)
    if current is None or current.proposal_ready:
        return

    def create_branch() -> None:
        store = context.open_store(record.collection_id)
        branch = change_set_branch_reference(record.change_set_id)
        archives = [
            change_set_archive_reference(record.change_set_id, outcome)
            for outcome in ChangeSetArchiveOutcome
        ]
        if store.read_reference(branch) is not None:
            return
        absent = [ReferenceUpdate(name=archive, expected=None, new=None) for archive in archives]
        try:
            store.update_references(
                [ReferenceUpdate(name=branch, expected=None, new=record.base_commit), *absent]
            )
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT or all(
                store.read_reference(name) is None for name in (branch, *archives)
            ):
                raise

    await _tried_while_locked(lambda: in_worker_thread(create_branch))


@dataclass(frozen=True, slots=True)
class FirstCommit:
    """What a proposal's first commit writes; a keyed proposal's change set takes no other
    commit before it is ready (`ChangeSetRecord.require_takes_commits`)."""

    changes: Sequence[TreeChange]
    description: CommitDescription


async def commit_initial(
    context: ContentContext, record: ChangeSetRecord, commit: FirstCommit | None
) -> GitObjectId | None:
    """The branch's head once the proposal's first commit is made: `commit` on the branch
    at its base (`None`: nothing to commit), unless an earlier call made it before a stop,
    or a concurrent one makes it first (it holds the branch's lock meanwhile, so this tries
    again). `None` if the branch is closed."""
    store = context.open_store(record.collection_id)
    branch = change_set_branch_reference(record.change_set_id)

    async def commit_or_find() -> GitObjectId | None:
        admitted = commit is not None and await _open_for_commits(context, record) is not None
        first = commit if admitted else None

        def write() -> GitObjectId | None:
            head = store.read_reference(branch)
            if head != record.base_commit or first is None:
                return head
            return commit_on_branch(
                store,
                branch=branch,
                expected_head=record.base_commit,
                changes=first.changes,
                description=first.description,
            )

        return await in_worker_thread(write)

    return await _tried_while_locked(commit_or_find)


async def _open_for_commits(
    context: ContentContext, record: ChangeSetRecord
) -> ChangeSetRecord | None:
    """The change set read again now, if it is still open for commits: only then may its
    branch be made or its first commit written; a caller's record may predate a close."""
    current = await context.records.change_sets.find(record.change_set_id)
    return current if current is not None and current.open_for_commits else None


async def _tried_while_locked[ResultT](work: Callable[[], Awaitable[ResultT]]) -> ResultT:
    """`work`, tried again while another writer holds or just moved a ref it moves; the
    conflict stands after about 100 ms, git's own wait for a ref lock
    (`core.filesRefLockTimeout`)."""
    for _attempt in range(_LOCKED_ATTEMPTS - 1):
        try:
            return await work()
        except DmwError as error:
            if error.code is not ErrorCode.CONTENT_VERSION_CONFLICT:
                raise
        await asyncio.sleep(_LOCKED_RETRY_SECONDS)
    return await work()


async def complete_proposal(
    context: ContentContext, record: ChangeSetRecord, *, head: GitObjectId
) -> GitObjectId:
    """Mark the proposal ready, unless it is, and answer the head its own write left: the
    first commit after the base on `head`'s line, whichever call made it, never a head
    someone committed since; the base if none changed anything."""
    own_head = await in_worker_thread(
        lambda: first_commit_after(
            context.open_store(record.collection_id), base=record.base_commit, head=head
        )
    )
    keyed = (
        None
        if record.client_key is None
        else KeyedCommit(record.client_key, own_head, author=record.opened_by)
    )
    await _rewrite(
        context,
        record,
        lambda current: (
            None
            if current.proposal_ready
            else replace(current, proposal_ready=True, last_keyed_commit=keyed)
        ),
    )
    return own_head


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
    context: ContentContext,
    record: ChangeSetRecord,
    client_key: str | None,
    head: GitObjectId,
    author: UserId,
) -> None:
    """Keep `author`'s write of `client_key` as the change set's last keyed one, with the
    `head` it left. A write without a key leaves the record as it is, and so does one on a
    proposal not ready yet: only an edit that changed nothing gets there, and the proposal's
    own write is the first it keys (`complete_proposal`)."""
    if client_key is None:
        return
    commit = KeyedCommit(client_key, head, author=author)
    await _rewrite(
        context,
        record,
        lambda current: (
            replace(current, last_keyed_commit=commit) if current.proposal_ready else None
        ),
    )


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
