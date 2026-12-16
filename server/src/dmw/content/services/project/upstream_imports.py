"""Importing a newer upstream version of the project's pinned files, as one change set for
review (open work E3; built provisionally 2026-11-26, awaiting Johannes).

The project's pins (the artifact bound to `upstream_modules`) say which files to read and
which item holds each: an ontology module, a guide or a worked example (`upstream_items`,
built provisionally 2026-12-03). The Git host reads them at the version the person names,
without a source or a clone (`UpstreamReads`); `planned_import` says what changed. Each
changed item keeps its ID and everything the file doesn't hold and takes the new file where
its kind keeps it, which the edit path stores canonically; a module's name follows its file's
release (`imported_item`). The pins name the new commit, branch, hashes and the licence the
files declare (`declared_licence`; built provisionally 2026-12-09, awaiting acceptance).
All of it is proposed as one change set for review, with the files a curator names to pin as
new items and the items they replace, retired (`upstream_changes`, `upstream_import_edits`;
built provisionally 2026-12-09).

The check in the background and a person's import (`builtin:import_upstream_modules@1`, which
the data model page offers too) are one path (`proposed_update`): for the branch or tag the
pins follow or the person names, when the pins don't name its commit or don't follow it yet,
keyed by the repository and that commit for whoever asks (`follow_key`), so one commit opens
one change set; it never proposes a change that drops an edit made in DMW
(`lost_local_edits`). Built provisionally 2026-11-30 and 2026-12-02, awaiting Johannes
(design: Daniel's ontology loop).
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Final, final

from pydantic import ValidationError

from dmw.content.domain.change_sets import ChangeSetState
from dmw.content.domain.item_values import fitted_name
from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.edit_bodies import CreateItemBody, RemoveItemBody, ReplaceItemBody
from dmw.content.project.item_files import read_item_file
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.version_catalog import searched_modules
from dmw.content.services.project.upstream_import_edits import (
    ImportedFiles,
    added_items,
    adopted_version,
    adoption_edits,
    edited_beside_file,
    edited_since_import,
    entry_inputs,
    removals,
    retired_item,
    unread_note,
)
from dmw.content.services.project.upstream_pins import (
    bound_upstream_modules,
    pinned_item_file,
)
from dmw.content.term_alignment.upstream_changes import (
    NO_PIN_CHANGES,
    PinChanges,
)
from dmw.content.term_alignment.upstream_imports import (
    FOLLOW_KEY_PREFIX,
    RequestedVersion,
    binding_of,
    follow_key,
    is_current,
    legacy_follow_key,
    lost_local_edits,
    pinned_repositories,
    pins_of,
    planned_import,
    requested_version,
)
from dmw.content.term_alignment.upstream_modules import (
    UpstreamModule,
    UpstreamModules,
    require_admissible_pins,
)
from dmw.content.term_alignment.upstream_skills import (
    adoption_key,
    skill_folder,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef
from dmw.kernel.remote_addresses import shown_remote

if TYPE_CHECKING:
    import asyncio
    from collections.abc import Awaitable, Callable, Mapping, Sequence

    from pydantic import JsonValue

    from dmw.content.domain.change_sets import ChangeSetOrigin, ChangeSetRecord
    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.git_host.upstream_reads import UpstreamFiles, UpstreamReads
    from dmw.content.process.artifacts import StoredArtifact
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.services.corpus.corpora import CorpusService
    from dmw.content.term_alignment.upstream_imports import PlannedImport
    from dmw.content.term_alignment.upstream_items import EntryInput
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import VersionRef


_WAITING_LISTED: Final = 100
"""Change sets of each deciding state read for imports that wait; a project has a handful."""


@dataclass(frozen=True, slots=True)
class _Pinned:
    """The project's pins at one version, the items they name, by item ID, and the items an
    import retires (`upstream_changes`), by kind and version."""

    reference: VersionRef
    artifact: StoredArtifact
    pins: UpstreamModules
    modules: dict[str, _PinnedItem]
    retired: tuple[tuple[ProjectItemKind, VersionRef], ...] = ()


@dataclass(frozen=True, slots=True)
class _PinnedItem:
    reference: VersionRef
    content: AnyItemContent
    """As stored; the part its kind keeps the file in is the import's."""
    stored_sha256: str
    """Its stored file's, as a pin's `item_sha256` hashes it."""


