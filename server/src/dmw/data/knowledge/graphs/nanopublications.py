"""Accepted results as nanopublications, and a dataset version's members as nanopublication
indexes (K-5; the owner's choice of 10 Dec 2026, investigation option (a)). Pure: the same
records give the same bytes, so a release exports the same file every time.

An additional representation beside the packages: the result's own two graphs, their
digests and the packages stay as they are. Each nanopublication follows the Nanopublication
Guidelines: a head graph that names exactly its assertion, provenance and publication
information graphs, all four named below the nanopublication, which is a trusty URI
(module RA, `trusty_uris.py`). It is unsigned and published nowhere.

- The assertion graph holds the result's assertion triples as DMW wrote them, with DMW's
  entity IRIs and source references.
- The provenance graph holds the result's provenance as DMW wrote it, the assertion's
  `prov:wasDerivedFrom` the original result, and the recorded curation decision that
  accepted it. Approval is never inferred from generation: a result is issued only with its
  acceptance frozen in a release.
- The publication information is fixed before hashing: created at the frozen event of the
  first version of the dataset that held the result, by the project, under that version's
  recorded licence, with the export profile's version; `npx:supersedes` names the issued
  nanopublication of the accepted predecessor, if the export issued one.

An index (`npx:NanopubIndex`) lists exactly the version's issued members; above
`MAXIMUM_INDEX_ENTRIES` the root lists subindexes, each a complete index of a part.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final

from dmw.data.knowledge.domain.datasets import licence_iri
from dmw.data.knowledge.domain.values import DatasetId
from dmw.data.knowledge.graphs.assertions import assertion_quads
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.packages import acceptance_triples
from dmw.data.knowledge.graphs.provenance import provenance_quads
from dmw.data.knowledge.graphs.trusty_uris import PLACEHOLDER, made_trusty
from dmw.kernel.dmw_terms import PROVENANCE_MAPPING
from dmw.kernel.ids import ProjectId
from dmw.kernel.rdf import Iri, Literal, Quad
from dmw.kernel.rdf_vocabularies import DCTERMS, NP, NPX, PROV, RDF_TYPE, date_time_literal

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import CurationDecision
    from dmw.data.knowledge.domain.datasets import DatasetRelease
    from dmw.data.knowledge.domain.facts import ExtractionFacts

EXPORT_PROFILE: Final = "dmw-nanopublications@1"
MAXIMUM_INDEX_ENTRIES: Final = 1000
"""Direct elements and subindexes of one index, as the reference implementation allows."""

type Triple = tuple[Iri, Iri, Iri | Literal]


@dataclass(frozen=True, slots=True)
class Nanopublication:
    iri: Iri
    quads: tuple[Quad, ...]


@dataclass(frozen=True, slots=True)
class IssuedResult:
    """One accepted result as the export issues it."""

    facts: ExtractionFacts
    acceptance: CurationDecision
    """The decision that accepted it, as its first release froze it."""
    release: DatasetRelease
    """The first version of the dataset that held it: its mapping, IRI base, time, licence."""
    supersedes: Iri | None
    """The issued nanopublication of the accepted result it corrects, if there is one."""


@dataclass(frozen=True, slots=True)
class _Graphs:
    nanopublication: Iri
    head: Iri
    assertion: Iri
    provenance: Iri
    publication_info: Iri

    @classmethod
    def under(cls, dataset: Iri) -> _Graphs:
        """The graphs of a nanopublication still to be hashed, named below the dataset."""
        nanopublication = dataset.child("nanopubs", PLACEHOLDER)
        return cls(
            nanopublication=nanopublication,
            head=nanopublication.child("Head"),
            assertion=nanopublication.child("assertion"),
            provenance=nanopublication.child("provenance"),
            publication_info=nanopublication.child("pubinfo"),
        )


def result_nanopublication(issued: IssuedResult) -> Nanopublication | None:
    """The result's nanopublication; `None` for a result without statements, which has no
    assertion to publish."""
    release = issued.release
    iris = KnowledgeIris(release.iri_base)
    statements = assertion_quads(issued.facts, release.mapping, iris)
    if not statements:
        return None
    graphs = _Graphs.under(iris.dataset(DatasetId.parse(release.dataset_id)))
    result = iris.extraction(issued.facts.key)
    provenance: list[Triple] = [
        *((q.subject, q.predicate, q.object) for q in provenance_quads(issued.facts, iris)),
        (graphs.assertion, PROV["wasDerivedFrom"], result),
        *acceptance_triples(issued.acceptance, iris),
    ]
    information = _publication_information(graphs.nanopublication, release)
    if issued.supersedes is not None:
        information.append((graphs.nanopublication, NPX["supersedes"], issued.supersedes))
    return _trusty(
        graphs,
        [(q.subject, q.predicate, q.object) for q in statements],
        provenance,
        information,
    )


def index_nanopublications(
    release: DatasetRelease, members: Sequence[Iri]
) -> tuple[Nanopublication, ...]:
    """The version's indexes, the root last: the root lists `members`, or, above
    `MAXIMUM_INDEX_ENTRIES`, subindexes that each list a part of them in order."""
    if len(members) <= MAXIMUM_INDEX_ENTRIES:
        return (_index(release, NPX["includesElement"], members, None),)
    parts = [
        members[start : start + MAXIMUM_INDEX_ENTRIES]
        for start in range(0, len(members), MAXIMUM_INDEX_ENTRIES)
    ]
    subindexes = tuple(
        _index(release, NPX["includesElement"], part, (number, len(parts)))
        for number, part in enumerate(parts, start=1)
    )
    root = _index(release, NPX["includesSubindex"], [index.iri for index in subindexes], None)
    return (*subindexes, root)


def _index(
    release: DatasetRelease,
    relation: Iri,
    entries: Sequence[Iri],
    part: tuple[int, int] | None,
) -> Nanopublication:
    iris = KnowledgeIris(release.iri_base)
    dataset_id = DatasetId.parse(release.dataset_id)
    graphs = _Graphs.under(iris.dataset(dataset_id))
    title = f"{release.metadata.title}, version {release.number}"
    if part is not None:
        title += f", part {part[0]} of {part[1]}"
    information = _publication_information(graphs.nanopublication, release)
    information.append((graphs.nanopublication, RDF_TYPE, NPX["NanopubIndex"]))
    information.append((graphs.nanopublication, DCTERMS["title"], Literal(title)))
    version = iris.dataset_version(dataset_id, release.number)
    return _trusty(
        graphs,
        [(graphs.nanopublication, relation, entry) for entry in entries],
        [(graphs.assertion, PROV["wasDerivedFrom"], version)],
        information,
    )


def _publication_information(nanopublication: Iri, release: DatasetRelease) -> list[Triple]:
    iris = KnowledgeIris(release.iri_base)
    return [
        (nanopublication, DCTERMS["created"], date_time_literal(release.created_at)),
        (nanopublication, DCTERMS["creator"], iris.project(ProjectId.parse(release.project_id))),
        (nanopublication, DCTERMS["license"], Iri(licence_iri(release.metadata.licence))),
        (nanopublication, PROVENANCE_MAPPING, Literal(EXPORT_PROFILE)),
    ]


def _trusty(
    graphs: _Graphs,
    assertion: Sequence[Triple],
    provenance: Sequence[Triple],
    information: Sequence[Triple],
) -> Nanopublication:
    head: list[Triple] = [
        (graphs.nanopublication, RDF_TYPE, NP["Nanopublication"]),
        (graphs.nanopublication, NP["hasAssertion"], graphs.assertion),
        (graphs.nanopublication, NP["hasProvenance"], graphs.provenance),
        (graphs.nanopublication, NP["hasPublicationInfo"], graphs.publication_info),
    ]
    quads = [
        Quad(subject, predicate, value, graph)
        for graph, triples in (
            (graphs.head, head),
            (graphs.assertion, assertion),
            (graphs.provenance, provenance),
            (graphs.publication_info, information),
        )
        for subject, predicate, value in triples
    ]
    code, trusty = made_trusty(quads, graphs.nanopublication)
    return Nanopublication(
        iri=Iri(graphs.nanopublication.value.replace(PLACEHOLDER, code)),
        quads=tuple(dict.fromkeys(trusty)),
    )
