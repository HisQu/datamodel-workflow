"""Which terms a data-model update changes (reviews.md R-5, #250): a term changes when a
statement about it changes, not when a new statement only points to it. Fictional
ontologies shaped like a real additive update: a new subclass of a used class, a new
property pointing to used classes, a widened domain."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.conflicts.conflict_checker import _own_changes
from dmw.content.conflicts.term_changes import term_changes
from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.public.reviews import TermChangeKind
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.ids import ItemId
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


MODULE: Final = "01a15806-d722-75c5-a78e-28ba8305c95a"
OTHER_MODULE: Final = "01a15806-d722-75c5-a78e-28ba8305c95b"


def _model(turtle: str) -> ModelGraph:
    return _modules({MODULE: turtle})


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
    assert _changes(BASE, relabelled) == {"Grant": (TermChangeKind.WORDING_CHANGED,)}
    assert _changes(BASE, moved) == {"Grant": (TermChangeKind.HIERARCHY_CHANGED,)}
    assert _changes(BASE, disjoint) == {
        "ValueState": (TermChangeKind.SIGNATURE_CHANGED,),
        "Grant": (TermChangeKind.SIGNATURE_CHANGED,),
    }, "a symmetric statement changes both ends"


def test_notes_and_labels_change_a_terms_wording_and_a_definition_its_meaning() -> None:
    skos = "http://www.w3.org/2004/02/skos/core#"
    noted = BASE.replace(
        'ex:Grant a owl:Class ; rdfs:label "grant"@en ;',
        f'ex:Grant a owl:Class ; rdfs:label "grant"@en ; <{skos}scopeNote> "Not a loan."@en ,'
        f' "Kein Darlehen."@de ; <{skos}altLabel> "award"@en ; <{skos}example> "A gift."@en ;',
    )
    defined = BASE.replace(
        'ex:Person a owl:Class ; rdfs:label "person"@en .',
        f'ex:Person a owl:Class ; rdfs:label "person"@en ; <{skos}definition> "A human."@en .',
    )

    assert _changes(BASE, noted) == {"Grant": (TermChangeKind.WORDING_CHANGED,)}
    assert _changes(BASE, defined) == {"Person": (TermChangeKind.DEFINITION_CHANGED,)}
    assert not TermChangeKind.WORDING_CHANGED.changes_meaning
    assert TermChangeKind.DEFINITION_CHANGED.changes_meaning


def test_symmetric_and_n_ary_axioms_change_every_term_they_name() -> None:
    expression = (
        BASE
        + "ex:Pair a owl:Class ; owl:equivalentClass _:pair .\n"
        + "_:pair owl:intersectionOf ( ex:Grant ex:ValueState ) .\n"
    )
    disjoint_expression = expression + "_:pair owl:disjointWith ex:Person .\n"
    members = BASE + "[] a owl:AllDisjointClasses ; owl:members ( ex:Grant ex:Person ) .\n"
    properties = BASE + "ex:estimatedValue owl:propertyDisjointWith ex:petitioner .\n"

    assert {"Pair", "Person"} <= set(_changes(expression, disjoint_expression))
    assert _changes(BASE, members) == {
        "Grant": (TermChangeKind.SIGNATURE_CHANGED,),
        "Person": (TermChangeKind.SIGNATURE_CHANGED,),
    }
    assert _changes(BASE, properties) == {
        "estimatedValue": (TermChangeKind.SIGNATURE_CHANGED,),
        "petitioner": (TermChangeKind.SIGNATURE_CHANGED,),
    }


OFFICES: Final = (
    "ex:bishop a owl:NamedIndividual . ex:dean a owl:NamedIndividual .\n"
    "[] a owl:AllDifferent ; owl:distinctMembers ( ex:bishop ex:dean ) .\n"
    "[] a owl:AllDisjointClasses ; owl:members ( ex:Grant ex:Person ex:Event ) .\n"
)


def test_an_n_ary_axiom_that_only_gains_members_changes_only_the_new_members() -> None:
    """#250, 2 Dec: an `owl:AllDifferent` list that gained new offices flagged every old
    office as changed, and every item using one as a conflict."""
    before = BASE + OFFICES
    grown = (
        BASE
        + OFFICES.replace("ex:bishop ex:dean )", "ex:bishop ex:dean ex:provost )")
        + "ex:provost a owl:NamedIndividual .\n"
    )

    assert _changes(before, grown) == {"provost": (TermChangeKind.ADDED,)}
    beside = (
        before + "[] a owl:AllDifferent ; owl:distinctMembers ( ex:bishop ex:dean ex:provost ) .\n"
    )
    assert _changes(before, beside + "ex:provost a owl:NamedIndividual .\n") == {
        "provost": (TermChangeKind.ADDED,)
    }, "a wider list beside the unchanged one relates nothing new among the old members"
    annotated = before.replace(
        "[] a owl:AllDisjointClasses ;", "[] a owl:AllDisjointClasses ; rdfs:seeAlso ex:Event ;"
    )
    assert _changes(before, annotated) == {}, "an axiom's annotation names no member"


def test_two_n_ary_axioms_merged_change_every_member_they_relate_anew() -> None:
    """Two lists of known terms made one says each of them is distinct from the other list's."""
    two = BASE + (
        "ex:bishop a owl:NamedIndividual . ex:dean a owl:NamedIndividual .\n"
        "ex:abbot a owl:NamedIndividual . ex:prior a owl:NamedIndividual .\n"
    )
    before = two + (
        "[] a owl:AllDifferent ; owl:distinctMembers ( ex:bishop ex:dean ) .\n"
        "[] a owl:AllDifferent ; owl:distinctMembers ( ex:abbot ex:prior ) .\n"
    )
    merged = (
        two
        + "[] a owl:AllDifferent ; owl:distinctMembers ( ex:bishop ex:dean ex:abbot ex:prior ) .\n"
    )

    assert set(_changes(before, merged)) == {"bishop", "dean", "abbot", "prior"}


