"""The catalogue of one dataset: how its versions relate, stated beside their packages (K-5;
ontology audit F38, decided by the orchestrator on 10 Dec 2026).

A pure function of records DMW already holds: each version's number, IRI base and package
digest. Nothing is stored and no package changes: the version relations are not in the
packages, whose bytes and stored digests stay as they are. As DCAT 3 does (section 11):

- the dataset is a `dcat:Dataset` that `dcat:hasVersion` each of its versions;
- each version is a `dcat:Dataset` with its `dcat:version` and `dcat:previousVersion` (its
  direct predecessor); DCAT 3 declares both version relations equivalent to PAV's;
- each version's package is its `dcat:Distribution`, canonical N-Quads, reached at the
  version's IRI, with the package's digest as its `spdx:checksum` (the SPDX terms DCAT 3
  reuses), so a reader can tie the description to the immutable bytes.

No `dcat:hasCurrentVersion` (audit Q12): which version is current depends on when you ask.
Each version is named under its own IRI base, as its package names it. The graph states its
own mapping version; a changed catalogue gets a new one.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.data.knowledge.domain.values import DatasetId
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.kernel.dmw_terms import PROVENANCE_MAPPING
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import DCAT, RDF_TYPE, SPDX, XSD

if TYPE_CHECKING:
    from collections.abc import Iterable

    from dmw.data.knowledge.domain.datasets import DatasetVersion

CATALOGUE_MAPPING: Final = "dmw-dataset-catalogue@1"
N_QUADS_MEDIA_TYPE: Final = Iri("http://www.iana.org/assignments/media-types/application/n-quads")
"""IANA's media type IRI, as DCAT 3's examples name media types."""
_SHA256_PREFIX: Final = "sha256:"


@dataclass(frozen=True, slots=True)
class CataloguedVersion:
    """What the catalogue reads of one dataset version."""

    dataset_id: DatasetId
    number: int
    iri_base: str
    package_digest: str
    """`sha256:<hex>` of the version's canonical N-Quads package."""

    @classmethod
    def of(cls, version: DatasetVersion) -> CataloguedVersion:
        release = version.release
        return cls(
            dataset_id=DatasetId.parse(release.dataset_id),
            number=release.number,
            iri_base=release.iri_base,
            package_digest=version.package_digest,
        )

    @property
    def iri(self) -> Iri:
        return KnowledgeIris(self.iri_base).dataset_version(self.dataset_id, self.number)

    @property
    def dataset(self) -> Iri:
        return KnowledgeIris(self.iri_base).dataset(self.dataset_id)


def catalogue_quads(versions: Iterable[CataloguedVersion]) -> list[Quad]:
    """The catalogue of one dataset's versions, in the graph below the dataset under its
    newest version's IRI base; none if it has no version yet."""
    ordered = sorted(versions, key=lambda version: version.number)
    if not ordered:
        return []
    newest = ordered[-1]
    graph = KnowledgeIris(newest.iri_base).dataset_catalogue(newest.dataset_id)
    quads: list[Quad] = []

    def add(subject: Iri, predicate: Iri, value: Iri | Literal) -> None:
        quads.append(Quad(subject, predicate, value, graph))

    add(graph, PROVENANCE_MAPPING, Literal(CATALOGUE_MAPPING))
    by_number = {version.number: version for version in ordered}
    for version in ordered:
        add(version.dataset, RDF_TYPE, DCAT["Dataset"])
        add(version.dataset, DCAT["hasVersion"], version.iri)
        add(version.iri, RDF_TYPE, DCAT["Dataset"])
        add(version.iri, DCAT["version"], Literal(str(version.number)))
        previous = by_number.get(version.number - 1)
        if previous is not None:
            add(version.iri, DCAT["previousVersion"], previous.iri)
        for subject, predicate, value in _package_distribution(version):
            add(subject, predicate, value)
    return quads


def _package_distribution(version: CataloguedVersion) -> list[tuple[Iri, Iri, Iri | Literal]]:
    """The version's package as its distribution, with the stored digest as its checksum."""
    iris = KnowledgeIris(version.iri_base)
    package = iris.dataset_package(version.dataset_id, version.number)
    checksum = package.child("checksum")
    hex_digest = version.package_digest.removeprefix(_SHA256_PREFIX)
    return [
        (version.iri, DCAT["distribution"], package),
        (package, RDF_TYPE, DCAT["Distribution"]),
        (package, DCAT["mediaType"], N_QUADS_MEDIA_TYPE),
        (package, DCAT["accessURL"], version.iri),
        (package, SPDX["checksum"], checksum),
        (checksum, RDF_TYPE, SPDX["Checksum"]),
        (checksum, SPDX["algorithm"], SPDX["checksumAlgorithm_sha256"]),
        (checksum, SPDX["checksumValue"], Literal(hex_digest, XSD["hexBinary"])),
    ]
