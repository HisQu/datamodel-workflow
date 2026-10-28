"""The move of every project to the DMW process ontology 1.0.0, through DMW's own versioning
(V13, V15, V21): for each project, one system change by the installation, proposed and
merged like any change set. The installation merging in a team's project decides who may
merge, so it is built provisionally, awaiting acceptance (V21; AGENTS.md
`provisional-builds`).

The order: the DMW library first, then the other libraries, then every other project, so a
project's pins move to libraries already moved. A project is
- **current**: nothing happens;
- **upgradable**: its preflight's edits are proposed as "Process ontology 1.0.0" and merged,
  so each changed item gets its next version and the old one stays as history; then each of
  its open change sets gets the same rewrite of the items it changed, committed to it, so
  its pins follow the moved versions and a merge conflicts only where both sides changed an
  item differently;
- **held**: its findings are logged by item, and until its curators resolve them a Thread
  start and a merge in it are refused (`require_runnable`, `require_mergeable`), except a
  change set that edits only the named items, the repair. After a merge in a held project,
  and at every start, its upgrade is tried again.

Until the start's first run has settled, every project that is not current counts as held,
so nothing runs on a mixed basis meanwhile. Finished Threads and other records keep the
versions they pinned (V21). Holds live in memory: each start sets them anew.

**Deleted with this package** once every installation has run it and logs "nothing to
upgrade" (`upgrade_installation`'s summary); the term map goes with it.
"""

from __future__ import annotations

