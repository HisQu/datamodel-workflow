"""The offer to keep a tool-built artifact up to date, and taking it (ADR-0044; IM-THREAD,
3 Nov 09:42: tool-built parts rebuild with the ontology change, in the same change set).

A change set that leaves an artifact out of date, which a tool step builds into the role that
binds it and which the project does not keep up to date yet, offers to declare that step in
the project's bindings. Whether the step can is the maintained-items verdict
(`MaintainedItemService.verdict`) and the build order (`rebuild_levels`): an offer that would
make an item built from what it builds says so. Taking the offer is one bindings edit in the
change set; module C then starts the rebuild.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Final, final

from dmw.content.process.bindings import MaintainedItem
from dmw.content.process.maintained_items import BuildCycle, rebuild_levels
from dmw.content.project.edit_operations import ReplaceItem
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.maintained_verdicts import MaintainOffer
from dmw.content.services.process.version_catalog import searched_modules
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from dmw.kernel.refs import CollectionVersionRef

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.maintained_items import MaintainedItemService
    from dmw.content.services.process.process_items import ProcessItemService
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.kernel.ids import ChangeSetId, UserId
    from dmw.kernel.refs import GitObjectId

_BUILT_FROM_ITSELF: Final = "it would be built from what it builds"


@final
class MaintainOfferService:
    __slots__ = ("_change_sets", "_context", "_libraries", "_maintained", "_process_items")

    def __init__(
        self,
        context: ContentContext,
        *,
        maintained: MaintainedItemService,
        process_items: ProcessItemService,
        libraries: ProjectLibraryService,
        change_sets: ProjectChangeSetService,
    ) -> None:
        self._context = context
        self._maintained = maintained
        self._process_items = process_items
        self._libraries = libraries
        self._change_sets = change_sets

    async def offers(
        self, change_set_id: ChangeSetId, items: Iterable[ItemId], *, head: GitObjectId
    ) -> tuple[MaintainOffer, ...]:
        """For each of `items` (the artifacts the conflict check found built from what the
        change set changes, `ConflictCheckRun.derived_artifacts`) that a tool step builds: the
        offer to keep it up to date, at the reviewed `head`, one per artifact. An artifact an
        agent or a person makes gets none."""
        record, _ = await self._change_sets.project_change_set(change_set_id)
        return await self._offers(CollectionVersionRef(record.collection_id, head), set(items))

    async def keep_up_to_date(
        self,
        change_set_id: ChangeSetId,
        item_id: ItemId,
        *,
        expected_head: GitObjectId,
        actor: UserId,
    ) -> ChangeSetView:
        """Take the offer for `item_id` at `expected_head`: the project's bindings declare its
        step as what keeps the item up to date, in this change set. The rebuild then runs in
        it, and its merge waits for that (ADR-0044). `INVALID_VALUE` where nothing is offered
        or the offered step can't keep it up to date; `CONTENT_VERSION_CONFLICT` if the head
        moved."""
        record, _ = await self._change_sets.project_change_set(change_set_id)
        await self._change_sets.require_head(record, expected_head)
        version = CollectionVersionRef(record.collection_id, expected_head)
        offer = next(iter(await self._offers(version, {item_id})), None)
        found = await self._libraries.bindings(version)
        if offer is None or offer.problem is not None or found is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "No tool step can keep this item up to date here.",
                details={
                    "item_id": str(item_id),
                    "problem": offer.problem if offer is not None else None,
                },
            )
        maintained = {**found.bindings.maintained, offer.role: offer.declaration}
        bindings = found.bindings.model_copy(update={"maintained": maintained})
        current = await self._process_items.open_artifact(found.reference)
        content = current.model_copy(
            update={"content": bindings.model_dump(mode="json", exclude_defaults=True)}
        )
        return await self._change_sets.commit_item_edits(
            change_set_id,
            expected_head=expected_head,
            edits=[ReplaceItem(found.reference.item_id, content, based_on=found.reference.version)],
            actor=actor,
            admit_pins=NO_LIBRARY_PINS,
            message=f"Keep '{offer.role}' up to date with its step",
        )

    async def _offers(
        self, version: CollectionVersionRef, items: set[ItemId]
    ) -> tuple[MaintainOffer, ...]:
        found = await self._libraries.bindings(version)
        if found is None:
            return ()
        bindings = found.bindings
        # An item kept up to date under one role is not offered again under another.
        kept_items = {bindings.roles[role] for role in bindings.maintained}
        wanted = {
            role: ItemId.parse(bound)
            for role, bound in sorted(bindings.roles.items())
            if bound not in kept_items and ItemId.parse(bound) in items
        }
        if not wanted:
            return ()

        def builders() -> dict[str, list[MaintainedItem]]:
            modules = searched_modules(self._context, version)
            return {
                role: [
                    MaintainedItem(step=str(builder.step.reference), output=builder.output)
                    for builder in modules.builders(role, ProjectItemKind.ARTIFACT)
                ]
                for role in wanted
            }

        kept = await self._maintained.at(version)
        reads = {verdict.item_id: verdict.depends_on for verdict in kept.verdicts}
        candidates: dict[ItemId, list[MaintainOffer]] = {}
        for role, declarations in (await in_worker_thread(builders)).items():
            for declaration in declarations:
                verdict = await self._maintained.verdict(
                    version, role, declaration, str(wanted[role])
                )
                cycle = rebuild_levels({**reads, verdict.item_id: verdict.depends_on})
                # A cycle the project's maintained items already have is not this offer's.
                in_cycle = isinstance(cycle, BuildCycle) and not isinstance(kept.order, BuildCycle)
                problem = verdict.problem or (_BUILT_FROM_ITSELF if in_cycle else None)
                offer = MaintainOffer(wanted[role], role, declaration, problem)
                candidates.setdefault(offer.item_id, []).append(offer)
        # One offer per artifact, whichever role binds it: one that can keep it up to date
        # first; else the first, with why it can't. The action takes the same one.
        return tuple(
            min(offers, key=lambda offer: offer.problem is not None)
            for offers in candidates.values()
        )
