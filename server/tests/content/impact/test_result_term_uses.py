"""Which accepted results use a data-model term (#247), as module D answers B's impact port.
Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.api.knowledge_impact import KnowledgeImpact
from dmw.data import InstanceDataFacts, RecordedEvidence, RecordedStatement
from dmw.kernel.rdf_vocabularies import RDF_TYPE
from tests.content.impact.test_knowledge_impact import PROJECT, _accept
from tests.data.knowledge import fictional_facts as fictional

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.data import KnowledgeData

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def test_accepted_results_that_use_a_changed_term_are_its_dependents(
    content_module: ContentModule,
    knowledge: KnowledgeData,
) -> None:
    """#247: a data-model update's review lists each accepted result that uses a term it
    changes, by its labels' terms or its statements' classes and properties. A proposal, or
    a result that uses only other terms, is not listed."""
    person = fictional.PERSON_TERM
    lives_in = "https://example.invalid/fictional-ontology#livesIn"
    annotated = fictional.agent_facts(output_entry=7)
    stated = annotated.model_copy(
        update={
            "output_entry": 17,
            "label_list": None,
            "annotations": (),
            "labels": (),
            "instance_data": InstanceDataFacts(
                model=fictional.CONTENT_VERSION,
                statements=(
                    RecordedStatement(
                        triples=(
                            f"<urn:dmw:entity:ada> <{RDF_TYPE.value}> <{person}> .",
                            f'<urn:dmw:entity:ada> <{lives_in}> "Fictitown" .',
                        ),
                        evidence=(
                            RecordedEvidence(
                                segment=f"{fictional.DOCUMENT}#entry.1",
                                start=0,
                                end=14,
                                quote="Ada of Elsewhy",
                            ),
                        ),
                        note="",
                    ),
                ),
            ),
        }
    )
    for facts in (annotated, stated):
        await _accept(knowledge, facts)
    await knowledge.extractions.record(annotated.model_copy(update={"output_entry": 27}))
    source = KnowledgeImpact(knowledge, content_module)
    other = "https://example.invalid/fictional-ontology#Other"

    found = await source.dependents_using(PROJECT, frozenset({person, lives_in, other}))

    assert {d.identifier: d.terms for d in found} == {
        str(annotated.key): frozenset({person}),
        str(stated.key): frozenset({person, lives_in}),
    }
    assert {str(d.document) for d in found} == {fictional.DOCUMENT}
    assert await source.dependents_using(PROJECT, frozenset({other})) == []