import logging
from collections import OrderedDict
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.collections import CollectionKind
from dmw.content.process.bindings import ModuleKind
from dmw.content.process.graph.vocabulary import DMWP
from dmw.content.services.change_sets.change_set_heads import displayed_head_of, touched_items
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.model_closure import model_closure
from dmw.content.upgrades.process_ontology_1.preflight import (
    PinnedLibrary,
    ProjectPreflight,
    UpgradeState,
    is_current,
    preflight_project,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence

    from dmw.content.domain.change_sets import ChangeSetRecord
    from dmw.content.services.change_sets.change_sets import ChangeSetService
    from dmw.content.services.change_sets.edit_planning import PinAdmission
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.versioning.ports import VersionStore
    from dmw.kernel.events import ChangeSetOutcomeRecorded
    from dmw.kernel.ids import CollectionId, ItemId, ProjectId, UserId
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
_CACHED_PREFLIGHTS: Final = 256
_SHOWN_ITEMS: Final = 20

type AdmissionOf = Callable[[ProjectId], Awaitable[PinAdmission]]
"""Module A's admission of the pins the installation writes into one project (JD-2)."""


@dataclass(frozen=True, slots=True)
class _System:
    actor: UserId
    admission: AdmissionOf


@final
class ProcessOntologyUpgrade:
    """The upgrade's runs, and the holds they leave: the one owner of whether a project is
    held for the DMW process ontology 1.0.0."""

    __slots__ = (
        "_change_sets",
        "_context",
        "_current",
        "_held",
        "_held_change_sets",
        "_libraries",
        "_pending",
        "_preflights",
        "_project_change_sets",
        "_project_content",
        "_running",
        "_system",
        "_system_changes",
    )

    def __init__(
        self,
        context: ContentContext,
        *,
        project_content: ProjectContentService,
        libraries: ProjectLibraryService,
        project_change_sets: ProjectChangeSetService,
        change_sets: ChangeSetService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._libraries = libraries
        self._project_change_sets = project_change_sets
        self._change_sets = change_sets
        self._held: dict[ProjectId, ProjectPreflight] = {}
        self._held_change_sets: dict[str, frozenset[ItemId]] = {}
        self._pending = False
        self._system: _System | None = None
        self._running: set[ProjectId] = set()
        self._system_changes = 0
        self._current: dict[tuple[CollectionId, GitObjectId], bool] = {}
        self._preflights: OrderedDict[tuple[str, ...], ProjectPreflight] = OrderedDict()

    def expect_run(self) -> None:
        """A run will start soon: until it settles, a project that is not current is held."""
        self._pending = True

    async def preflight(self, project_id: ProjectId) -> ProjectPreflight | None:
        """The project's preflight at its latest content; `None` before it has content."""
        if await self._project_content.find_project_content(project_id) is None:
            return None
        return await self._preflight_at(await self._project_content.latest_version(project_id))

    async def upgrade_installation(
        self, projects: Sequence[ProjectId], *, actor: UserId, admission: AdmissionOf
    ) -> dict[ProjectId, ProjectPreflight]:
        """Move every project, libraries first; what each one's state is afterwards. A
        project that fails is logged and stays held until the next start."""
        self._system = _System(actor=actor, admission=admission)
        changes_before = self._system_changes
        results: dict[ProjectId, ProjectPreflight] = {}
        try:
            for project_id in await self._library_first(projects):
                try:
                    found = await self.upgrade_project(project_id)
                except DmwError as error:
                    _logger.warning(
                        "A project was not moved to the DMW process ontology 1.0.0",
                        extra=log_fields(error_code=error.code.identifier, project=str(project_id)),
                    )
                    continue
                if found is not None:
                    results[project_id] = found
        finally:
            self._pending = False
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
            self._record(project_id, found)
            return found
        finally:
            self._running.discard(project_id)

    async def require_runnable(self, project_id: ProjectId) -> None:
        """Refuses a Thread start in a held project, naming what holds it."""
        held = await self._hold_of(project_id)
        if held is not None:
            raise _held_error(held, "Threads start in it again once they are resolved.")

    async def require_mergeable(self, record: ChangeSetRecord) -> None:
        """Refuses a merge in a held project unless the change set edits only the items
        the hold names (its repair) or leaves the project current (the system change); and
        a merge of a change set the upgrade could not move. The DMW library is exempt: the
        installation's seed load, which replays its history, is its system change."""
        collection = await self._context.collection(record.collection_id)
        if (
            collection.kind is not CollectionKind.PROJECT_CONTENT
            or collection.project_id in await self._context.required_libraries.required_libraries()
        ):
            return
        moved_off = str(record.change_set_id) in self._held_change_sets
        held = await self._hold_of(collection.project_id)
        if not moved_off and held is None:
            return
        touched, head = await in_worker_thread(partial(self._touched, record))
        if moved_off:
            # Its curators may have fixed it since: its own items decide.
            own = await self._preflight_at(
                CollectionVersionRef(record.collection_id, head), only=touched
            )
            if own.named_items:
                raise DmwError(
                    ErrorCode.DEFINITION_INVALID,
                    "This change set still names release 2 terms of the DMW process ontology "
                    "that need its curators' judgement; change them to 1.0.0's terms first.",
                    details={"rule": _HOLD_RULE, "items": _shown(own.named_items)},
                )
            del self._held_change_sets[str(record.change_set_id)]
        if held is None or touched <= held.named_items:
            return
        at_head = await self._preflight_at(CollectionVersionRef(record.collection_id, head))
        if at_head.state is not UpgradeState.CURRENT:
            raise _held_error(held, "A change set that edits only these items merges.")

    async def after_outcome(self, event: ChangeSetOutcomeRecorded) -> None:
        """A merge in a held project may have resolved it: its upgrade is tried again."""
        if event.project_id not in self._held:
            return
        record = await self._change_sets.change_set(event.change_set_id)
        if record.state is ChangeSetState.MERGED:
            await self.upgrade_project(event.project_id)

    async def _hold_of(self, project_id: ProjectId) -> ProjectPreflight | None:
        held = self._held.get(project_id)
        if held is not None or not self._pending:
            return held
        found = await self.preflight(project_id)
        return found if found is not None and found.state is not UpgradeState.CURRENT else None

    def _record(self, project_id: ProjectId, found: ProjectPreflight | None) -> None:
        if found is None or found.state is not UpgradeState.HELD:
            self._held.pop(project_id, None)
            return
        self._held[project_id] = found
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

    async def _system_change(
        self, project_id: ProjectId, found: ProjectPreflight, system: _System
    ) -> None:
        admission = await system.admission(project_id)
        view = await self._project_change_sets.propose_change_set(
            project_id=project_id,
            title=SYSTEM_CHANGE_TITLE,
            edits=found.edits,
            actor=system.actor,
            description=CHANGE_NOTE,
            client_key=f"{_CLIENT_KEY}:{found.version.commit}",
            admit_pins=admission,
        )
        await self._change_sets.merge_change_set(
            view.record.change_set_id,
            reviewed_head=view.diff.head,
            actor=system.actor,
            reason=CHANGE_NOTE,
        )
        self._system_changes += 1
        await self._move_open_change_sets(project_id, found, system.actor, admission)

    async def _move_open_change_sets(
        self, project_id: ProjectId, found: ProjectPreflight, actor: UserId, admission: PinAdmission
    ) -> None:
        for state in (ChangeSetState.OPEN, ChangeSetState.SENT_BACK):
            for record in await self._project_change_sets.list_change_sets(
                project_id, state=state, limit=self._context.maximum_listed_items
            ):
                head = await self._change_sets.change_set_head(record.change_set_id)
                if head is None:
                    continue
                version = CollectionVersionRef(record.collection_id, head)
                touched, _ = await in_worker_thread(partial(self._touched, record))
                moved = await self._preflight_at(version, only=touched, moved=found.moves)
                if moved.state is UpgradeState.HELD:
                    self._held_change_sets[str(record.change_set_id)] = moved.named_items
                    continue
                if moved.state is UpgradeState.UPGRADABLE:
                    await self._project_change_sets.commit_item_edits(
                        record.change_set_id,
                        expected_head=head,
                        edits=moved.edits,
                        actor=actor,
                        client_key=f"{_CLIENT_KEY}:{head}",
                        admit_pins=admission,
                    )
                self._held_change_sets.pop(str(record.change_set_id), None)

    async def _preflight_at(
        self,
        version: CollectionVersionRef,
        *,
        only: frozenset[ItemId] | None = None,
        moved: Mapping[str, str] | None = None,
    ) -> ProjectPreflight:
        bindings = await self._libraries.bindings(version)
        pinned = {} if bindings is None else dict(bindings.bindings.library_versions)
        latest = {
            library: await self._project_content.latest_version(library) for library in pinned
        }
        # Content versions never change: a preflight is one of its inputs' versions.
        key = (
            str(version),
            *sorted(str(latest_version) for latest_version in latest.values()),
            *sorted(str(item) for item in only or ()),
            *sorted(f"{old}>{new}" for old, new in (moved or {}).items()),
        )
        cached = self._preflights.get(key)
        if cached is not None:
            return cached

        def read() -> ProjectPreflight:
            codec = self._context.item_files
            store = self._context.open_store(version.collection_id)
            libraries = []
            for library, pin in pinned.items():
                library_store = self._context.open_store(pin.collection_id)
                libraries.append(
                    PinnedLibrary(
                        project_id=library,
                        pinned=pin,
                        latest=latest[library],
                        store=library_store,
                        pinned_is_current=self._is_current(library_store, pin),
                        latest_is_current=self._is_current(library_store, latest[library]),
                    )
                )
            return preflight_project(
                store,
                version,
                codec,
                libraries=libraries,
                closure_modules=lambda: tuple(
                    model_closure(self._context, version, store).modules()
                ),
                only=only,
                moved=moved,
            )

        found = await in_worker_thread(read)
        self._preflights[key] = found
        while len(self._preflights) > _CACHED_PREFLIGHTS:
            self._preflights.popitem(last=False)
        return found

    def _is_current(self, store: VersionStore, version: CollectionVersionRef) -> bool:
        key = (version.collection_id, version.commit)
        if key not in self._current:
            self._current[key] = is_current(store, version.commit, self._context.item_files)
        return self._current[key]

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


def _held_error(held: ProjectPreflight, then: str) -> DmwError:
    names = [
        f"{finding.name} ({finding.location.kind.value} {finding.location.item_id})"
        for finding in held.findings
    ] or [str(item) for item in sorted(held.named_items, key=str)]
    return DmwError(
        ErrorCode.DEFINITION_INVALID,
        "This project is held for the DMW process ontology 1.0.0: its curators resolve the "
        f"named items first. {then}",
        details={"rule": _HOLD_RULE, "items": _shown(names)},
    )


def _shown(items: Iterable[object]) -> str:
    listed = sorted(str(item) for item in items)
    more = len(listed) - _SHOWN_ITEMS
    return "; ".join(listed[:_SHOWN_ITEMS]) + (f"; and {more} more" if more > 0 else "")
