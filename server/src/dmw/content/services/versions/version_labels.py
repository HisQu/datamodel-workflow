"""Version labels: the index, what a change set proposes, and lists that know their changes
(ADR-0033 D1 to D5; built provisionally, awaiting acceptance).

Labels are derived: the index of a collection is folded from its main branch's first-parent
history (`label_history.py`). A merge commit names its change set (`DMW-Change-Set`), whose
merge decision holds what the person merging confirmed (`ReleaseNote`); without one, DMW's
proposal stands. Nothing is written into Git, so every label can be rebuilt.

Project content labels the content as a whole and each item; a corpus labels itself.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.project.item_kinds import item_location_of_path
from dmw.content.reviews.model import ReviewDecisionKind
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import bindings_at
from dmw.content.services.process.project_starts import recorded_start
from dmw.content.versioning.blob_reads import required_blob
from dmw.content.versioning.branch_operations import CHANGE_SET_TRAILER
from dmw.content.versioning.ports import FileChangeKind
from dmw.content.versioning.repository_layout import change_set_branch_reference
from dmw.content.versions.item_changes import BumpProposal, proposal_of, version_bump
from dmw.content.versions.label_history import (
    Confirmation,
    HistoryStep,
    ItemStep,
    LabelIndex,
    whole_proposal,
)
from dmw.content.versions.reasons import ChangeReason
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ChangeSetId, ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Callable

    from dmw.content.project.item_files import ItemFileCodec
    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.reviews.model import ReleaseNote
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.versioning.ports import CommitSummary, VersionStore
    from dmw.content.versions.label_history import VersionLabel
    from dmw.content.versions.semantic_versions import SemanticVersion
    from dmw.kernel.ids import CollectionId
    from dmw.kernel.refs import GitObjectId

_FIRST_HISTORY_PAGE: Final = 64
_LABELLED_KINDS: Final = frozenset({CollectionKind.PROJECT_CONTENT, CollectionKind.CORPUS})


@dataclass(frozen=True, slots=True)
class SubjectPlan:
    """One subject a change set changes: its current label and DMW's proposal."""

    item_id: ItemId | None
    """None: the project content as a whole."""
    kind: ProjectItemKind | None
    current: SemanticVersion | None
    """None for a new item: it starts at 1.0.0."""
    proposal: BumpProposal | None
    """None for a new or removed item: neither is bumped."""
    removed: bool

    @property
    def proposed(self) -> SemanticVersion | None:
        if self.current is None or self.proposal is None:
            return None
        return self.current.after(self.proposal.bump)


@dataclass(frozen=True, slots=True)
class VersionPlan:
    """ "Draft based on 1.2.0 · proposes 1.3.0 · why", per subject (D3)."""

    change_set_id: ChangeSetId
    head: GitObjectId
    whole: SubjectPlan
    items: tuple[SubjectPlan, ...]


@dataclass(frozen=True, slots=True)
class _RawStep:
    """One main-branch commit as read from Git, before its merge decision is looked up."""

    summary: CommitSummary
    items: tuple[ItemStep, ...]
    whole: BumpProposal | None
    change_set_id: ChangeSetId | None


