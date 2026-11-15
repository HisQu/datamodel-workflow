"""Spec: module D's two lenses on the same data (F84 §9, D-02). A document lists what was
recorded on any of its versions, a batch's results included, and nothing of another
document. A term lists the instance-data results that use it, as a class (its typed
individuals) or as a property (its statements), each in its own state. MongoDB and the
store; fictional facts only."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio

from dmw.api.recorded_results import KnowledgeRecordedResults
from dmw.content.public.corpus import AttachedKind
from dmw.data import (
    CurationDecisionKind,
    CurationState,
    DocumentUse,
    HumanGeneration,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
    open_data_module,
    uses_by_document,
)
from dmw.kernel.ids import ItemId, ProjectId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.rdf import Iri, canonical_n_triples
from dmw.kernel.refs import VersionRef
from tests.content.mongo_support import mongo_test_settings, release_test_database
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import ExtractionFacts, KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

PROJECT: Final = ProjectId.parse(fictional.PROJECT)
DOCUMENT_ID: Final = ItemId.parse(fictional.DOCUMENT.split("@")[0])
LATER_VERSION: Final = f"{DOCUMENT_ID}@{'9' * 40}"
OTHER_DOCUMENT: Final = f"{ItemId.generate()}@{'a' * 40}"
PERSON: Final = "http://example.invalid/fictional#Person"
NAME: Final = "http://example.invalid/fictional#name"
RDF_TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(tmp_path)
    try:
        async with (
            open_mongo_database_connection(settings.mongo) as connection,
            open_data_module(
                settings.data, connection, now=lambda: datetime.now(UTC), store_directory=None
            ) as data,
        ):
            await data.knowledge.recover()
            yield data.knowledge
    finally:
        release_test_database(settings)


def _instance_data(entry: int, document: str, triples: tuple[str, ...]) -> ExtractionFacts:
    return fictional.agent_facts(output_entry=entry).model_copy(
        update={
            "document": document,
            "label_list": None,
            "annotations": (),
            "labels": (),
            "recorded_at": fictional.AT + timedelta(minutes=entry),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                statements=(
                    RecordedStatement(
                        triples=triples,
                        evidence=(
                            RecordedEvidence(
                                segment=f"{document}#entry.1", start=0, end=3, quote="Ada"
                            ),
                        ),
                        note="",
                    ),
                ),
            ),
        }
    )


async def test_a_document_lists_its_results_on_every_version_and_no_other_documents(
    knowledge: KnowledgeData,
) -> None:
    annotations = fictional.agent_facts(output_entry=3)
    later = _instance_data(5, LATER_VERSION, (f'<urn:dmw:entity:ada> <{NAME}> "Ada" .',))
    other = _instance_data(9, OTHER_DOCUMENT, (f'<urn:dmw:entity:bo> <{NAME}> "Bo" .',))
    batch = annotations.model_copy(
        update={
            "output_entry": 13,
            "recorded_at": fictional.AT + timedelta(minutes=13),
            "documents": tuple(sorted((fictional.DOCUMENT, OTHER_DOCUMENT))),
        }
    )
    for facts in (annotations, later, other, batch):
        await knowledge.extractions.record(facts)

    listed = await knowledge.extractions.of_document(PROJECT, DOCUMENT_ID)

    # Both kinds, both versions, the batch that includes it; newest first.
    assert [record.facts.key for record in listed] == [
        batch.key,
        later.key,
        annotations.key,
    ]


async def test_a_term_lists_the_results_that_use_it_as_a_class_or_a_property(
    knowledge: KnowledgeData,
) -> None:
    typed = _instance_data(
        5,
        fictional.DOCUMENT,
        (
            f"<urn:dmw:entity:ada> <{RDF_TYPE}> <{PERSON}> .",
            f"<urn:dmw:entity:bo> <{RDF_TYPE}> <{PERSON}> .",
            f'<urn:dmw:entity:ada> <{NAME}> "Ada" .',
        ),
    )
    named = _instance_data(9, OTHER_DOCUMENT, (f'<urn:dmw:entity:cy> <{NAME}> "Cy" .',))
    unrelated = _instance_data(
        11, OTHER_DOCUMENT, ('<urn:dmw:entity:cy> <http://example.invalid/fictional#age> "3" .',)
    )
    for facts in (typed, named, unrelated):
        await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        typed.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
    )

    as_class = await knowledge.extractions.uses_of_term(PROJECT, Iri(PERSON))
    as_property = await knowledge.extractions.uses_of_term(PROJECT, Iri(NAME))

    assert [(use.record.facts.key, use.individuals, use.statements) for use in as_class] == [
        (typed.key, 2, 0)
    ]
    assert as_class[0].record.state is CurationState.ACCEPTED
    assert [(use.record.facts.key, use.individuals, use.statements) for use in as_property] == [
        (named.key, 0, 1),
        (typed.key, 0, 1),
    ]


async def test_what_is_attached_is_the_live_results_with_the_terms_they_use(
    knowledge: KnowledgeData,
) -> None:
    """F88's filters: proposed and accepted results count, rejected ones don't. A result
    uses its statements' classes and properties, or the terms its labels stand for, on the
    document its spans are on: a batch's labels don't count on its other documents."""
    annotations = fictional.agent_facts(output_entry=3).model_copy(
        update={"documents": tuple(sorted((fictional.DOCUMENT, OTHER_DOCUMENT)))}
    )
    typed = _instance_data(
        5,
        fictional.DOCUMENT,
        (
            f"<urn:dmw:entity:ada> <{RDF_TYPE}> <{PERSON}> .",
            f'<urn:dmw:entity:ada> <{NAME}> "Ada" .',
        ),
    )
    rejected = _instance_data(9, OTHER_DOCUMENT, (f'<urn:dmw:entity:bo> <{NAME}> "Bo" .',))
    for facts in (annotations, typed, rejected):
        await knowledge.extractions.record(facts)
    curator = UserId.generate()
    await knowledge.extractions.decide(
        typed.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=curator
    )
    await knowledge.extractions.decide(
        rejected.source,
        kind=CurationDecisionKind.REJECT,
        comment="Fictional: the wrong person.",
        curator=curator,
    )

    attached = await knowledge.extractions.attached_to_documents(PROJECT)

    assert {record.facts.key: record.state for record in attached} == {
        typed.key: CurationState.ACCEPTED,
        annotations.key: CurationState.PROPOSED,
    }
    other = ItemId.parse(OTHER_DOCUMENT.split("@")[0])
    assert uses_by_document(typed)[DOCUMENT_ID].terms == {Iri(PERSON), Iri(NAME)}
    by_document = uses_by_document(annotations)
    assert Iri(fictional.PERSON_TERM) in by_document[DOCUMENT_ID].terms
    assert by_document[DOCUMENT_ID].labels
    assert by_document[other] == DocumentUse(labels=frozenset(), terms=frozenset())


async def test_the_port_gives_each_document_the_texts_its_statements_say(
    knowledge: KnowledgeData,
) -> None:
    """F141 (Johannes, 2 Nov: "Compared to what simeon has in the branch we are far behind";
    Simeon's "Search T-/A-boxes"): the literal values of a result's statements are its texts on
    the document their evidence is on, module D's to give (`uses_by_document`), and the port to
    module B carries them (`KnowledgeRecordedResults`) for a search in attached statements.
    IRIs give no text, and an annotation set gives none: its quotes are the document's own."""
    typed = _instance_data(
        5,
        fictional.DOCUMENT,
        (
            f"<urn:dmw:entity:ada> <{RDF_TYPE}> <{PERSON}> .",
            f'<urn:dmw:entity:ada> <{NAME}> "Ada" .',
            f'<urn:dmw:entity:ada> <{NAME}> "Ada Fabel, abbess"@en .',
        ),
    )
    annotations = fictional.agent_facts(output_entry=3)
    for facts in (typed, annotations):
        await knowledge.extractions.record(facts)

    assert uses_by_document(typed)[DOCUMENT_ID].texts == {"Ada", "Ada Fabel, abbess"}
    assert uses_by_document(annotations)[DOCUMENT_ID].texts == frozenset()
    attached = await KnowledgeRecordedResults(knowledge).attached_to_documents(PROJECT)
    assert {(data.kind, data.texts) for data in attached if data.document == DOCUMENT_ID} == {
        (AttachedKind.EXTRACTION_RESULT, frozenset({"Ada", "Ada Fabel, abbess"})),
        (AttachedKind.ANNOTATION, frozenset()),
    }


async def test_the_port_gives_each_label_the_kinds_of_segment_it_lies_in(
    knowledge: KnowledgeData,
) -> None:
    """F141 with Simeon's header and subentry labels (CO-12, amended 2 Nov; Sol r1 S1): an
    annotation result recorded in knowledge data says, for each label, the kinds of segment
    its annotations lie in, a segment's parents included, as an annotation set does; so a
    search limited to one kind of segment keeps the document there."""
    head, place = fictional.ANNOTATIONS
    annotations = fictional.agent_facts(output_entry=3).model_copy(
        update={
            "annotations": (
                head.model_copy(update={"segment": f"{fictional.DOCUMENT}#head"}),
                place.model_copy(update={"segment": f"{fictional.DOCUMENT}#subentry.1/part.2"}),
            )
        }
    )
    await knowledge.extractions.record(annotations)

    attached = await KnowledgeRecordedResults(knowledge).attached_to_documents(PROJECT)

    [data] = [data for data in attached if data.document == DOCUMENT_ID]
    places = {place for mark in data.label_marks for place in mark.places}
    assert {(place.label.key, place.segment_type) for place in places} == {
        ("person", "head"),
        ("place", "subentry"),
        ("place", "part"),
    }


async def test_one_documents_accepted_data_is_what_was_accepted_on_that_version(
    knowledge: KnowledgeData,
) -> None:
    """`accepted_instance_data@2`'s value (F84 D-07): the accepted heads recorded on the exact
    document version, each statement with its evidence; not a proposal, not another version,
    not another document."""
    accepted = _instance_data(5, fictional.DOCUMENT, (f'<urn:dmw:entity:ada> <{NAME}> "Ada" .',))
    proposed = _instance_data(7, fictional.DOCUMENT, (f'<urn:dmw:entity:bo> <{NAME}> "Bo" .',))
    later = _instance_data(9, LATER_VERSION, (f'<urn:dmw:entity:cy> <{NAME}> "Cy" .',))
    other = _instance_data(11, OTHER_DOCUMENT, (f'<urn:dmw:entity:di> <{NAME}> "Di" .',))
    for facts in (accepted, proposed, later, other):
        await knowledge.extractions.record(facts)
    for facts in (accepted, later, other):
        await knowledge.extractions.decide(
            facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
        )

    read = await knowledge.accepted_data.accepted_instance_data(
        PROJECT, VersionRef.parse(fictional.DOCUMENT)
    )

    assert read.results == (str(accepted.key),)
    assert '"Ada"' in read.n_triples
    assert not any(name in read.n_triples for name in ('"Bo"', '"Cy"', '"Di"'))
    assert "http://www.w3.org/ns/oa#TextPositionSelector" in read.n_triples, "with its evidence"


async def test_a_result_of_several_documents_gives_each_only_what_is_said_on_it(
    knowledge: KnowledgeData,
) -> None:
    """A selection's result names several documents; one document's read keeps the statements
    with evidence on it, each with only its spans there (review S2)."""
    documents = tuple(sorted((fictional.DOCUMENT, OTHER_DOCUMENT)))

    def statement(name: str, *on: str) -> RecordedStatement:
        return RecordedStatement(
            triples=(f'<urn:dmw:entity:{name}> <{NAME}> "{name}" .',),
            evidence=tuple(
                RecordedEvidence(segment=f"{document}#entry.1", start=0, end=3, quote="Ada")
                for document in on
            ),
            note="",
        )

    facts = _instance_data(
        5, fictional.DOCUMENT, (f'<urn:dmw:entity:x> <{NAME}> "x" .',)
    ).model_copy(
        update={
            "documents": documents,
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                statements=(
                    statement("ada", fictional.DOCUMENT),
                    statement("bo", OTHER_DOCUMENT),
                    statement("cy", fictional.DOCUMENT, OTHER_DOCUMENT),
                ),
            ),
        }
    )
    await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
    )

    read = await knowledge.accepted_data.accepted_instance_data(
        PROJECT, VersionRef.parse(fictional.DOCUMENT)
    )

    assert '"ada"' in read.n_triples
    assert '"cy"' in read.n_triples
    assert '"bo"' not in read.n_triples, "said only on the other document"
    assert "/statements/3" in read.n_triples, "numbered as in the whole result"
    assert "/statements/3/targets/2" not in read.n_triples, "its span on the other document"

    # Spec: R4-R1-01: the regest uses exactly the same document-scoped assertion graph.
    record = await knowledge.extractions.view(facts.key)
    graph = canonical_n_triples(
        knowledge.accepted_data.assertions_on_document(record, VersionRef.parse(fictional.DOCUMENT))
    ).decode()
    assert '"ada"' in graph
    assert '"cy"' in graph
    assert '"bo"' not in graph
    assert "/statements/3/targets/2" not in graph


