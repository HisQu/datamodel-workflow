"""A project's pin of the DMW library, kept at the version a release ships (ADR-0037 D2 and D3
as amended on 2 Nov; F142, F144).

Johannes, 2 Nov: "OK tht should have been done with the redeployment automatically", and
"updates stay review if the human did them in the app man that should be obvious". At every
start the installation keeps each project with items pinning the library's latest version
(`keep_current`), its first pin included, as a system change (`SystemChanges`): one change
set, keyed by the version, merged with the installation's standing. Where the project's rules
keep system changes for its curators (MA-C1), or the review refuses it, it waits as the
project's one offer.

- **Superseded offers.** Releases before offered one change set per version, and none was
  withdrawn (F142). Each open one of the installation's for another version is scrapped, naming
  the version that replaced it; one for this version is merged as it is.
- **A person's decision stands.** A change set for this version that a person sent back,
  scrapped or merged stays as they left it; the next release's version comes as a new one.
- **The project's own items stay its own.** An item the project made from a library item, a
  derivation or a starter's copy, keeps its content. The update names each one whose source
  the library now holds in another version, so its curators see it: WordPress lists a child
  theme's outdated template copies, and Debian keeps an edited configuration file and sets the
  package's new one beside it.
- **The DMW basis alone.** A version that changes nothing but the library's ontology modules
  is applied with the installation's basis standing, which no project rule withholds, and its
  change set says so (Johannes, 3 Nov: "ontology-only library pin moves are applied
  automatically, and announced in the project"). Any other change still waits where the
  project's rules keep system changes for its curators.
- **A retired library Workflow.** A library Workflow the project's bindings name that the
  new version no longer holds has no version there to run; the update stops naming it and
  says so, rather than wait on the library shapes for the project's curators.
- **The record.** The change set is the update's record: the installation opened and merged
  it, at the time its history gives, and its description and merge reason name the version
  pinned before and after, and the kept items.
"""

from __future__ import annotations

import logging
from enum import StrEnum
from functools import partial
from typing import TYPE_CHECKING, Final, final

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.project_items import NothingToChange
from dmw.content.project.project_repository import derived_copies, list_item_files
from dmw.content.services.context import in_worker_thread
from dmw.kernel.structured_logging import log_fields

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content.services.change_sets.edit_planning import PinAdmission
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.process.project_libraries import ProjectLibraryService
    from dmw.content.services.process.project_starts import ProjectStartService
    from dmw.content.services.project.project_content import ProjectContentService
    from dmw.content.services.reviews.system_changes import StandingOf, SystemChanges
    from dmw.content.services.versions.version_labels import VersionLabelService
    from dmw.kernel.ids import ChangeSetId, ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef

_logger: Final = logging.getLogger(__name__)
UPDATE_TITLE: Final = "Pin the DMW library"
_KEY_PREFIX: Final = "dmw-library-update:"
"""Every update and offer since ADR-0037 D3 is keyed so, with the library commit it pins."""
_WAITING: Final = (ChangeSetState.OPEN, ChangeSetState.SENT_BACK)
_SHOWN_COPIES: Final = 20
BASIS_ONLY_NOTE: Final = (
    "This version changes only the DMW basis, the library's ontology, so it is applied in "
    "every project."
)


class LibraryUpdate(StrEnum):
    """What a start did to one project's pin of the library."""

    CURRENT = "current"
    """It pins the latest version already."""
    APPLIED = "applied"
    WAITING = "waiting"
    """The update waits for the project's curators, its one offer (MA-C1)."""
    LEFT = "left"
    """A person sent back, scrapped or merged this version's change set: left as it is."""


