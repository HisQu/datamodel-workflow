"""Importing a newer upstream version of the project's pinned modules, as one change set for
review (open work E3; built provisionally 2026-11-26, awaiting Johannes).

The project's pins (the artifact bound to `upstream_modules`) say which files to read; the
Git host reads them at the version the person names, without a source or a clone
(`UpstreamReads`); `planned_import` says what changed. Each changed module keeps its item,
name and graph and takes the new file as its Turtle, which the edit path stores canonically,
and the pins name the new commit, branch and hashes. All of it is proposed as one change set
for review, under the caller's key (`builtin:import_upstream_modules@1` passes its step's).
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, final

from dmw.content.domain.item_values import fitted_name
from dmw.content.project.edit_bodies import ReplaceItemBody
from dmw.content.project.item_contents import CheckedGraph, OntologyModuleContent
from dmw.content.project.item_kinds import ProjectItemKind
from dmw.content.project.rdf_item_files import read_rdf_item_header
from dmw.content.services.change_sets.edit_planning import NO_LIBRARY_PINS
from dmw.content.services.context import in_worker_thread
from dmw.content.services.process.project_libraries import searched_modules
from dmw.content.services.project.term_alignments import bound_upstream_modules
from dmw.content.term_alignment.upstream_imports import (
    pinned_paths,
    pins_of,
    planned_import,
    requested_version,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId

if TYPE_CHECKING:
    from dmw.content.domain.change_sets import ChangeSetOrigin
    from dmw.content.domain.project_items import ChangeSetView
    from dmw.content.git_host.upstream_reads import UpstreamFiles, UpstreamReads
    from dmw.content.services.change_sets.project_change_sets import ProjectChangeSetService
    from dmw.content.services.context import ContentContext
    from dmw.content.term_alignment.upstream_modules import UpstreamModule, UpstreamModules
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.refs import CollectionVersionRef, VersionRef


@final
class UpstreamImports:
    __slots__ = ("_change_sets", "_context", "_reads")

    def __init__(
        self,
        context: ContentContext,
        reads: UpstreamReads,
        change_sets: ProjectChangeSetService,
    ) -> None:
        self._context = context
        self._reads = reads
        self._change_sets = change_sets

    async def proposed(  # noqa: PLR0913 - one import, by keyword
        self,
        project_id: ProjectId,
        version: CollectionVersionRef,
        requested: str,
        *,
        person: UserId,
        origin: ChangeSetOrigin | None,
        client_key: str,
    ) -> ChangeSetView:
        """The change set, proposed by `person` under `client_key`, that moves the project's
        pins at `version` to the version `requested` names (`requested_version`): the changed
        modules and the pins. A private repository is read through `person`'s own connection
        unless the project binds it, and the change set is stored while that grant holds
        (`UpstreamReads`). The same key returns the change set it wrote before.
        `INVALID_VALUE` saying why when the project pins nothing, the request names too
        little, or nothing changes."""
        bound = await in_worker_thread(lambda: bound_upstream_modules(self._context, version))
        if bound is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                "The project pins no upstream modules: it binds no artifact to the role "
                "upstream_modules.",
            )
        pins_reference, pins_artifact, pins = bound
        wanted = requested_version(requested, pins)
        modules = await in_worker_thread(lambda: self._modules(version, pins, wanted.repository))

        def item_sha256(pin: UpstreamModule, text: str) -> str:
            reference, module = modules[pin.module]
            stored = self._context.item_files.serialise(reference.item_id, _replaced(module, text))
            return hashlib.sha256(stored).hexdigest()

        def edits(read: UpstreamFiles) -> list[ReplaceItemBody]:
            plan = planned_import(
                pins, version=wanted, commit=read.commit, files=read.files, item_sha256=item_sha256
            )
            pinned = plan.pins.model_dump(mode="json", exclude_none=True)
            return [
                *(
                    ReplaceItemBody(
                        operation="replace",
                        item_id=str(modules[source.pin.module][0].item_id),
                        content=_replaced(modules[source.pin.module][1], source.text),
                        based_on=str(modules[source.pin.module][0].version),
                    )
                    for source in plan.changed
                ),
                ReplaceItemBody(
                    operation="replace",
                    item_id=str(pins_reference.item_id),
                    content=pins_artifact.content.model_copy(update={"content": pinned}),
                    based_on=str(pins_reference.version),
                ),
            ]

        async def keep(read: UpstreamFiles) -> ChangeSetView:
            planned = await in_worker_thread(lambda: edits(read))
            title = f"Upstream modules from {wanted.repository} at {wanted.ref} ({read.commit[:8]})"
            return await self._change_sets.propose_change_set(
                project_id=project_id,
                title=fitted_name(title),
                edits=[edit.to_edit() for edit in planned],
                actor=person,
                origin=origin,
                client_key=client_key,
                admit_pins=NO_LIBRARY_PINS,
            )

        return await self._reads.read(
            project_id=project_id,
            person=person,
            remote=wanted.repository,
            ref=wanted.ref,
            paths=pinned_paths(pins, wanted.repository),
            keep=keep,
        )

    def _modules(
        self, version: CollectionVersionRef, pins: UpstreamModules, repository: str
    ) -> dict[str, tuple[VersionRef, OntologyModuleContent]]:
        """The module items the pins of `repository` name, by item ID. Synchronous."""
        return {pin.module: self._module(version, pin) for pin in pins_of(pins, repository)}

    def _module(
        self, version: CollectionVersionRef, pin: UpstreamModule
    ) -> tuple[VersionRef, OntologyModuleContent]:
        """The module item a pin names, as stored at `version`. Synchronous."""
        modules = searched_modules(self._context, version)
        reference = modules.stored_item(
            (ProjectItemKind.ONTOLOGY_MODULE,), ItemId.parse(pin.module)
        )
        stored = None if reference is None else modules.read_blob(reference.version)
        if reference is None or stored is None:
            raise DmwError(
                ErrorCode.INVALID_VALUE,
                f"The pins name module {pin.module} for {pin.path}, which the project does "
                "not hold.",
            )
        header = read_rdf_item_header(stored)
        return reference, OntologyModuleContent(
            kind="ontology_module",
            name=header.name,
            turtle="",
            graph=header.graph or CheckedGraph.MODEL,
        )


def _replaced(module: OntologyModuleContent, turtle: str) -> OntologyModuleContent:
    return module.model_copy(update={"turtle": turtle})
