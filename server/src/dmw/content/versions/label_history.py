"""The label index of one collection, folded from its main branch's history (ADR-0033). Pure.

Every commit on the main branch's first-parent history is one step, oldest first, from the
project's start (`refs/dmw/start`, recorded by its start owner) where it has one: a seed's
project starts after the history its content was loaded with, which earns no label. The
first step labels everything 1.0.0: the collection as a whole and each item in it
(Johannes, F29: "initial version on first project start at 1.0.0 for all things"). A later
step labels what it changed: a modified item gets its previous label bumped, an added item
starts at 1.0.0 (one that comes back continues from its last label, as a major bump), a
removed item keeps its labels and gets no new one, and the collection as a whole is bumped
by its largest change. The bump is the one the person merging confirmed, where the merge
decision recorded one, otherwise DMW's proposal.

Built provisionally, awaiting acceptance: nothing here is written into Git. The same fold
reads the confirmed bumps from merge trailers once ADR-0033 is accepted.
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import TYPE_CHECKING

from dmw.content.versions.item_changes import BumpProposal, proposal_of
from dmw.content.versions.reasons import ChangeReason
from dmw.content.versions.semantic_versions import INITIAL_VERSION, VersionBump

if TYPE_CHECKING:
    from collections.abc import Mapping
    from datetime import datetime

    from dmw.content.project.item_kinds import ProjectItemKind
    from dmw.content.versions.semantic_versions import SemanticVersion
    from dmw.kernel.ids import ItemId
    from dmw.kernel.refs import GitObjectId


_NO_REASONS: tuple[ChangeReason, ...] = ()


@dataclass(frozen=True, slots=True)
class VersionLabel:
    """One label: exactly one version of one subject, forever (D1)."""

    item_id: ItemId | None
    """None: the collection as a whole (the project content, or a corpus)."""
    version: SemanticVersion
    commit: GitObjectId
    """The main-branch commit that made this version."""
    blob: GitObjectId | None
    """The item's blob, its exact version (`<item id>@<blob>`); None for a collection."""
    change_line: str
    bump: VersionBump | None
    """None for a subject's first label."""
    reasons: tuple[ChangeReason, ...]
    confirmed: bool
    """True if the person merging confirmed the bump; False for DMW's proposal."""
    labelled_at: datetime


@dataclass(frozen=True, slots=True)
class ItemStep:
    kind: ProjectItemKind
    item_id: ItemId
    blob: GitObjectId | None
    """None if the step removed the item."""
    proposal: BumpProposal | None
    """For a modified item; None for an added or removed one."""


@dataclass(frozen=True, slots=True)
class Confirmation:
    """What the person merging confirmed (`ReleaseNote`): bumps and the change line."""

    change_line: str
    whole: VersionBump | None
    items: Mapping[ItemId, VersionBump]


@dataclass(frozen=True, slots=True)
class HistoryStep:
    """One commit of the main branch, as the fold needs it."""

    commit: GitObjectId
    committed_at: datetime
    change_line: str
    """The change set's title, or the commit's first line."""
    items: tuple[ItemStep, ...]
    whole: BumpProposal | None
    """The collection's own proposal; None if the step changed nothing."""
    confirmation: Confirmation | None