@final
class VersionLabelService:
    __slots__ = ("_context", "_process_items")

    def __init__(self, context: ContentContext, process_items: ProcessItemService) -> None:
        self._context = context
        self._process_items = process_items

    async def index(self, collection_id: CollectionId) -> LabelIndex:
        """The collection's labels up to its main head, caught up first."""
        record = await self._context.collection(collection_id)
        if record.kind not in _LABELLED_KINDS:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Only project content and corpora carry version labels.",
                details={"collection_id": str(collection_id), "kind": record.kind.value},
            )
        async with self._context.version_labels.held(collection_id) as index:
            context = self._context

            def read_new_steps() -> tuple[GitObjectId | None, list[_RawStep]]:
                store = context.open_store(collection_id)
                head = store.read_reference(context.main_branch)
                start = recorded_start(store)
                # An index folded before the project started is folded again from its start.
                known = index.head if index.start == start else None
                return start, _new_steps(
                    store, head, known, start=start, kind=record.kind, codec=context.item_files
                )

            start, raw_steps = await in_worker_thread(read_new_steps)
            if start != index.start:
                index.restart(start)
            for raw in raw_steps:
                index.apply(await self._step(raw))
            return index

    async def label_of(self, reference: VersionRef | CollectionVersionRef) -> VersionLabel | None:
        """The label of an exact version, in the index of the collection that holds it (a
        library's items are labelled in the library). None for a version without one."""
        if isinstance(reference, CollectionVersionRef):
            index = await self.index(reference.collection_id)
            return index.by_commit.get(reference.commit)
        await self._context.records.ensure_ready()
        collection_id = await self._context.records.item_locations.collection_of(reference.item_id)
        if collection_id is None:
            return None
        index = await self.index(collection_id)
        return index.by_blob.get((reference.item_id, reference.version))

    async def history(
        self, collection_id: CollectionId, item_id: ItemId | None, *, limit: int
    ) -> tuple[VersionLabel, ...]:
        """A subject's labels, newest first."""
        page_size = self._context.checked_page_size(limit)
        index = await self.index(collection_id)
        labels = index.whole if item_id is None else index.items.get(item_id, [])
        return tuple(reversed(labels[-page_size:]))

    async def plan(self, change_set_id: ChangeSetId) -> VersionPlan:
        """What an open change set proposes for each subject it changes (D3)."""
        record = await self._context.records.change_sets.find(change_set_id)
        if record is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "No change set has this ID.",
                details={"resource_kind": "change_set", "change_set_id": str(change_set_id)},
            )
        index = await self.index(record.collection_id)
        context = self._context

        def read_items() -> tuple[GitObjectId, tuple[ItemStep, ...]]:
            store = context.open_store(record.collection_id)
            head = store.read_reference(change_set_branch_reference(change_set_id))
            if head is None or index.head is None:
                raise DmwError(
                    ErrorCode.CONTENT_VERSION_CONFLICT,
                    f"A change set that is {record.state.value} proposes no versions.",
                    details={"change_set_id": str(change_set_id), "state": record.state.value},
                )
            base = store.merge_base(index.head, head)
            return head, _item_steps(store, base, head, context.item_files)

        head, items = await in_worker_thread(read_items)
        whole = index.current(None)
        return VersionPlan(
            change_set_id=change_set_id,
            head=head,
            whole=SubjectPlan(
                item_id=None,
                kind=None,
                current=whole.version if whole is not None else None,
                proposal=whole_proposal(items),
                removed=False,
            ),
            items=tuple(
                SubjectPlan(
                    item_id=item.item_id,
                    kind=item.kind,
                    current=current.version if (current := index.current(item.item_id)) else None,
                    proposal=item.proposal,
                    removed=item.blob is None,
                )
                for item in items
            ),
        )

    async def require_confirmable(
        self, change_set_id: ChangeSetId, reviewed_head: GitObjectId, release: ReleaseNote | None
    ) -> None:
        """Refuse confirmed bumps for anything the reviewed head doesn't modify: a new item
        starts at 1.0.0, a removed one gets no label. `INVALID_VALUE` naming them."""
        if release is None or not release.item_bumps:
            return
        plan = await self.plan(change_set_id)
        if plan.head != reviewed_head:
            return  # The merge refuses the stale head itself.
        bumped = {item.item_id for item in plan.items if item.proposal is not None}
        unknown = sorted(str(item_id) for item_id in release.item_bumps if item_id not in bumped)
        if unknown:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "Only items the change set modifies take a version bump.",
                details={"field": "item_bumps", "items": list(unknown)},
            )

    async def content_versions(
        self, version: CollectionVersionRef, workflow: VersionRef, *, limit: int
    ) -> tuple[VersionLabel, ...]:
        """The project content's labels whose change touched something the Workflow reads:
        the items its pinned closure names, the items behind the roles, and the bindings
        (D5). Newest first; the first label always counts."""
        page_size = self._context.checked_page_size(limit)
        index = await self.index(version.collection_id)
        reads = await self._reads(version, workflow)
        changed = _changed_items(index)
        return _newest_where(
            index, page_size, lambda label: bool(changed.get(label.commit, frozenset()) & reads)
        )

    async def data_model_changes(
        self, collection_id: CollectionId, *, limit: int
    ) -> tuple[VersionLabel, ...]:
        """The project content's labels whose change added, changed or removed one of its
        ontology modules or shapes: where its own data model changed, the content versions a
        release is checked against (K-12). Newest first; the first label always counts."""
        page_size = self._context.checked_page_size(limit)
        index = await self.index(collection_id)
        return _newest_where(
            index, page_size, lambda label: label.commit in index.data_model_commits
        )

    async def _reads(self, version: CollectionVersionRef, workflow: VersionRef) -> frozenset[str]:
        """What a run of the Workflow at `version` reads (the process service owns that), the
        items behind the project's roles, and the bindings themselves."""
        reads = {str(item_id) for item_id in await self._process_items.run_reads(workflow, version)}
        context = self._context
        found = await in_worker_thread(lambda: bindings_at(context, version))
        if found is not None:
            reads.update(str(item_id) for item_id in found.bindings.roles.values())
            reads.add(str(found.reference.item_id))
        return frozenset(reads)

    async def _step(self, raw: _RawStep) -> HistoryStep:
        change_line = _first_line(raw.summary.message)
        confirmation = None
        if raw.change_set_id is not None:
            record = await self._context.records.change_sets.find(raw.change_set_id)
            if record is not None:
                change_line = record.title
            confirmation = await self._confirmation(raw)
        return HistoryStep(
            commit=raw.summary.commit,
            committed_at=raw.summary.committed_at,
            change_line=change_line,
            items=raw.items,
            whole=raw.whole,
            confirmation=confirmation,
        )

    async def _confirmation(self, raw: _RawStep) -> Confirmation | None:
        assert raw.change_set_id is not None  # noqa: S101 - checked by the caller
        merged_head = raw.summary.parents[1] if len(raw.summary.parents) > 1 else None
        decisions = await self._context.records.review_decisions.list_for(raw.change_set_id)
        merge = next(
            (
                decision
                for decision in reversed(decisions)
                if decision.kind is ReviewDecisionKind.MERGE
                and (merged_head is None or decision.reviewed_head == merged_head)
            ),
            None,
        )
        if merge is None or merge.release is None:
            return None
        return Confirmation(
            change_line=merge.release.note,
            whole=merge.release.version_bump,
            items=merge.release.item_bumps,
        )


