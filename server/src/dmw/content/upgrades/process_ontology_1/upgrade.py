"""The move of every project to the DMW process ontology 1.0.0, through DMW's own versioning
(V13, V15, V21): for each project, one system change by the installation (`SystemChanges`),
proposed and merged like any change set: the consistency refusal no acknowledgement
overrides, the exact head and acknowledgements apply as to anyone, and a system change those
refuse stays open with its findings, for its curators. A project whose rules withhold the
installation's standing (MA-C1) keeps the change open for its curators, and waits for it as
for a refused one.

The order: the DMW library first, then the other libraries, then every other project, so a
project's pins move to libraries already moved. A project is
- **current**: nothing happens;
- **upgradable**: its preflight's edits are proposed as "Process ontology 1.0.0" and merged,
  so each changed item gets its next version and the old one stays as history; then each of
  its open change sets gets the same rewrite of the items it changed, committed to it, so
  its pins follow the moved versions and a merge conflicts only where both sides changed an
  item differently;
- **held**: its findings are logged by item, and until its curators resolve them a Thread
  start and a merge in it are refused (`require_runnable`, `require_mergeable`), except the
  repair: an "Edit an item" Thread of a named item, and a change set that edits only named
  items. After a merge in a held project, and at every start, its upgrade is tried again.

Both holds are read from the stored content at every start and every request, never kept:
a project whose latest content, or a library version it pins, is not current refuses
Thread starts, whether it waits for its system change or for its curators, and a held one
merges only its repair. So nothing runs on a mixed basis before a start's run, after one
that failed, or where none runs, and a merge is admitted alike before, during and after a
run. In a current project, a change set opened on an earlier basis merges only once the
items it changes are current, so one the system change could not move waits for its
curators.

The one history replay that passes through held states on purpose is the installation's
load of the DMW library into its own project (V21), which only the installation changes
(module A's release-only core); that project is exempt, as the required library. Finished
Threads and other records keep the versions they pinned (V21).

**Deleted with this package** once every installation has run it and logs "nothing to
upgrade" (`upgrade_installation`'s summary); the term map goes with it.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.domain.project_items import NothingToChange
from dmw.content.process.bindings import ModuleKind
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.services.change_sets.change_set_heads import displayed_head_of, touched_items
from dmw.content.services.context import in_worker_thread
from dmw.content.upgrades.process_ontology_1.preflight import ProjectPreflight, UpgradeState
from dmw.content.upgrades.process_ontology_1.preflight_reads import PreflightReads
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Sequence

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.edit_planning import PinAdmission
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.reviews.system_changes import StandingOf, SystemChanges
    from dmw.kernel.events import ChangeSetOutcomeRecorded
    from dmw.kernel.ids import ChangeSetId, ItemId, ProjectId, UserId
    from dmw.kernel.refs import GitObjectId

_logger: Final = logging.getLogger(__name__)
SYSTEM_CHANGE_TITLE: Final = "Process ontology 1.0.0"
CHANGE_NOTE: Final = (
    f"Process ontology 1.0.0: the items that named release 2 terms of the DMW process "
    f"ontology get their next version in {DMWP.version}'s terms, and every pin of a version "
    "this replaces moves to the new one. The earlier versions stay as history."
)
_CLIENT_KEY: Final = "process-ontology-1.0.0"
_HOLD_RULE: Final = "process_ontology_upgrade"
_SHOWN_ITEMS: Final = 20

type AdmissionOf = Callable[[ProjectId], Awaitable[PinAdmission]]
"""Module A's admission of the pins the installation writes into one project (JD-2)."""


@dataclass(frozen=True, slots=True)
class _System:
    actor: UserId
    admission: AdmissionOf
    standing: StandingOf


@dataclass(frozen=True, slots=True)
class StartHold:
    """What holds a project's Run starts (`require_runnable`), as one reads it before a start."""

    waits_for_curators: bool
    """Its curators judge the named items first (`HELD`); otherwise it waits for its system
    change to merge (`UPGRADABLE`)."""
    items: str
    """The items it names, as its refusal names them."""
    change_set_id: ChangeSetId | None
    """The open system change it waits for, where one is open."""


