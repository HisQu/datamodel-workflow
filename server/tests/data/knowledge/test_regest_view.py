"""Spec: P2 / IM-DOCUMENTS, 5 Nov: text, spans and the whole view work purely on TTL."""

from __future__ import annotations

from typing import Final

import pytest

from dmw.content.public.process import AboxView
from dmw.content.public.project import OxigraphRdfSyntax, RdfLiteral, canonical_graph
from dmw.data import (
    KnowledgeIris,
    RegestView,
    project_regest_turtle,
    recorded_statements,
    regest_sources,
)
from dmw.kernel.ids import ThreadId
from dmw.kernel.refs import ThreadEntryRef

PREFIXES: Final = """
@prefix e: <https://example.invalid/> .
@prefix oa: <http://www.w3.org/ns/oa#> .
@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix schema: <https://schema.org/> .
@prefix dct: <http://purl.org/dc/terms/> .
@prefix dmwt: <https://w3id.org/hisqu/dmw/terms#> .
"""
TBOX: Final = """
e:Claim rdfs:label "Claim"@en, "Aussage"@de .
e:Specific rdfs:subClassOf e:Claim .
e:Part rdfs:label "Clause"@en .
e:contains rdfs:label "contains"@en .
"""
ABOX: Final = """
e:doc schema:text "A😀 echo echo" ; dmwt:start 0 ; dmwt:end 12 .
e:segment schema:text "echo echo" ; dmwt:start 3 ; dmwt:end 12 ; dct:isPartOf e:doc .
e:s a e:Specific ; oa:hasTarget e:target ; e:contains e:p .
e:t a e:Claim ; e:contains e:p .
e:p a e:Part ; e:contains e:s .
e:target oa:hasSource e:segment ; oa:hasSelector e:q, e:pos .
e:q a oa:TextQuoteSelector ; oa:exact "echo" .
e:pos a oa:TextPositionSelector ; oa:start 8 ; oa:end 12 .
e:member a rdf:Statement ; rdf:subject e:person ; rdf:predicate e:name ;
    rdf:object "Ada" ; dct:isPartOf e:s .
"""
PROFILE: Final = AboxView.model_validate(
    {
        "evidence": {"classes": ["https://example.invalid/Claim"]},
        "roles": {
            "statement": ["https://example.invalid/Claim"],
            "part": ["https://example.invalid/Part"],
        },
    }
)


def project(text: str = ABOX, tbox: str = TBOX) -> RegestView:
    return project_regest_turtle(
        (PREFIXES + text).encode(), (PREFIXES + tbox).encode(), PROFILE, "en", maximum_triples=1000
    )


@pytest.mark.parametrize(
    ("language", "entity", "term"), [("de", "Beispiel", "Aussage"), ("en", "Example", "Claim")]
)
def test_projection_labels_select_abox_language_and_keep_tbox_terms(
    language: str,
    entity: str,
    term: str,
) -> None:
    text = ABOX + 'e:person rdfs:label "Beispiel"@de, "Example"@en .'
    view = project_regest_turtle(
        (PREFIXES + text).encode(),
        (PREFIXES + TBOX).encode(),
        PROFILE,
        language,
        maximum_triples=1000,
    )
    labels = dict(view.labels)
    assert labels.get("https://example.invalid/person") == entity
    assert labels["https://example.invalid/Claim"] == term


@pytest.mark.parametrize("anonymous", [False, True])
def test_ttl_pair_carries_text_membership_and_shared_cyclic_edges(*, anonymous: bool) -> None:
    text = ABOX
    if anonymous:
        for name in ("target", "q", "pos"):
            text = text.replace("e:" + name, "_:" + name)
    view = project(text)
    assert [(s.text, s.start, s.end) for s in view.sources] == [
        ("A😀 echo echo", 0, 12),
        ("echo echo", 3, 12),
    ]
    nodes = {n.key.rsplit("/", 1)[-1]: n for n in view.nodes}
    assert nodes["s"].roles == frozenset({"statement"})
    assert nodes["p"].roles == frozenset({"part"})
    value = nodes["s"].members[0].object
    assert isinstance(value, RdfLiteral)
    assert value.lexical_form == "Ada"
    edges = {(r.source, r.target) for r in view.relations if r.label == "contains"}
    base = "https://example.invalid/"
    assert edges == {(base + "s", base + "p"), (base + "t", base + "p"), (base + "p", base + "s")}
    anchor = nodes["s"].anchors[0]
    assert (anchor.start, anchor.end, anchor.status) == (8, 12, "placed")
    assert nodes["p"].anchors[0].status == "missing"
    assert nodes["t"].label == "Claim"
    assert project(tbox=TBOX.replace('"Claim"@en', '"Petition"@en')).nodes != view.nodes
    # Canonical blank-node labels and ordering come from B's existing parser/encoder.
    reordered = ".\n".join(reversed(text.strip().removesuffix(".").split(".\n"))) + "."
    assert view == project_regest_turtle(
        (PREFIXES + reordered).replace("e:", "other:").encode(),
        (PREFIXES + TBOX).replace("e:", "other:").encode(),
        PROFILE,
        "en",
        maximum_triples=1000,
    )


