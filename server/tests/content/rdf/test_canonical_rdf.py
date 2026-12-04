"""Canonical RDF items and the triple-level diff (FR-VERSION-7, content spec D-9, D-12):
reformatting and blank-node relabelling change nothing, real changes show precisely."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.project.rdf_item_files import RdfItemCodec, RdfItemLimits
from dmw.content.public.project import OntologyModuleContent
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.terms import n_triples_line
from dmw.content.rdf.triple_diff import diff_graphs
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import ItemId
from tests.fictional_ontologies import (
    CORE_TURTLE,
    CORE_TURTLE_REFORMATTED,
    FICTIONAL_NAMESPACE,
    PREFIXES,
)

CODEC: Final = RdfItemCodec(
    syntax=OxigraphRdfSyntax(),
    limits=RdfItemLimits(maximum_item_bytes=1_000_000, maximum_item_triples=10_000),
)
ITEM_ID: Final = ItemId.generate()
EX: Final = FICTIONAL_NAMESPACE


def _stored(turtle: str) -> bytes:
    content = OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=turtle)
    return CODEC.serialise(ITEM_ID, content).content


def _diff_lines(old_turtle: str, new_turtle: str) -> tuple[list[str], list[str]]:
    diff = diff_graphs(
        CODEC.parse(_stored(old_turtle)).graph, CODEC.parse(_stored(new_turtle)).graph
    )
    return (
        [n_triples_line(triple) for triple in diff.added_triples],
        [n_triples_line(triple) for triple in diff.removed_triples],
    )


def test_reformatting_and_relabelling_give_the_same_bytes_and_no_diff() -> None:
    assert _stored(CORE_TURTLE) == _stored(CORE_TURTLE_REFORMATTED)
    assert _diff_lines(CORE_TURTLE, CORE_TURTLE_REFORMATTED) == ([], [])


def test_blank_node_labels_of_the_upload_do_not_matter() -> None:
    first = PREFIXES + "ex:A ex:p _:x . _:x ex:q ex:B . ex:C ex:p _:y . _:y ex:q ex:B ."
    swapped = PREFIXES + "ex:A ex:p _:y . _:y ex:q ex:B . ex:C ex:p _:x . _:x ex:q ex:B ."

    assert _stored(first) == _stored(swapped)


def test_stored_item_is_a_fixed_point() -> None:
    stored = _stored(CORE_TURTLE)

    assert _stored(stored.decode()) == stored


def test_added_property_shows_exactly_its_triples() -> None:
    changed = CORE_TURTLE + 'ex:name a owl:DatatypeProperty ; rdfs:label "name"@en .\n'

    added, removed = _diff_lines(CORE_TURTLE, changed)

    assert removed == []
    assert added == [
        f"<{EX}name> <http://www.w3.org/1999/02/22-rdf-syntax-ns#type> "
        "<http://www.w3.org/2002/07/owl#DatatypeProperty> .",
        f'<{EX}name> <http://www.w3.org/2000/01/rdf-schema#label> "name"@en .',
    ]


def test_changed_restriction_is_one_axiom_out_and_one_in_and_touches_its_terms() -> None:
    changed = CORE_TURTLE.replace("owl:someValuesFrom ex:Monastery", "owl:allValuesFrom ex:Abbey")

    diff = diff_graphs(CODEC.parse(_stored(CORE_TURTLE)).graph, CODEC.parse(_stored(changed)).graph)

    # The restriction is one blank-node component of four triples: it goes out whole and
    # comes back whole; nothing else in the module changes.
    assert len(diff.removed_triples) == len(diff.added_triples) == 4
    assert {triple.predicate.value.rsplit("#")[1] for triple in diff.added_triples} == {
        "subClassOf",
        "type",
        "onProperty",
        "allValuesFrom",
    }
    assert [term.value for term in diff.touched_terms] == [
        f"{EX}Abbey",
        f"{EX}Monastery",
        f"{EX}Monk",
        f"{EX}livesIn",
    ]


def test_literals_keep_their_exact_lexical_form() -> None:
    padded = PREFIXES + 'ex:A ex:count "01"^^<http://www.w3.org/2001/XMLSchema#integer> .'
    plain = PREFIXES + 'ex:A ex:count "1"^^<http://www.w3.org/2001/XMLSchema#integer> .'

    added, removed = _diff_lines(padded, plain)

    assert len(added) == len(removed) == 1


@pytest.mark.parametrize(
    "turtle",
    [
        pytest.param(PREFIXES + "ex:A ex:p .", id="does not parse"),
        pytest.param(
            "<relative> <http://example.invalid/p> <http://example.invalid/o> .", id="relative IRI"
        ),
        pytest.param(PREFIXES + "ex:A ex:p << ex:B ex:q ex:C >> .", id="RDF 1.2 triple term"),
    ],
)
def test_turtle_outside_rdf_1_1_with_absolute_iris_is_rejected(turtle: str) -> None:
    with pytest.raises(DmwError) as raised:
        _stored(turtle)

    assert raised.value.code is ErrorCode.RDF_SYNTAX_INVALID


def test_items_beyond_the_triple_limit_are_rejected_while_parsing() -> None:
    small = RdfItemCodec(
        syntax=OxigraphRdfSyntax(),
        limits=RdfItemLimits(maximum_item_bytes=1_000_000, maximum_item_triples=3),
    )
    content = OntologyModuleContent(kind="ontology_module", name="Too big", turtle=CORE_TURTLE)

    with pytest.raises(DmwError) as raised:
        small.serialise(ITEM_ID, content)

    assert raised.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
