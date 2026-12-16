"""Spec: M4 design note §1 (`dmw-regest-view/2`) and IM-DOCUMENTS (5 Nov: the view works purely
on the TTL): D's one regest projection reads statements, individuals, names and terms from
the graphs, for recorded results, drafts and worked examples alike."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.public.project import (
    CanonicalGraph,
    ModelGraph,
    OxigraphRdfSyntax,
    canonical_graph,
)
from dmw.data import (
    InstanceDataFacts,
    KnowledgeIris,
    RecordedStatement,
    RegestResultGraph,
    RegestView,
    numbered_statements,
    project_regest,
    project_regest_turtle,
    regest_sources,
)
from dmw.data.knowledge.graphs.regest_values import IndividualValue, LiteralValue, TermValue
from dmw.data.knowledge.graphs.regest_view import wrapped_statements
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef, VersionRef

E: Final = "https://example.invalid/"
PREFIXES: Final = """
@prefix e: <https://example.invalid/> .
@prefix oa: <http://www.w3.org/ns/oa#> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .
@prefix schema: <https://schema.org/> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix dmwt: <https://w3id.org/hisqu/dmw/terms#> .
"""
TBOX: Final = """
e:Person a owl:Class ; rdfs:label "Person"@en, "Person"@de .
e:Site a owl:Class ; rdfs:label "Site"@en .
e:Place a owl:Class ; rdfs:subClassOf e:Site ; rdfs:label "Place"@en, "Ort"@de .
e:Abbey a owl:Class ; rdfs:subClassOf e:Place ; rdfs:label "Abbey"@en .
e:livesIn a owl:ObjectProperty ; rdfs:label "lives in"@en .
e:amount a owl:ObjectProperty ; rdfs:label "amount"@en .
e:Grant a owl:Class ; rdfs:label "Grant"@en .
"""
ABOX: Final = """
e:doc schema:text "A😀 echo echo" ; dmwt:start 0 ; dmwt:end 12 .
e:segment schema:text "echo echo" ; dmwt:start 3 ; dmwt:end 12 ; dct:isPartOf e:doc .
e:s oa:hasTarget e:target ; rdfs:comment "a note" .
e:target oa:hasSource e:segment ; oa:hasSelector e:q, e:pos .
e:q a oa:TextQuoteSelector ; oa:exact "echo" .
e:pos a oa:TextPositionSelector ; oa:start 8 ; oa:end 12 .
e:m1 rdf:subject e:person ; rdf:predicate rdf:type ; rdf:object e:Person ; dct:isPartOf e:s .
e:m2 rdf:subject e:person ; rdf:predicate rdfs:label ; rdf:object "Ada" ; dct:isPartOf e:s .
e:m3 rdf:subject e:person ; rdf:predicate e:livesIn ; rdf:object e:abbey ; dct:isPartOf e:s .
e:m4 rdf:subject e:abbey ; rdf:predicate rdf:type ; rdf:object e:Abbey ; dct:isPartOf e:s .
e:m5 rdf:subject e:person ; rdf:predicate e:kind ; rdf:object e:Grant ; dct:isPartOf e:s .
"""
EXAMPLE: Final = VersionRef.parse("0190a8b4-0000-7000-8000-000000000001@" + "1" * 40)
DOCUMENT: Final = VersionRef.parse("0190a8b4-0000-7000-8000-000000000002@" + "2" * 40)
MODULE: Final = VersionRef.parse("0190a8b4-0000-7000-8000-000000000003@" + "3" * 40)
MODEL: Final = "0190a8b4-0000-7000-8000-000000000004@" + "4" * 40


def _graph(text: str) -> CanonicalGraph:
    syntax = OxigraphRdfSyntax()
    parsed = syntax.parse_turtle((PREFIXES + text).encode(), maximum_triples=1000)
    return canonical_graph(parsed.triples, syntax)


def _model(tbox: str = TBOX) -> ModelGraph:
    """The data model as B reads it, with its term cards."""
    return model_graph([ModuleGraph(MODULE, "Fictional terms", {}, _graph(tbox))])


def project(
    text: str = ABOX,
    language: str = "en",
    notes: tuple[str, ...] = (),
    kinds: frozenset[str] = frozenset(),
) -> RegestView:
    return project_regest_turtle(
        EXAMPLE,
        MODEL,
        (PREFIXES + text).encode(),
        _model(),
        language,
        name_notes=notes,
        kind_properties=kinds,
        maximum_triples=1000,
    )


def _recorded(triples: int, spans: int) -> RecordedStatement:
    """A recorded statement of so many triples and spans: the writer's numbering of them."""
    span = {"segment": f"{DOCUMENT}#head", "start": 0, "end": 1, "quote": "a"}
    return RecordedStatement.model_validate(
        {"triples": ["<urn:a> <urn:b> <urn:c> ."] * triples, "evidence": [span] * spans, "note": ""}
    )


