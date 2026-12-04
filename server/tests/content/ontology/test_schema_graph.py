"""The schema graph and the walks over it: neighbourhoods, paths, and slices by relation."""

from __future__ import annotations

from dmw.content.ontology.reads import SliceWalk, ontology_slice
from dmw.content.ontology.schema_graph import Direction, Edge, Relation, schema_graph
from tests.content.ontology.register_fixture import EX, register_model
from tests.content.ontology.test_class_expressions import TERMS, model_of
from tests.fictional_ontologies import FICTIONAL_NAMESPACE


def test_edges_read_unions_restrictions_and_individuals() -> None:
    graph = schema_graph(register_model())
    belongs = {
        e.target for e in graph.edges(f"{EX}belongsTo", relations=frozenset({Relation.DOMAIN}))
    }
    assert belongs == {f"{EX}Monastery", f"{EX}Cleric"}
    assert Edge(f"{EX}Monk", Relation.RESTRICTS, f"{EX}livesIn") in graph.outgoing[f"{EX}Monk"]
    assert (
        Edge(f"{EX}Monk", Relation.RESTRICTS_TO, f"{EX}Monastery", via=f"{EX}livesIn")
        in graph.outgoing[f"{EX}Monk"]
    )
    assert (
        Edge(f"{EX}VaticanRegister", Relation.INSTANCE_OF, f"{EX}Register")
        in graph.outgoing[f"{EX}VaticanRegister"]
    )
    assert graph.ancestors(f"{EX}Abbot") == (
        f"{EX}Monk",
        f"{EX}Cleric",
        f"{EX}Person",
        f"{EX}Agent",
        "http://example.invalid/other#Entity",  # undeclared, but still a named parent
    )


def test_a_walk_follows_the_asked_relations_and_direction() -> None:
    model = register_model()
    properties = ontology_slice(
        model,
        [f"{EX}Person"],
        depth=1,
        walk=SliceWalk(
            relations=frozenset({Relation.DOMAIN, Relation.RANGE}), direction=Direction.INCOMING
        ),
    )
    assert set(properties.included_iris) == {f"{EX}Person", f"{EX}livesIn", f"{EX}hasRecipient"}
    parents = ontology_slice(
        model,
        [f"{EX}Abbot"],
        depth=3,
        walk=SliceWalk(relations=frozenset({Relation.SUBCLASS_OF}), direction=Direction.OUTGOING),
    )
    assert set(parents.included_iris) == {f"{EX}Abbot", f"{EX}Monk", f"{EX}Cleric", f"{EX}Person"}


def test_slice_walk_keeps_the_default_and_can_connect_terms() -> None:
    model = register_model()
    default = ontology_slice(model, [f"{EX}Monk"], depth=1)
    assert {f"{EX}Cleric", f"{EX}Abbot"} <= set(default.included_iris)
    assert f"{EX}livesIn" not in default.included_iris  # its domain is Person, not Monk
    connected = ontology_slice(
        model, [f"{EX}Abbot", f"{EX}Diocese"], depth=0, walk=SliceWalk(connect=True)
    )
    assert connected.paths  # Abbot, Monk, Cleric, belongs to, Diocese
    assert f"{EX}belongsTo" in connected.included_iris
    assert all(
        e.source in connected.included_iris and e.target in connected.included_iris
        for e in connected.edges
    )


def test_an_equivalence_written_from_the_expression_restricts_the_class_too() -> None:
    """Sol r2: the graph read `[ ... ] owl:equivalentClass ex:Prebend` as nothing; it reads
    class expressions through module B's one reader now."""
    reversed_definition = TERMS + (
        "ex:Prebend a owl:Class .\n"
        "[ a owl:Restriction ; owl:onProperty ex:hasOffice ; owl:hasValue ex:canon ]"
        " owl:equivalentClass ex:Prebend .\n"
    )
    graph = schema_graph(model_of(reversed_definition))

    prebend = f"{FICTIONAL_NAMESPACE}Prebend"
    office, canon = f"{FICTIONAL_NAMESPACE}hasOffice", f"{FICTIONAL_NAMESPACE}canon"
    assert Edge(prebend, Relation.RESTRICTS, office) in graph.outgoing[prebend]
    assert Edge(prebend, Relation.RESTRICTS_TO, canon, via=office) in graph.outgoing[prebend]
