"""Graphs of an extraction result, the metadata graph of a dataset version, and the export
package of that version (K-3, K-5). All pure: the same records give the same bytes.

The package is built from the recorded facts, never read back from the store, because
Oxigraph canonicalises typed literals (`xsd:nonNegativeInteger` came back as `xsd:integer`).
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum, unique
from typing import TYPE_CHECKING, Final

from dmw.content.public.process import DMWP
from dmw.data.knowledge.domain.curation import CurationDecisionKind, GraphDigests
from dmw.data.knowledge.domain.datasets import licence_iri
from dmw.data.knowledge.domain.values import CurationDecisionId, DatasetId
from dmw.data.knowledge.graphs.assertions import assertion_quads
from dmw.data.knowledge.graphs.identifiers import KnowledgeIris
from dmw.data.knowledge.graphs.provenance import provenance_quads
from dmw.kernel.digests import sha256_digest
from dmw.kernel.dmw_terms import ACCEPTANCE, PROVENANCE_MAPPING, ProvenanceRole
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.rdf import (
    Iri,
    Literal,
    Quad,
    canonical_n_quads,
    canonical_trig,
)
from dmw.kernel.rdf_vocabularies import DCAT, DCTERMS, PROV, RDF_TYPE, date_time_literal
from dmw.kernel.refs import ResultKey

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.data.knowledge.domain.curation import CurationDecision
    from dmw.data.knowledge.domain.datasets import DatasetRelease
    from dmw.data.knowledge.domain.facts import ExtractionFacts
    from dmw.data.knowledge.graphs.mapping import ProvenanceMapping


@unique
class PackageFormat(StrEnum):
    N_QUADS = "nquads"
    TRIG = "trig"

    @property
    def media_type(self) -> str:
        return "application/n-quads" if self is PackageFormat.N_QUADS else "application/trig"

    @property
    def file_extension(self) -> str:
        return "nq" if self is PackageFormat.N_QUADS else "trig"


@dataclass(frozen=True, slots=True)
class ExtractionGraphs:
    """The two graphs of one extraction result."""

    assertion: tuple[Quad, ...]
    provenance: tuple[Quad, ...]

    def digests(self, mapping: ProvenanceMapping) -> GraphDigests:
        return GraphDigests(
            mapping_version=mapping.mapping_version,
            assertion=sha256_digest(canonical_n_quads(self.assertion)),
            provenance=sha256_digest(canonical_n_quads(self.provenance)),
            quads=len(set(self.assertion)) + len(set(self.provenance)),
        )


def extraction_graphs(
    facts: ExtractionFacts, mapping: ProvenanceMapping, iris: KnowledgeIris
) -> ExtractionGraphs:
    return ExtractionGraphs(
        assertion=tuple(assertion_quads(facts, mapping, iris)),
        provenance=tuple(provenance_quads(facts, iris)),
    )


def version_metadata_quads(release: DatasetRelease) -> list[Quad]:
    """The metadata graph of a dataset version: DCAT and Dublin Core metadata, its members'
    graphs, and the curation decisions that accepted them, as PROV activities."""
    iris = KnowledgeIris(release.iri_base)
    dataset_id = DatasetId.parse(release.dataset_id)
    graph = iris.dataset_version(dataset_id, release.number)
    quads: list[Quad] = []

    def add(subject: Iri, predicate: Iri, value: Iri | Literal) -> None:
        quads.append(Quad(subject, predicate, value, graph))

    metadata = release.metadata
    add(graph, RDF_TYPE, DCAT["Dataset"])
    add(graph, RDF_TYPE, PROV["Entity"])
    add(graph, DCTERMS["title"], Literal(metadata.title))
    if metadata.description:
        add(graph, DCTERMS["description"], Literal(metadata.description))
    add(graph, DCTERMS["license"], Iri(licence_iri(metadata.licence)))
    for keyword in metadata.keywords:
        add(graph, DCAT["keyword"], Literal(keyword))
    add(graph, DCTERMS["issued"], date_time_literal(release.created_at))
    creator = iris.user(UserId.parse(release.created_by))
    add(graph, DCTERMS["creator"], creator)
    add(creator, RDF_TYPE, PROV["Person"])
    add(graph, DCTERMS["isVersionOf"], iris.dataset(dataset_id))
    add(graph, DCAT["version"], Literal(str(release.number)))
    add(graph, DCTERMS["isPartOf"], iris.project(ProjectId.parse(release.project_id)))
    if release.number > 1:
        add(graph, PROV["wasRevisionOf"], iris.dataset_version(dataset_id, release.number - 1))
    if release.mapping.core_ontology is not None:
        add(graph, DCTERMS["conformsTo"], Iri(release.mapping.core_ontology.version_iri))
    add(graph, PROVENANCE_MAPPING, Literal(release.mapping.mapping_version))
    for name in release.context.graphs:
        add(graph, DCTERMS["hasPart"], Iri(name))
    for member in release.members:
        source = ResultKey.parse(member.extraction)
        add(graph, DCTERMS["hasPart"], iris.extraction(source))
        add(graph, DCTERMS["hasPart"], iris.provenance_graph(source))
        add(graph, PROV["wasDerivedFrom"], iris.extraction(source))
    for decision in release.decisions:
        for subject, predicate, value in acceptance_triples(decision, iris):
            add(subject, predicate, value)
    return quads


ACCEPTANCE_MAPPING: Final = "dmw-acceptance@2"
"""The version of a standalone acceptance graph (`acceptance_quads`), served before any
dataset release; @2 adds `rdf:type dmwp:Acceptance` (council C1) beside `acceptance_triples`,
leaving frozen dataset release metadata and nanopublication trusty URIs unchanged."""


def acceptance_triples(
    decision: CurationDecision, iris: KnowledgeIris
) -> list[tuple[Iri, Iri, Iri | Literal]]:
    """A curation decision that accepted a result, as a PROV activity of its curator: in a
    standalone acceptance graph (`acceptance_quads`), a version's metadata graph and a
    nanopublication's provenance (`nanopublications.py`)."""
    activity = iris.curation_decision(CurationDecisionId.parse(decision.decision_id))
    curator = iris.user(UserId.parse(decision.curator))
    association = iris.association(activity, ProvenanceRole.CURATOR, curator)
    return [
        (activity, RDF_TYPE, PROV["Activity"]),
        (activity, DCTERMS["type"], ACCEPTANCE),
        (activity, PROV["used"], iris.extraction(ResultKey.parse(decision.extraction))),
        (activity, PROV["endedAtTime"], date_time_literal(decision.at)),
        (activity, PROV["wasAssociatedWith"], curator),
        (curator, RDF_TYPE, PROV["Person"]),
        (activity, PROV["qualifiedAssociation"], association),
        (association, RDF_TYPE, PROV["Association"]),
        (association, PROV["agent"], curator),
        (association, PROV["hadRole"], ProvenanceRole.CURATOR.iri),
    ]


