"""Datasets and their immutable versions, and the byte-stable package of a version (K-5)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, final

from dmw.data.knowledge.domain.curation import CurationState
from dmw.data.knowledge.domain.datasets import (
    DatasetMember,
    DatasetRecord,
    DatasetRelease,
    DatasetVersion,
    ReleaseContext,
)
from dmw.data.knowledge.domain.lineages import accepted_head, lineage_of
from dmw.data.knowledge.domain.result_keys import ResultKey, ResultReference
from dmw.data.knowledge.domain.values import DatasetId
from dmw.data.knowledge.exporters.ports import ExportPackage
from dmw.data.knowledge.graphs.packages import (
    PackageFormat,
    package_quads,
    serialise_package,
)
from dmw.data.knowledge.services.release_sources import build_context, context_of
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import Iri, canonical_n_quads

if TYPE_CHECKING:
    from collections.abc import Sequence

    from pydantic import JsonValue

    from dmw.data.knowledge.domain.curation import CurationDecision, ExtractionRecord
    from dmw.data.knowledge.domain.datasets import DatasetMetadata
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.kernel.ids import ProjectId, UserId
    from dmw.kernel.rdf import Quad

DATASET_RESOURCE_KIND: Final = "dataset"
VERSION_RESOURCE_KIND: Final = "dataset_version"


@dataclass(frozen=True, slots=True)
class DatasetView:
    record: DatasetRecord
    versions: tuple[DatasetVersion, ...]
    """Newest first."""


@final
class Datasets:
    __slots__ = ("_context",)

    def __init__(self, context: KnowledgeContext) -> None:
        self._context = context

    async def create(
        self, project_id: ProjectId, metadata: DatasetMetadata, actor: UserId
    ) -> DatasetRecord:
        now = self._context.now()
        record = DatasetRecord(
            dataset_id=str(DatasetId.generate()),
            project_id=str(project_id),
            metadata=metadata,
            created_by=str(actor),
            created_at=now,
            updated_at=now,
            latest_version=0,
        )
        await self._context.records.datasets.insert(record)
        return record

    async def update(self, dataset_id: DatasetId, metadata: DatasetMetadata) -> DatasetRecord:
        """New metadata for the next version; existing versions keep theirs."""
        updated = await self._context.records.datasets.update_metadata(
            dataset_id, metadata, self._context.now()
        )
        if updated is None:
            raise _dataset_not_found(dataset_id)
        return updated

    async def record(self, dataset_id: DatasetId) -> DatasetRecord:
        found = await self._context.records.datasets.find(dataset_id)
        if found is None:
            raise _dataset_not_found(dataset_id)
        return found

    async def view(self, dataset_id: DatasetId) -> DatasetView:
        record = await self.record(dataset_id)
        versions = await self._context.records.versions.list_of(dataset_id)
        return DatasetView(record=record, versions=tuple(versions))

    async def list_of_project(self, project_id: ProjectId) -> list[DatasetRecord]:
        return await self._context.records.datasets.list_of_project(project_id)

    async def create_version(
        self,
        dataset_id: DatasetId,
        *,
        members: Sequence[ResultReference],
        expected_latest_version: int,
        actor: UserId,
    ) -> DatasetVersion:
        """Freeze these accepted results, the dataset's metadata, the mapping and the IRI
        base into the next version. `dataset_version_conflict` if another version came
        first; `dataset_member_invalid` for a member that is not an accepted result of the
        dataset's project or for multiple revisions of one lineage."""
        context = self._context
        dataset = await self.record(dataset_id)
        latest = await context.records.versions.latest_number(dataset_id)
        if latest != expected_latest_version:
            raise _version_conflict(latest)
        records = await self._members(dataset, members)
        sources = context.release_sources.attached
        release_context = ReleaseContext()
        context_quads: list[Quad] = []
        if sources is not None:
            context_quads, release_context = await build_context(
                sources, context_of([record.facts for record in records]), context.iris
            )
        release = DatasetRelease(
            dataset_id=dataset.dataset_id,
            number=latest + 1,
            project_id=dataset.project_id,
            metadata=dataset.metadata,
            members=tuple(_member(record) for record in records),
            decisions=tuple(_acceptance(record) for record in records),
            mapping=context.mapping_for(dataset.project_id),
            iri_base=context.iris.base.value,
            created_by=str(actor),
            created_at=context.now(),
            context=release_context,
        )
        quads = package_quads(release, [record.facts for record in records], context_quads)
        unique = len(set(quads))
        if unique > context.policy.maximum_package_quads:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "This dataset version would hold more quads than allowed.",
                details={
                    "quads": unique,
                    "setting": "data.knowledge.maximum_package_quads",
                },
            )
        version = DatasetVersion(
            release=release,
            package_digest=sha256_digest(canonical_n_quads(quads)),
            package_quads=unique,
        )
        # The version's insert is the commit point (datasets_mongo.py).
        if not await context.records.versions.insert(version):
            raise _version_conflict(await context.records.versions.latest_number(dataset_id))
        await context.records.datasets.note_version(dataset_id, release.number, context.now())
        return version

    async def version(self, dataset_id: DatasetId, number: int) -> DatasetVersion:
        found = await self._context.records.versions.find(dataset_id, number)
        if found is None:
            raise DmwError(
                ErrorCode.RESOURCE_NOT_FOUND,
                "This dataset has no version with this number.",
                details={
                    "resource_kind": VERSION_RESOURCE_KIND,
                    "dataset_id": str(dataset_id),
                    "version": number,
                },
            )
        return found

    async def package(self, version: DatasetVersion, package_format: PackageFormat) -> bytes:
        """The version's package in `package_format`; always the bytes its digest names."""
        quads = await self._verified_quads(version)
        return serialise_package(quads, package_format)

    async def export_package(self, version: DatasetVersion) -> ExportPackage:
        quads = await self._verified_quads(version)
        by_graph: dict[Iri, list[Quad]] = defaultdict(list)
        for quad in quads:
            by_graph[quad.graph].append(quad)
        release = version.release
        return ExportPackage(
            file_stem=f"{release.dataset_id}-v{release.number}",
            graphs={graph: tuple(graph_quads) for graph, graph_quads in by_graph.items()},
            n_quads=serialise_package(quads, PackageFormat.N_QUADS),
            trig=serialise_package(quads, PackageFormat.TRIG),
        )

    async def _verified_quads(self, version: DatasetVersion) -> list[Quad]:
        release = version.release
        records = await self._context.records.extractions.find_many(
            [_source(member.extraction) for member in release.members]
        )
        by_source = {str(record.facts.key): record for record in records}
        missing = [m.extraction for m in release.members if m.extraction not in by_source]
        if missing:
            raise _stored_invalid(version, "a member's extraction result is missing")
        quads = package_quads(
            release,
            [by_source[member.extraction].facts for member in release.members],
            await self._context_quads(version),
        )
        if sha256_digest(canonical_n_quads(quads)) != version.package_digest:
            raise _stored_invalid(version, "the package no longer has its digest")
        return quads

    async def _context_quads(self, version: DatasetVersion) -> list[Quad]:
        """The release's model and source graphs, rebuilt from the exact versions it names."""
        release = version.release
        if not release.context.graphs:
            return []
        sources = self._context.release_sources.attached
        if sources is None:
            raise _stored_invalid(version, "module B's model and source graphs are not available")
        quads, rebuilt = await build_context(sources, release.context, self._context.iris)
        if rebuilt.graphs != release.context.graphs:
            raise _stored_invalid(version, "the model and source graphs no longer match")
        return quads

    async def _members(
        self, dataset: DatasetRecord, members: Sequence[ResultReference]
    ) -> list[ExtractionRecord]:
        unique = sorted({str(member) for member in members})
        limit = self._context.policy.maximum_members_per_version
        if not unique or len(unique) > limit:
            raise DmwError(
                ErrorCode.DATASET_MEMBER_INVALID,
                f"A dataset version has 1 to {limit} members.",
                details={
                    "members": len(unique),
                    "setting": "data.knowledge.maximum_members_per_version",
                },
            )
        found = {
            str(record.facts.key): record
            for record in await self._context.records.extractions.find_many(
                [_source(text) for text in unique]
            )
        }
        problems: list[JsonValue] = []
        by_lineage: dict[str, list[str]] = defaultdict(list)
        for text in unique:
            record = found.get(text)
            if record is None or record.facts.project_id != dataset.project_id:
                problems.append({"extraction": text, "reason": "not_found"})
            elif record.state is not CurationState.ACCEPTED:
                problems.append({"extraction": text, "reason": record.state.value})
            else:
                by_lineage[lineage_of(record.facts) or str(record.facts.source)].append(text)
        explanation = [
            "Only accepted extraction results of the dataset's project can be members. "
            "Choose at most one revision per lineage."
        ]
        for lineage, sources in sorted(by_lineage.items()):
            if len(sources) < 2:
                continue
            head = accepted_head(await self._context.records.extractions.list_of_lineage(lineage))
            head_source = str(head.facts.key) if head is not None else None
            problems.append(
                {
                    "lineage": lineage,
                    "reason": "multiple_revisions",
                    "members": [*sources],
                    "accepted_head": head_source,
                }
            )
            explanation.append(
                f"Lineage {lineage}: members {', '.join(sources)}; "
                f"current accepted head: {head_source or 'none'}."
            )
        if problems:
            raise DmwError(
                ErrorCode.DATASET_MEMBER_INVALID,
                " ".join(explanation),
                details={"problems": problems},
            )
        return [found[text] for text in unique]


