"""What the ontology browser reads about one term (content spec D-15): labels and
definitions as stored, children, restrictions in parts, and the items that use the term.
Fictional ontology only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import OntologyTermKind
from dmw.content.public.project import (
    CompetencyQuestionContent,
    CreateItem,
    OntologyModuleContent,
    ProjectItemKind,
    RestrictionAxiom,
    RestrictionConstraint,
    ShapesContent,
)
from dmw.kernel.checks import InferenceMode
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId, UserId
from dmw.kernel.refs import CollectionVersionRef
from tests.fictional_ontologies import (
    CORE_TURTLE,
    FICTIONAL_NAMESPACE,
    PERSON_NAME_SHAPES_TURTLE,
    PERSONS_QUERY,
    PREFIXES,
)
from tests.support import admit_any_pins

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.services import OntologyModuleSummary

ACTOR: Final = UserId.generate()
EX: Final = FICTIONAL_NAMESPACE
RDFS_LABEL: Final = "http://www.w3.org/2000/01/rdf-schema#label"
SKOS_DEFINITION: Final = "http://www.w3.org/2004/02/skos/core#definition"
ANNOTATIONS_TURTLE: Final = (
    PREFIXES
    + """@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
ex:Monk rdfs:label "Mönch"@de ;
    skos:definition "A person living under monastic vows."@en ;
    rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:livesIn ; owl:maxCardinality 1 ] .
ex:Abbot a owl:Class ; rdfs:subClassOf ex:Monk .
"""
)

pytestmark = pytest.mark.asyncio


async def _model(content_module: ContentModule) -> CollectionVersionRef:
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Add the fictional model",
        edits=[
            CreateItem(
                OntologyModuleContent(kind="ontology_module", name="Core", turtle=CORE_TURTLE)
            ),
            CreateItem(
                OntologyModuleContent(
                    kind="ontology_module", name="Annotations", turtle=ANNOTATIONS_TURTLE
                )
            ),
            CreateItem(
                ShapesContent(
                    kind="shapes",
                    name="Persons have names",
                    turtle=PERSON_NAME_SHAPES_TURTLE,
                    inference=InferenceMode.NONE,
                )
            ),
            CreateItem(
                CompetencyQuestionContent(
                    kind="competency_question",
                    question="Which persons are there?",
                    sparql=PERSONS_QUERY,
                    example_answer=None,
                    expected_result=None,
                    inference=InferenceMode.OWL_2_RL,
                    tags=(),
                )
            ),
        ],
        actor=ACTOR,
        admit_pins=admit_any_pins,
    )
    return CollectionVersionRef(collection_id=view.record.collection_id, commit=view.diff.head)


async def test_term_details_name_every_statement_and_its_module(
    content_module: ContentModule,
) -> None:
    version = await _model(content_module)

    read = await content_module.ontology.term_details(version, f"{EX}Monk")

    details = read.details
    core, annotations = (module.reference for module in await _modules(content_module, version))
    assert details.term.kind is OntologyTermKind.CLASS
    assert details.declared_in == (core,)
    assert [(s.predicate, s.text, s.language, s.modules) for s in details.labels] == [
        (RDFS_LABEL, "Mönch", "de", (annotations,)),
        (RDFS_LABEL, "Monk", "en", (core,)),
    ]
    assert [(s.predicate, s.text) for s in details.definitions] == [
        (SKOS_DEFINITION, "A person living under monastic vows.")
    ]
    assert details.children == (f"{EX}Abbot",)
    assert [
        (r.axiom, r.on_property, r.constraint, r.filler, r.cardinality)
        for r in details.restrictions
    ] == [
        (
            RestrictionAxiom.SUBCLASS_OF,
            f"{EX}livesIn",
            RestrictionConstraint.SOME_VALUES_FROM,
            f"{EX}Monastery",
            None,
        ),
        (
            RestrictionAxiom.SUBCLASS_OF,
            f"{EX}livesIn",
            RestrictionConstraint.MAX_CARDINALITY,
            None,
            1,
        ),
    ]
    assert "owl:someValuesFrom ex:Monastery" in details.turtle
    assert [usage.item.kind for usage in read.usage] == [ProjectItemKind.ONTOLOGY_MODULE]


async def test_term_usage_lists_shapes_and_questions(content_module: ContentModule) -> None:
    version = await _model(content_module)

    read = await content_module.ontology.term_details(version, f"{EX}Person")

    assert sorted((usage.item.kind, usage.item.name) for usage in read.usage) == [
        (ProjectItemKind.COMPETENCY_QUESTION, "Which persons are there?"),
        (ProjectItemKind.SHAPES, "Persons have names"),
    ]


async def test_unknown_term_is_not_found(content_module: ContentModule) -> None:
    version = await _model(content_module)

    with pytest.raises(DmwError) as missing:
        await content_module.ontology.term_details(version, f"{EX}Nobody")

    assert missing.value.code is ErrorCode.RESOURCE_NOT_FOUND
    assert missing.value.details["resource_kind"] == "ontology_term"


async def _modules(
    content_module: ContentModule, version: CollectionVersionRef
) -> tuple[OntologyModuleSummary, ...]:
    listing = await content_module.ontology.terms(
        version, term_kinds=frozenset(OntologyTermKind), modules=None
    )
    return listing.modules
