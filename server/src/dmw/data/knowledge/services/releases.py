"""Releasing from the Ontology page (K-12, F2). A project's datasets are its release series:
the first release creates the dataset, every later one is the next version of the dataset
changed most recently.

`release_dataset` is ADR-0026's effect of the same name, on D4's `check_release`; built
provisionally, awaiting ADR-0026 slice 3: its route becomes a step adapter, then is
removed."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import TYPE_CHECKING, final

from dmw.data.knowledge.domain.values import DatasetId
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from dmw.data.knowledge.domain.datasets import DatasetMetadata, DatasetVersion
    from dmw.data.knowledge.researchspace.domain import Publication
    from dmw.data.knowledge.researchspace.service import ResearchSpacePublishing
    from dmw.data.knowledge.services.datasets import Datasets, VersionRequest
    from dmw.kernel.ids import ProjectId


@dataclass(frozen=True, slots=True)
class ReleaseView:
    """One release with its state in ResearchSpace."""

    version: DatasetVersion
    publication: Publication | None
    """Its newest publication."""
    live: bool
    """ResearchSpace shows this release for the project now."""


@final
class Releases:
    __slots__ = ("_datasets", "_researchspace", "_series_locks")

    def __init__(self, datasets: Datasets, researchspace: ResearchSpacePublishing) -> None:
        self._datasets = datasets
        self._researchspace = researchspace
        self._series_locks: dict[str, asyncio.Lock] = {}
        """One per project: two first releases at once make one series (one server process)."""

    async def release_dataset(
        self,
        project_id: ProjectId,
        *,
        metadata: DatasetMetadata,
        request: VersionRequest,
    ) -> DatasetVersion:
        """The project's next release with this metadata, after `check_release` (D4).
        `expected_latest_version` is 0 for the first release. A refused release changes
        nothing: no dataset is created and no metadata changes.

        Idempotent by ADR-0026's key (dataset, expected latest version, members): asked
        again after it happened, it returns the version made then."""
        async with self._series_locks.setdefault(str(project_id), asyncio.Lock()):
            return await self._release(project_id, metadata, request)

    async def _release(
        self, project_id: ProjectId, metadata: DatasetMetadata, request: VersionRequest
    ) -> DatasetVersion:
        datasets = self._datasets
        series = await datasets.list_of_project(project_id)
        if not series:
            return await datasets.freeze(
                datasets.new_record(project_id, metadata, request.actor), request, stored=False
            )
        current = series[0]
        try:
            version = await datasets.freeze(
                current.model_copy(update={"metadata": metadata}), request, stored=True
            )
        except DmwError as error:
            made = await self._made_already(current.dataset_id, request, error)
            if made is None:
                raise
            return made
        if current.metadata != metadata:
            await datasets.update(DatasetId.parse(current.dataset_id), metadata)
        return version

    async def _made_already(
        self, dataset_id: str, request: VersionRequest, error: DmwError
    ) -> DatasetVersion | None:
        """The version this exact request made before, if a version conflict is that."""
        if error.code is not ErrorCode.DATASET_VERSION_CONFLICT:
            return None
        number = request.expected_latest_version + 1
        for version in await self._datasets.versions_of(DatasetId.parse(dataset_id)):
            if version.release.number == number:
                members = {member.extraction for member in version.release.members}
                return version if members == {str(member) for member in request.members} else None
        return None

    async def list_of(self, project_id: ProjectId) -> list[ReleaseView]:
        """The project's releases, newest first."""
        records, publications, setting = await asyncio.gather(
            self._datasets.list_of_project(project_id),
            self._researchspace.list_of_project(project_id),
            self._researchspace.view(project_id),
        )
        newest: dict[tuple[str, int], Publication] = {}
        for publication in publications:
            newest.setdefault((publication.dataset_id, publication.version), publication)
        live = setting.live
        shown = (live.dataset_id, live.version) if live is not None else None
        versions = await asyncio.gather(
            *(self._datasets.versions_of(DatasetId.parse(record.dataset_id)) for record in records)
        )
        views = [
            ReleaseView(
                version=version,
                publication=newest.get((version.release.dataset_id, version.release.number)),
                live=(version.release.dataset_id, version.release.number) == shown,
            )
            for of_dataset in versions
            for version in of_dataset
        ]
        return sorted(views, key=lambda view: view.version.release.created_at, reverse=True)