def test_a_statement_reads_as_rows_by_individual_with_its_evidence() -> None:
    view = project()
    assert (view.document.id, view.document.version) == (
        str(EXAMPLE.item_id),
        str(EXAMPLE.version),
    )
    assert [(part.text, part.start, part.end) for part in view.parts] == [
        ("A😀 echo echo", 0, 12),
        ("echo echo", 3, 12),
    ]
    ((statement,),) = [result.statements for result in view.results]
    assert (statement.key, statement.note) == (E + "s", "a note")
    # Classes and names are the individual's; every other triple is a row.
    assert statement.subjects == (E + "person", E + "abbey")
    assert [(row.subject, row.predicate, row.value) for row in statement.rows] == [
        (E + "person", E + "livesIn", IndividualValue(E + "abbey")),
        (E + "person", E + "kind", TermValue(E + "Grant")),
    ]
    assert [(a.start, a.end, a.quote, a.status) for a in statement.evidence] == [
        (8, 12, "echo", "placed")
    ]
    assert len(statement.triples) == 5
    person, abbey = view.individuals
    assert (person.key, person.name, person.classes, person.words) == (
        E + "person",
        "Ada",
        (E + "Person",),
        "echo",
    )
    assert [(m.start, m.end) for m in person.mentions] == [(8, 12)]
    assert (abbey.name, abbey.classes) == (None, (E + "Abbey",))


def test_a_kind_stated_by_a_property_the_view_names_is_a_class_not_a_row() -> None:
    # Spec: the view-claims-on-mentions brief (16 Dec), as Daniel's viewer names an entity's kind
    # (`entity_kind`: its claimed kind, "entity proxy" only without one): where the data model
    # states an entity's kind by a property, the view's `kind_properties` make the stated kind
    # the class every class rule of the view reads, in place of its record class, and no row; its
    # parents come with it.
    view = project(kinds=frozenset({E + "kind"}))
    ((statement,),) = [result.statements for result in view.results]
    assert [(row.predicate, row.value) for row in statement.rows] == [
        (E + "livesIn", IndividualValue(E + "abbey"))
    ]
    person = next(found for found in view.individuals if found.key == E + "person")
    assert person.classes == (E + "Grant",)
    assert E + "Grant" in {term.iri for term in view.terms}


def test_data_that_states_no_kind_by_a_property_reads_the_same_with_the_setting() -> None:
    # Spec: the brief (16 Dec): results of an older content version, whose entities are typed
    # with their class, read exactly as before; the setting changes nothing for them.
    older = "\n".join(line for line in ABOX.splitlines() if not line.startswith("e:m5 "))
    assert project(older, kinds=frozenset({E + "kind"})) == project(older)


def test_terms_carry_the_whole_parent_chain_of_the_data_model() -> None:
    # Spec: the view's class rules walk parents (an evidence class, a family): every term above
    # a used one comes with it, from B's term cards of the whole closure (Sol review R1).
    terms = {term.iri: term for term in project().terms}
    assert terms[E + "Abbey"].label == "Abbey"
    assert terms[E + "Abbey"].parents == (E + "Place",)
    assert terms[E + "Place"].parents == (E + "Site",)
    assert terms[E + "Site"].label == "Site"
    assert terms[E + "livesIn"].label == "lives in"
    assert {term.model for term in terms.values()} == {MODEL}


