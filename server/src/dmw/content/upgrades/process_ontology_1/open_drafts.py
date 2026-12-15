"""Moving a project's open and sent-back change sets after its move to the DMW process
ontology 1.0.0: each draft on its own, once, whether right after the migration merges or on a
later start's recovery (V13, V21).

A draft that cannot be moved stays as it is and is logged once as a warning without a
traceback, naming the project, the change set, its head, the error code and any definition
problems for its curators; the remaining drafts still move. Whether a draft predates the
migration and whether this upgrade already moved it are read from the migration's merge commit,
the draft's `last_keyed_commit` and its branch's commit history — no extra stored field.
"""

from __future__ import annotations

import logging
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.services.change_sets.change_set_heads import displayed_head_of, touched_items
from dmw.content.services.context import in_worker_thread
from dmw.content.upgrades.process_ontology_1.preflight import UpgradeState
from dmw.content.versioning.branch_operations import HISTORY_SEARCH_LIMIT
from dmw.content.versioning.main_history import FirstParentHistory
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Sequence

    from pydantic import JsonValue

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.project.edit_operations import ReplaceItem
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.edit_planning import PinAdmission
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.upgrades.process_ontology_1.preflight_reads import PreflightReads
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_logger: Final = logging.getLogger(__name__)
_OPEN_STATES: Final = (ChangeSetState.OPEN, ChangeSetState.SENT_BACK)
_SHOWN_PROBLEMS: Final = 20

type AdmissionOf = Callable[[ProjectId], Awaitable[PinAdmission]]


def is_system_change(record: ChangeSetRecord, actor: UserId, client_key: str) -> bool:
    """Whether `record` is `actor`'s system change for `client_key`."""
    return record.opened_by == actor and (record.client_key or "").startswith(f"{client_key}:")


def touched_item_ids(
    context: ContentContext, record: ChangeSetRecord
) -> tuple[frozenset[ItemId], GitObjectId]:
    """The items `record` changes against `main`, and its displayed head; synchronous."""
    store = context.open_store(record.collection_id)
    head = displayed_head_of(store, record)
    main = store.read_reference(context.main_branch) or record.base_commit
    base = store.merge_base(main, head) or record.base_commit
    touched = frozenset(location.item_id for location in touched_items(store, base, head))
    return touched, head


