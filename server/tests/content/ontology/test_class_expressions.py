"""A changed class reads as its whole definition before and after, never as blank nodes
(3 Dec, IM-DATA-MODEL: a changed definition reads as the definition, before and after).
Fictional terms only."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.class_expressions import (
    ClassAxiom,
    ClassExpression,
    ExpressionKind,
    definition_changes,
)
from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph

EX: Final = FICTIONAL_NAMESPACE
TERMS: Final = """
ex:Living a owl:Class ; rdfs:label "Pfründe"@de , "benefice"@en .
ex:Office a owl:Class ; rdfs:label "office"@en .
ex:hasOffice a owl:ObjectProperty ; rdfs:label "has office"@en .
ex:canon a owl:NamedIndividual , ex:Office ; rdfs:label "canon"@en .
ex:seniorCanon a owl:NamedIndividual , ex:Office ; rdfs:label "senior canon"@en .
ex:Chapter a owl:Class ; rdfs:label "chapter"@en ; rdfs:subClassOf ex:Office .
"""
BEFORE: Final = (
    TERMS
    + """
ex:Prebend a owl:Class ; rdfs:label "prebend"@en ;
    owl:equivalentClass [ owl:intersectionOf ( ex:Living
        [ a owl:Restriction ; owl:onProperty ex:hasOffice ; owl:hasValue ex:canon ] ) ] .
"""
)
AFTER: Final = (
    TERMS
    + """
ex:Prebend a owl:Class ; rdfs:label "prebend"@en ;
    owl:equivalentClass [ owl:intersectionOf ( ex:Living
        [ a owl:Restriction ; owl:onProperty ex:hasOffice ;
          owl:someValuesFrom [ owl:oneOf ( ex:canon ex:seniorCanon ) ] ] ) ] .
"""
)
MODULE: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"


def _model(turtle: str) -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    content = (PREFIXES + turtle).encode()
    parsed = syntax.parse_turtle(content, maximum_triples=10_000)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    return model_graph(
        [
            ModuleGraph(
                reference=VersionRef.parse(f"{MODULE}@{blob}"),
                name="module",
                prefixes=dict(parsed.prefixes),
                graph=canonical_graph(parsed.triples, syntax),
            )
        ]
    )


def _named(name: str) -> ClassExpression:
    return ClassExpression(ExpressionKind.NAMED, iri=EX + name)


def test_a_widened_definition_reads_whole_before_and_after_with_labels() -> None:
    changes = definition_changes(_model(BEFORE), _model(AFTER), [EX + "Prebend", EX + "Chapter"])

    assert list(changes) == [EX + "Prebend"]  # an unchanged class is not listed
    change = changes[EX + "Prebend"]
    assert change.before is not None
    assert change.after is not None
    [before] = change.before.statements
    [after] = change.after.statements
    assert before.axiom is ClassAxiom.EQUIVALENT_CLASS
    assert before.expression == ClassExpression(
        ExpressionKind.AND,
        operands=(
            _named("Living"),
            ClassExpression(
                ExpressionKind.VALUE, on_property=EX + "hasOffice", operands=(_named("canon"),)
            ),
        ),
    )
    assert after.expression == ClassExpression(
        ExpressionKind.AND,
        operands=(
            _named("Living"),
            ClassExpression(
                ExpressionKind.SOME,
                on_property=EX + "hasOffice",
                operands=(
                    ClassExpression(
                        ExpressionKind.ONE_OF, operands=(_named("canon"), _named("seniorCanon"))
                    ),
                ),
            ),
        ),
    )
    # Every term the definition names comes with its labels, properties and individuals too.
    labels = {
        iri.removeprefix(EX): {label.text for label in found}
        for iri, found in change.after.labels.items()
    }
    assert labels["Living"] == {"Pfründe", "benefice"}
    assert labels["hasOffice"] == {"has office"}
    assert labels["seniorCanon"] == {"senior canon"}


def test_a_new_class_has_no_definition_before_and_properties_are_not_classes() -> None:
    added = TERMS + "ex:Dean a owl:Class ; rdfs:subClassOf ex:Office .\n"
    changes = definition_changes(_model(TERMS), _model(added), [EX + "Dean", EX + "hasOffice"])

    assert list(changes) == [EX + "Dean"]
    assert changes[EX + "Dean"].before is None
    after = changes[EX + "Dean"].after
    assert after is not None
    assert [(s.axiom, s.expression) for s in after.statements] == [
        (ClassAxiom.SUBCLASS_OF, _named("Office"))
    ]


def test_a_part_it_cannot_put_into_words_is_named_unreadable_not_dropped() -> None:
    inverse = (
        TERMS
        + """
ex:Holder a owl:Class ;
    rdfs:subClassOf [ a owl:Restriction ; owl:onProperty [ owl:inverseOf ex:hasOffice ] ;
                      owl:someValuesFrom ex:Office ] .
"""
    )
    changes = definition_changes(_model(TERMS), _model(inverse), [EX + "Holder"])

    after = changes[EX + "Holder"].after
    assert after is not None
    assert [s.expression.kind for s in after.statements] == [ExpressionKind.UNREADABLE]