def acceptance_quads(decision: CurationDecision, iris: KnowledgeIris) -> list[Quad]:
    """An accepted result's curation decision as a named provenance graph of its own, served
    before any dataset release (statement audit gap 7). Reuses `acceptance_triples`; refuses
    a non-acceptance decision."""
    if decision.kind is not CurationDecisionKind.ACCEPT:
        raise DmwError(
            ErrorCode.INVALID_VALUE,
            "Only an acceptance decision has an acceptance provenance graph.",
            details={"decision_id": decision.decision_id, "kind": decision.kind.value},
        )
    decision_id = CurationDecisionId.parse(decision.decision_id)
    graph = iris.acceptance_provenance_graph(decision_id)
    return [
        Quad(graph, PROVENANCE_MAPPING, Literal(ACCEPTANCE_MAPPING), graph),
        Quad(iris.curation_decision(decision_id), RDF_TYPE, DMWP.term("Acceptance"), graph),
        *(Quad(s, p, o, graph) for s, p, o in acceptance_triples(decision, iris)),
    ]


def package_quads(
    release: DatasetRelease,
    members: Sequence[ExtractionFacts],
    context_quads: Sequence[Quad] = (),
) -> list[Quad]:
    """Every quad of the version's package: each member's two graphs, built with the
    version's mapping and IRI base, the model and source graphs the release names (K-10),
    and the version's metadata graph."""
    iris = KnowledgeIris(release.iri_base)
    quads = version_metadata_quads(release)
    quads.extend(context_quads)
    for facts in members:
        graphs = extraction_graphs(facts, release.mapping, iris)
        quads.extend(graphs.assertion)
        quads.extend(graphs.provenance)
    return quads


def serialise_package(quads: Sequence[Quad], package_format: PackageFormat) -> bytes:
    if package_format is PackageFormat.N_QUADS:
        return canonical_n_quads(quads)
    return canonical_trig(quads)