@final
class OpenDrafts:
    """Moves a migrated project's open and sent-back change sets, one draft at a time."""

    __slots__ = (
        "_change_sets",
        "_client_key",
        "_context",
        "_project_change_sets",
        "_reads",
        "_title",
    )

    def __init__(  # noqa: PLR0913 - the services it composes, by keyword
        self,
        context: ContentContext,
        *,
        project_change_sets: ProjectChangeSetService,
        change_sets: ChangeSetService,
        reads: PreflightReads,
        client_key: str,
        title: str,
    ) -> None:
        self._context = context
        self._project_change_sets = project_change_sets
        self._change_sets = change_sets
        self._reads = reads
        self._client_key = client_key
        self._title = title

    async def recover(
        self, project_id: ProjectId, *, actor: UserId, admission_of: AdmissionOf
    ) -> int:
        """For a project whose migration already merged, move any open or sent-back drafts
        not moved before. Returns how many drafts got an upgrade commit."""
        drafts = await self._list_open(project_id)
        if not drafts:
            return 0
        merged = await self._project_change_sets.list_change_sets(
            project_id, state=ChangeSetState.MERGED, limit=self._context.maximum_listed_items
        )
        system_change = next(
            (record for record in merged if is_system_change(record, actor, self._client_key)),
            None,
        )
        if system_change is None:
            return 0
        return await self.move(
            project_id, system_change, actor=actor, admission_of=admission_of, drafts=drafts
        )

    async def move(
        self,
        project_id: ProjectId,
        system_change: ChangeSetRecord,
        *,
        actor: UserId,
        admission_of: AdmissionOf,
        drafts: Sequence[ChangeSetRecord] | None = None,
    ) -> int:
        """Move each unmoved pre-migration open or sent-back draft of `project_id` on its own.
        Returns how many drafts got an upgrade commit."""
        listed = list(drafts) if drafts is not None else await self._list_open(project_id)
        if not listed:
            return 0
        candidates: list[tuple[ChangeSetRecord, GitObjectId, frozenset[ItemId]]] = []
        for record in listed:
            head: GitObjectId | None = None
            try:
                head = await self._change_sets.change_set_head(record.change_set_id)
                if head is None:
                    continue
                touched = await in_worker_thread(
                    partial(self._unmoved_touched_items, record, head, system_change, actor)
                )
                if touched:
                    candidates.append((record, head, touched))
            except DmwError as error:
                _log_unmoved_draft(project_id, record.change_set_id, head, error)
        if not candidates:
            return 0
        found = await self._reads.preflight_at(
            CollectionVersionRef(system_change.collection_id, system_change.base_commit)
        )
        admission = await admission_of(project_id)
        moved_count = 0
        for record, head, touched in candidates:
            planned_edits: tuple[ReplaceItem, ...] = ()
            try:
                version = CollectionVersionRef(record.collection_id, head)
                moved = await self._reads.preflight_at(version, only=touched, moved=found.moves)
                # One that needs judgement stays as it is; `require_mergeable` holds it.
                if moved.state is UpgradeState.UPGRADABLE:
                    planned_edits = moved.edits
                    await self._project_change_sets.commit_item_edits(
                        record.change_set_id,
                        expected_head=head,
                        edits=moved.edits,
                        actor=actor,
                        client_key=f"{self._client_key}:{head}",
                        admit_pins=admission,
                        message=self._title,
                        # Moving a draft is no revision: a sent-back one stays sent back.
                        revision=False,
                    )
                    moved_count += 1
            except DmwError as error:
                _log_unmoved_draft(
                    project_id, record.change_set_id, head, error, edits=planned_edits
                )
        return moved_count

    async def _list_open(self, project_id: ProjectId) -> list[ChangeSetRecord]:
        """Open and sent-back change sets of `project_id`; pending proposals stay out."""
        drafts: list[ChangeSetRecord] = []
        for state in _OPEN_STATES:
            drafts.extend(
                await self._project_change_sets.list_change_sets(
                    project_id, state=state, limit=self._context.maximum_listed_items
                )
            )
        return drafts

    def _unmoved_touched_items(
        self,
        record: ChangeSetRecord,
        head: GitObjectId,
        system_change: ChangeSetRecord,
        actor: UserId,
    ) -> frozenset[ItemId]:
        """The items `record` changes against `main` if it predates `system_change` and has
        not already been moved by this upgrade; empty if nothing is to be done."""
        store = self._context.open_store(record.collection_id)
        if not _predates_migration(store, record, system_change):
            return frozenset()
        if self._already_moved(store, record, head, actor):
            return frozenset()
        main = store.read_reference(self._context.main_branch) or record.base_commit
        base = store.merge_base(main, head) or record.base_commit
        return frozenset(location.item_id for location in touched_items(store, base, head))

    def _already_moved(
        self, store: VersionStore, record: ChangeSetRecord, head: GitObjectId, actor: UserId
    ) -> bool:
        """Whether `actor` already committed this upgrade on `record`, read from the change
        set's `last_keyed_commit` or its branch history."""
        keyed = record.last_keyed_commit
        if (
            keyed is not None
            and keyed.author == actor
            and keyed.client_key.startswith(f"{self._client_key}:")
        ):
            return True
        if head == record.base_commit:
            return False
        for summary in FirstParentHistory(store, head, HISTORY_SEARCH_LIMIT).commits():
            if summary.commit == record.base_commit:
                return False
            if summary.author == actor and summary.message.strip() == self._title:
                return True
        return False


def _predates_migration(
    store: VersionStore, record: ChangeSetRecord, system_change: ChangeSetRecord
) -> bool:
    """Whether `record` was opened before `system_change` merged onto `main`."""
    merge = system_change.merge
    if merge is None:
        return True
    return store.merge_base(merge.merge_commit, record.base_commit) != merge.merge_commit


def _log_unmoved_draft(
    project_id: ProjectId,
    change_set_id: ChangeSetId,
    head: GitObjectId | None,
    error: DmwError,
    *,
    edits: Sequence[ReplaceItem] = (),
) -> None:
    problems = _problem_lines(error, edits)
    fields: dict[str, JsonValue] = {
        "project": str(project_id),
        "change_set": str(change_set_id),
        "head": "" if head is None else str(head),
        "error_code": error.code.identifier,
        "reason": error.message,
    }
    if problems:
        fields["problems"] = problems
    _logger.warning(
        "A change set could not be moved to the DMW process ontology 1.0.0 and was left as "
        "it is; a curator can update it from main or fix the named problems",
        extra=log_fields(**fields),
    )


def _problem_lines(error: DmwError, edits: Sequence[ReplaceItem]) -> str:
    raw = error.details.get("problems")
    if not isinstance(raw, list):
        return ""
    lines: list[str] = []
    for entry in raw:
        if not isinstance(entry, dict):
            continue
        path = entry.get("path")
        message = entry.get("message")
        if not isinstance(path, str) or not isinstance(message, str):
            continue
        item = _edited_item(path, edits)
        where = f"{path} (item {item})" if item is not None else path
        lines.append(f"{where}: {message}")
    more = len(lines) - _SHOWN_PROBLEMS
    return "; ".join(lines[:_SHOWN_PROBLEMS]) + (f"; and {more} more" if more > 0 else "")


def _edited_item(path: str, edits: Sequence[ReplaceItem]) -> ItemId | None:
    parts = path.split(".", 2)
    if len(parts) < 2 or parts[0] != "edits" or not parts[1].isdigit():
        return None
    index = int(parts[1])
    return edits[index].item_id if 0 <= index < len(edits) else None
