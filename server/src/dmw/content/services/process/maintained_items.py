"""Which of a project's maintained items are fresh at a content version, and the commit of
what their rebuild built (ADR-0044). Module B decides freshness alone, from its own data.

A maintained item is fresh at a version where its `built` record equals the record its
declaration would give there: the declared step, and the digest of the declaration and of
every item version that step reads at that version (`reads_of`, which reads through the
same functions the step's value rendering reads through). An item whose declaration cannot
be built (its step, a missing source, a missing item) is `UNBUILDABLE`, with the reason.

The rebuild's commit names what was built from an exact head. Module B writes the `built`
record and `derived_from` itself, from its own reads at that head, and replaces only items
that are stale there: so neither the runner nor a tool decides what an item records.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, final

from dmw.content.domain.collections import CollectionKind
from dmw.content.process.artifacts import MAXIMUM_DERIVED_FROM, ArtifactContent, BuiltRecord
from dmw.content.process.maintained_items import (
    BuildCycle,
    build_digest,
    declaration_problems,
    rebuild_levels,
)
from dmw.content.process.selectors import (
    ItemValueSelector,
    LabelListSelector,
    OntologyTermsSelector,
)
from dmw.content.process.step_inputs import SelectorSource
from dmw.content.process.tool_steps import ToolStepDefinition, parse_tool_reference
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.change_sets.change_set_reads import diff_base
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.term_card_reads import term_card_reads
from dmw.content.versioning.branch_operations import prospective_merge
from dmw.content.versioning.ports import CommitDescription
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Mapping

    from pydantic import JsonValue

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.process.bindings import MaintainedItem
    from dmw.content.process.steps import StepContent
    from dmw.content.process.tool_steps import ToolReference
    from dmw.content.process.tools import ToolContent
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.ontology import OntologyService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId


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


@dataclass(frozen=True, slots=True)
class MaintainedItemsAt:
    version: CollectionVersionRef
    verdicts: tuple[MaintainedVerdict, ...]
    order: tuple[tuple[ItemId, ...], ...] | BuildCycle
    """The items in the order their rebuilds run: an item after every one it reads."""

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


@final
class MaintainedItemService:
    __slots__ = ("_change_sets", "_context", "_libraries", "_ontology", "_process_items")

    def __init__(
        self,
        context: ContentContext,
        *,
        process_items: ProcessItemService,
        ontology: OntologyService,
        libraries: ProjectLibraryService,
        change_sets: ProjectChangeSetService,
    ) -> None:
        self._context = context
        self._process_items = process_items
        self._ontology = ontology
        self._libraries = libraries
        self._change_sets = change_sets

    async def at(self, version: CollectionVersionRef) -> MaintainedItemsAt:
        """Every maintained item of the project at `version`, with its verdict."""
        found = await self._libraries.bindings(version)
        if found is None or not found.bindings.maintained:
            return MaintainedItemsAt(version=version, verdicts=(), order=())
        bindings = found.bindings
        verdicts = tuple(
            [
                await self._verdict(version, role, declaration, bindings.roles[role])
                for role, declaration in sorted(bindings.maintained.items())
            ]
        )
        order = rebuild_levels(
            {
                verdict.item_id: frozenset(read.item_id for read in verdict.reads)
                for verdict in verdicts
            }
        )
        return MaintainedItemsAt(version=version, verdicts=verdicts, order=order)

    async def rebuilds_due(self, limit: int) -> list[RebuildDue]:
        """The open change sets (at most `limit`, oldest first) whose head leaves items they
        concern out of date, by the rule the merge gate keeps, and those items' first level.
        An item out of date in the change set's base already, which it leaves alone, is not
        its to rebuild; nor is one in a cycle or one that cannot be built (the gate says why)."""
        due: list[RebuildDue] = []
        for record in await self._context.records.change_sets.list_open(limit):
            found = await self._due(record)
            if found is not None:
                due.append(found)
        return due

    async def rebuild_due(self, change_set_id: ChangeSetId) -> RebuildDue | None:
        """What `rebuilds_due` says of this one change set; `None` for one that takes no
        commits or has nothing to rebuild now."""
        record = await self._context.records.change_sets.find(change_set_id)
        return None if record is None or not record.open_for_commits else await self._due(record)

    async def _due(self, record: ChangeSetRecord) -> RebuildDue | None:
        collection = await self._context.records.collections.find(record.collection_id)
        if collection is None or collection.kind is not CollectionKind.PROJECT_CONTENT:
            return None
        head = await self._change_sets.displayed_head(record, collection)
        after = await self.at(CollectionVersionRef(record.collection_id, head))
        stale = [v for v in after.verdicts if v.state is MaintainedState.STALE]
        if not stale or isinstance(after.order, BuildCycle):
            return None
        base = await in_worker_thread(
            partial(
                diff_base,
                self._context.open_store(record.collection_id),
                record,
                head,
                self._context.main_branch,
            )
        )
        before = await self.at(CollectionVersionRef(record.collection_id, base))
        concerned = {v.item_id: v for v in stale if _concerns(v, before.verdict(v.item_id))}
        level = next((lv for lv in after.order if concerned.keys() & set(lv)), ())
        if not level:
            return None
        return RebuildDue(
            change_set_id=record.change_set_id,
            project_id=collection.project_id,
            head=after.version,
            opened_by=record.opened_by,
            items=tuple(concerned[item] for item in level if item in concerned),
        )

    async def require_mergeable(
        self, record: ChangeSetRecord, head: GitObjectId, target_head: GitObjectId | None
    ) -> None:
        """Refuses a merge that would land a maintained item it concerns out of date:
        `MERGE_BLOCKED_BY_MAINTAINED_ITEMS`, no acknowledgement overrides it. Judged on the
        tree the merge makes from `target_head`, the head the merge then moves from (INV-1).
        A merge concerns an item where it changes the item, its declaration or what the item
        is built from; an item out of date on the target already, untouched, is not this
        merge's (A10). `fix` says what to do: wait for or start the rebuild, or update the
        change set from `main` where only the merged tree is out of date."""
        found = await self._context.records.collections.find(record.collection_id)
        if target_head is None or found is None or found.kind is not CollectionKind.PROJECT_CONTENT:
            return
        store = self._context.open_store(record.collection_id)
        merged = await in_worker_thread(
            lambda: prospective_merge(
                store,
                target_head=target_head,
                change_set_head=head,
                description=CommitDescription(
                    message=f"Prospective merge of change set '{record.title}'",
                    author=record.opened_by,
                ),
            )
        )
        if merged is None:
            return
        after = await self.at(CollectionVersionRef(record.collection_id, merged))
        if not after.verdicts:
            return
        before = await self.at(CollectionVersionRef(record.collection_id, target_head))
        at_head = await self.at(CollectionVersionRef(record.collection_id, head))
        blocking = [
            verdict
            for verdict in after.not_fresh
            if _concerns(verdict, before.verdict(verdict.item_id))
        ]
        cycle = after.order if isinstance(after.order, BuildCycle) else None
        if not blocking and cycle is None:
            return
        items: list[JsonValue] = [
            _blocked(verdict, at_head.verdict(verdict.item_id)) for verdict in blocking
        ]
        cycled: list[JsonValue] = [*sorted(str(item) for item in cycle.items)] if cycle else []
        raise DmwError(
            ErrorCode.MERGE_BLOCKED_BY_MAINTAINED_ITEMS,
            "Items this change keeps up to date are not rebuilt yet.",
            details={"change_set_id": str(record.change_set_id), "items": items, "cycle": cycled},
        )

    async def reads_of(
        self, version: CollectionVersionRef, definition: ToolStepDefinition
    ) -> tuple[tuple[str, VersionRef], ...]:
        """Every item version a rebuildable step reads at `version`, with the input that
        reads it, in input order; `RESOURCE_NOT_FOUND` if a source does not resolve."""
        reads: list[tuple[str, VersionRef]] = []
        for name, source in sorted(definition.inputs.items()):
            if not isinstance(source, SelectorSource):
                continue
            match source.selector:
                case LabelListSelector(label_list=named) | ItemValueSelector(item=named):
                    reads.append((name, await self._process_items.item_reference(version, named)))
                case OntologyTermsSelector() as selector:
                    terms = await term_card_reads(
                        self._process_items, self._ontology, version, selector
                    )
                    reads.extend((name, reference) for reference in terms.references)
                case _:
                    pass
        return tuple(reads)

    async def commit_rebuilt(
        self,
        change_set_id: ChangeSetId,
        *,
        expected_head: GitObjectId,
        built: Mapping[ItemId, ArtifactContent],
        actor: UserId,
        client_key: str,
    ) -> ChangeSetView:
        """Commit what the rebuild built at `expected_head`: each item stale there is
        replaced by its built content, with the name and description it has, the `built`
        record and `derived_from` of its reads there. `CONTENT_VERSION_CONFLICT` if the
        head moved; `INVALID_VALUE` for an item that is not stale there."""
        record, _ = await self._change_sets.project_change_set(change_set_id)
        version = CollectionVersionRef(record.collection_id, expected_head)
        state = await self.at(version)
        edits: list[ReplaceItem] = []
        for item_id, content in sorted(built.items(), key=lambda pair: str(pair[0])):
            verdict = state.verdict(item_id)
            if verdict is None or verdict.state is not MaintainedState.STALE:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "Only a maintained item that is out of date here is rebuilt.",
                    details={"item_id": str(item_id), "head": str(expected_head)},
                )
            assert verdict.current is not None  # noqa: S101 - a stale item exists
            current = await self._process_items.open_artifact(verdict.current)
            rebuilt = content.model_copy(
                update={
                    "name": current.name,
                    "description": current.description,
                    "lifecycle": current.lifecycle,
                    "kind_of": current.kind_of,
                    "built": verdict.expected,
                    "derived_from": (str(version), *(str(read) for read in verdict.reads)),
                }
            )
            edits.append(
                ReplaceItem(
                    item_id=item_id,
                    content=ArtifactContent.model_validate(rebuilt.model_dump(by_alias=True)),
                    based_on=verdict.current.version,
                )
            )
        return await self._change_sets.commit_item_edits(
            change_set_id,
            expected_head=expected_head,
            edits=edits,
            actor=actor,
            client_key=client_key,
            admit_pins=NO_LIBRARY_PINS,
            rebuilt=frozenset(built),
        )

    async def _verdict(
        self,
        version: CollectionVersionRef,
        role: str,
        declaration: MaintainedItem,
        bound: str,
    ) -> MaintainedVerdict:
        item_id = ItemId.parse(bound)

        def unbuildable(
            problem: str, current: VersionRef | None, reads: tuple[VersionRef, ...] = ()
        ) -> MaintainedVerdict:
            return MaintainedVerdict(
                role=role,
                item_id=item_id,
                declaration=declaration,
                state=MaintainedState.UNBUILDABLE,
                current=current,
                reads=reads,
                expected=None,
                problem=problem,
            )

        try:
            current = await self._process_items.find_item(version, item_id)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return unbuildable("its item is missing", None)
        try:
            artifact = await self._process_items.open_artifact(current)
            step = await self._process_items.open_step(VersionRef.parse(declaration.step))
            definition = step.definition
            pinned = (
                parse_tool_reference(definition.tool)
                if isinstance(definition, ToolStepDefinition)
                else None
            )
            tool = (
                await self._process_items.open_tool(pinned)
                if isinstance(pinned, VersionRef)
                else None
            )
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return unbuildable(error.message, current)
        problem = await self._producer_problem(declaration, step, pinned, tool)
        if problem is not None:
            return unbuildable(problem, current)
        assert isinstance(definition, ToolStepDefinition)  # noqa: S101 - no problem above
        try:
            inputs = await self.reads_of(version, definition)
        except DmwError as error:
            if error.code is not ErrorCode.RESOURCE_NOT_FOUND:
                raise
            return unbuildable(f"a source it reads does not resolve: {error.message}", current)
        reads = tuple(dict.fromkeys(reference for _, reference in inputs))
        if len(reads) + 1 > MAXIMUM_DERIVED_FROM:
            return unbuildable(
                f"its step reads {len(reads)} items, more than {MAXIMUM_DERIVED_FROM - 1}; "
                "narrow what it reads",
                current,
                reads,
            )
        expected = BuiltRecord(step=declaration.step, digest=build_digest(declaration, inputs))
        return MaintainedVerdict(
            role=role,
            item_id=item_id,
            declaration=declaration,
            state=MaintainedState.FRESH if artifact.built == expected else MaintainedState.STALE,
            current=current,
            reads=reads,
            expected=expected,
        )

    async def _producer_problem(
        self,
        declaration: MaintainedItem,
        step: StepContent,
        pinned: ToolReference | None,
        tool: ToolContent | None,
    ) -> str | None:
        """Why the declared step cannot keep an item up to date; `None` if it can. Only
        reviewed versions run (P-5), so its step and tool are merged ones."""
        problems = declaration_problems(declaration, step, tool)
        if problems:
            return f"its step cannot keep it up to date: {'; '.join(problems)}"
        assert isinstance(pinned, VersionRef)  # noqa: S101 - an item tool, no problems above
        reviewed = await self._process_items.is_reviewed(
            VersionRef.parse(declaration.step), ProjectItemKind.STEP
        ) and await self._process_items.is_reviewed(pinned, ProjectItemKind.TOOL)
        if not reviewed:
            return (
                "its step or its tool is not merged yet (P-5): merge it first, then keep the item "
                "up to date with it"
            )
        return None


class MaintainedFix(StrEnum):
    REBUILD = "rebuild"
    """The change set's head is out of date: its rebuild runs, or failed, or waits."""
    UPDATE_FROM_MAIN = "update_from_main"
    """Fresh at the head, out of date only on the tree the merge makes: `main` moved."""
    CHANGE_DECLARATION = "change_declaration"
    """The declaration cannot be built: its step, a source, or its item."""


def _concerns(after: MaintainedVerdict, before: MaintainedVerdict | None) -> bool:
    """Whether a merge leaving `after` changes the item, its declaration or its inputs
    compared with the target's `before`, or makes a fresh item out of date."""
    return (
        before is None
        or before.state is MaintainedState.FRESH
        or before.declaration != after.declaration
        or before.current != after.current
        or before.reads != after.reads
    )


def _blocked(after: MaintainedVerdict, at_head: MaintainedVerdict | None) -> JsonValue:
    if after.state is MaintainedState.UNBUILDABLE:
        fix = MaintainedFix.CHANGE_DECLARATION
    elif at_head is not None and at_head.state is MaintainedState.FRESH:
        fix = MaintainedFix.UPDATE_FROM_MAIN
    else:
        fix = MaintainedFix.REBUILD
    return {
        "role": after.role,
        "item_id": str(after.item_id),
        "step": after.declaration.step,
        "state": after.state.value,
        "problem": after.problem,
        "fix": fix.value,
    }