@final
class ProcessOntologyUpgrade:
    """The upgrade's runs, and the one owner of whether a project is held for the DMW
    process ontology 1.0.0, which it reads from the project's stored content."""

    __slots__ = (
        "_change_sets",
        "_context",
        "_libraries",
        "_merges",
        "_project_change_sets",
        "_project_content",
        "_reads",
        "_running",
        "_system",
        "_system_changes",
    )

    def __init__(  # noqa: PLR0913 - the services it composes, by keyword
        self,
        context: ContentContext,
        *,
        project_content: ProjectContentService,
        libraries: ProjectLibraryService,
        project_change_sets: ProjectChangeSetService,
        change_sets: ChangeSetService,
        system_changes: SystemChanges,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._libraries = libraries
        self._project_change_sets = project_change_sets
        self._change_sets = change_sets
        self._merges = system_changes
        self._system: _System | None = None
        self._running: set[ProjectId] = set()
        self._system_changes = 0
        self._reads = PreflightReads(context, project_content=project_content, libraries=libraries)

    async def preflight(self, project_id: ProjectId) -> ProjectPreflight | None:
        """The project's preflight at its latest content; `None` before it has content."""
        if await self._project_content.find_project_content(project_id) is None:
            return None
        return await self._reads.preflight_at(
            await self._project_content.latest_version(project_id)
        )

    async def upgrade_installation(
        self,
        projects: Sequence[ProjectId],
        *,
        actor: UserId,
        admission: AdmissionOf,
        standing: StandingOf,
    ) -> dict[ProjectId, ProjectPreflight]:
        """Move every project, libraries first; what each one's state is afterwards. A
        project that fails, or whose system change its review refuses, is logged, and its
        content keeps it held until a later try."""
        self._system = _System(actor=actor, admission=admission, standing=standing)
        changes_before = self._system_changes
        results: dict[ProjectId, ProjectPreflight] = {}
        waiting = await self._library_first(projects)
        # A library visited before one it pins moves once that one has: each pass that moved
        # a project tries the rest again, at most once per project.
        for _pass in range(len(waiting)):
            moved_before = self._system_changes
            for project_id in waiting:
                found = await self._try_upgrade(project_id)
                if found is not None:
                    results[project_id] = found
            waiting = [
                project
                for project in waiting
                if project not in results or results[project].state is not UpgradeState.CURRENT
            ]
            if not waiting or self._system_changes == moved_before:
                break
        held = sorted(
            str(project) for project, found in results.items() if found.state is UpgradeState.HELD
        )
        changed = self._system_changes - changes_before
        # "nothing to upgrade" on every installation is the signal to delete this package.
        _logger.info(
            "Process ontology 1.0.0: %s",
            "nothing to upgrade" if not changed and not held else "upgraded or held",
            extra=log_fields(
                projects=len(results), system_changes=changed, held=", ".join(held) or "none"
            ),
        )
        return results

    async def upgrade_project(self, project_id: ProjectId) -> ProjectPreflight | None:
        """One project's system change, if it needs one and nothing holds it; its state
        afterwards. `None` for a project without content."""
        if self._system is None or project_id in self._running:
            return await self.preflight(project_id)
        self._running.add(project_id)
        try:
            found = await self.preflight(project_id)
            if found is not None and found.state is UpgradeState.UPGRADABLE:
                await self._system_change(project_id, found, self._system)
                found = await self.preflight(project_id)
            if found is not None and found.state is UpgradeState.HELD:
                _log_hold(project_id, found)
            return found
        finally:
            self._running.discard(project_id)

    async def require_runnable(
        self,
        project_id: ProjectId,
        repairing: Callable[[], Awaitable[frozenset[ItemId]]] | None = None,
    ) -> None:
        """Refuses a Thread start in a project that is not current, naming what holds it.
        A held project still starts its repair: `repairing` gives the items the Thread edits,
        if it is an "Edit an item" Thread, and every one of them must be named by the hold."""
        held = await self._hold_of(project_id)
        if held is None:
            return
        if held.state is UpgradeState.HELD and repairing is not None:
            edited = await repairing()
            if edited and edited <= held.named_items:
                return
        raise _held_error(
            held,
            "Until they are resolved, only a Run that edits one of these items starts in it.",
        )

    async def start_hold(self, project_id: ProjectId) -> StartHold | None:
        """What `require_runnable` would refuse a new Run in the project for, without starting
        one: `None` where nothing holds it."""
        held = await self._hold_of(project_id)
        if held is None:
            return None
        upgradable = held.state is UpgradeState.UPGRADABLE
        return StartHold(
            waits_for_curators=not upgradable,
            items=_held_items(held),
            change_set_id=await self._open_system_change(project_id, held) if upgradable else None,
        )

    async def _open_system_change(
        self, project_id: ProjectId, held: ProjectPreflight
    ) -> ChangeSetId | None:
        """The system change `_system_change` proposed for this content and left open for the
        project's curators, by its exact key; `None` if there is none."""
        key = _system_change_key(held)
        for state in (ChangeSetState.OPEN, ChangeSetState.SENT_BACK):
            for record in await self._project_change_sets.list_change_sets(
                project_id, state=state, limit=self._context.maximum_listed_items
            ):
                if record.client_key == key:
                    return record.change_set_id
        return None

    async def require_mergeable(
        self, record: ChangeSetRecord, head: GitObjectId, target_head: GitObjectId | None
    ) -> None:
        """Refuses a merge in a held project unless the change set edits only the items
        the hold names (its repair) or leaves the project current (the system change); and,
        in a current project, a change set opened on an earlier basis whose own items are not
        current yet. A project waiting for its system change merges: that change moves what
        merged. The DMW library is exempt: the installation's seed load, which replays its
        history, is its system change. A merge admission (`merge_admissions.py`): the heads
        are not read here."""
        del head, target_head
        collection = await self._context.collection(record.collection_id)
        if (
            collection.kind is not CollectionKind.PROJECT_CONTENT
            or collection.project_id in await self._context.required_libraries.required_libraries()
        ):
            return
        held = await self._hold_of(collection.project_id)
        if held is not None and held.state is UpgradeState.UPGRADABLE:
            return
        store = self._context.open_store(record.collection_id)
        base = CollectionVersionRef(record.collection_id, record.base_commit)
        if held is None and await in_worker_thread(partial(self._reads.is_current, store, base)):
            return
        touched, head = await in_worker_thread(partial(self._touched, record))
        if held is None:
            # Opened on an earlier basis, and the system change could not move it: its own
            # items decide, so it merges once its curators have changed them.
            own = await self._reads.preflight_at(
                CollectionVersionRef(record.collection_id, head), only=touched
            )
            if own.named_items:
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "This change set still names release 2 terms of the DMW process ontology "
                    "that need its curators' judgement; change them to 1.0.0's terms first.",
                    details={"rule": _HOLD_RULE, "items": _shown(own.named_items)},
                )
            return
        if touched <= held.named_items:
            return
        at_head = await self._reads.preflight_at(CollectionVersionRef(record.collection_id, head))
        if at_head.state is not UpgradeState.CURRENT:
            raise _held_error(held, "A change set that edits only these items merges.")

    async def after_outcome(self, event: ChangeSetOutcomeRecorded) -> None:
        """Once this start's run has begun: a merged system change, whether the installation
        or a curator merged it (MA-C1), moves the project's open change sets with it; any
        other merge in a project that is not current may have resolved it, so its upgrade is
        tried again."""
        system = self._system
        if system is None:
            return
        record = await self._change_sets.change_set(event.change_set_id)
        if record.state is not ChangeSetState.MERGED:
            return
        if record.opened_by == system.actor and (record.client_key or "").startswith(
            f"{_CLIENT_KEY}:"
        ):
            found = await self._reads.preflight_at(
                CollectionVersionRef(record.collection_id, record.base_commit)
            )
            await self._move_open_change_sets(
                event.project_id, found, system.actor, await system.admission(event.project_id)
            )
        elif await self._hold_of(event.project_id):
            await self._try_upgrade(event.project_id)

    async def _try_upgrade(self, project_id: ProjectId) -> ProjectPreflight | None:
        """Try `upgrade_project`, logging and swallowing a review or merge refusal so neither
        the startup sweep nor `after_outcome` crashes when a system change waits for curators."""
        try:
            return await self.upgrade_project(project_id)
        except DmwError as error:
            _logger.warning(
                "A project was not moved to the DMW process ontology 1.0.0",
                extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
            )
            return None

    async def _hold_of(self, project_id: ProjectId) -> ProjectPreflight | None:
        """What holds the project, from its stored content: its preflight if its latest
        content or a library version it depends on, directly or through a library, is not
        current, in its items or the versions they pin; `None` if all are, or it has no
        content yet."""
        if await self._project_content.find_project_content(project_id) is None:
            return None
        latest = await self._project_content.latest_version(project_id)
        if await self._reads.closure_is_current(latest):
            return None
        found = await self._reads.preflight_at(latest)
        return None if found.state is UpgradeState.CURRENT else found

    async def _system_change(
        self, project_id: ProjectId, found: ProjectPreflight, system: _System
    ) -> None:
        admission = await system.admission(project_id)
        view = await self._project_change_sets.propose(
            project_id=project_id,
            title=SYSTEM_CHANGE_TITLE,
            edits=found.edits,
            actor=system.actor,
            description=CHANGE_NOTE,
            client_key=_system_change_key(found),
            admit_pins=admission,
        )
        if isinstance(view, NothingToChange):
            # The move writes what the version already holds: nothing to merge.
            _logger.warning(
                "The move to the DMW process ontology 1.0.0 changes nothing in this project",
                extra=log_fields(project=str(project_id), version=str(view.version)),
            )
            return
        merged = await self._merges.merge(
            project_id, view, actor=system.actor, standing=system.standing, reason=CHANGE_NOTE
        )
        if not merged:
            # Left open, as a change its review refused: its curators merge it (MA-C1).
            _logger.info(
                "The installation's system change waits for the project's curators",
                extra=log_fields(
                    project=str(project_id), change_set=str(view.record.change_set_id)
                ),
            )
            return
        # Its open change sets move with it, as `after_outcome` does for every system change.
        self._system_changes += 1

    async def _move_open_change_sets(
        self, project_id: ProjectId, found: ProjectPreflight, actor: UserId, admission: PinAdmission
    ) -> None:
        for state in (ChangeSetState.OPEN, ChangeSetState.SENT_BACK):
            # A pending proposal is not listed: it takes only its own first write, and its
            # retry finishes it.
            for record in await self._project_change_sets.list_change_sets(
                project_id, state=state, limit=self._context.maximum_listed_items
            ):
                head = await self._change_sets.change_set_head(record.change_set_id)
                if head is None:
                    continue
                version = CollectionVersionRef(record.collection_id, head)
                touched, _ = await in_worker_thread(partial(self._touched, record))
                moved = await self._reads.preflight_at(version, only=touched, moved=found.moves)
                # One that needs judgement stays as it is; `require_mergeable` holds it.
                if moved.state is UpgradeState.UPGRADABLE:
                    await self._project_change_sets.commit_item_edits(
                        record.change_set_id,
                        expected_head=head,
                        edits=moved.edits,
                        actor=actor,
                        client_key=f"{_CLIENT_KEY}:{head}",
                        admit_pins=admission,
                    )

    def _touched(self, record: ChangeSetRecord) -> tuple[frozenset[ItemId], GitObjectId]:
        """The items the change set changes against `main`, and its head."""
        store = self._context.open_store(record.collection_id)
        head = displayed_head_of(store, record)
        main = store.read_reference(self._context.main_branch) or record.base_commit
        base = store.merge_base(main, head) or record.base_commit
        touched = frozenset(location.item_id for location in touched_items(store, base, head))
        return touched, head

    async def _library_first(self, projects: Sequence[ProjectId]) -> list[ProjectId]:
        """The DMW library, the other libraries, then the rest, each in the given order."""
        required = await self._context.required_libraries.required_libraries()
        libraries: list[ProjectId] = []
        others: list[ProjectId] = []
        for project_id in projects:
            if project_id in required:
                continue
            content = await self._project_content.find_project_content(project_id)
            if content is None:
                continue
            version = await self._project_content.latest_version(project_id)
            kind = await self._libraries.module_kind(version)
            (libraries if kind is ModuleKind.LIBRARY else others).append(project_id)
        return [*(project for project in projects if project in required), *libraries, *others]