def test_an_example_of_plain_assertions_reads_as_one_statement() -> None:
    # Spec: the examples route returns the same body; a worked example with no statements of
    # its own (plain Turtle) keeps its data (Sol review R1).
    view = project('e:person a e:Person ; rdfs:label "Ada" ; e:livesIn e:abbey .')
    ((statement,),) = [result.statements for result in view.results]
    assert statement.subjects == (E + "person",)
    assert [(row.predicate, row.value) for row in statement.rows] == [
        (E + "livesIn", IndividualValue(E + "abbey"))
    ]
    assert [(i.key, i.name, i.classes) for i in view.individuals] == [
        (E + "person", "Ada", (E + "Person",))
    ]


def test_blank_nodes_are_individuals_scoped_to_their_result() -> None:
    # Spec: M4 note §0/§1: the browser dropped blank nodes ("Hat Beteiligung" rows lost,
    # amounts read `_:n…`); the served view keeps them as individuals of their result.
    text = (
        ABOX
        + """
e:m6 rdf:subject e:person ; rdf:predicate e:amount ; rdf:object _:n ; dct:isPartOf e:s .
e:m7 rdf:subject _:n ; rdf:predicate rdf:value ; rdf:object "12" ; dct:isPartOf e:s .
"""
    )
    graph = _graph(text)
    results = [
        RegestResultGraph(name, name, MODEL, None, graph, wrapped_statements(graph))
        for name in ("thread#1", "thread#2")
    ]
    view = project_regest(DOCUMENT, regest_sources(graph), results, {MODEL: _model()}, "en")
    blanks = [i.key for i in view.individuals if i.key.startswith("_:")]
    assert len(blanks) == 2
    assert blanks[0].startswith("_:thread#1/")
    assert blanks[1].startswith("_:thread#2/")
    (first,) = view.results[0].statements
    amount = next(row for row in first.rows if row.predicate == E + "amount")
    assert amount.value == IndividualValue(blanks[0])
    string = "http://www.w3.org/2001/XMLSchema#string"
    assert any(
        row.subject == blanks[0] and row.value == LiteralValue("12", string) for row in first.rows
    )


def test_a_result_shows_what_the_rules_derive_apart_from_its_statements() -> None:
    # Spec: checks.md DR-2: the derived graph is read beside the result, never as one of its
    # statements; classes and names stay out, as in statements; a rule that could not run
    # says why.
    graph = _graph(ABOX)
    derived = _graph('e:person e:status e:candidate ; a e:Site ; rdfs:label "Ada" .')
    results = [
        RegestResultGraph(
            "thread#1", "thread#1", MODEL, None, graph, wrapped_statements(graph), derived=derived
        ),
        RegestResultGraph(
            "thread#2",
            "thread#2",
            MODEL,
            None,
            graph,
            wrapped_statements(graph),
            derived_problem="The derivation rule status does not parse.",
        ),
    ]

    view = project_regest(DOCUMENT, regest_sources(graph), results, {MODEL: _model()}, "en")

    with_rules, broken = view.results
    assert [(row.subject, row.predicate, row.value) for row in with_rules.derived] == [
        (E + "person", E + "status", IndividualValue(E + "candidate"))
    ]
    assert with_rules.statements == broken.statements
    assert broken.derived == ()
    assert broken.derived_problem == "The derivation rule status does not parse."


@pytest.mark.parametrize(
    ("labels", "language", "name"),
    [
        ('"Ada"@de, "Ada E."@en, "A."', "de", "Ada"),
        ('"Ada"@de-AT, "Ada E."@en', "de", "Ada"),
        ('"Ada"@fr, "Ada E."@en, "A."', "de", "Ada E."),
        ('"Ada"@fr, "A."', "de", "A."),
        ('"Ada"@fr', "de", "Ada"),
    ],
)
def test_one_name_rule_reader_then_english_then_untagged(
    labels: str, language: str, name: str
) -> None:
    text = ABOX.replace('rdf:object "Ada"', f"rdf:object {labels.split(', ', maxsplit=1)[0]}")
    for extra in labels.split(", ")[1:]:
        text += f"e:x{len(text)} rdf:subject e:person ; rdf:predicate skos:prefLabel ; "
        text += f"rdf:object {extra} ; dct:isPartOf e:s .\n"
    assert project(text, language).individuals[0].name == name