@final
class LibraryUpdates:
    __slots__ = (
        "_context",
        "_libraries",
        "_project_change_sets",
        "_project_content",
        "_starts",
        "_system_changes",
        "_version_labels",
    )

    def __init__(  # noqa: PLR0913 - the services it composes, by keyword
        self,
        context: ContentContext,
        *,
        project_content: ProjectContentService,
        project_change_sets: ProjectChangeSetService,
        project_starts: ProjectStartService,
        libraries: ProjectLibraryService,
        system_changes: SystemChanges,
        version_labels: VersionLabelService,
    ) -> None:
        self._context = context
        self._project_content = project_content
        self._project_change_sets = project_change_sets
        self._starts = project_starts
        self._libraries = libraries
        self._system_changes = system_changes
        self._version_labels = version_labels

    async def keep_current(  # noqa: PLR0913 - the project, the library and the system parts, by keyword
        self,
        project_id: ProjectId,
        library: ProjectId,
        *,
        actor: UserId,
        admission: PinAdmission,
        standing: StandingOf,
        basis_standing: StandingOf,
    ) -> LibraryUpdate:
        """Pin the library's latest version in the project, as `actor`, the installation,
        with module A's `admission` of the pin and its `standing` to merge, or its
        `basis_standing` when the move changes only the DMW basis; withdraw the
        offers it left for other versions. A refusal by the review raises, after those are
        withdrawn: the update then waits for the project's curators."""
        latest = await self._project_content.latest_version(library)
        key = _key(latest)
        pinning = await self._starts.pin_edit(project_id, library)
        if pinning is None:
            await self._withdraw_offers(project_id, actor, latest, keeping=None)
            return LibraryUpdate.CURRENT
        collection = await self._project_content.project_content(project_id)
        decided = await self._context.records.change_sets.find_by_client_key(
            collection.collection_id, actor, key
        )
        if decided is not None and decided.state is not ChangeSetState.OPEN:
            await self._withdraw_offers(project_id, actor, latest, keeping=decided.change_set_id)
            return LibraryUpdate.LEFT
        head = await self._project_content.latest_version(project_id)
        note = await self._note(head, library, latest, pinning.retired_workflows)
        if pinning.only_ontology:
            note = f"{BASIS_ONLY_NOTE} {note}"
        proposed = await self._project_change_sets.propose(
            project_id=project_id,
            title=UPDATE_TITLE,
            edits=[pinning.edit],
            actor=actor,
            description=note,
            client_key=key,
            admit_pins=admission,
        )
        if isinstance(proposed, NothingToChange):
            await self._withdraw_offers(project_id, actor, latest, keeping=None)
            return LibraryUpdate.CURRENT
        await self._withdraw_offers(
            project_id, actor, latest, keeping=proposed.record.change_set_id
        )
        # An offer an earlier release left for this version says it too.
        await self._project_change_sets.describe(proposed.record.change_set_id, description=note)
        merged = await self._system_changes.merge(
            project_id,
            proposed,
            actor=actor,
            standing=basis_standing if pinning.only_ontology else standing,
            reason=f"Applied with the release that ships it. {note}",
        )
        return LibraryUpdate.APPLIED if merged else LibraryUpdate.WAITING

    async def waiting_update(self, project_id: ProjectId, library: ProjectId) -> ChangeSetId | None:
        """The open change set that pins the library's latest version in the project, if one
        waits for its curators."""
        latest = await self._project_content.latest_version(library)
        return await self._project_change_sets.open_keyed_change_set(project_id, _key(latest))

    async def _withdraw_offers(
        self,
        project_id: ProjectId,
        actor: UserId,
        latest: CollectionVersionRef,
        *,
        keeping: ChangeSetId | None,
    ) -> None:
        """Scrap each of `actor`'s waiting library change sets in the project but `keeping`,
        a pending one too: no retry comes for a version a release no longer ships."""
        reason = f"Superseded: this release ships the DMW library {await self._named(latest)}."
        for state in _WAITING:
            for record in await self._project_change_sets.list_change_sets(
                project_id,
                state=state,
                limit=self._context.maximum_listed_items,
                with_pending_proposals=True,
            ):
                if (
                    record.opened_by == actor
                    and (record.client_key or "").startswith(_KEY_PREFIX)
                    and record.change_set_id != keeping
                ):
                    withdrawn = await self._system_changes.withdraw(
                        record.change_set_id, actor=actor, reason=reason
                    )
                    if not withdrawn:  # a person committed to it: theirs to decide
                        continue
                    _logger.info(
                        "A DMW library offer was withdrawn as superseded",
                        extra=log_fields(
                            project=str(project_id), change_set=str(record.change_set_id)
                        ),
                    )

    async def _note(
        self,
        head: CollectionVersionRef,
        library: ProjectId,
        latest: CollectionVersionRef,
        retired: Sequence[str],
    ) -> str:
        """What the update pins in place of what, the `retired` library Workflows its
        bindings stop naming, and the project's own items it keeps."""
        found = await self._libraries.bindings(head)
        before = None if found is None else found.bindings.library_versions.get(library)
        note = f"Pins the DMW library {await self._named(latest)}"
        note += (
            ", the project's first pin of it."
            if before is None
            else f" in place of {await self._named(before)}."
        )
        if retired:
            them = "it" if len(retired) == 1 else "them"
            note += (
                f" Its bindings stop naming the Workflows {_listed(retired)}: this version of "
                f"the library no longer holds {them}."
            )
        kept = await in_worker_thread(partial(self._kept, head, latest))
        if kept:
            note += (
                f" The project keeps its own {_listed(kept)}: the library holds another version "
                "of the item each was made from."
            )
        return note

    def _kept(self, head: CollectionVersionRef, latest: CollectionVersionRef) -> Sequence[str]:
        """The names of the project's items made from a library item that the latest version
        holds in another version. Synchronous."""
        copies = derived_copies(
            self._context.open_store(head.collection_id), head.commit, self._context.item_files
        )
        if not copies:
            return ()
        held = {
            stored.location.item_id: stored.file.blob
            for stored in list_item_files(
                self._context.open_store(latest.collection_id), latest.commit
            )
        }
        return sorted(
            {
                copy.name
                for copy in copies
                if copy.source.item_id in held and held[copy.source.item_id] != copy.source.version
            }
        )

    async def _named(self, version: CollectionVersionRef) -> str:
        label = await self._version_labels.label_of(version)
        return str(version) if label is None else f"{label.version} ({version})"


def _key(version: CollectionVersionRef) -> str:
    return f"{_KEY_PREFIX}{version.commit}"


def _listed(names: Sequence[str]) -> str:
    shown = ", ".join(names[:_SHOWN_COPIES])
    more = len(names) - _SHOWN_COPIES
    return shown + (f" and {more} more" if more > 0 else "")