@dataclass(slots=True)
class LabelIndex:
    """Labels of one collection, from `start` up to `head`. Lists are oldest first."""

    start: GitObjectId | None = None
    """The project's start, its first step; `None`: the collection's first commit."""
    head: GitObjectId | None = None
    whole: list[VersionLabel] = field(default_factory=list)
    items: dict[ItemId, list[VersionLabel]] = field(default_factory=dict)
    by_blob: dict[tuple[ItemId, GitObjectId], VersionLabel] = field(default_factory=dict)
    by_commit: dict[GitObjectId, VersionLabel] = field(default_factory=dict)
    """Each main-branch commit's label of the whole; a commit that changed nothing has
    the label before it."""
    present: set[ItemId] = field(default_factory=set)
    data_model_commits: set[GitObjectId] = field(default_factory=set)
    """The main-branch commits that added, changed or removed an ontology module or shapes:
    where the collection's own data model changed (K-12)."""

    def current(self, item_id: ItemId | None) -> VersionLabel | None:
        labels = self.whole if item_id is None else self.items.get(item_id, [])
        return labels[-1] if labels else None

    def restart(self, start: GitObjectId | None) -> None:
        """Forget every label, to fold again from `start`: the project started since."""
        fresh = LabelIndex(start=start)
        for each in fields(self):
            setattr(self, each.name, getattr(fresh, each.name))

    def apply(self, step: HistoryStep) -> None:
        """Fold one step in; steps come oldest first, each exactly once."""
        first = self.head is None
        confirmation = step.confirmation
        change_line = (
            confirmation.change_line
            if confirmation is not None and confirmation.change_line
            else step.change_line
        )
        if any(item.kind.is_rdf_graph for item in step.items):
            self.data_model_commits.add(step.commit)
        for item in step.items:
            if item.blob is None:
                self.present.discard(item.item_id)
                continue
            confirmed = confirmation.items.get(item.item_id) if confirmation else None
            self._label_item(item, step, change_line, confirmed, first=first)
        if first or step.whole is not None:
            confirmed_whole = confirmation.whole if confirmation is not None else None
            self._label_whole(step, change_line, confirmed_whole, first=first)
        elif self.whole:
            self.by_commit[step.commit] = self.whole[-1]
        self.head = step.commit

    def _label_item(
        self,
        item: ItemStep,
        step: HistoryStep,
        change_line: str,
        confirmed: VersionBump | None,
        *,
        first: bool,
    ) -> None:
        assert item.blob is not None  # noqa: S101 - removals are handled by the caller
        previous = self.current(item.item_id)
        returning = previous is not None and item.item_id not in self.present
        if first or previous is None:
            version, bump, reasons = INITIAL_VERSION, None, _NO_REASONS
        elif returning:
            version, bump = previous.version.after(VersionBump.MAJOR), VersionBump.MAJOR
            reasons = (ChangeReason.ITEMS_ADDED,)
        else:
            proposal = item.proposal or proposal_of(frozenset({ChangeReason.CONTENT_CHANGED}))
            bump = confirmed or proposal.bump
            version, reasons = previous.version.after(bump), proposal.reasons
        label = VersionLabel(
            item_id=item.item_id,
            version=version,
            commit=step.commit,
            blob=item.blob,
            change_line=change_line,
            bump=bump,
            reasons=reasons,
            confirmed=confirmed is not None and bump is not None,
            labelled_at=step.committed_at,
        )
        self.items.setdefault(item.item_id, []).append(label)
        # A version keeps the label it got first, even when an item returns to it.
        self.by_blob.setdefault((item.item_id, item.blob), label)
        self.present.add(item.item_id)

    def _label_whole(
        self, step: HistoryStep, change_line: str, confirmed: VersionBump | None, *, first: bool
    ) -> None:
        previous = self.current(None)
        if first or previous is None:
            version, bump, reasons = INITIAL_VERSION, None, _NO_REASONS
        else:
            assert step.whole is not None  # noqa: S101 - checked by `apply`
            bump = confirmed or step.whole.bump
            version, reasons = previous.version.after(bump), step.whole.reasons
        label = VersionLabel(
            item_id=None,
            version=version,
            commit=step.commit,
            blob=None,
            change_line=change_line,
            bump=bump,
            reasons=reasons,
            confirmed=confirmed is not None and bump is not None,
            labelled_at=step.committed_at,
        )
        self.whole.append(label)
        self.by_commit[step.commit] = label


def whole_proposal(items: tuple[ItemStep, ...]) -> BumpProposal | None:
    """The project content's proposal from its items' changes: the largest of their bumps,
    a removal major and an addition minor. None if no item changed."""
    if not items:
        return None
    reasons: set[ChangeReason] = set()
    for item in items:
        if item.blob is None:
            reasons.add(ChangeReason.ITEMS_REMOVED)
        elif item.proposal is None:
            reasons.add(ChangeReason.ITEMS_ADDED)
        else:
            reasons.update(item.proposal.reasons)
    proposal = proposal_of(frozenset(reasons))
    item_bumps = [item.proposal.bump for item in items if item.proposal is not None]
    largest = max([proposal.bump, *item_bumps], key=lambda bump: bump.size)
    return BumpProposal(largest, proposal.reasons)