def _member(record: ExtractionRecord) -> DatasetMember:
    return DatasetMember(
        extraction=str(record.facts.key),
        assertion_digest=record.digests.assertion,
        provenance_digest=record.digests.provenance,
        accepted_by=_acceptance(record).decision_id,
    )


def _acceptance(record: ExtractionRecord) -> CurationDecision:
    acceptance = record.acceptance
    if acceptance is None:
        raise DmwError(ErrorCode.STORED_DATA_INVALID, "An accepted result has no acceptance.")
    return acceptance


def _source(text: str) -> ResultKey:
    return ResultKey.parse(text)


def _dataset_not_found(dataset_id: DatasetId) -> DmwError:
    return DmwError(
        ErrorCode.RESOURCE_NOT_FOUND,
        "No dataset has this ID.",
        details={"resource_kind": DATASET_RESOURCE_KIND, "dataset_id": str(dataset_id)},
    )


def _version_conflict(latest: int) -> DmwError:
    return DmwError(
        ErrorCode.DATASET_VERSION_CONFLICT,
        "The dataset has another latest version than expected; read it again.",
        details={"latest_version": latest},
    )


def _stored_invalid(version: DatasetVersion, reason: str) -> DmwError:
    return DmwError(
        ErrorCode.STORED_DATA_INVALID,
        f"Dataset version {version.release.number} cannot be served: {reason}.",
        details={"dataset_id": version.release.dataset_id, "version": version.release.number},
    )
