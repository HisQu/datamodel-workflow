"""DMW's own vocabularies are searchable and readable like reference vocabularies
(mcp-endpoint.md, DMW vocabularies; core-skills.md CSK-3): ranked compact cards within a
budget, one term with its neighbourhood, and the status of terms that are no type to use."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.process.graph.ontology_core import PACKAGED_CORE
from dmw.content.public.process import (
    dmw_vocabulary_summaries,
    read_dmw_term,
    search_dmw_vocabularies,
)
from dmw.content.public.reviews import ReferenceSearch, ReferenceTermKind

if TYPE_CHECKING:
    from pydantic import JsonValue

DMWP: Final = "https://w3id.org/hisqu/dmw/process#"
DMWT: Final = "https://w3id.org/hisqu/dmw/terms#"


def _search(
    query: str,
    *,
    vocabularies: frozenset[str] | None = None,
    kinds: frozenset[ReferenceTermKind] | None = None,
) -> list[dict[str, JsonValue]]:
    search = ReferenceSearch(
        query=query,
        vocabularies=vocabularies,
        kinds=kinds,
        offset=0,
        limit=10,
        maximum_characters=20_000,
    )
    page = search_dmw_vocabularies(PACKAGED_CORE, search)
    return [card for card in page.cards if isinstance(card, dict)]


def test_both_vocabularies_are_read_with_exact_versions() -> None:
    summaries = {summary.name: summary for summary in dmw_vocabulary_summaries(PACKAGED_CORE)}
    assert set(summaries) == {"dmw-process", "dmw-terms"}
    assert summaries["dmw-process"].namespace == DMWP
    assert summaries["dmw-terms"].namespace == DMWT
    version = PACKAGED_CORE.vocabulary.version
    assert summaries["dmw-process"].reference.startswith(f"dmw-process {version}+")
    assert summaries["dmw-terms"].terms >= 3


def test_a_search_ranks_the_local_name_first_and_marks_abstract_terms() -> None:
    cards = _search("step definition", kinds=frozenset({ReferenceTermKind.CLASS}))
    iris = [card["iri"] for card in cards]
    assert iris[0] == f"{DMWP}StepDefinition", "the whole label ranks first"
    kinds = {f"{DMWP}{kind}StepDefinition" for kind in ("Agent", "Human", "Tool")}
    assert kinds <= set(iris)
    assert cards[0]["abstract"] is True, (
        "the exporter never types a version a step definition alone"
    )
    agent = next(card for card in cards if card["iri"] == f"{DMWP}AgentStepDefinition")
    assert "abstract" not in agent


def test_a_search_finds_dmwt_terms_by_label_and_can_be_limited_to_one_vocabulary() -> None:
    (card,) = _search("attested in", vocabularies=frozenset({"dmw-terms"}))
    assert card["iri"] == f"{DMWT}attestedIn"
    assert card["vocabulary"] == "dmw-terms"
    assert _search("attested in", vocabularies=frozenset({"dmw-process"})) == []


def test_a_term_reads_with_its_neighbourhood_and_an_unknown_iri_is_none() -> None:
    term = read_dmw_term(PACKAGED_CORE, f"{DMWP}Workflow")
    assert isinstance(term, dict)
    parents = term["parents"]
    assert isinstance(parents, list)
    assert f"{DMWP}ItemVersion" in {parent["iri"] for parent in parents if isinstance(parent, dict)}
    assert term["vocabulary_version"] == next(
        summary.reference
        for summary in dmw_vocabulary_summaries(PACKAGED_CORE)
        if summary.name == "dmw-process"
    )
    assert read_dmw_term(PACKAGED_CORE, f"{DMWP}Unicorn") is None
    assert read_dmw_term(PACKAGED_CORE, "https://example.invalid/fictional#Workflow") is None
