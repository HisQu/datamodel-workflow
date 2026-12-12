"""Term cards (`term_cards`, `ProjectOntologyService.term_cards`): requested annotation
properties accept CURIEs, full IRIs and bracketed IRIs just like requested term IRIs.
Fictional ontology only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.ontology.term_cards import term_card_values
from dmw.content.public.project import CreateItem, OntologyModuleContent
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.content.ontology.test_term_lookup import EX, MODEL
from tests.fictional_ontologies import CORE_TURTLE, FICTIONAL_NAMESPACE, PREFIXES
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule

ACTOR: Final = UserId.generate()
SKOS_ALT_LABEL: Final = "http://www.w3.org/2004/02/skos/core#altLabel"
SKOS_SCOPE_NOTE: Final = "http://www.w3.org/2004/02/skos/core#scopeNote"
SCOPE_NOTES_TURTLE: Final = (
    PREFIXES
    + """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
ex:Monk skos:scopeNote "A monastic resident, not a secular clerk."@en ,
    "Ein Klosterbewohner, kein Weltgeistlicher."@de .
"""
)


def test_term_card_values_resolves_annotation_property_curies_and_deduplicates() -> None:
    office = MODEL.terms[f"{EX}Office"]

    (card,) = term_card_values(
        MODEL,
        (office,),
        ("skos:altLabel", SKOS_ALT_LABEL, f"<{SKOS_ALT_LABEL}>", "ex:form"),
    )

    assert isinstance(card, dict)
    assert card["annotations"] == {
        SKOS_ALT_LABEL: [{"text": "officium", "language": "la"}],
        f"{EX}form": [],
    }


@pytest.mark.asyncio
async def test_ontology_service_term_cards_resolves_annotation_property_curies(
    content_module: ContentModule,
) -> None:
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add fictional ontology with scope notes",
        edits=[
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE_TURTLE)
            ),
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module", name="Notes", turtle=SCOPE_NOTES_TURTLE
                )
            ),
        ],
        actor=ACTOR,
        admit_pins=admit_any_pins,
    )
    version = CollectionVersionRef(collection_id=view.record.collection_id, commit=view.diff.head)

    cards = await content_module.ontology.term_cards(
        version, ("ex:Monk",), annotation_properties=("skos:scopeNote",)
    )

    assert cards.unknown_iris == ()
    (card,) = cards.cards
    assert isinstance(card, dict)
    assert card["iri"] == f"{FICTIONAL_NAMESPACE}Monk"
    assert card["annotations"] == {
        SKOS_SCOPE_NOTE: [
            {"text": "A monastic resident, not a secular clerk.", "language": "en"},
            {"text": "Ein Klosterbewohner, kein Weltgeistlicher.", "language": "de"},
        ]
    }
