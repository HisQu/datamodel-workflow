"""The graphs of an extraction result that holds instance data (knowledge-data.md K-9):
individuals get the stable IRIs of their lineage's first result, every triple has a
statement with a quote selector on an exact segment version, and the bytes are stable.
Fictional facts only."""

from __future__ import annotations

from typing import Final

from dmw.data import (
    ExtractionFacts,
    InstanceDataFacts,
    KnowledgeIris,
    RecordedEvidence,
    RecordedStatement,
    load_provenance_mapping,
)
from dmw.data.knowledge.graphs.packages import extraction_graphs
from dmw.kernel.rdf import Iri, Literal, canonical_n_quads
from dmw.kernel.rdf_vocabularies import OA, RDF
from dmw.kernel.refs import CollectionVersionRef, ThreadEntryRef
from tests.data.knowledge import fictional_facts as fictional

IRIS: Final = KnowledgeIris("http://dmw.example.invalid/id")
MAPPING: Final = load_provenance_mapping("")
EX: Final = "http://example.invalid/fictional#"


def _facts(*, entity_root: str | None = None, entry: int = 7) -> ExtractionFacts:
    base = fictional.agent_facts(output_entry=entry)
    evidence = RecordedEvidence(
        segment=f"{fictional.DOCUMENT}#entry.1", start=0, end=14, quote="Ada of Elsewhy"
    )
    return base.model_copy(
        update={
            "label_list": None,
            "annotations": (),
            "labels": (),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                entity_root=entity_root,
                statements=(
                    RecordedStatement(
                        triples=(
                            f"<urn:dmw:entity:ada> <{RDF['type'].value}> <{EX}Person> .",
                            f'<urn:dmw:entity:ada> <{EX}name> "Ada"@en .',
                        ),
                        evidence=(evidence,),
                        note="",
                    ),
                ),
            ),
        }
    )


def test_individuals_are_named_under_their_result_and_every_triple_has_a_statement() -> None:
    facts = _facts()
    quads = extraction_graphs(facts, MAPPING, IRIS).assertion
    ada = IRIS.extracted_entity(facts.source.thread_id, facts.output_entry, "ada")

    assert any(q.subject == ada and q.object == Iri(f"{EX}Person") for q in quads)
    assert any(q.subject == ada and q.object == Literal("Ada", None, "en") for q in quads)
    reified = {q.subject for q in quads if q.object == RDF["Statement"]}
    assert len(reified) == 2
    statement = IRIS.statement(facts.source, 1)
    assert any(q.subject == statement and q.predicate == OA["hasTarget"] for q in quads)
    assert any(q.predicate == OA["exact"] and q.object == Literal("Ada of Elsewhy") for q in quads)


def test_a_revision_keeps_the_individuals_of_the_result_it_revises() -> None:
    first = _facts(entry=7)
    revision = _facts(entity_root=str(first.source), entry=11)

    ada_first = IRIS.extracted_entity(first.source.thread_id, 7, "ada")
    quads = extraction_graphs(revision, MAPPING, IRIS).assertion

    assert any(q.subject == ada_first for q in quads)
    assert not any(
        q.subject == IRIS.extracted_entity(revision.source.thread_id, 11, "ada") for q in quads
    )
    assert ThreadEntryRef.parse(str(first.source)) == first.source


def test_the_same_facts_give_the_same_bytes_after_a_round_trip() -> None:
    facts = _facts()
    stored = ExtractionFacts.model_validate_json(facts.model_dump_json())

    first = extraction_graphs(facts, MAPPING, IRIS)
    again = extraction_graphs(stored, MAPPING, IRIS)

    assert canonical_n_quads(first.assertion) == canonical_n_quads(again.assertion)
    assert canonical_n_quads(first.provenance) == canonical_n_quads(again.provenance)


def test_the_provenance_names_the_model_version_the_data_was_written_against() -> None:
    facts = _facts()
    provenance = extraction_graphs(facts, MAPPING, IRIS).provenance
    model = IRIS.collection_version(CollectionVersionRef.parse(fictional.CONTENT_VERSION))

    assert any(q.object == model for q in provenance)
