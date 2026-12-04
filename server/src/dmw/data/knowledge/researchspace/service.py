"""Publishing releases to the installation's one ResearchSpace (K-13, F5).

A project's rule (module A's, read through `PublishingRules`) switches publishing on;
publishing a release then runs one recorded publication:
export the version to ResearchSpace's store, regenerate the project's pages, compose the
installation's app from every live project, and make ResearchSpace use it. Publications
run one at a time, so two never compose at once.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.data.knowledge.domain.exports import ExportProblem, ExportState
from dmw.data.knowledge.domain.values import DatasetId, PublicationId
from dmw.data.knowledge.researchspace.domain import (
    PUBLICATION_STATE_MACHINE,
    Publication,
    PublicationEvent,
    PublicationState,
)
from dmw.data.knowledge.researchspace.ports import ReleaseInput
from dmw.data.knowledge.services.exports import unchecked
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.datasets import DatasetVersion
    from dmw.data.knowledge.researchspace.ports import (
        ProjectFolder,
        PublishingRules,
        ResearchSpaceConfigurator,
        ResearchSpaceRuntime,
        RuntimeStatus,
    )
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.datasets import Datasets
    from dmw.data.knowledge.services.exports import Exports
    from dmw.kernel.config import ResearchSpaceSettings
    from dmw.kernel.ids import UserId


@dataclass(frozen=True, slots=True)
class PublishingView:
    """Whether a project can publish to ResearchSpace, and what it shows there."""

    available: bool
    """The installation has a ResearchSpace."""
    publishes: bool
    live: Publication | None
    """The release ResearchSpace shows for the project, while it publishes."""


@dataclass(frozen=True, slots=True, kw_only=True)
class ResearchSpaceParts:
    settings: ResearchSpaceSettings
    configurator: ResearchSpaceConfigurator
    runtime: ResearchSpaceRuntime


@final
class ResearchSpacePublishing:
    __slots__ = ("_context", "_datasets", "_exports", "_lock", "_parts", "_rules")

    def __init__(
        self,
        context: KnowledgeContext,
        datasets: Datasets,
        exports: Exports,
        parts: ResearchSpaceParts,
    ) -> None:
        self._context = context
        self._datasets = datasets
        self._exports = exports
        self._parts = parts
        self._lock = asyncio.Lock()
        self._rules: PublishingRules | None = None

    def attach_rules(self, rules: PublishingRules) -> None:
        """Module A's rules, once module A exists: module D is built first."""
        self._rules = rules

    @property
    def rules(self) -> PublishingRules:
        if self._rules is None:
            raise DmwError(
                ErrorCode.INTERNAL_ERROR, "ResearchSpace publishing has no project rules."
            )
        return self._rules

    @property
    def available(self) -> bool:
        return self._parts.settings.configured

    async def view(self, project_id: ProjectId) -> PublishingView:
        publishes = await self.rules.publishes(str(project_id))
        live = (
            await self._context.records.publications.latest_published(project_id)
            if publishes
            else None
        )
        return PublishingView(available=self.available, publishes=publishes, live=live)

    async def status(self) -> RuntimeStatus | None:
        return await self._parts.runtime.status() if self.available else None

    async def rule_changed(self, project_id: ProjectId) -> None:
        """Module A recorded the project's `publish_to_researchspace`. If ResearchSpace holds
        the project's pages, or held them before, the app is composed and applied again, so
        they appear or go at once; the project's graphs stay in the store."""
        if not self.available:
            return
        async with self._lock:
            if self._parts.configurator.folder_of(str(project_id)) is None:
                return
            configuration = await self._parts.configurator.compose(await self._live_folders())
            await self._parts.runtime.apply_configuration(configuration)

    async def require_publishing(self, project_id: ProjectId) -> None:
        """Return if the project's releases may go to ResearchSpace: the installation has one
        (`researchspace_not_configured`) and the project's rule publishes there
        (`researchspace_not_enabled`). Asked again by `export_release`, and before a release
        is asked to go there, so none is made only to fail its publication."""
        self._require_available()
        if not await self.rules.publishes(str(project_id)):
            raise DmwError(
                ErrorCode.RESEARCHSPACE_NOT_ENABLED,
                "This project does not publish to ResearchSpace; a project administrator "
                "can switch it on in the project's settings.",
                details={"project_id": str(project_id)},
            )

    async def export_release(self, version: DatasetVersion, actor: UserId) -> Publication:
        """ADR-0026's `export_release` to the installation's ResearchSpace: put the version
        there. The record says who asked, when, for which release, and how far it came; a
        failed publication can simply be repeated, since every step overwrites. Idempotent
        by ADR-0026's key (release and target): a release ResearchSpace already shows
        returns that publication. Built provisionally, awaiting ADR-0026 slice 3: its route
        becomes a step adapter, then is removed."""
        release = version.release
        project_id = ProjectId.parse(release.project_id)
        await self.require_publishing(project_id)
        if not version.checks_passed:
            raise unchecked(version)
        async with self._lock:
            live = await self._context.records.publications.latest_published(project_id)
            if live is not None and (live.dataset_id, live.version) == (
                release.dataset_id,
                release.number,
            ):
                return live
            return await self._run(version, actor)

    async def _run(self, version: DatasetVersion, actor: UserId) -> Publication:
        parts = self._parts
        release = version.release
        record = Publication(
            publication_id=str(PublicationId.generate()),
            project_id=release.project_id,
            dataset_id=release.dataset_id,
            version=release.number,
            state=PublicationState.REQUESTED,
            requested_by=str(actor),
            requested_at=self._context.now(),
            finished_at=None,
            export_id=None,
            configuration_digest=None,
            problem=None,
        )
        await self._context.records.publications.insert(record)
        record = await self._move(record, PublicationEvent.EXPORT)
        package = await self._datasets.export_package(version)
        try:
            export = await self._exports.push(
                version, target_id=parts.settings.export_target, actor=actor, package=package
            )
        except DmwError as error:
            return await self._fail(record, ExportProblem.of(error))
        record = record.model_copy(update={"export_id": export.export_id})
        if export.state is not ExportState.SUCCEEDED:
            return await self._fail(record, export.problem)
        record = await self._move(record, PublicationEvent.CONFIGURE)
        staged: ProjectFolder | None = None
        try:
            staged = await parts.configurator.generate(
                self._release_input(version, package.n_quads)
            )
            others = [f for f in await self._live_folders() if f.project_key != staged.project_key]
            configuration = await parts.configurator.compose([*others, staged])
            record = await self._move(
                record.model_copy(update={"configuration_digest": configuration.digest}),
                PublicationEvent.APPLY,
            )
            await parts.runtime.apply_configuration(configuration)
        except DmwError as error:
            if staged is not None:
                await parts.configurator.discard(staged)
            return await self._fail(record, ExportProblem.of(error))
        await parts.configurator.promote(staged)
        return await self._move(record, PublicationEvent.PUBLISH)

    async def list_of(self, version: DatasetVersion) -> list[Publication]:
        release = version.release
        return await self._context.records.publications.list_of_version(
            DatasetId.parse(release.dataset_id), release.number
        )

    async def list_of_project(self, project_id: ProjectId) -> list[Publication]:
        return await self._context.records.publications.list_of_project(project_id)

    async def recover(self) -> None:
        """At startup: a publication a stopped server left open failed; publishing again
        repeats every step."""
        interrupted = ExportProblem(
            code=ErrorCode.RESEARCHSPACE_INTERRUPTED.identifier,
            detail="The server stopped during this publication; publish the release again.",
            details={},
        )
        for record in await self._context.records.publications.list_open():
            await self._fail(record, interrupted)

    async def _live_folders(self) -> list[ProjectFolder]:
        folders: list[ProjectFolder] = []
        for project_key in sorted(await self.rules.publishing_projects()):
            folder = self._parts.configurator.folder_of(project_key)
            if folder is not None:
                folders.append(folder)
        return folders

    def _release_input(self, version: DatasetVersion, package: bytes) -> ReleaseInput:
        release = version.release
        iris = self._context.iris
        documents = {
            iris.item_version(VersionRef.parse(text)).value for text in release.context.documents
        }
        return ReleaseInput(
            project_key=release.project_id,
            publication=iris.dataset_version(
                DatasetId.parse(release.dataset_id), release.number
            ).value,
            package=package,
            model_graphs=tuple(graph for graph in release.context.graphs if graph not in documents),
            shapes=tuple(
                (shapes.graph, shapes.file)
                for shapes in self._parts.settings.separately_supplied_shapes
                if shapes.project_id == release.project_id
            ),
        )

    async def _move(
        self, record: Publication, event: PublicationEvent, problem: ExportProblem | None = None
    ) -> Publication:
        state = PUBLICATION_STATE_MACHINE.apply(record.state, event)
        finished = state in (PublicationState.PUBLISHED, PublicationState.FAILED)
        changed = record.model_copy(
            update={
                "state": state,
                "finished_at": self._context.now() if finished else None,
                "problem": problem,
            }
        )
        return await self._context.records.publications.transition(record, event, changed)

    async def _fail(self, record: Publication, problem: ExportProblem | None) -> Publication:
        return await self._move(record, PublicationEvent.FAIL, problem)

    def _require_available(self) -> None:
        if not self.available:
            raise DmwError(
                ErrorCode.RESEARCHSPACE_NOT_CONFIGURED,
                "ResearchSpace is not configured on this installation.",
                details={"setting": self._parts.settings.missing_setting},
            )
