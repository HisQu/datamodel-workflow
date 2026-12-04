"""Spec: the `accepted_instance_data` selector's answer (K-9, F11) holds every accepted head
of the project, not one page of the listing: `maximum_listed_extractions` bounds what a request
lists, not what a tool reads. It comes statement by statement, each read again by its
reference, and together the statements are the accepted graph, however many a result has.
MongoDB; fictional facts only."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest
import pytest_asyncio
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, XSD

from dmw.data import (
    CurationDecisionKind,
    CurationState,
    InstanceDataFacts,
    RecordedEvidence,
    RecordedStatement,
    open_data_module,
)
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId, ProjectId, ThreadId, UserId
from dmw.kernel.persistence.mongo import open_mongo_database_connection
from dmw.kernel.rdf import canonical_n_triples
from dmw.kernel.refs import VersionRef
from dmw.threads.frozen_scopes.models import UNIT_BYTES
from tests.content.mongo_support import (
    mongo_test_settings,
    release_test_database,
)
from tests.data.knowledge import fictional_facts as fictional
from tests.data.knowledge.test_lineages import ADA, _first

if TYPE_CHECKING:
    from collections.abc import AsyncIterator
    from pathlib import Path

    from dmw.data import ExtractionRecord, KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

OA: Final = Namespace("http://www.w3.org/ns/oa#")
NAME: Final = URIRef("http://example.invalid/fictional#name")


@pytest_asyncio.fixture
async def knowledge(tmp_path: Path) -> AsyncIterator[KnowledgeData]:
    settings = mongo_test_settings(
        tmp_path,
        extra_configuration="[data.knowledge]\nmaximum_listed_extractions = 1\n",
    )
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


async def test_every_accepted_head_is_read_beyond_the_listing_limit(
    knowledge: KnowledgeData,
) -> None:
    curator = UserId.generate()
    sources = []
    for entry in (7, 21):
        # Two independent lineages: each result is its own accepted head.
        facts = _first().model_copy(update={"output_entry": entry})
        await knowledge.extractions.record(facts)
        await knowledge.extractions.decide(
            facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=curator
        )
        sources.append(str(facts.key))

    answer = await knowledge.accepted_data.accepted_instance_data(
        ProjectId.parse(fictional.PROJECT)
    )

    assert sorted(answer.results) == sorted(sources)


async def test_a_result_to_decide_is_found_beyond_newer_ones_already_claimed(
    knowledge: KnowledgeData,
) -> None:
    """Spec: A8 (Sol S4): the results "Accept the knowledge data" offers count toward the
    listing limit only once kept, so a newer one a step already claimed hides no other."""
    project = ProjectId.parse(fictional.PROJECT)
    keys = set()
    for entry in (7, 21):
        facts = _first().model_copy(update={"output_entry": entry})
        await knowledge.extractions.record(facts)
        keys.add(facts.key)
    (shown,) = await knowledge.extractions.list_of_project(project, state=CurationState.PROPOSED)
    await knowledge.extractions.claim_acceptance(
        shown.facts.key, thread_id=ThreadId.generate(), step_key="accept"
    )

    async def anyone(_record: ExtractionRecord) -> bool:
        return True

    decidable = await knowledge.extractions.decidable_of_project(project, startable=anyone)

    assert [record.facts.key for record in decidable] == list(keys - {shown.facts.key})


async def test_each_statement_is_its_own_unit_and_together_they_are_the_graph(
    knowledge: KnowledgeData,
) -> None:
    """One result far beyond a hundred statements: each statement is a unit far under a
    unit's bound, given again by its reference, and their union is the result's assertion
    graph, of the project and of its document."""
    statements = tuple(
        RecordedStatement(
            triples=(f'{ADA}"Ada {number}" .',),
            evidence=(
                RecordedEvidence(
                    segment=f"{fictional.DOCUMENT}#entry.1", start=0, end=3, quote="Ada"
                ),
            ),
            note=f"Fictional statement {number}.",
        )
        for number in range(1, 251)
    )
    facts = _first().model_copy(
        update={
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION, entity_root=None, statements=statements
            )
        }
    )
    record = (await knowledge.extractions.record(facts)).record
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
    )
    graph = canonical_n_triples(knowledge.extractions.graphs(record).assertion).decode()
    project = ProjectId.parse(fictional.PROJECT)
    document = VersionRef.parse(fictional.DOCUMENT)

    for on in (None, document):
        read = await knowledge.accepted_data.accepted_instance_data(project, on)

        assert len(read.statements) == 250
        assert read.n_triples == graph
        for statement in read.statements:
            assert len(statement.n_triples.encode()) < UNIT_BYTES
            again = await knowledge.accepted_data.accepted_statement(statement.reference, on)
            assert again == statement.n_triples
    elsewhere = VersionRef.parse(f"{document.item_id}@{'9' * 40}")
    with pytest.raises(DmwError) as refused:
        await knowledge.accepted_data.accepted_statement(read.statements[0].reference, elsewhere)
    assert refused.value.code is ErrorCode.RESOURCE_NOT_FOUND, "said on another version only"


async def test_a_documents_statement_is_worked_out_by_hand(knowledge: KnowledgeData) -> None:
    """Sol F2, F1: independent of how module D builds its graph. Of a result on two documents,
    the third statement read on the first is its annotation with its note, its one target there
    (the second span; the first is on the other document) with position and quote, and its one
    triple with its reification, numbered as in the whole result. A note with a line separator
    (U+2028) stays inside its literal, in the unit and in the union."""
    other = f"{ItemId.generate()}@{'a' * 40}"
    documents = tuple(sorted((fictional.DOCUMENT, other)))

    def statement(name: str, note: str, *on: str) -> RecordedStatement:
        return RecordedStatement(
            triples=(f'{ADA}"{name}" .',),
            evidence=tuple(
                RecordedEvidence(segment=f"{document}#entry.1", start=0, end=3, quote="Ada")
                for document in on
            ),
            note=note,
        )

    note = "Said\u2028twice"
    facts = _first().model_copy(
        update={
            "documents": documents,
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                entity_root=None,
                statements=(
                    statement("ada", "", other),
                    statement("bo", "", other),
                    statement("cy", note, other, fictional.DOCUMENT),
                ),
            ),
        }
    )
    await knowledge.extractions.record(facts)
    await knowledge.extractions.decide(
        facts.source, kind=CurationDecisionKind.ACCEPT, comment="", curator=UserId.generate()
    )

    read = await knowledge.accepted_data.accepted_instance_data(
        ProjectId.parse(fictional.PROJECT), VersionRef.parse(fictional.DOCUMENT)
    )

    (unit,) = read.statements
    assert unit.reference == f"{facts.key}/statements/3"
    graph = Graph().parse(data=unit.n_triples, format="nt")
    (node,) = graph.subjects(RDF.type, OA.Annotation)
    assert str(node).endswith("/statements/3"), "numbered as in the whole result"
    target, reified = URIRef(f"{node}/targets/2"), URIRef(f"{node}/triples/1")
    position, quote = URIRef(f"{target}/position"), URIRef(f"{target}/quote")
    entity = graph.value(reified, RDF.subject)
    integer = XSD.nonNegativeInteger
    worked = {
        (node, RDF.type, OA.Annotation),
        (node, OA.motivatedBy, OA.describing),
        (node, RDFS.comment, Literal(note)),
        (node, OA.hasTarget, target),
        (target, RDF.type, OA.SpecificResource),
        (target, OA.hasSelector, position),
        (target, OA.hasSelector, quote),
        (position, RDF.type, OA.TextPositionSelector),
        (position, OA.start, Literal("0", datatype=integer)),
        (position, OA.end, Literal("3", datatype=integer)),
        (quote, RDF.type, OA.TextQuoteSelector),
        (quote, OA.exact, Literal("Ada")),
        (entity, NAME, Literal("cy")),
        (reified, RDF.type, RDF.Statement),
        (reified, RDF.subject, entity),
        (reified, RDF.predicate, NAME),
        (reified, RDF.object, Literal("cy")),
        (reified, DCTERMS.isPartOf, node),
    }
    assert worked <= set(graph)
    # The mapping's assertion class, source property and fragment class, and the segment.
    rest = set(graph) - worked
    assert len(rest) == 4, "nothing else: the first span is on the other document"
    assert {(s, p == RDF.type, o == target) for s, p, o in rest if p != OA.hasSource} == {
        (node, True, False),
        (node, False, True),
        (target, True, False),
    }
    assert any(s == target and p == OA.hasSource for s, p, _o in rest)
    assert set(Graph().parse(data=read.n_triples, format="nt")) == set(graph), "the union"