def _said_on(name: str, document: str) -> RecordedStatement:
    return RecordedStatement(
        triples=(f'<urn:dmw:entity:{name}> <{NAME}> "{name}" .',),
        evidence=(RecordedEvidence(segment=f"{document}#entry.1", start=0, end=3, quote="Ada"),),
        note="",
    )


async def test_a_correction_that_leaves_a_document_out_leaves_it_nothing_to_read(
    knowledge: KnowledgeData,
) -> None:
    """The head of the whole lineage decides (BA15C-01): a selection's result said something
    on two documents, and its accepted correction keeps only the navigation document. The
    other document reads no older revision."""
    left_out = fictional.DOCUMENT
    kept = OTHER_DOCUMENT
    first = _instance_data(5, kept, (f'<urn:dmw:entity:x> <{NAME}> "x" .',)).model_copy(
        update={
            "documents": tuple(sorted((left_out, kept))),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                statements=(_said_on("ada", left_out), _said_on("bo", kept)),
            ),
        }
    )
    correction = first.model_copy(
        update={
            "output_entry": 11,
            "recorded_at": fictional.AT + timedelta(minutes=11),
            "documents": (),
            "generation": HumanGeneration(
                kind="human_review",
                step_request_entry=10,
                step_key="correct",
                step=fictional.REVIEW_STEP,
                reviewer=fictional.REVIEWER,
                reviewed_output=str(first.source),
            ),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                entity_root=str(first.source),
                statements=(_said_on("bo", kept),),
            ),
        }
    )
    for facts in (first, correction):
        await knowledge.extractions.record(facts)
        await knowledge.extractions.decide(
            facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
        )

    on_left_out = await knowledge.accepted_data.accepted_instance_data(
        PROJECT, VersionRef.parse(left_out)
    )
    on_kept = await knowledge.accepted_data.accepted_instance_data(PROJECT, VersionRef.parse(kept))

    assert on_left_out.results == (), "the head no longer names it"
    assert '"ada"' not in on_left_out.n_triples
    assert on_kept.results == (str(correction.key),)
    # F88: the replaced revision is no longer attached to the document it named (Sol S2).
    attached = await knowledge.extractions.attached_to_documents(PROJECT)
    assert [record.facts.key for record in attached] == [correction.key]
