"""What module B says about maintained items at a version (ADR-0044): each item's verdict,
the order rebuilds run in, what is due for module C's runner, and what blocks a merge with
its fix. Values and their rules; `maintained_items.py` reads the repository to make them."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import TYPE_CHECKING

from dmw.content.process.maintained_items import BuildCycle

if TYPE_CHECKING:
    from collections.abc import Iterable

    from pydantic import JsonValue

    from dmw.content.process.artifacts import BuiltRecord
    from dmw.content.process.bindings import MaintainedItem
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


class MaintainedState(StrEnum):
    FRESH = "fresh"
    STALE = "stale"
    """Built from other versions than its step reads here: the rebuild runs it."""
    UNBUILDABLE = "unbuildable"
    """Its declaration cannot be built here; `problem` says why and what fixes it."""


@dataclass(frozen=True, slots=True)
class MaintainedVerdict:
    role: str
    item_id: ItemId
    declaration: MaintainedItem
    state: MaintainedState
    current: VersionRef | None
    """The item's version here; `None` if the role names an item the version lacks."""
    reads: tuple[VersionRef, ...]
    """What its step reads here; empty if that cannot be told."""
    expected: BuiltRecord | None
    """The record a fresh item holds here; `None` when `UNBUILDABLE`."""
    problem: str | None = None
    name: str | None = None
    """The item's name, as people see it; `None` where the item is missing."""
    depends_on: frozenset[ItemId] = frozenset()
    """The items whose change moves its build (`build_dependencies`); what orders it."""


@dataclass(frozen=True, slots=True)
class MaintainOffer:
    """An artifact a change set leaves out of date that a tool step builds, bound to a role no
    step keeps up to date yet: what its review offers to keep up to date from now on, in the
    change set (ADR-0044; IM-THREAD, 3 Nov 09:42), or why that step can't."""

    item_id: ItemId
    role: str
    declaration: MaintainedItem
    problem: str | None
    """Why the step cannot keep it up to date (`declaration_problems`, P-5); `None` if it can."""


@dataclass(frozen=True, slots=True)
class MaintainedItemsAt:
    version: CollectionVersionRef
    verdicts: tuple[MaintainedVerdict, ...]
    order: tuple[tuple[ItemId, ...], ...] | BuildCycle
    """The items in the order their rebuilds run: an item after every one it depends on."""

    @property
    def not_fresh(self) -> tuple[MaintainedVerdict, ...]:
        return tuple(
            verdict for verdict in self.verdicts if verdict.state is not MaintainedState.FRESH
        )

    def verdict(self, item_id: ItemId) -> MaintainedVerdict | None:
        return next((verdict for verdict in self.verdicts if verdict.item_id == item_id), None)


@dataclass(frozen=True, slots=True)
class RebuildDue:
    """An open change set whose head leaves items it concerns out of date: the ones to
    rebuild now, the first level of their order (module C's runner builds them)."""

    change_set_id: ChangeSetId
    project_id: ProjectId
    head: CollectionVersionRef
    opened_by: UserId
    items: tuple[MaintainedVerdict, ...]


class MaintainedFix(StrEnum):
    REBUILD = "rebuild"
    """The change set's head is out of date: its rebuild runs, or failed, or waits."""
    UPDATE_FROM_MAIN = "update_from_main"
    """Fresh at the head, out of date only on the tree the merge makes: `main` moved."""
    CHANGE_DECLARATION = "change_declaration"
    """The declaration cannot be built: its step, a source, or its item."""


@dataclass(frozen=True, slots=True)
class MaintainedBlock:
    """An item a merge would land out of date, and what fixes it."""

    role: str
    item_id: ItemId
    name: str | None
    step: str
    state: MaintainedState
    problem: str | None
    fix: MaintainedFix

    def details(self) -> JsonValue:
        return {
            "role": self.role,
            "item_id": str(self.item_id),
            "name": self.name,
            "step": self.step,
            "state": self.state.value,
            "problem": self.problem,
            "fix": self.fix.value,
        }


@dataclass(frozen=True, slots=True)
class MaintainedBlocks:
    """What blocks a merge for maintained items (reviews.md R-3, ADR-0044): the items, and
    the items that read each other."""

    items: tuple[MaintainedBlock, ...]
    cycle: tuple[ItemId, ...]

    @property
    def any(self) -> bool:
        return bool(self.items) or bool(self.cycle)


NO_MAINTAINED_BLOCKS = MaintainedBlocks(items=(), cycle=())


def concerns(after: MaintainedVerdict, before: MaintainedVerdict | None) -> bool:
    """Whether a merge leaving `after` changes the item, its declaration or its inputs
    compared with the target's `before`, or makes a fresh item out of date."""
    return (
        before is None
        or before.state is MaintainedState.FRESH
        or before.declaration != after.declaration
        or before.current != after.current
        or before.reads != after.reads
    )


def blocks_of(
    after: MaintainedItemsAt, before: MaintainedItemsAt, at_head: MaintainedItemsAt
) -> MaintainedBlocks:
    """What blocks a merge that makes `after` from the target's `before`, a change set's head
    being `at_head`: each item it concerns that is not fresh, with its fix, and a cycle."""
    items = tuple(
        _block(verdict, at_head.verdict(verdict.item_id))
        for verdict in after.not_fresh
        if concerns(verdict, before.verdict(verdict.item_id))
    )
    cycle = tuple(sorted(after.order.items, key=str)) if isinstance(after.order, BuildCycle) else ()
    return MaintainedBlocks(items=items, cycle=cycle)


def conflict_blocks(
    conflicting: Iterable[ItemId | None], at_head: MaintainedItemsAt, target: MaintainedItemsAt
) -> MaintainedBlocks:
    """What blocks a merge that would conflict: where both sides changed only items kept up
    to date, each of them, for the change set to take from `main` and rebuild. Any other
    conflict (`None`: a path that is no item) is the merge's own, with no maintained fix."""
    verdicts: dict[ItemId, MaintainedVerdict] = {}
    for item_id in conflicting:
        verdict = None if item_id is None else at_head.verdict(item_id) or target.verdict(item_id)
        if verdict is None:
            return NO_MAINTAINED_BLOCKS
        verdicts[verdict.item_id] = verdict
    return MaintainedBlocks(
        items=tuple(
            MaintainedBlock(
                role=verdict.role,
                item_id=verdict.item_id,
                name=verdict.name,
                step=verdict.declaration.step,
                state=MaintainedState.STALE,
                problem=None,
                fix=MaintainedFix.UPDATE_FROM_MAIN,
            )
            for verdict in verdicts.values()
        ),
        cycle=(),
    )


def _block(after: MaintainedVerdict, at_head: MaintainedVerdict | None) -> MaintainedBlock:
    if after.state is MaintainedState.UNBUILDABLE:
        fix = MaintainedFix.CHANGE_DECLARATION
    elif at_head is not None and at_head.state is MaintainedState.FRESH:
        fix = MaintainedFix.UPDATE_FROM_MAIN
    else:
        fix = MaintainedFix.REBUILD
    return MaintainedBlock(
        role=after.role,
        item_id=after.item_id,
        name=after.name,
        step=after.declaration.step,
        state=after.state,
        problem=after.problem,
        fix=fix,
    )
