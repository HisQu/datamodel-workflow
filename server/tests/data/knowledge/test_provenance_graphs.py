"""The graphs of an extraction result (knowledge-data.md K-3): the same recorded facts give
the same bytes; every extracted statement names its exact source (NFR-3); the provenance
names the versions, the model, the host and the reviewer, and never copies model text.
Fictional facts only."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pyoxigraph
import pytest

from dmw.data import ExtractionFacts, KnowledgeIris, ResultKey, load_provenance_mapping
from dmw.data.knowledge.domain.datasets import DatasetMetadata, DatasetRelease
from dmw.data.knowledge.graphs.packages import extraction_graphs, package_quads
from dmw.kernel.ids import UserId
from dmw.kernel.rdf import Iri, Literal, canonical_n_quads
from dmw.kernel.rdf_vocabularies import OA, PROV, RDF_TYPE, XSD_NON_NEGATIVE_INTEGER
from dmw.kernel.refs import SegmentRef, VersionRef
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from dmw.kernel.rdf import Quad, Term

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
MAPPING: Final = load_provenance_mapping("")


def _objects(quads: tuple[Quad, ...], subject: Iri, predicate: Iri) -> set[Term]:
    return {
        quad.object for quad in quads if quad.subject == subject and quad.predicate == predicate
    }


def test_the_same_facts_give_the_same_bytes_also_after_a_round_trip() -> None:
    facts = fictional.agent_facts()
    stored = ExtractionFacts.model_validate_json(facts.model_dump_json())

    first = extraction_graphs(facts, MAPPING, IRIS)
    again = extraction_graphs(stored, MAPPING, IRIS)

    assert canonical_n_quads(first.assertion) == canonical_n_quads(again.assertion)
    assert canonical_n_quads(first.provenance) == canonical_n_quads(again.provenance)
    assert first.digests(MAPPING) == again.digests(MAPPING)


def test_every_extracted_statement_hangs_off_an_annotation_with_its_exact_source() -> None:
    facts = fictional.agent_facts()
    assertion = extraction_graphs(facts, MAPPING, IRIS).assertion
    source = facts.source

    annotations = {quad.subject for quad in assertion if quad.object == OA["Annotation"]}
    assert len(annotations) == len(facts.annotations)
    sourced: set[Iri] = set()
    for number, recorded in enumerate(facts.annotations, start=1):
        annotation = IRIS.annotation(source, number)
        (target,) = _objects(assertion, annotation, OA["hasTarget"])
        assert isinstance(target, Iri)
        assert _objects(assertion, annotation, Iri(MAPPING.terms.source_property)) == {target}
        assert _objects(assertion, target, OA["hasSource"]) == {
            IRIS.segment(SegmentRef.parse(recorded.segment))
        }
        position = IRIS.position_selector(source, number)
        assert _objects(assertion, position, OA["start"]) == {
            Literal(str(recorded.start), XSD_NON_NEGATIVE_INTEGER)
        }
        sourced |= {annotation, target, position, IRIS.quote_selector(source, number)}
    assert {quad.subject for quad in assertion} <= sourced, "no statement without its source"


def test_provenance_names_versions_model_host_and_never_copies_model_text() -> None:
    facts = fictional.agent_facts()
    provenance = extraction_graphs(facts, MAPPING, IRIS).provenance
    extraction = IRIS.extraction(facts.source)
    (activity,) = _objects(provenance, extraction, PROV["wasGeneratedBy"])
    assert isinstance(activity, Iri)
    used = _objects(provenance, activity, PROV["used"])

    for version in (fictional.DOCUMENT, fictional.LABEL_LIST, fictional.STEP, fictional.PROMPT):
        assert IRIS.item_version(VersionRef.parse(version)) in used
    assert IRIS.version_reference(fictional.CONTENT_VERSION) in used
    associated = _objects(provenance, activity, PROV["wasAssociatedWith"])
    model = IRIS.software_agent("agent", "fake-agent", "fictional-model-1")
    assert {model, IRIS.user(UserId.parse(fictional.HOST))} <= associated
    assert PROV["SoftwareAgent"] in _objects(provenance, model, RDF_TYPE)
    text = canonical_n_quads(provenance).decode()
    for annotation in facts.annotations:
        assert annotation.quote not in text
        if annotation.note:
            assert "made-up" not in text


@pytest.mark.parametrize("revision", [0, 1])
def test_a_review_revises_the_reviewed_result_and_names_its_reviewer(revision: int) -> None:
    """Spec: K-9b and the correction decision allow a review of an exact revision.

    Older review records still read and serialize without a migration.
    """
    facts = fictional.human_facts(reviewed_entry=7)
    data = facts.model_dump(mode="json")
    generation = data["generation"]
    assert isinstance(generation, dict)
    key = ResultKey.parse(f"{fictional.THREAD}#7")
    if revision:
        key = ResultKey(key.thread_id, key.entry_number, revision)
        generation["reviewed_output"] = str(key)
    facts = ExtractionFacts.model_validate(data)
    assert facts.model_dump(mode="json") == data
    provenance = extraction_graphs(facts, MAPPING, IRIS).provenance
    extraction = IRIS.extraction(facts.source)
    reviewed = IRIS.extraction(key)

    assert _objects(provenance, extraction, PROV["wasRevisionOf"]) == {reviewed}
    (activity,) = _objects(provenance, extraction, PROV["wasGeneratedBy"])
    assert isinstance(activity, Iri)
    assert reviewed in _objects(provenance, activity, PROV["used"])
    assert IRIS.user(UserId.parse(fictional.REVIEWER)) in _objects(
        provenance, activity, PROV["wasAssociatedWith"]
    )


def test_the_core_terms_come_from_the_mapping_file(tmp_path: Path) -> None:
    shipped = Path(__file__).parents[3] / "src/dmw/data/knowledge/graphs/provenance-mapping.toml"
    other = shipped.read_text(encoding="utf-8").replace(
        "http://www.w3.org/ns/prov#Entity", "https://example.invalid/other#Claim"
    )
    mapping_file = tmp_path / "mapping.toml"
    mapping_file.write_text(
        other.replace("dmw-standard-provenance@1", "fictional-mapping@1"), "utf-8"
    )
    mapping = load_provenance_mapping(str(mapping_file))

    assertion = extraction_graphs(fictional.agent_facts(), mapping, IRIS).assertion

    types = {quad.object for quad in assertion if quad.predicate == RDF_TYPE}
    assert Iri("https://example.invalid/other#Claim") in types
    assert Iri("https://hisqu.de/fco#ExtractedContent") not in types
    assert mapping.digest != MAPPING.digest


def test_the_shipped_mapping_has_no_project_ontology() -> None:
    assert MAPPING.mapping_version == "dmw-standard-provenance@1"
    assert MAPPING.core_ontology is None
    assertion = extraction_graphs(fictional.agent_facts(), MAPPING, IRIS).assertion
    assert PROV["Entity"] in {quad.object for quad in assertion if quad.predicate == RDF_TYPE}
    assert b"hisqu.de" not in canonical_n_quads(assertion)


def test_the_rg_project_mapping_annotates_with_fco_without_making_factoids() -> None:
    """dmw-provenance@3 (OMQ-2 (c)): since FCO 0.8.0 fco:hasSource has domain
    fco:ExtractedContent, so the annotations link their span with it and no annotation
    is a factoid."""
    mapping = load_provenance_mapping(
        str(Path(__file__).parents[3] / "seed/rg/provenance-mapping.toml")
    )
    assertion = extraction_graphs(fictional.agent_facts(), mapping, IRIS).assertion

    assert mapping.mapping_version == "dmw-provenance@3"
    assert mapping.core_ontology is not None
    assert mapping.core_ontology.version_iri == "https://hisqu.de/fco/0.8.0"
    types = {quad.object for quad in assertion if quad.predicate == RDF_TYPE}
    assert {Iri("https://hisqu.de/fco#ExtractedContent"), Iri("https://hisqu.de/fco#Fragment")} <= (
        types
    )
    assert Iri("https://hisqu.de/fco#Factoid") not in types
    assert Iri("https://hisqu.de/fco#hasSource") in {quad.predicate for quad in assertion}


def test_the_graphs_parse_as_rdf_with_no_blank_nodes() -> None:
    graphs = extraction_graphs(fictional.agent_facts(), MAPPING, IRIS)
    store = pyoxigraph.Store()
    store.load(
        canonical_n_quads((*graphs.assertion, *graphs.provenance)), pyoxigraph.RdfFormat.N_QUADS
    )

    assert len(store) == len(set(graphs.assertion)) + len(set(graphs.provenance))
    assert not any(
        isinstance(term, pyoxigraph.BlankNode)
        for quad in store
        for term in (quad.subject, quad.object)
    )


@pytest.mark.parametrize("version", [1, 2])
def test_legacy_dataset_releases_keep_their_mapping_and_bytes(version: int) -> None:
    mapping = load_provenance_mapping(
        str(Path(__file__).parents[3] / "seed/rg/provenance-mapping.toml")
    )
    old = mapping.model_dump(mode="json")
    if version == 2:
        old["mapping_version"] = "dmw-provenance@2"
        old["core_ontology"]["version_iri"] = "https://hisqu.de/fco/0.7.0"
        old["core_ontology"]["branch"] = "rgo-0.5.0-rg-vi-02029"
        old["core_ontology"]["commit"] = "d084badac5d580a3077d4bf033b3ecd6d304f35c"
        old["terms"]["source_property"] = "http://www.w3.org/ns/prov#wasDerivedFrom"
    if version == 1:
        old["mapping_version"] = "dmw-provenance@1"
        old["core_ontology"]["version_iri"] = "https://hisqu.de/ontology/0.1.0"
        old["terms"] = {
            "assertion_class": "https://hisqu.de/ontology#Assertion",
            "source_property": "https://hisqu.de/ontology#hasSource",
            "fragment_class": "https://hisqu.de/ontology#Fragment",
        }
    mapping = type(mapping).model_validate(old)
    release = DatasetRelease(
        dataset_id=fictional.PROJECT,
        project_id=fictional.PROJECT,
        number=1,
        metadata=DatasetMetadata(
            title="Fictional release", description="", licence="CC-BY-4.0", keywords=()
        ),
        members=(),
        decisions=(),
        mapping=mapping,
        iri_base=IRIS.base.value,
        created_by=fictional.HOST,
        created_at=fictional.AT,
    )
    stored = DatasetRelease.model_validate_json(release.model_dump_json())
    before = canonical_n_quads(package_quads(release, [fictional.agent_facts()]))
    after = canonical_n_quads(package_quads(stored, [fictional.agent_facts()]))
    assert before == after
    assert stored.mapping.model_dump(mode="json") == old
    assert stored.mapping.mapping_version != MAPPING.mapping_version
