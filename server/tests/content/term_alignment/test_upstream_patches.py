"""Spec: the ontology loop's draft pull request (M6; orchestrator's ruling of 3 Dec: "A PR
that rewrites Daniel's whole file is unreviewable for him"). A reviewed change reaches the
upstream file as its graph delta: every statement it does not touch keeps its bytes and
comments, the result parses to exactly the expected graph, and where the file's text cannot
be kept the whole file is rewritten canonically and marked so. All names are fictional."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.rdf.canonical_graphs import CanonicalGraph, canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.content.rdf.turtle_statements import UnsplittableTurtleError, turtle_statements
from dmw.content.term_alignment.upstream_patches import PatchedSource, patched_source
from dmw.kernel.errors import DmwError, ErrorCode

SYNTAX: Final = OxigraphRdfSyntax()
MAXIMUM: Final = 10_000

UPSTREAM: Final = """\
@prefix ex: <https://example.invalid/onto#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .

# Benefices, as the fictional team models them.
ex:Benefice a rdfs:Class ;
    rdfs:label "Benefice"@en .   # kept as written

ex:Office a rdfs:Class ;
    rdfs:label "Office"@en ;
    rdfs:comment "An office. Version 1.5 of ex:a.b." .

ex:Expectancy a rdfs:Class .
"""


def _graph(text: str) -> CanonicalGraph:
    return canonical_graph(
        SYNTAX.parse_turtle(text.encode(), maximum_triples=MAXIMUM).triples, SYNTAX
    )


def _patched(base: str, head: str, source: str = UPSTREAM) -> PatchedSource | None:
    return patched_source(
        source, base=_graph(base), head=_graph(head), syntax=SYNTAX, maximum_triples=MAXIMUM
    )


def _with(text: str, *, old: str, new: str) -> str:
    assert old in text
    return text.replace(old, new)


def test_only_the_changed_subject_is_rewritten_and_everything_else_keeps_its_bytes() -> None:
    head = _with(UPSTREAM, old='rdfs:label "Office"@en ;', new='rdfs:label "Church office"@en ;')

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert not patched.rewritten
    assert _graph(patched.text) == _graph(head)
    assert "# Benefices, as the fictional team models them." in patched.text
    assert 'rdfs:label "Benefice"@en .   # kept as written' in patched.text
    assert patched.text.index("Church office") < patched.text.index("ex:Expectancy")
    assert patched.text.startswith(UPSTREAM.split("ex:Office", 1)[0])


def test_a_removed_subject_loses_its_statement_and_a_new_one_is_appended() -> None:
    head = (
        _with(UPSTREAM, old="ex:Expectancy a rdfs:Class .\n", new="")
        + 'ex:Provision a rdfs:Class ; rdfs:label "Provision"@en .\n'
    )

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert not patched.rewritten
    assert _graph(patched.text) == _graph(head)
    assert "Expectancy" not in patched.text
    assert patched.text.rstrip().endswith('rdfs:label "Provision"@en .')
    assert "# kept as written" in patched.text


def test_the_change_set_delta_is_applied_not_the_change_sets_whole_module() -> None:
    # The upstream file moved on since DMW's base: a change on another subject stays.
    base = UPSTREAM
    head = _with(
        base,
        old="ex:Expectancy a rdfs:Class .",
        new='ex:Expectancy a rdfs:Class ; rdfs:label "Expectancy"@en .',
    )
    upstream = _with(UPSTREAM, old='rdfs:label "Benefice"@en .', new='rdfs:label "Pfründe"@de .')

    patched = _patched(base, head, upstream)

    assert patched is not None
    assert 'rdfs:label "Pfründe"@de .' in patched.text
    assert _graph(patched.text) == _graph(
        _with(
            upstream,
            old="ex:Expectancy a rdfs:Class .",
            new='ex:Expectancy a rdfs:Class ; rdfs:label "Expectancy"@en .',
        )
    )


def test_a_file_that_already_holds_the_change_gives_nothing_to_write() -> None:
    head = _with(
        UPSTREAM,
        old="ex:Expectancy a rdfs:Class .",
        new='ex:Expectancy a rdfs:Class ; rdfs:label "E"@en .',
    )

    assert _patched(UPSTREAM, head, head) is None


def test_where_the_text_cannot_be_kept_the_whole_file_is_rewritten_and_marked() -> None:
    # A change on a blank node no named subject reaches: no statement owns it.
    head = UPSTREAM + '[] rdfs:label "Anonymous"@en .\n'

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert patched.rewritten
    assert _graph(patched.text) == _graph(head)


def test_a_change_that_rests_on_an_earlier_dmw_change_upstream_lacks_is_refused() -> None:
    # Upstream says 1; an earlier DMW change made it 2, not proposed; this one makes it 3.
    # Applied alone, the removal of 2 would miss and the file would say both 1 and 3.
    restriction = """\
@prefix ex: <https://example.invalid/onto#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .

ex:Benefice a owl:Class ;
    owl:equivalentClass [ a owl:Restriction ; owl:onProperty ex:holder ;
        owl:cardinality {} ] .
"""
    upstream, base, head = (restriction.replace("{}", count) for count in ("1", "2", "3"))

    with pytest.raises(DmwError) as refused:
        _patched(base, head, upstream)

    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    assert refused.value.details["subjects"] == ["https://example.invalid/onto#Benefice"]


def test_a_crlf_file_keeps_its_line_endings_and_an_untouched_multiline_literal() -> None:
    upstream = (
        "@prefix ex: <https://example.invalid/onto#> .\r\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\r\n\r\n"
        'ex:Office rdfs:comment """First line\nsecond line""" .\n\r\n'
        'ex:Benefice rdfs:label "Benefice"@en .\r\n'
    )
    head = _with(
        upstream, old='"Benefice"@en .', new='"Church benefice"@en ; rdfs:comment "A living" .'
    )

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert not patched.rewritten
    assert _graph(patched.text) == _graph(head)
    assert 'ex:Office rdfs:comment """First line\nsecond line""" .\n\r\n' in patched.text
    replaced = patched.text[patched.text.index("ex:Benefice") :]
    assert replaced.count("\n") > 1
    assert "\n" not in replaced.replace("\r\n", "")


def test_a_prefix_declared_after_the_changed_statement_still_gives_the_expected_graph() -> None:
    upstream = (
        '<https://example.invalid/onto#Office> <http://www.w3.org/2000/01/rdf-schema#label> "O" .\n'
        "PREFIX ex: <https://example.invalid/onto#>\n"
        "ex:Benefice a ex:Class .\n"
    )
    head = _with(upstream, old='"O"', new='"Office"')

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('ex:a ex:p "1.5 ex:x. y" .\nex:b ex:p 1.5 .', 2),
        ("ex:a.b ex:p ex:c.d .\n", 1),
        ('ex:a ex:p """long. "quoted" ."""" .', 1),
        ("PREFIX ex: <https://example.invalid/>\nex:a ex:p [ ex:q ( 1 2 ) ] .", 2),
        ("ex:a ex:p <https://example.invalid/x.y> . # a comment . here\nex:b ex:p ex:c.", 2),
        ('ex:a ex:p "old" .ex:b ex:q 1 .', 2),
        ('ex:a ex:p "old".ex:b ex:q 1 .', 2),
    ],
)
def test_statements_end_only_at_a_full_stop_outside_names_numbers_strings_and_iris(
    text: str, expected: int
) -> None:
    assert len(turtle_statements(text)) == expected


def test_a_text_ending_inside_a_string_cannot_be_split() -> None:
    with pytest.raises(UnsplittableTurtleError):
        turtle_statements('ex:a ex:p "open .\n')
