"""Which terms a data-model update changes (reviews.md R-5, #250): a term changes when a
statement about it changes, not when a new statement only points to it. Fictional
ontologies shaped like a real additive update: a new subclass of a used class, a new
property pointing to used classes, a widened domain."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.conflicts.term_changes import term_changes
from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.public.reviews import TermChangeKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef
from tests.fictional_ontologies import FICTIONAL_NAMESPACE, PREFIXES

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph

EX: Final = FICTIONAL_NAMESPACE
BASE: Final = """
ex:Event a owl:Class ; rdfs:label "event"@en .
ex:State a owl:Class ; rdfs:label "state"@en .
ex:Grant a owl:Class ; rdfs:label "grant"@en ; rdfs:subClassOf ex:Event .
ex:ValueState a owl:Class ; rdfs:label "value state"@en ; rdfs:subClassOf ex:State .
ex:Person a owl:Class ; rdfs:label "person"@en .
ex:estimatedValue a owl:ObjectProperty ; rdfs:label "estimated value"@en ;
    rdfs:domain ex:ValueState .
ex:petitioner a owl:ObjectProperty ; rdfs:label "petitioner"@en ;
    rdfs:domain ex:Event ; rdfs:range ex:Person .
"""
ADDITIVE: Final = (
    BASE.replace(
        "rdfs:domain ex:ValueState .",
        "rdfs:domain [ a owl:Class ; owl:unionOf ( ex:ValueState ex:JointValueState ) ] .",
    )
    + """
ex:Mandate a owl:Class ; rdfs:label "mandate"@en ; rdfs:subClassOf ex:Event ;
    rdfs:subClassOf [ a owl:Restriction ; owl:onProperty ex:petitioner ;
                      owl:someValuesFrom ex:Person ] .
ex:JointValueState a owl:Class ; rdfs:label "joint value state"@en ;
    rdfs:subClassOf ex:State .
ex:jointlyValued a owl:ObjectProperty ; rdfs:label "jointly valued"@en ;
    rdfs:domain ex:JointValueState ; rdfs:range ex:Grant .
ex:exampleRole a owl:NamedIndividual , ex:State ; ex:petitioner ex:somebody .
[] a owl:AllDisjointClasses ; owl:members ( ex:Mandate ex:JointValueState ) .
"""
)
USED_TERMS: Final = (
    "Event",
    "State",
    "Grant",
    "ValueState",
    "Person",
    "estimatedValue",
    "petitioner",
)


def _model(turtle: str) -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    content = (PREFIXES + turtle).encode()
    parsed = syntax.parse_turtle(content, maximum_triples=10_000)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    module = ModuleGraph(
        reference=VersionRef.parse(f"01a15806-d722-75c5-a78e-28ba8305c95a@{blob}"),
        name="fictional core",
        prefixes=dict(parsed.prefixes),
        graph=canonical_graph(parsed.triples, syntax),
    )
    return model_graph([module])


def _changes(before: str, after: str) -> dict[str, tuple[TermChangeKind, ...]]:
    return {
        change.iri.removeprefix(EX): change.kinds
        for change in term_changes(_model(before), _model(after))
    }


def test_an_additive_update_changes_no_term_it_only_points_to() -> None:
    changes = _changes(BASE, ADDITIVE)

    assert not set(USED_TERMS) & set(changes), "new statements only point to these terms"
    assert changes == {
        "Mandate": (TermChangeKind.ADDED,),
        "JointValueState": (TermChangeKind.ADDED,),
        "jointlyValued": (TermChangeKind.ADDED,),
        "exampleRole": (TermChangeKind.ADDED,),
    }


def test_a_domain_widened_to_a_superclass_or_dropped_changes_nothing() -> None:
    to_superclass = BASE.replace("rdfs:domain ex:ValueState .", "rdfs:domain ex:State .")
    dropped = BASE.replace("rdfs:domain ex:ValueState .", ".").replace("en ;\n    .", "en .")

    assert "estimatedValue" not in _changes(BASE, to_superclass)
    assert "estimatedValue" not in _changes(BASE, dropped)


@pytest.mark.parametrize(
    "narrowed",
    [
        BASE.replace("rdfs:range ex:Person .", "rdfs:range ex:Grant ."),
        BASE.replace("rdfs:domain ex:ValueState .", "rdfs:domain ex:ValueState , ex:Grant ."),
        BASE.replace("rdfs:domain ex:Event ;", "rdfs:domain ex:Grant ;"),
        BASE.replace(
            "rdfs:domain ex:ValueState .",
            "rdfs:domain [ a owl:Class ; owl:intersectionOf ( ex:ValueState ex:Grant ) ] .",
        ),
    ],
    ids=["other_range", "a_second_domain", "a_subclass_domain", "an_intersection"],
)
def test_a_narrowed_or_replaced_domain_or_range_changes_the_propertys_signature(
    narrowed: str,
) -> None:
    changes = _changes(BASE, narrowed)

    assert len(changes) == 1
    (kinds,) = changes.values()
    assert kinds == (TermChangeKind.SIGNATURE_CHANGED,)


def test_a_used_terms_own_statements_still_change_it() -> None:
    renamed = BASE.replace("ex:Grant", "ex:Conferral")
    removed = BASE.replace('ex:Person a owl:Class ; rdfs:label "person"@en .\n', "")
    relabelled = BASE.replace('"grant"@en', '"award"@en')
    moved = BASE.replace("rdfs:subClassOf ex:Event .", "rdfs:subClassOf ex:State .")
    disjoint = BASE + "ex:ValueState owl:disjointWith ex:Grant .\n"

    assert _changes(BASE, renamed)["Grant"] == (TermChangeKind.REMOVED, TermChangeKind.RENAMED)
    assert _changes(BASE, removed)["Person"] == (TermChangeKind.REMOVED,)
    assert _changes(BASE, relabelled) == {"Grant": (TermChangeKind.LABEL_CHANGED,)}
    assert _changes(BASE, moved) == {"Grant": (TermChangeKind.HIERARCHY_CHANGED,)}
    assert _changes(BASE, disjoint) == {
        "ValueState": (TermChangeKind.SIGNATURE_CHANGED,),
        "Grant": (TermChangeKind.SIGNATURE_CHANGED,),
    }, "a symmetric statement changes both ends"