@pytest.mark.parametrize(
    "after",
    [
        BASE + OFFICES.replace("ex:Grant ex:Person ex:Event", "ex:Grant ex:Person"),
        BASE + OFFICES.replace("ex:Grant ex:Person ex:Event", "ex:Grant ex:Person ex:Mandate"),
        BASE + OFFICES.replace("[] a owl:AllDisjointClasses", "[] a owl:AllDifferent"),
        BASE + OFFICES.split("[] a owl:AllDisjointClasses")[0],
        BASE
        + OFFICES.replace(
            "owl:members ( ex:Grant ex:Person ex:Event )",
            "rdfs:seeAlso ex:Event ; owl:members ( ex:Grant ex:Person )",
        ),
    ],
    ids=["shrunk", "a_member_replaced", "another_axiom_type", "removed", "shrunk_still_naming"],
)
def test_an_n_ary_axiom_that_loses_a_member_changes_all_its_old_members(after: str) -> None:
    changes = _changes(BASE + OFFICES, after)

    for old_member in ("Grant", "Person", "Event"):
        assert changes[old_member] == (TermChangeKind.SIGNATURE_CHANGED,)
    assert not {"bishop", "dean"} & set(changes), "the other, unchanged axiom changes nobody"


def test_the_ontology_header_is_no_term() -> None:
    """A module's own version (`owl:versionInfo`) is its release, not a term without a label."""
    header = '<https://example.org/fictional-ontology> a owl:Ontology ; owl:versionInfo "{}" .\n'

    assert _changes(BASE + header.format("1.0.0"), BASE + header.format("1.1.0")) == {}


def test_an_annotated_new_subclass_axiom_changes_only_the_new_subclass() -> None:
    annotated = BASE + (
        'ex:Fresh a owl:Class ; rdfs:label "fresh"@en ; rdfs:subClassOf ex:Grant .\n'
        "[] a owl:Axiom ; owl:annotatedSource ex:Fresh ; "
        "owl:annotatedProperty rdfs:subClassOf ; owl:annotatedTarget ex:Grant ; "
        'rdfs:comment "Why the fictional subclass exists."@en .\n'
    )

    assert _changes(BASE, annotated) == {"Fresh": (TermChangeKind.ADDED,)}


@pytest.mark.parametrize(
    ("before", "after", "changed"),
    [
        (
            "ex:A a owl:Class , owl:ObjectProperty . ex:B a owl:Class , owl:ObjectProperty .\n"
            "ex:A rdfs:subPropertyOf ex:B .\nex:p a owl:ObjectProperty ; rdfs:domain ex:A .\n",
            "ex:A a owl:Class , owl:ObjectProperty . ex:B a owl:Class , owl:ObjectProperty .\n"
            "ex:A rdfs:subPropertyOf ex:B .\nex:p a owl:ObjectProperty ; rdfs:domain ex:B .\n",
            True,
        ),
        (
            "ex:p rdfs:domain ex:A .\n",
            "ex:p rdfs:domain ex:B .\n",
            True,
        ),
        (
            "ex:p a owl:ObjectProperty ;\n"
            "    rdfs:domain [ a owl:Class ; owl:intersectionOf ( ex:A ex:B ) ] .\n",
            "ex:p a owl:ObjectProperty ; rdfs:domain owl:Thing .\n",
            False,
        ),
    ],
    ids=["property_ancestry_is_no_class_ancestry", "bounded_where_not_declared", "to_thing"],
)
def test_a_domain_is_judged_by_class_subsumption_wherever_the_property_is_declared(
    before: str, after: str, *, changed: bool
) -> None:
    assert ("p" in _changes(before, after)) is changed


def test_a_module_that_only_points_to_a_term_does_not_claim_its_change() -> None:
    """Another module's change of the term still reaches the items of this one."""
    first, second = MODULE, OTHER_MODULE
    base = _modules({first: 'ex:A a owl:Class ; rdfs:label "a"@en .\n', second: ""})
    head = _modules(
        {
            first: 'ex:A a owl:Class ; rdfs:label "another a"@en .\n',
            second: "ex:Fresh a owl:Class ; rdfs:subClassOf ex:A .\n",
        }
    )

    own = _own_changes(base, head)

    assert {iri.removeprefix(EX) for iri in own[ItemId.parse(second)]} == {"Fresh"}
    assert {iri.removeprefix(EX) for iri in own[ItemId.parse(first)]} == {"A"}


def _modules(turtles: dict[str, str]) -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    modules = []
    for item_id, turtle in turtles.items():
        content = (PREFIXES + turtle).encode()
        parsed = syntax.parse_turtle(content, maximum_triples=10_000)
        blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
        modules.append(
            ModuleGraph(
                reference=VersionRef.parse(f"{item_id}@{blob}"),
                name=item_id,
                prefixes=dict(parsed.prefixes),
                graph=canonical_graph(parsed.triples, syntax),
            )
        )
    return model_graph(modules)
