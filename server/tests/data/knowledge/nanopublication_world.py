"""A fictional dataset with released versions, read by `DatasetPublications` through
stand-ins for the records and the dataset service, and a structural check of a
nanopublication by the Nanopublication Guidelines. All data is fictional."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Final, cast

from dmw.data import (
    CurationDecision,
    CurationDecisionKind,
    CurationState,
    DatasetMember,
    DatasetMetadata,
    DatasetRelease,
    DatasetVersion,
    ExtractionRecord,
    KnowledgeIris,
    load_provenance_mapping,
)
from dmw.data.knowledge.domain.values import CurationDecisionId
from dmw.data.knowledge.graphs.packages import extraction_graphs, package_quads
from dmw.data.knowledge.graphs.trusty_uris import ARTIFACT_CODE, PLACEHOLDER, artifact_code
from dmw.data.knowledge.services.publications import DatasetPublications
from dmw.kernel.digests import sha256_digest
from dmw.kernel.rdf import Iri, Quad, canonical_n_quads
from dmw.kernel.rdf_vocabularies import NP, RDF_TYPE
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from dmw.data import ExtractionFacts
    from dmw.data.knowledge.domain.result_keys import ResultReference
    from dmw.data.knowledge.services.context import KnowledgeContext
    from dmw.data.knowledge.services.datasets import Datasets

IRIS: Final = KnowledgeIris("https://dmw.example.invalid/id")
DATASET: Final = "01a257cc-b63f-7335-bd94-30a0ca7a1091"
MAPPING: Final = load_provenance_mapping("")


@dataclass
class World:
    """The records of one project: results with their curation, and a dataset's versions."""

    records: dict[str, ExtractionRecord] = field(default_factory=dict)
    versions: list[DatasetVersion] = field(default_factory=list)

    def result(self, facts: ExtractionFacts, *, accepted: bool) -> ExtractionRecord:
        decisions: tuple[CurationDecision, ...] = ()
        if accepted:
            decisions = (
                CurationDecision(
                    decision_id=str(CurationDecisionId.generate()),
                    extraction=str(facts.key),
                    kind=CurationDecisionKind.ACCEPT,
                    curator=fictional.REVIEWER,
                    comment="",
                    at=facts.recorded_at,
                ),
            )
        record = ExtractionRecord(
            facts=facts,
            state=CurationState.ACCEPTED if accepted else CurationState.PROPOSED,
            digests=extraction_graphs(facts, MAPPING, IRIS).digests(MAPPING),
            recorded_at=facts.recorded_at,
            decisions=decisions,
        )
        self.records[str(facts.key)] = record
        return record

    def release(
        self, *members: ExtractionRecord, title: str = "Fictional people"
    ) -> DatasetVersion:
        """The next version, holding `members` as `Datasets.freeze` freezes them."""
        number = len(self.versions) + 1
        ordered = sorted(members, key=lambda record: str(record.facts.key))
        acceptances = [record.acceptance for record in ordered]
        assert all(acceptance is not None for acceptance in acceptances)
        release = DatasetRelease(
            dataset_id=DATASET,
            number=number,
            project_id=fictional.PROJECT,
            metadata=DatasetMetadata(title=title, description="", licence="CC-BY-4.0", keywords=()),
            members=tuple(
                DatasetMember(
                    extraction=str(record.facts.key),
                    assertion_digest=record.digests.assertion,
                    provenance_digest=record.digests.provenance,
                    accepted_by=record.acceptance.decision_id,  # type: ignore[union-attr]
                )
                for record in ordered
            ),
            decisions=tuple(cast("CurationDecision", a) for a in acceptances),
            mapping=MAPPING,
            iri_base=IRIS.base.value,
            created_by=fictional.REVIEWER,
            created_at=fictional.AT + timedelta(days=number),
        )
        quads = package_quads(release, [record.facts for record in ordered])
        version = DatasetVersion(
            release=release,
            package_digest=sha256_digest(canonical_n_quads(quads)),
            package_quads=len(set(quads)),
        )
        self.versions.append(version)
        return version

    def publications(self) -> DatasetPublications:
        stand_in = _StandIn(self)
        return DatasetPublications(cast("KnowledgeContext", stand_in), cast("Datasets", stand_in))


@dataclass
class _StandIn:
    """What `DatasetPublications` reads: `records.extractions.find`, and the dataset's
    record and versions."""

    world: World

    @property
    def records(self) -> _StandIn:
        return self

    @property
    def extractions(self) -> _StandIn:
        return self

    async def find(self, source: ResultReference) -> ExtractionRecord | None:
        return self.world.records.get(str(source))

    async def record(self, dataset_id: object) -> None:
        del dataset_id

    async def versions_of(self, dataset_id: object) -> list[DatasetVersion]:
        del dataset_id
        return list(reversed(self.world.versions))


def check_nanopublication(quads: list[Quad], nanopublication: Iri) -> None:
    """The Guidelines' structure, and the trusty URI recomputed: fails with the rule broken."""
    head = nanopublication.child("Head")
    by_graph: dict[Iri, list[Quad]] = {}
    for quad in quads:
        by_graph.setdefault(quad.graph, []).append(quad)
    parts = {
        NP["hasAssertion"]: nanopublication.child("assertion"),
        NP["hasProvenance"]: nanopublication.child("provenance"),
        NP["hasPublicationInfo"]: nanopublication.child("pubinfo"),
    }
    expected_head = {Quad(nanopublication, RDF_TYPE, NP["Nanopublication"], head)} | {
        Quad(nanopublication, relation, graph, head) for relation, graph in parts.items()
    }
    assert set(by_graph[head]) == expected_head, "the head names exactly the three parts"
    assert set(by_graph) == {head, *parts.values()}, "every quad is in one of the four graphs"
    assert len({nanopublication, head, *parts.values()}) == 5, "the five IRIs are distinct"
    for graph in parts.values():
        assert by_graph.get(graph), f"{graph.value} is not empty"
    code = ARTIFACT_CODE.search(nanopublication.value)
    assert code is not None, "the nanopublication is a trusty URI"
    placeholder = [_replaced(quad, code.group(), PLACEHOLDER) for quad in quads]
    assert artifact_code(placeholder) == code.group(), "the trusty URI matches the content"


def _replaced(quad: Quad, old: str, new: str) -> Quad:
    def term(value: Iri) -> Iri:
        return Iri(value.value.replace(old, new))

    obj = term(quad.object) if isinstance(quad.object, Iri) else quad.object
    return Quad(term(quad.subject), term(quad.predicate), obj, term(quad.graph))