@pytest.mark.parametrize(
    ("edit", "status", "offsets"),
    [
        (("oa:start 8", "oa:start 3"), "invalid", (None, None)),
        (("oa:start 8", "oa:start -1"), "invalid", (None, None)),
        (("oa:start 8", 'oa:start "8"'), "invalid", (None, None)),
        (("oa:end 12", "oa:end 99"), "invalid", (None, None)),
        (('oa:exact "echo"', 'oa:exact "wrong"'), "invalid", (None, None)),
        (("oa:hasSelector e:q, e:pos", "oa:hasSelector e:q"), "ambiguous", (None, None)),
        (("oa:hasSelector e:q, e:pos", "oa:hasSelector e:pos"), "placed", (8, 12)),
        (("oa:hasSelector e:q, e:pos", "e:unknown e:q"), "missing", (None, None)),
        (('oa:exact "echo"', 'oa:exact "echo" ; oa:suffix " echo"'), "invalid", (None, None)),
    ],
)
def test_anchor_outcomes_are_explicit(
    edit: tuple[str, str],
    status: str,
    offsets: tuple[int | None, int | None],
) -> None:
    view = project(ABOX.replace(*edit))
    anchor = next(n for n in view.nodes if n.key.endswith("/s")).anchors[0]
    assert (anchor.start, anchor.end) == offsets
    assert anchor.status == status


def test_quote_context_disambiguates_repeated_quotes() -> None:
    text = ABOX.replace("oa:hasSelector e:q, e:pos", "oa:hasSelector e:q")
    view = project(text + 'e:q oa:prefix "echo " .')
    anchor = next(n for n in view.nodes if n.key.endswith("/s")).anchors[0]
    assert (anchor.start, anchor.end) == (8, 12)
    assert anchor.status == "placed"


def test_segment_anchor_cannot_contradict_its_document() -> None:
    text = ABOX.replace("dmwt:start 3 ; dmwt:end 12", "dmwt:start 13 ; dmwt:end 22")
    text = text.replace("oa:start 8 ; oa:end 12", "oa:start 18 ; oa:end 22")
    anchor = next(n for n in project(text).nodes if n.key.endswith("/s")).anchors[0]
    assert (anchor.start, anchor.end) == (None, None)
    assert anchor.status == "invalid"


def test_recorded_statements_keep_every_wrapper_order_and_failed_anchor() -> None:
    # Spec: #202 steps 1-2: the recorded read hands every same-class wrapper with members
    # to the shared view (which decides what is numbered), members in the writer's order,
    # and keeps a failed anchor as a diagnostic instead of dropping the statement.
    key = ThreadEntryRef(ThreadId.generate(), 3)
    iris = KnowledgeIris("https://dmw.example.invalid/id")

    def at(number: int, *rest: int) -> str:
        node = iris.statement(key, number)
        return f"<{(iris.statement_triple(key, number, rest[0]) if rest else node).value}>"

    abox = f"""
e:doc schema:text "Ada gave Bob a mill" ; dmwt:start 0 ; dmwt:end 19 .
{at(1)} a e:Recorded ; rdfs:comment "a gift" ; oa:hasTarget e:t1 .
e:t1 oa:hasSource e:doc ; oa:hasSelector e:p1 .
e:p1 a oa:TextPositionSelector ; oa:start 0 ; oa:end 8 .
{at(1, 2)} rdf:subject e:gift ; rdf:predicate e:recipient ; rdf:object e:bob ;
    dct:isPartOf {at(1)} .
{at(1, 1)} rdf:subject e:gift ; rdf:predicate e:giver ; rdf:object e:ada ; dct:isPartOf {at(1)} .
{at(2)} a e:Recorded ; oa:hasTarget e:t2 .
e:t2 oa:hasSource e:doc ; oa:hasSelector e:p2 .
e:p2 a oa:TextPositionSelector ; oa:start 9 ; oa:end 40 .
{at(2, 1)} rdf:subject e:bob ; rdf:predicate rdfs:label ; rdf:object "Bob" ; dct:isPartOf {at(2)} .
{at(3)} a e:Recorded ; oa:hasTarget e:t1 .
"""
    syntax = OxigraphRdfSyntax()
    graph = canonical_graph(
        syntax.parse_turtle((PREFIXES + abox).encode(), maximum_triples=1000).triples, syntax
    )
    first, second = recorded_statements(graph, iris, key, range(1, 5))
    assert (first.number, first.key, first.note) == (1, at(1)[1:-1], "a gift")
    e = "https://example.invalid/"
    assert first.members == (
        f"<{e}gift> <{e}giver> <{e}ada> .",
        f"<{e}gift> <{e}recipient> <{e}bob> .",
    )
    assert [(a.status, a.start, a.end) for a in first.anchors] == [("placed", 0, 8)]
    assert second.members == (f'<{e}bob> <http://www.w3.org/2000/01/rdf-schema#label> "Bob" .',)
    assert [a.status for a in second.anchors] == ["invalid"]
    assert [s.key for s in regest_sources(graph)] == [f"{e}doc"]