def test_a_text_in_several_languages_reads_in_the_readers() -> None:
    text = (
        ABOX
        + """
e:m6 rdf:subject e:person ; rdf:predicate e:said ; rdf:object "Hallo"@de ; dct:isPartOf e:s .
e:m7 rdf:subject e:person ; rdf:predicate e:said ; rdf:object "Hello"@en ; dct:isPartOf e:s .
e:m8 rdf:subject e:person ; rdf:predicate e:said ; rdf:object "plain" ; dct:isPartOf e:s .
"""
    )
    for language, kept in (("de", ["Hallo", "plain"]), ("fr", ["Hello", "plain"])):
        (statement,) = project(text, language).results[0].statements
        said = [r.value for r in statement.rows if r.predicate == E + "said"]
        assert [v.literal for v in said if isinstance(v, LiteralValue)] == kept


def test_the_view_is_a_function_of_its_graphs_not_their_order() -> None:
    reordered = ".\n".join(reversed(ABOX.strip().removesuffix(".").split(".\n"))) + "."
    assert project(reordered) == project()


@pytest.mark.parametrize(
    ("edits", "status", "offsets"),
    [
        ((("oa:start 8", "oa:start 3"),), "invalid", (None, None)),
        ((("oa:start 8", "oa:start -1"),), "invalid", (None, None)),
        ((("oa:start 8", 'oa:start "8"'),), "invalid", (None, None)),
        ((("oa:end 12", "oa:end 99"),), "invalid", (None, None)),
        ((('oa:exact "echo"', 'oa:exact "wrong"'),), "invalid", (None, None)),
        ((("oa:hasSelector e:q, e:pos", "oa:hasSelector e:q"),), "ambiguous", (None, None)),
        ((("oa:hasSelector e:q, e:pos", "oa:hasSelector e:pos"),), "placed", (8, 12)),
        ((("oa:hasSelector e:q, e:pos", "e:unknown e:q"),), "missing", (None, None)),
        ((('oa:exact "echo"', 'oa:exact "echo" ; oa:suffix " echo"'),), "invalid", (None, None)),
        (
            (
                ("oa:hasSelector e:q, e:pos", "oa:hasSelector e:q"),
                ('oa:exact "echo" .', 'oa:exact "echo" ; oa:prefix "echo " .'),
            ),
            "placed",
            (8, 12),
        ),
        # A segment's anchor cannot contradict its document.
        (
            (
                ("dmwt:start 3 ; dmwt:end 12", "dmwt:start 13 ; dmwt:end 22"),
                ("oa:start 8 ; oa:end 12", "oa:start 18 ; oa:end 22"),
            ),
            "invalid",
            (None, None),
        ),
    ],
)
def test_anchor_outcomes_are_explicit(
    edits: tuple[tuple[str, str], ...],
    status: str,
    offsets: tuple[int | None, int | None],
) -> None:
    text = ABOX
    for old, new in edits:
        text = text.replace(old, new)
    (statement,) = project(text).results[0].statements
    (anchor,) = statement.anchors
    assert (anchor.start, anchor.end, anchor.status) == (*offsets, status)
    # Only a placed anchor is evidence, with its words from the text where it has no quote.
    placed = [(8, 12, "echo")] if status == "placed" else []
    assert [(a.start, a.end, a.quote) for a in statement.evidence] == placed