def _new_steps(  # noqa: PLR0913 - the history's bounds, then how to read it
    store: VersionStore,
    head: GitObjectId | None,
    known: GitObjectId | None,
    *,
    start: GitObjectId | None,
    kind: CollectionKind,
    codec: ItemFileCodec,
) -> list[_RawStep]:
    """The main-branch commits after `known`, oldest first, read from Git: none before the
    project's `start`, which is read as a first commit, all its items added."""
    if head is None or head == known:
        return []
    page = _FIRST_HISTORY_PAGE
    while True:
        summaries = store.first_parent_history(head, page)
        commits = [summary.commit for summary in summaries]
        if known in commits:
            summaries = summaries[: commits.index(known)]
            break
        if start in commits:
            summaries = summaries[: commits.index(start) + 1]
            break
        if len(summaries) < page:
            break
        page *= 4
    steps: list[_RawStep] = []
    for summary in reversed(summaries):
        parent = summary.parents[0] if summary.parents and summary.commit != start else None
        if kind is CollectionKind.PROJECT_CONTENT:
            items = _item_steps(store, parent, summary.commit, codec)
            whole = whole_proposal(items)
        else:
            items = ()
            whole = _corpus_proposal(store, parent, summary.commit)
        steps.append(
            _RawStep(summary=summary, items=items, whole=whole, change_set_id=_merged(summary))
        )
    return steps


def _item_steps(
    store: VersionStore, base: GitObjectId | None, head: GitObjectId, codec: ItemFileCodec
) -> tuple[ItemStep, ...]:
    steps: list[ItemStep] = []
    for change in store.changed_files(base, head):
        location = item_location_of_path(change.path)
        if location is None:
            continue
        proposal = None
        if change.kind is FileChangeKind.MODIFIED and change.old_blob and change.new_blob:
            proposal = _proposal(store, location.kind, change.old_blob, change.new_blob, codec)
        steps.append(
            ItemStep(
                kind=location.kind,
                item_id=location.item_id,
                blob=change.new_blob,
                proposal=proposal,
            )
        )
    return tuple(sorted(steps, key=lambda step: str(step.item_id)))


def _proposal(
    store: VersionStore,
    kind: ProjectItemKind,
    old: GitObjectId,
    new: GitObjectId,
    codec: ItemFileCodec,
) -> BumpProposal:
    try:
        return version_bump(
            kind, required_blob(store, old), required_blob(store, new), rdf=codec.rdf
        )
    except DmwError:
        # Stored content that no longer parses still counts as changed.
        return proposal_of(frozenset({ChangeReason.CONTENT_CHANGED}))


def _corpus_proposal(
    store: VersionStore, parent: GitObjectId | None, commit: GitObjectId
) -> BumpProposal | None:
    reasons: set[ChangeReason] = set()
    for change in store.changed_files(parent, commit):
        reasons.add(
            ChangeReason.DOCUMENTS_ADDED
            if change.kind is FileChangeKind.ADDED
            else ChangeReason.DOCUMENTS_REMOVED
            if change.kind is FileChangeKind.REMOVED
            else ChangeReason.DOCUMENTS_CHANGED
        )
    return proposal_of(frozenset(reasons)) if reasons else None


def _merged(summary: CommitSummary) -> ChangeSetId | None:
    """The change set a merge commit names in its `DMW-Change-Set` trailer."""
    prefix = f"{CHANGE_SET_TRAILER}: "
    for line in reversed(summary.message.splitlines()):
        if line.startswith(prefix):
            try:
                return ChangeSetId.parse(line.removeprefix(prefix).strip())
            except DmwError:
                return None
    return None


def _newest_where(
    index: LabelIndex, page_size: int, counts: Callable[[VersionLabel], bool]
) -> tuple[VersionLabel, ...]:
    """The whole's labels that `counts`, newest first, at most `page_size`: the first label
    always counts, since it holds everything as the project started."""
    kept = [label for position, label in enumerate(index.whole) if position == 0 or counts(label)]
    return tuple(reversed(kept[-page_size:]))


def _changed_items(index: LabelIndex) -> dict[GitObjectId, frozenset[str]]:
    """Per main-branch commit, the items it labelled. A removal labels nothing, but the
    whole's label of that commit stays in the list through its other changes."""
    changed: dict[GitObjectId, set[str]] = {}
    for item_id, labels in index.items.items():
        for label in labels:
            changed.setdefault(label.commit, set()).add(str(item_id))
    return {commit: frozenset(items) for commit, items in changed.items()}


def _first_line(message: str) -> str:
    return next((line.strip() for line in message.splitlines() if line.strip()), "")
