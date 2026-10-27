"""Change sets: open, commit, merge, send back, resubmit, scrap and reopen (D-5).

Each transition is checked against the state machine before anything is written. Writes
go to Git first and then to the record, conditional on its revision: Git decides who won.
If the server stops between the two, the record lags behind Git; repeating the call sees
Git's state and completes the record, so nothing stays half done.

Who may do what is decided by module A before these calls; they receive the actor only.
Review decisions call the transitions here (reviews.md R-1).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import (
    CHANGE_SET_STATE_MACHINE,
    STATES_THAT_TAKE_COMMITS,
    ChangeSetEvent,
    ChangeSetHistoryEntry,
    ChangeSetMergeFacts,
    ChangeSetOrigin,
    ChangeSetRecord,
    ChangeSetState,
)
from dmw.content.services.context import in_worker_thread
from dmw.content.versioning.branch_operations import (
    close_change_set_branch_as_scrapped,
    commit_on_branch,
    confirm_change_set_head,
    find_completed_merge,
    merge_change_set_branch,
    reopen_change_set_branch,
    start_change_set_branch,
)
from dmw.content.versioning.ports import CommitDescription
from dmw.content.versioning.repository_layout import (
    ChangeSetArchiveOutcome,
    branch_reference,
    change_set_archive_reference,
    change_set_branch_reference,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.events import ChangeSetOutcomeRecorded
from dmw.kernel.ids import ChangeSetId

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.domain.corpus_imports import CorpusImportProvenance
    from dmw.content.services.context import ContentContext
    from dmw.content.versioning.ports import TreeChange, VersionStore
    from dmw.kernel.ids import CollectionId, UserId
    from dmw.kernel.refs import GitObjectId


@final
class ChangeSetService:
    __slots__ = ("_context",)

    def __init__(self, context: ContentContext) -> None:
        self._context = context

    async def open_change_set(  # noqa: PLR0913 - one change set, by keyword
        self,
        *,
        collection_id: CollectionId,
        title: str,
        actor: UserId,
        description: str = "",
        origin: ChangeSetOrigin | None = None,
        corpus_import: CorpusImportProvenance | None = None,
    ) -> ChangeSetRecord:
        """Start a change set on the collection's main branch, at its current head."""
        await self._context.collection(collection_id)
        change_set_id = ChangeSetId.generate()
        base_commit = await in_worker_thread(
            lambda: start_change_set_branch(
                self._context.open_store(collection_id),
                change_set_id=change_set_id,
                target_branch=self._context.main_branch,
            )
        )
        record = ChangeSetRecord(
            change_set_id=change_set_id,
            collection_id=collection_id,
            title=title,
            target_branch_name=self._context.main_branch_name,
            base_commit=base_commit,
            state=ChangeSetState.OPEN,
            revision=1,
            opened_by=actor,
            opened_at=self._context.now(),
            merge=None,
            history=(),
            description=description,
            origin=origin,
            corpus_import=corpus_import,
        )
        await self._context.records.change_sets.insert(record)
        return record

    async def change_set(self, change_set_id: ChangeSetId) -> ChangeSetRecord:
        await self._context.records.ensure_ready()
        record = await self._context.records.change_sets.find(change_set_id)
        if record is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No change set has this ID.",
                details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
            )
        return record

    async def change_set_head(self, change_set_id: ChangeSetId) -> GitObjectId | None:
        """The head of the change set's branch; `None` once it is merged or scrapped."""
        record = await self.change_set(change_set_id)
        return await in_worker_thread(
            lambda: self._context.open_store(record.collection_id).read_reference(
                change_set_branch_reference(change_set_id)
            )
        )

    async def commit_to_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        changes: Sequence[TreeChange],
        description: CommitDescription,
    ) -> GitObjectId:
        """Add a commit on `expected_head`; a moved, merged or scrapped branch conflicts."""
        record = await self.change_set(change_set_id)
        if record.state not in STATES_THAT_TAKE_COMMITS:
            raise DmwError(
                ErrorCode.CONTENT_VERSION_CONFLICT,
                f"A change set that is {record.state.value} takes no commits.",
                details={"change_set_id": str(change_set_id), "state": record.state.value},
            )
        return await in_worker_thread(
            lambda: commit_on_branch(
                self._context.open_store(record.collection_id),
                branch=change_set_branch_reference(change_set_id),
                expected_head=expected_head,
                changes=changes,
                description=description,
            )
        )

    async def merge_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        reviewed_head: GitObjectId,
        actor: UserId,
        reason: str,
    ) -> ChangeSetRecord:
        """Merge exactly `reviewed_head`, all items or none. Repeating a merge that Git has
        already done completes the record and returns it."""
        record = await self.change_set(change_set_id)
        if record.state is ChangeSetState.MERGED:
            return record
        CHANGE_SET_STATE_MACHINE.apply(record.state, ChangeSetEvent.MERGE)
        target_branch = branch_reference(record.target_branch_name)

        def merge_in_git() -> ChangeSetMergeFacts:
            store = self._context.open_store(record.collection_id)
            completed = find_completed_merge(
                store, change_set_id=change_set_id, target_branch=target_branch
            )
            if completed is None:
                completed = merge_change_set_branch(
                    store,
                    change_set_id=change_set_id,
                    target_branch=target_branch,
                    expected_change_set_head=reviewed_head,
                    description=CommitDescription(
                        message=f"Merge change set '{record.title}'", author=actor
                    ),
                )
            return ChangeSetMergeFacts(
                change_set_head=completed.change_set_head, merge_commit=completed.merge_commit
            )

        merge = await in_worker_thread(merge_in_git)
        return await self._record(record, ChangeSetEvent.MERGE, actor, reason, merge=merge)

    async def send_back_change_set(
        self, change_set_id: ChangeSetId, *, reviewed_head: GitObjectId, actor: UserId, reason: str
    ) -> ChangeSetRecord:
        """Return `reviewed_head` with feedback; the branch stays and takes commits. A commit
        on another head before the branch is confirmed at it conflicts; one after it follows
        the send-back."""
        record = await self.change_set(change_set_id)
        await in_worker_thread(
            lambda: confirm_change_set_head(
                self._context.open_store(record.collection_id),
                change_set_id=change_set_id,
                head=reviewed_head,
            )
        )
        return await self._record(record, ChangeSetEvent.SEND_BACK, actor, reason)

    async def resubmit_change_set(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> ChangeSetRecord:
        record = await self.change_set(change_set_id)
        return await self._record(record, ChangeSetEvent.RESUBMIT, actor, reason)

    async def scrap_change_set(
        self,
        change_set_id: ChangeSetId,
        *,
        actor: UserId,
        reason: str,
        reviewed_head: GitObjectId | None = None,
    ) -> ChangeSetRecord:
        """Close it as redundant or outdated; its commits stay under an archive ref. With
        `reviewed_head`, only that head: a commit on the branch since conflicts."""
        record = await self.change_set(change_set_id)
        CHANGE_SET_STATE_MACHINE.apply(record.state, ChangeSetEvent.SCRAP)

        def scrap_in_git() -> None:
            store = self._context.open_store(record.collection_id)
            if not _branch_closed_as_scrapped(store, change_set_id):
                close_change_set_branch_as_scrapped(
                    store, change_set_id=change_set_id, expected_head=reviewed_head
                )

        await in_worker_thread(scrap_in_git)
        return await self._record(record, ChangeSetEvent.SCRAP, actor, reason)

    async def reopen_change_set(
        self, change_set_id: ChangeSetId, *, actor: UserId, reason: str
    ) -> ChangeSetRecord:
        record = await self.change_set(change_set_id)
        CHANGE_SET_STATE_MACHINE.apply(record.state, ChangeSetEvent.REOPEN)

        def reopen_in_git() -> None:
            store = self._context.open_store(record.collection_id)
            if _branch_closed_as_scrapped(store, change_set_id):
                reopen_change_set_branch(store, change_set_id=change_set_id)

        await in_worker_thread(reopen_in_git)
        return await self._record(record, ChangeSetEvent.REOPEN, actor, reason)

    async def _record(
        self,
        record: ChangeSetRecord,
        event: ChangeSetEvent,
        actor: UserId,
        reason: str,
        *,
        merge: ChangeSetMergeFacts | None = None,
    ) -> ChangeSetRecord:
        entry = ChangeSetHistoryEntry(
            event=event, actor=actor, at=self._context.now(), reason=reason
        )
        updated = record.after(entry, merge=merge)
        await self._context.records.change_sets.replace(updated)
        events = self._context.events
        if event in _OUTCOMES and events is not None:
            collection = await self._context.collection(record.collection_id)
            await events.publish(
                ChangeSetOutcomeRecorded(
                    change_set_id=record.change_set_id, project_id=collection.project_id
                )
            )
        return updated


_OUTCOMES: Final = frozenset({ChangeSetEvent.SEND_BACK, ChangeSetEvent.SCRAP, ChangeSetEvent.MERGE})
"""The transitions that are a review's outcome (ADR-0026-D4)."""


def _branch_closed_as_scrapped(store: VersionStore, change_set_id: ChangeSetId) -> bool:
    """True if the branch is gone and its head is archived as scrapped."""
    branch_head = store.read_reference(change_set_branch_reference(change_set_id))
    archived_head = store.read_reference(
        change_set_archive_reference(change_set_id, ChangeSetArchiveOutcome.SCRAPPED)
    )
    return branch_head is None and archived_head is not None