@final
class UpstreamImports:
    __slots__ = ("_change_sets", "_context", "_corpora", "_reads")

    def __init__(
        self,
        context: ContentContext,
        reads: UpstreamReads,
        change_sets: ProjectChangeSetService,
        corpora: CorpusService,
    ) -> None:
        self._context = context
        self._reads = reads
        self._change_sets = change_sets
        self._corpora = corpora

    async def waiting(self, project_id: ProjectId) -> list[ChangeSetRecord]:
        """The project's imports that wait for review or revision, newest first: the change
        sets proposed under an import's key that are open or sent back, so the data model page
        leads to them (the owner, 16 Dec 19:54: "Just from the datamodel page alone how to do
        that")."""
        waiting: list[ChangeSetRecord] = []
        for state in (ChangeSetState.OPEN, ChangeSetState.SENT_BACK):
            records = await self._change_sets.list_change_sets(
                project_id, state=state, limit=_WAITING_LISTED
            )
            waiting.extend(
                record
                for record in records
                if record.client_key is not None and record.client_key.startswith(FOLLOW_KEY_PREFIX)
            )
        return sorted(waiting, key=lambda record: record.opened_at, reverse=True)

    async def followed(self, version: CollectionVersionRef) -> tuple[RequestedVersion, ...]:
        """The repositories the project's pins at `version` follow, each with its branch or
        tag (`pinned_repositories`); none when it pins nothing."""
        bound = await in_worker_thread(lambda: bound_upstream_modules(self._context, version))
        repositories = () if bound is None else pinned_repositories(bound[2])
        return tuple(
            RequestedVersion(repository=found.repository, ref=found.follows)
            for found in repositories
            if found.follows is not None
        )

    async def requested(self, version: CollectionVersionRef, named: str) -> RequestedVersion:
        """The repository and the branch, tag or commit a person's line `named` names at
        `version`, completed from the pins as an import reads it (`requested_version`), for
        the page to say what it understood before a Run starts. Refused as the import
        would refuse the line."""
        pins = await in_worker_thread(lambda: self._bound(version)[2])
        return requested_version(named, pins)

    async def proposed_update(  # noqa: PLR0913 - one check, by keyword
        self,
        project_id: ProjectId,
        version: CollectionVersionRef,
        followed: RequestedVersion | str,
        *,
        actor: UserId,
        person: UserId | None = None,
        origin: ChangeSetOrigin | None = None,
        stop: asyncio.Event | None = None,
        changes: PinChanges = NO_PIN_CHANGES,
        corpus: CollectionVersionRef | None = None,
    ) -> ChangeSetView | None:
        """The change set, proposed by `actor`, that moves the pins at `version` to the
        commit `followed` names now (a person's line is read by `requested_version`), and to
        the branch or tag it names; `None` when the pins name both already (`is_current`)
        and `changes` adds and retires nothing. With `changes`, the same change set pins each
        added file as a new item, an example's input the entry of `corpus` it names, and
        removes each retired item with its pin (`upstream_changes`).
        It is keyed by the repository and the commit (`follow_key`) for whoever asks, so one
        commit of one repository opens one change set, whether the background check, a
        person's Run or another person asked first, even after a person scrapped it: it is
        resumed as its first proposer's, with their `origin`, finished or not. A private
        repository is read through the project's binding of it, else through `person`'s own
        connection, and the change set is stored while that grant holds (`UpstreamReads`);
        the background check names no person.
        `INVALID_VALUE` saying why when the project pins nothing or the line names too
        little, and with the rule `local_edits` when a module holds an edit made in DMW that
        the new file lacks (`lost_local_edits`). Once `stop` is set, no `git` starts
        (`GitNotStarted`)."""
        pinned, wanted = await in_worker_thread(lambda: self._pinned(version, followed, changes))
        entries = await entry_inputs(self._corpora, changes, corpus)
        beside = await edited_beside_file(
            self._reads,
            self._context.item_files,
            project_id=project_id,
            person=person,
            edited=edited_since_import(
                pins_of(pinned.pins, wanted.repository),
                {
                    module: (found.content, found.stored_sha256)
                    for module, found in pinned.modules.items()
                },
            ),
            stop=stop,
        )

        async def keep(read: UpstreamFiles) -> ChangeSetView | None:
            if not changes and is_current(pinned.pins, wanted, read.commit):
                return None
            plan, edits = await in_worker_thread(
                lambda: self._planned(pinned, wanted, read, changes, entries)
            )
            stored = {module: found.stored_sha256 for module, found in pinned.modules.items()}
            lost = lost_local_edits(pinned.pins, plan, stored, beside.kept)
            if lost:
                modules: list[JsonValue] = [*lost]
                pinned_commits: list[JsonValue] = [
                    *sorted({pin.commit for pin in pins_of(pinned.pins, wanted.repository)})
                ]
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    f"Items {', '.join(lost)} may hold changes made in DMW that "
                    f"{shown_remote(wanted.repository)} at {read.commit[:8]} lacks; "
                    f"importing it could drop them.{unread_note(lost, beside.unread)}",
                    details={
                        "rule": "local_edits",
                        "modules": modules,
                        "pinned_commits": pinned_commits,
                        "commit": read.commit,
                    },
                )
            source = shown_remote(wanted.repository)
            return await self._propose(
                project_id,
                f"Upstream files from {source} at {wanted.ref} ({read.commit[:8]})",
                edits,
                actor=actor,
                origin=origin,
                key=await self._key(project_id, pinned, wanted, read.commit, changes),
            )

        added = tuple(file.path for file in changes.added)
        return await self._read(project_id, person, wanted, pinned, keep, stop=stop, added=added)

    async def proposed_adoption(  # noqa: PLR0913 - one adoption, by keyword
        self,
        project_id: ProjectId,
        version: CollectionVersionRef,
        named: str,
        folder: str,
        *,
        actor: UserId,
        person: UserId | None = None,
        origin: ChangeSetOrigin | None = None,
        stop: asyncio.Event | None = None,
    ) -> ChangeSetView:
        """The change set, proposed by `actor`, that adopts the skill folder `folder` of the
        repository and version the line `named` names as a pinned skill (`adopted_skill`),
        its pins added to the project's at `version`. Read as `proposed_update` reads, keyed
        by repository, folder and commit (`adoption_key`). `INVALID_VALUE` saying why."""
        wanted = adopted_version(named)
        where = skill_folder(folder)
        bound = await in_worker_thread(lambda: self._bound(version))

        async def keep(read: UpstreamFiles) -> ChangeSetView:
            key = adoption_key(wanted, where, read.commit)
            stored = await self._change_sets.keyed_change_set(project_id, key)
            if stored is not None and not stored.open_for_commits:  # merged or scrapped: as it is
                return await self._change_sets.change_set_view(stored.change_set_id)
            adopted, edits = await in_worker_thread(
                lambda: adoption_edits(self._context.item_files, bound, wanted, where, read)
            )
            source = shown_remote(wanted.repository)
            return await self._propose(
                project_id,
                f"Skill {adopted.skill.name} from {source} at {wanted.ref} ({read.commit[:8]})",
                edits,
                actor=actor,
                origin=origin,
                key=key,
            )

        return await self._reads.read(
            project_id=project_id,
            person=person,
            remote=wanted.repository,
            ref=wanted.ref,
            paths=(f"{where}/",),
            keep=keep,
            stop=stop,
        )

    async def _read[KeptT](  # noqa: PLR0913 - one read's facts
        self,
        project_id: ProjectId,
        person: UserId | None,
        wanted: RequestedVersion,
        pinned: _Pinned,
        keep: Callable[[UpstreamFiles], Awaitable[KeptT]],
        *,
        stop: asyncio.Event | None = None,
        added: tuple[str, ...] = (),
    ) -> KeptT:
        retired = {str(reference.item_id) for _, reference in pinned.retired}
        followed = tuple(
            pin.path for pin in pins_of(pinned.pins, wanted.repository) if pin.module not in retired
        )
        return await self._reads.read(
            project_id=project_id,
            person=person,
            remote=wanted.repository,
            ref=wanted.ref,
            paths=tuple(dict.fromkeys((*followed, *added))),
            keep=keep,
            stop=stop,
        )

    async def _propose(  # noqa: PLR0913 - one proposal, by keyword
        self,
        project_id: ProjectId,
        title: str,
        edits: Sequence[CreateItemBody | ReplaceItemBody | RemoveItemBody],
        *,
        actor: UserId,
        origin: ChangeSetOrigin | None,
        key: str,
    ) -> ChangeSetView:
        return await self._change_sets.propose_change_set(
            project_id=project_id,
            title=fitted_name(title),
            edits=[edit.to_edit() for edit in edits],
            actor=actor,
            origin=origin,
            client_key=key,
            key_shared=True,
            admit_pins=NO_LIBRARY_PINS,
        )

    def _planned(
        self,
        pinned: _Pinned,
        wanted: RequestedVersion,
        read: UpstreamFiles,
        changes: PinChanges,
        entries: Mapping[str, EntryInput],
    ) -> tuple[PlannedImport, list[CreateItemBody | ReplaceItemBody | RemoveItemBody]]:
        """What the read changes, and the edits that store it: the changed items, the new
        ones, the removed ones and the pins. Synchronous."""

        files = ImportedFiles(
            self._context.item_files,
            {
                module: (item.reference.item_id, item.content)
                for module, item in pinned.modules.items()
            },
        )
        plan = planned_import(
            pinned.pins,
            version=wanted,
            commit=read.commit,
            files=read.files,
            item_sha256=files.item_sha256,
            licence_of=files.licence_of,
            changes=changes,
        )
        created, added_pins = added_items(
            self._context.item_files, plan.added, wanted=wanted, commit=read.commit, entries=entries
        )
        new_pins = plan.pins.model_copy(update={"modules": (*plan.pins.modules, *added_pins)})
        require_admissible_pins(new_pins)
        pins = new_pins.model_dump(mode="json", exclude_none=True)
        edits: list[CreateItemBody | ReplaceItemBody | RemoveItemBody] = [
            *(
                ReplaceItemBody(
                    operation="replace",
                    item_id=str(pinned.modules[source.pin.module].reference.item_id),
                    content=files.imported(source.pin.module, source.text),
                    based_on=str(pinned.modules[source.pin.module].reference.version),
                )
                for source in plan.changed
            ),
            ReplaceItemBody(
                operation="replace",
                item_id=str(pinned.reference.item_id),
                content=pinned.artifact.content.model_copy(update={"content": pins}),
                based_on=str(pinned.reference.version),
            ),
            *created,
            *removals(pinned.retired),
        ]
        return plan, edits

    def _pinned(
        self,
        version: CollectionVersionRef,
        requested: str | RequestedVersion,
        changes: PinChanges = NO_PIN_CHANGES,
    ) -> tuple[_Pinned, RequestedVersion]:
        """The pins at `version`, the version `requested` names (a person's line is read by
        `requested_version`), the items the pins of its repository name but those `changes`
        retires, and the retired items. Synchronous."""
        reference, artifact, pins = self._bound(version)
        wanted = requested_version(requested, pins) if isinstance(requested, str) else requested
        retired = tuple(retired_item(self._context, version, item) for item in changes.retired)
        gone = {str(item_id) for item_id in changes.retired}
        modules = {
            pin.module: self._item(version, pin)
            for pin in pins_of(pins, wanted.repository)
            if pin.module not in gone
        }
        pinned = _Pinned(
            reference=reference, artifact=artifact, pins=pins, modules=modules, retired=retired
        )
        return pinned, wanted

    def _bound(
        self, version: CollectionVersionRef
    ) -> tuple[VersionRef, StoredArtifact, UpstreamModules]:
        """The project's pins at `version`, with their artifact. Synchronous."""
        bound = bound_upstream_modules(self._context, version)
        if bound is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The project pins no upstream modules: it binds no artifact to the role "
                "upstream_modules.",
            )
        return bound

    async def _key(
        self,
        project_id: ProjectId,
        pinned: _Pinned,
        wanted: RequestedVersion,
        commit: str,
        changes: PinChanges = NO_PIN_CHANGES,
    ) -> str:
        """The key to propose `commit` under: the one whose change set binds what the pins
        bind now, so a change set is resumed only for the import it stands for. A change set
        stored under the key used before keys named the binding (`legacy_follow_key`) is
        resumed while its base binds the same, unless the import adds or retires items, which
        that change set never did; else the import gets its own (`follow_key`)."""
        binding = binding_of(pinned.pins, wanted.repository)
        key = follow_key(pinned.pins, wanted, commit, changes)
        legacy: tuple[str, ...] = (
            () if changes else (legacy_follow_key(pinned.pins, wanted, commit),)
        )
        for candidate in (key, *legacy):
            record = await self._change_sets.keyed_change_set(project_id, candidate)
            if record is None:
                continue
            held = await in_worker_thread(partial(self._binding_at, record, pinned, wanted))
            if held == binding:
                return candidate
            if candidate == key:
                raise DmwError(
                    ErrorCode.INVALID_VALUE,
                    "The change set this import is keyed under binds other upstream files.",
                    details={"rule": "import_key", "change_set": str(record.change_set_id)},
                )
        return key

    def _binding_at(
        self, record: ChangeSetRecord, pinned: _Pinned, wanted: RequestedVersion
    ) -> tuple[tuple[str, str], ...] | None:
        """What the pins bound where `record` was proposed from; `None` if they can't be read
        there. Synchronous."""
        base = searched_modules(
            self._context, CollectionVersionRef(record.collection_id, record.base_commit)
        )
        reference = base.own_item((ProjectItemKind.ARTIFACT,), pinned.reference.item_id)
        stored = None if reference is None else base.read_blob(reference.version)
        artifact = None if stored is None else read_item_file(stored).content
        if not isinstance(artifact, ArtifactContent):
            return None
        try:
            pins = UpstreamModules.model_validate(artifact.content)
        except ValidationError:
            return None
        return binding_of(pins, wanted.repository)

    def _item(self, version: CollectionVersionRef, pin: UpstreamModule) -> _PinnedItem:
        """The item a pin names, as stored at `version`. Synchronous."""
        found = pinned_item_file(searched_modules(self._context, version), pin.module)
        if found is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The pins name item {pin.module} for {pin.path}, which the project does not hold.",
            )
        reference, stored = found
        return _PinnedItem(
            reference=reference,
            content=read_item_file(stored).content,
            stored_sha256=hashlib.sha256(stored).hexdigest(),
        )
