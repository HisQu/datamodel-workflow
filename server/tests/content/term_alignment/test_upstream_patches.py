"""Spec: the ontology loop's draft pull request (M6; orchestrator's rulings of 3 Dec: "A PR that
rewrites Daniel's whole file is unreviewable for him"; round 3: Daniel writes his Turtle by hand,
so DMW places a change exactly or refuses it). A reviewed change reaches the upstream file
operation by operation: every byte outside a statement it touches stays, a touched statement is
re-laid alone and named, an added value is folded into its term's statement by insertion alone,
in the file's layout, an operation upstream holds already is skipped, and a change that cannot
be placed exactly is refused with the statement named. All names are fictional."""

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
ONTO: Final = "https://example.invalid/onto#"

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
OFFICE: Final = UPSTREAM[UPSTREAM.index("ex:Office") : UPSTREAM.index("\n\nex:Expectancy")]


def _graph(text: str) -> CanonicalGraph:
    """As the import reads a module: line endings made LF."""
    lf = text.replace("\r\n", "\n")
    return canonical_graph(
        SYNTAX.parse_turtle(lf.encode(), maximum_triples=MAXIMUM).triples, SYNTAX
    )


def _patched(base: str, head: str, source: str = UPSTREAM) -> PatchedSource | None:
    return patched_source(
        source,
        base=_graph(base),
        head=_graph(head),
        syntax=SYNTAX,
        maximum_triples=MAXIMUM,
        path="onto.ttl",
    )


def _refused(base: str, head: str, source: str = UPSTREAM) -> DmwError:
    with pytest.raises(DmwError) as refused:
        _patched(base, head, source)
    assert refused.value.code is ErrorCode.CONTENT_VERSION_CONFLICT
    return refused.value


def _with(text: str, *, old: str, new: str) -> str:
    assert old in text
    return text.replace(old, new)


def test_a_changed_value_re_lays_its_statement_alone_and_names_it() -> None:
    head = _with(UPSTREAM, old='rdfs:label "Office"@en ;', new='rdfs:label "Church office"@en ;')

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    before, after = UPSTREAM.split(OFFICE)
    assert patched.text.startswith(before), "every byte before the statement stays"
    assert patched.text.endswith(after), "every byte after it stays, its comments included"
    assert patched.relaid == (f"{ONTO}Office (line 8)",)


def test_a_value_added_to_a_term_is_folded_into_its_statement_and_moves_nothing() -> None:
    head = UPSTREAM + 'ex:Benefice rdfs:comment "A living."@en .\n'

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    assert not patched.relaid
    folded = ' ;\n    rdfs:comment "A living."@en'
    assert 'rdfs:label "Benefice"@en' + folded + " .   # kept as written\n" in patched.text
    assert patched.text.replace(folded, "", 1) == UPSTREAM


def test_a_value_of_the_predicate_ending_a_statement_joins_its_object_list() -> None:
    head = _with(
        UPSTREAM, old='"An office. Version 1.5 of ex:a.b." .', new='"An office." , "Ein Amt." .'
    )
    base = _with(UPSTREAM, old='"An office. Version 1.5 of ex:a.b." .', new='"An office." .')
    upstream = _with(UPSTREAM, old='"An office. Version 1.5 of ex:a.b." .', new='"An office." .')

    patched = _patched(base, head, upstream)

    assert patched is not None
    assert patched.text == _with(
        upstream, old='"An office." .', new='"An office." ,\n        "Ein Amt." .'
    )


def test_a_long_object_list_is_written_one_value_per_line() -> None:
    seen = [f"ex:SeeAlsoNumber{number}" for number in range(1, 7)]
    head = UPSTREAM + f"ex:Expectancy rdfs:seeAlso {' , '.join(seen)} .\n"

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    lines = " ,\n        ".join(seen)
    assert f"ex:Expectancy a rdfs:Class ;\n    rdfs:seeAlso {lines} .\n" in patched.text
    assert max(len(line) for line in patched.text.splitlines()) <= 100


def test_a_long_literals_lines_do_not_set_the_indent() -> None:
    upstream = _with(
        UPSTREAM,
        old='rdfs:label "Benefice"@en .',
        new='rdfs:comment """A living,\nheld for life."""@en .',
    )
    head = upstream + 'ex:Benefice rdfs:label "Pfründe"@de .\n'

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    assert 'held for life."""@en ;\n    rdfs:label "Pfründe"@de .' in patched.text


def test_a_term_whose_statement_holds_a_comment_gets_a_new_statement_after_it() -> None:
    upstream = _with(UPSTREAM, old="ex:Office a rdfs:Class ;", new="ex:Office a rdfs:Class ; # v1")
    head = upstream + 'ex:Office rdfs:label "Amt"@de .\n'

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    new = '\nex:Office rdfs:label "Amt"@de .\n'
    assert patched.text.replace(new, "", 1) == upstream


def test_a_removed_term_loses_its_statement_and_a_new_term_is_appended() -> None:
    head = (
        _with(UPSTREAM, old="ex:Expectancy a rdfs:Class .\n", new="")
        + 'ex:Provision a rdfs:Class ; rdfs:label "Provision"@en .\n'
    )

    patched = _patched(UPSTREAM, head)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    assert "Expectancy" not in patched.text
    assert patched.text.startswith(UPSTREAM.split("ex:Expectancy", 1)[0].rstrip())
    assert patched.text.rstrip().endswith('rdfs:label "Provision"@en .')