def test_numbered_statements_keep_the_writers_order_and_a_failed_anchor() -> None:
    # Spec: #202 steps 1-2: members in the writer's order; a failed anchor stays a diagnostic
    # instead of dropping the statement; a statement without members here is left out.
    key = ThreadEntryRef(ThreadId.generate(), 3)
    iris = KnowledgeIris("https://dmw.example.invalid/id")

    def at(number: int, *rest: int) -> str:
        node = iris.statement(key, number)
        return f"<{(iris.statement_triple(key, number, rest[0]) if rest else node).value}>"

    graph = _graph(f"""
e:doc schema:text "Ada gave Bob a mill" ; dmwt:start 0 ; dmwt:end 19 .
{at(1)} oa:hasTarget e:t1 .
e:t1 oa:hasSource e:doc ; oa:hasSelector e:p1 .
e:p1 a oa:TextPositionSelector ; oa:start 0 ; oa:end 8 .
{at(1, 2)} rdf:subject e:gift ; rdf:predicate e:recipient ; rdf:object e:bob ;
    dct:isPartOf {at(1)} .
{at(1, 1)} rdf:subject e:gift ; rdf:predicate e:giver ; rdf:object e:ada ; dct:isPartOf {at(1)} .
{at(2)} oa:hasTarget e:t2 .
e:t2 oa:hasSource e:doc ; oa:hasSelector e:p2 .
e:p2 a oa:TextPositionSelector ; oa:start 9 ; oa:end 40 .
{at(2, 1)} rdf:subject e:bob ; rdf:predicate rdfs:label ; rdf:object "Bob" ; dct:isPartOf {at(2)} .
{at(3)} oa:hasTarget e:t1 .
""")
    data = InstanceDataFacts(model=MODEL, statements=(_recorded(2, 1),) * 4)
    numbered = numbered_statements(graph, iris, key, data)
    result = RegestResultGraph(str(key), str(key), MODEL, None, graph, numbered)
    view = project_regest(DOCUMENT, (), (result,), {}, "en")
    first, second = view.results[0].statements
    assert (first.number, first.key) == (1, at(1)[1:-1])
    assert first.triples == (
        f"<{E}gift> <{E}giver> <{E}ada> .",
        f"<{E}gift> <{E}recipient> <{E}bob> .",
    )
    assert [a.status for a in first.anchors] == ["placed"]
    assert second.number == 2
    assert [a.status for a in second.anchors] == ["invalid"]
    assert second.evidence == ()


@pytest.mark.parametrize("kept", [range(1, 11), range(9, 11)], ids=["all", "sparse"])
def test_evidence_keeps_the_writers_order_past_nine_spans(kept: range) -> None:
    # Spec: M4 parity with the browser (run-page-speed's fictional regest): an individual's
    # words join its statement's spans in the order the statement gives them, so target 10
    # does not come before target 2 or 9 by its IRI's spelling, also when a document keeps
    # only some of them (Sol review R1).
    key = ThreadEntryRef(ThreadId.generate(), 3)
    iris = KnowledgeIris("https://dmw.example.invalid/id")
    statement = iris.statement(key, 1).value
    member = iris.statement_triple(key, 1, 1).value
    spans = ""
    for at in kept:
        target = iris.statement_target(key, 1, at).value
        spans += f"<{statement}> oa:hasTarget <{target}> .\n"
        spans += f"<{target}> oa:hasSource e:doc ; oa:hasSelector e:p{at} .\n"
        spans += f"e:p{at} a oa:TextPositionSelector ; oa:start {at - 1} ; oa:end {at} .\n"
    graph = _graph(f"""
e:doc schema:text "abcdefghij" ; dmwt:start 0 ; dmwt:end 10 .
<{member}> rdf:subject e:ada ; rdf:predicate rdf:type ; rdf:object e:Person ;
    dct:isPartOf <{statement}> .
{spans}""")
    data = InstanceDataFacts(model=MODEL, statements=(_recorded(1, 10),))
    numbered = numbered_statements(graph, iris, key, data)
    result = RegestResultGraph(str(key), str(key), MODEL, None, graph, numbered)
    view = project_regest(DOCUMENT, regest_sources(graph), (result,), {}, "en")
    (ada,) = view.individuals
    assert ada.words == " … ".join("abcdefghij"[at - 1] for at in kept)
