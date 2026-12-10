"""A dataset's versions in the standards for immutable, versioned data, computed on each read
from recorded facts (K-5): the DCAT 3 catalogue beside the packages (`graphs/catalogue.py`)
and each version's accepted results as nanopublications (`graphs/nanopublications.py`).
Nothing is stored, and no package, digest or record changes.

The export issues each accepted result once per dataset: as its first version holding it
froze it, so a later version reuses the same nanopublication. A result is issued only with
the acceptance its release froze; its graphs must still have the digests frozen there.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING, final

from dmw.data.knowledge.domain.curation import CurationDecisionKind
from dmw.data.knowledge.domain.lineages import revision_base
from dmw.data.knowledge.domain.values import DatasetId
from dmw.data.knowledge.graphs.catalogue import (
    CataloguedVersion,
    NanopublicationDistribution,
    catalogue_quads,
)
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.nanopublications import (
    IssuedResult,
    Nanopublication,
    index_nanopublications,
    result_nanopublication,
)
from dmw.data.knowledge.graphs.packages import extraction_graphs, serialise_package
from dmw.kernel.digests import sha256_digest
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.rdf import canonical_trig
from dmw.kernel.refs import ResultKey

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import CurationDecision, ExtractionRecord
    from dmw.data.knowledge.domain.datasets import DatasetRelease, DatasetVersion
    from dmw.data.knowledge.graphs.packages import PackageFormat
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.datasets import Datasets
    from dmw.kernel.rdf import Iri


@dataclass(frozen=True, slots=True)
class NanopublicationExport:
    """A version's nanopublications as one canonical TriG file: the issued members and the
    indexes that list them, the root last."""

    content: bytes
    digest: str
    root_index: Iri
    issued: int
    left_out_without_statements: int
    """Accepted members without statements: they have no assertion to publish."""


@final
class DatasetPublications:
    __slots__ = ("_context", "_datasets")

    def __init__(self, context: KnowledgeContext, datasets: Datasets) -> None:
        self._context = context
        self._datasets = datasets

    async def catalogue(self, dataset_id: DatasetId, package_format: PackageFormat) -> bytes:
        """The dataset's catalogue: its versions, how they relate, and each version's
        package and nanopublication export with their checksums."""
        await self._datasets.record(dataset_id)
        versions = await self._datasets.versions_of(dataset_id)
        issuing = _Issuing(self._context, versions)
        catalogued = []
        for version in versions:
            export = await _export(version, issuing)
            catalogued.append(
                CataloguedVersion.of(
                    version,
                    NanopublicationDistribution(export.digest, export.root_index)
                    if export is not None
                    else None,
                )
            )
        return serialise_package(catalogue_quads(catalogued), package_format)

    async def nanopublications(self, version: DatasetVersion) -> NanopublicationExport:
        """The version's accepted results as nanopublications with their index; the same
        bytes every time. `dataset_member_invalid` if no member has statements."""
        release = version.release
        versions = await self._datasets.versions_of(DatasetId.parse(release.dataset_id))
        export = await _export(version, _Issuing(self._context, versions))
        if export is None:
            raise DmwError(
                ErrorCode.DATASET_MEMBER_INVALID,
                "No member of this version has statements to publish as a nanopublication.",
                details={"left_out": len(release.members), "reason": "no_statements"},
            )
        return export


async def _export(version: DatasetVersion, issuing: _Issuing) -> NanopublicationExport | None:
    """The version's export; `None` if no member has statements."""
    release = version.release
    issued: list[Nanopublication] = []
    for member in release.members:
        nanopublication = await issuing.issue(member.extraction)
        if nanopublication is not None:
            issued.append(nanopublication)
    if not issued:
        return None
    indexes = index_nanopublications(release, [unit.iri for unit in issued])
    content = canonical_trig([quad for unit in (*issued, *indexes) for quad in unit.quads])
    return NanopublicationExport(
        content=content,
        digest=sha256_digest(content),
        root_index=indexes[-1].iri,
        issued=len(issued),
        left_out_without_statements=len(release.members) - len(issued),
    )


@dataclass(slots=True)
class _Issuing:
    """What the export issues for one dataset. A result's nanopublication depends only on
    the first version that held it and on earlier versions, so one issuing serves every
    version, and a later version reuses what an earlier one issued."""

    context: KnowledgeContext
    versions: Sequence[DatasetVersion]
    releases: dict[int, DatasetRelease] = field(init=False)
    first: dict[str, int] = field(init=False)
    """Each result's first release that holds it."""
    issued: dict[str, Nanopublication | None] = field(default_factory=dict)
    records: dict[str, ExtractionRecord | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        self.releases = {version.release.number: version.release for version in self.versions}
        self.first = {}
        for number in sorted(self.releases):
            for member in self.releases[number].members:
                self.first.setdefault(member.extraction, number)

    async def issue(self, key: str) -> Nanopublication | None:
        """The nanopublication of a member of a release; `None` without statements."""
        if key in self.issued:
            return self.issued[key]
        release = self.releases[self.first[key]]
        record = await self._record(key)
        if record is None:
            raise _stored_invalid(release, "a member's extraction result is missing")
        acceptance = _frozen_acceptance(release, key)
        _check_digests(release, key, record)
        predecessor = await self._predecessor(record, self.first[key])
        nanopublication = result_nanopublication(
            IssuedResult(
                facts=record.facts,
                acceptance=acceptance,
                release=release,
                supersedes=predecessor.iri if predecessor is not None else None,
            )
        )
        self.issued[key] = nanopublication
        return nanopublication

    async def _predecessor(self, record: ExtractionRecord, number: int) -> Nanopublication | None:
        """The nanopublication of the nearest result `record` revises, along the recorded
        lineage, that an earlier release issued; proposals between are passed over, and a
        result no release accepted is never one."""
        seen: set[str] = {str(record.facts.key)}
        base = revision_base(record.facts)
        while base is not None and base not in seen:
            seen.add(base)
            if self.first.get(base, number) < number:
                issued = await self.issue(base)
                if issued is not None:
                    return issued
            found = await self._record(base)
            if found is None:
                return None
            base = revision_base(found.facts)
        return None

    async def _record(self, key: str) -> ExtractionRecord | None:
        if key not in self.records:
            self.records[key] = await self.context.records.extractions.find(ResultKey.parse(key))
        return self.records[key]


def _frozen_acceptance(release: DatasetRelease, key: str) -> CurationDecision:
    member = next(member for member in release.members if member.extraction == key)
    decision = next(
        (d for d in release.decisions if d.decision_id == member.accepted_by),
        None,
    )
    if decision is None or decision.kind is not CurationDecisionKind.ACCEPT:
        raise _stored_invalid(release, "a member has no acceptance frozen with it")
    if decision.extraction != key:
        raise _stored_invalid(release, "a member's acceptance names another result")
    return decision


def _check_digests(release: DatasetRelease, key: str, record: ExtractionRecord) -> None:
    member = next(member for member in release.members if member.extraction == key)
    digests = extraction_graphs(
        record.facts, release.mapping, KnowledgeIris(release.iri_base)
    ).digests(release.mapping)
    if (digests.assertion, digests.provenance) != (
        member.assertion_digest,
        member.provenance_digest,
    ):
        raise _stored_invalid(release, "a member's graphs no longer have their digests")


def _stored_invalid(release: DatasetRelease, reason: str) -> DmwError:
    return DmwError(
        ErrorCode.STORED_DATA_INVALID,
        f"Dataset version {release.number} cannot be published: {reason}.",
        details={"dataset_id": release.dataset_id, "version": release.number},
    )