def test_the_change_sets_operations_apply_on_the_file_as_upstream_has_it() -> None:
    # Upstream changed another term since DMW's base: that change stays.
    head = _with(
        UPSTREAM,
        old="ex:Expectancy a rdfs:Class .",
        new='ex:Expectancy a rdfs:Class ; rdfs:label "Expectancy"@en .',
    )
    upstream = _with(UPSTREAM, old='rdfs:label "Benefice"@en .', new='rdfs:label "Pfründe"@de .')

    patched = _patched(UPSTREAM, head, upstream)

    assert patched is not None
    assert 'rdfs:label "Pfründe"@de .' in patched.text
    assert _graph(patched.text) == _graph(
        _with(
            upstream,
            old="ex:Expectancy a rdfs:Class .",
            new='ex:Expectancy a rdfs:Class ; rdfs:label "Expectancy"@en .',
        )
    )


def test_a_file_that_already_holds_every_operation_gives_nothing_to_write() -> None:
    head = _with(
        UPSTREAM,
        old="ex:Expectancy a rdfs:Class .",
        new='ex:Expectancy a rdfs:Class ; rdfs:label "E"@en .',
    )

    assert _patched(UPSTREAM, head, head) is None


def test_an_operation_upstream_holds_is_skipped_and_the_others_still_apply() -> None:
    # Upstream applied the label change itself; the change set also adds a separate term.
    relabelled = _with(UPSTREAM, old='"Office"@en', new='"Church office"@en')
    head = relabelled + "ex:Provision a rdfs:Class .\n"

    patched = _patched(UPSTREAM, head, relabelled)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    assert not patched.relaid
    assert patched.text.startswith(relabelled.rstrip())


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

    refused = _refused(base, head, upstream)

    assert refused.details["rule"] == "earlier_change_not_upstream"
    assert refused.details["subject"] == f"{ONTO}Benefice"


def test_a_touched_statement_holding_a_comment_is_refused_and_named() -> None:
    commented = _with(UPSTREAM, old='"Office"@en ;', new='"Office"@en ;  # Daniel: check\n   ')
    head = _with(commented, old='"Office"@en', new='"Church office"@en')

    refused = _refused(commented, head, commented)

    assert refused.details["rule"] == "commented_statement"
    assert (refused.details["subject"], refused.details["line"]) == (f"{ONTO}Office", 8)


def test_a_change_no_named_term_owns_is_refused() -> None:
    head = UPSTREAM + '[] rdfs:label "Anonymous"@en .\n'

    assert _refused(UPSTREAM, head).details["rule"] == "no_named_owner"


def test_a_crlf_file_keeps_its_bytes_and_its_multiline_literals_can_change() -> None:
    upstream = (
        "@prefix ex: <https://example.invalid/onto#> .\r\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\r\n\r\n"
        'ex:Office rdfs:comment """First line\r\nsecond line""" .\r\n\r\n'
        'ex:Benefice rdfs:label "Benefice"@en .\r\n'
    )
    # The import read the literal with LF; DMW edits that literal and labels another term.
    head = _with(upstream, old="second line", new="second, revised line")
    head = _with(head, old='"Benefice"@en .', new='"Benefice"@en ; rdfs:comment "A living" .')

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    assert patched.text.startswith(upstream.split("ex:Office", 1)[0])
    assert "\n" not in patched.text.replace("\r\n", ""), "every line ends as the file's do"


def test_a_statement_before_a_late_prefix_is_re_laid_with_the_names_in_scope() -> None:
    upstream = (
        '<https://example.invalid/onto#Office> <http://www.w3.org/2000/01/rdf-schema#label> "O" .\n'
        "PREFIX ex: <https://example.invalid/onto#>\n"
        "ex:Benefice a ex:Class .\n"
    )
    head = _with(upstream, old='"O"', new='"Office"')

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert _graph(patched.text) == _graph(head)
    assert patched.text.endswith(
        "PREFIX ex: <https://example.invalid/onto#>\nex:Benefice a ex:Class .\n"
    )


def test_another_statement_of_the_same_term_keeps_its_bytes_and_comment() -> None:
    upstream = UPSTREAM + "ex:Office rdfs:seeAlso ex:Benefice .  # added later by hand\n"
    head = _with(upstream, old='"Office"@en', new='"Church office"@en')

    patched = _patched(upstream, head, upstream)

    assert patched is not None
    assert patched.text.endswith("ex:Office rdfs:seeAlso ex:Benefice .  # added later by hand\n")
    assert patched.relaid == (f"{ONTO}Office (line 8)",)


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
        ("ex:a ex:p .5 .\nex:b ex:p ex:c .", 2),
    ],
)
def test_statements_end_only_at_a_full_stop_outside_names_numbers_strings_and_iris(
    text: str, expected: int
) -> None:
    assert len(turtle_statements(text)) == expected


def test_a_text_ending_inside_a_string_cannot_be_split() -> None:
    with pytest.raises(UnsplittableTurtleError):
        turtle_statements('ex:a ex:p "open .\n')
