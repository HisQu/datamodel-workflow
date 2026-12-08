"""The one term lookup (`term_lookup`): what matches, in which order, and why, over an
invented register ontology whose abbreviations, homonyms and retired terms never existed."""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Final

from dmw.content.ontology.model_graph import ModuleGraph, model_graph
from dmw.content.ontology.term_lookup import (
    MatchedField,
    MatchedText,
    MatchQuality,
    closure_entries,
    folded,
    lexical_entry,
    ranked_hits,
)
from dmw.content.rdf.canonical_graphs import canonical_graph
from dmw.content.rdf.oxigraph_syntax import OxigraphRdfSyntax
from dmw.kernel.refs import VersionRef

if TYPE_CHECKING:
    from dmw.content.ontology.model_graph import ModelGraph, OntologyTerm
    from dmw.content.ontology.term_lookup import LexicalEntry, TermHit

EX: Final = "http://example.invalid/curia#"
TRIGGER: Final = f"{EX}form"
CURIA: Final = f"""
@prefix ex: <{EX}> .
@prefix dcterms: <http://purl.org/dc/terms/> .
@prefix obo: <http://purl.obolibrary.org/obo/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix skos: <http://www.w3.org/2004/02/skos/core#> .

ex:form a owl:AnnotationProperty .
ex:Canon a owl:Class ; rdfs:label "Canon"@en , "Kanoniker"@de ; ex:form "can."@la .
ex:Canonry a owl:Class ; rdfs:label "Canonry"@en ; ex:form "can. et preb."@la .
ex:CanonLaw a owl:Class ; rdfs:label "Canon law"@en .
ex:Office a owl:Class ; rdfs:label "Kirchliches Amt"@de ; skos:altLabel "officium"@la .
ex:Ward a owl:Class ; rdfs:label "Officium ward"@en .
ex:Vacancy a owl:Class ; rdfs:label "Vacancy"@en ;
    skos:definition "An office without a holder, common after a death."@en .
ex:Monastery a owl:Class ; rdfs:label "Monastery"@en .
ex:OldVacancy a owl:Class ; rdfs:label "Vacancy (old)"@en ; ex:form "vac."@la ;
    owl:deprecated true ; dcterms:isReplacedBy ex:Vacancy .
ex:NewVacancy a owl:Class ; rdfs:label "Vacancy by death"@en ; ex:form "vac."@la .
ex:OlderVacancy a owl:Class ; owl:deprecated true ; obo:IAO_0100001 ex:NewVacancy .
ex:Peter_House a owl:Class .
ex:Alpha a owl:Class ; rdfs:label "Alpha"@en ; skos:definition "A holding place."@en .
ex:Zeta a owl:Class ; rdfs:label "Zeta"@en ; skos:definition "Holding."@en .
ex:Long a owl:Class ; skos:definition
    "Kept in the chancery among the minutes of every session, the scrivener copies."@en .
ex:Chancery a owl:Class ; rdfs:label "Chancery"@en .
ex:RegisterBook a owl:Class ; rdfs:label "Register book"@en ;
    skos:definition "Bound by the chancery."@en .
"""


def _curia() -> ModelGraph:
    syntax = OxigraphRdfSyntax()
    content = CURIA.encode()
    parsed = syntax.parse_turtle(content, maximum_triples=1_000)
    blob = hashlib.sha1(content, usedforsecurity=False).hexdigest()
    return model_graph(
        [
            ModuleGraph(
                reference=VersionRef.parse(f"01a15806-d722-75c5-a78e-28ba8305c95b@{blob}"),
                name="curia",
                prefixes=dict(parsed.prefixes),
                graph=canonical_graph(parsed.triples, syntax),
            )
        ]
    )


MODEL: Final = _curia()


def _hits(query: str) -> list[TermHit[OntologyTerm]]:
    return ranked_hits(closure_entries(MODEL, (TRIGGER,)), query, MODEL.prefixes)


def _iris(query: str) -> list[str]:
    return [hit.term.iri.removeprefix(EX) for hit in _hits(query)]


def test_an_exact_iri_or_curie_comes_first_and_says_so() -> None:
    for query in (f"{EX}Canonry", f"<{EX}Canonry>", " ex:Canonry "):
        first = _hits(query)[0]
        assert first.term.iri == f"{EX}Canonry"
        assert (first.field, first.quality) == (MatchedField.IRI, MatchQuality.EXACT_IRI)
    assert _iris("ex:Abbey") == [], "a CURIE of no term finds nothing"
    assert _iris("<ex:Canonry>") == [], "a bracketed IRI is never read as a CURIE"