def _log_hold(project_id: ProjectId, found: ProjectPreflight) -> None:
    _logger.warning(
        "A project is held for the DMW process ontology 1.0.0 until its curators resolve "
        "the named items",
        extra=log_fields(
            project=str(project_id),
            items="; ".join(
                f"{finding.name} ({finding.location.kind.value} {finding.location.item_id}): "
                + ", ".join(sorted({j.term for j in finding.judgements}))
                for finding in found.findings
            ),
        ),
    )


def _held_error(held: ProjectPreflight, then: str) -> DmwError:
    if held.state is UpgradeState.UPGRADABLE:
        return DmwError(
            ErrorCode.DEFINITION_INVALID,
            "This project is waiting for its move to the DMW process ontology 1.0.0, the "
            f'change set "{SYSTEM_CHANGE_TITLE}". Runs start in it again once that has '
            "merged.",
            details={"rule": _HOLD_RULE, "items": _held_items(held)},
        )
    return DmwError(
        ErrorCode.DEFINITION_INVALID,
        "This project is held for the DMW process ontology 1.0.0: its curators resolve the "
        f"named items first. {then}",
        details={"rule": _HOLD_RULE, "items": _held_items(held)},
    )


def _system_change_key(found: ProjectPreflight) -> str:
    """The client key of the system change proposed for the content `found` read."""
    return f"{_CLIENT_KEY}:{found.version.commit}"


def _held_items(held: ProjectPreflight) -> str:
    """The items a hold names: what a held project's findings name, else every item it moves."""
    if held.state is UpgradeState.UPGRADABLE:
        return _shown(held.named_items)
    names = [
        f"{finding.name} ({finding.location.kind.value} {finding.location.item_id})"
        for finding in held.findings
    ] or [str(item) for item in sorted(held.named_items, key=str)]
    return _shown(names)


def _shown(items: Iterable[object]) -> str:
    listed = sorted(str(item) for item in items)
    more = len(listed) - _SHOWN_ITEMS
    return "; ".join(listed[:_SHOWN_ITEMS]) + (f"; and {more} more" if more > 0 else "")