def test_match_quality_ranks_before_field() -> None:
    # A whole abbreviation (trigger form) beats labels that only start with the query.
    assert _iris("can.")[0] == "Canon"
    # A whole alternative label beats a label that only starts with it.
    assert _iris("officium")[:2] == ["Office", "Ward"]
    # Among labels: whole first, then those starting with the query, by label.
    assert _iris("canon")[:3] == ["Canon", "CanonLaw", "Canonry"]


def test_each_hit_says_which_field_and_text_matched_in_which_language() -> None:
    (office,) = [hit for hit in _hits("OFFICIUM") if hit.term.iri == f"{EX}Office"]
    assert (office.field, office.quality) == (MatchedField.ALTERNATIVE_LABEL, MatchQuality.WHOLE)
    assert office.matched.tagged() == "officium@la"
    kanoniker = _hits("kanoniker")[0]
    assert (kanoniker.field, kanoniker.matched.language) == (MatchedField.LABEL, "de")
    assert _hits("CanonLaw")[0].field is MatchedField.LOCAL_NAME
    assert _iris("Peter_House") == _iris("peter house") == ["Peter_House"]
    assert folded("  Kirchliches   AMT ") == folded("kirchliches amt")


def test_definitions_match_at_word_starts_and_rank_after_every_name() -> None:
    by_definition = _hits("holder")
    assert [hit.term.iri for hit in by_definition] == [f"{EX}Vacancy"]
    assert by_definition[0].field is MatchedField.DEFINITION
    assert _iris("mon") == ["Monastery"], "not the definition's 'common'"
    assert _iris("office death")[0] == "Vacancy", "every word, before terms with only some"
    assert _iris("office")[-1] == "Vacancy"
    assert _iris("holding") == ["Zeta", "Alpha"], "a whole definition before a word inside one"
    (long,) = _hits("scrivener")
    assert long.matched.text == "…minutes of every session, the scrivener copies.", (
        "from a word start"
    )


def test_a_term_sharing_some_query_words_follows_every_full_match_most_shared_first() -> None:
    # Spec (term_lookup's module text; mcp-endpoint.md, Reference vocabularies): a longer
    # query also finds terms that share only some of its words, after every full match.
    office_death = _hits("office death")
    assert [hit.term.iri.removeprefix(EX) for hit in office_death] == [
        "Vacancy",
        "NewVacancy",
        "Office",
    ], "'death' in a label, 'office' in a local name, both after the full definition match"
    assert [hit.quality for hit in office_death[1:]] == [MatchQuality.SOME_WORDS] * 2
    # Words count across a term's fields: the register book holds "register" in its label
    # and "chancery" in its definition, so it comes before terms holding one of them.
    assert _iris("chancery register")[0] == "RegisterBook"
    (long,) = _hits("abbot scrivener")
    assert (long.field, long.matched.text) == (
        MatchedField.DEFINITION,
        "…minutes of every session, the scrivener copies.",
    ), "the excerpt starts near a shared word, not the first query word"
    assert _iris("mon abbey") == ["Monastery"], "in a definition only where a word starts"


def test_a_query_sharing_no_counted_word_still_finds_nothing() -> None:
    assert _iris("abbey cellarer") == []
    assert _iris("of la") == [], "words under three characters never count"


def test_a_word_most_searched_terms_hold_does_not_count_towards_a_partial_match() -> None:
    def entry(name: str, definition: str) -> LexicalEntry[str]:
        return lexical_entry(
            f"{EX}{name}",
            name,
            labels=(MatchedText(name, "en"),),
            alternative_labels=(),
            trigger_forms=(),
            definitions=(MatchedText(definition, "en"),),
        )

    entries = [
        entry("Alpha", "The first letter."),
        entry("Beta", "The second letter."),
        entry("Gamma", "A third sign."),
    ]
    assert [hit.term for hit in ranked_hits(entries, "the sign", {})] == ["Gamma"], (
        "'the' is in two of three definitions, so it finds nothing on its own"
    )


def test_a_retired_term_follows_a_live_one_and_names_its_replacement() -> None:
    assert _iris("vac.") == ["NewVacancy", "OldVacancy"]
    old = MODEL.terms[f"{EX}OldVacancy"]
    assert old.deprecated
    assert old.replaced_by == (f"{EX}Vacancy",)
    assert MODEL.terms[f"{EX}OlderVacancy"].replaced_by == (f"{EX}NewVacancy",)
