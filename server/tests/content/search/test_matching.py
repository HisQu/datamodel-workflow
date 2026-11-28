"""Where a found document matches, the same way for every engine (`matching.py`): here for
v1's partial word, which matches the words it starts. Fictional text."""

from __future__ import annotations

from dmw.content.domain.documents import CorpusDocument, Segment
from dmw.content.search.matching import locate_hit, text_matches, text_snippet
from dmw.content.search.query import AllTerms, PartialWord, PhraseTerm, SearchQuery
from dmw.kernel.ids import ItemId
from tests.content.search.corpus_search_support import marked


def _query(*terms: PartialWord | PhraseTerm) -> SearchQuery:
    return SearchQuery((AllTerms(terms),))


def test_a_partial_word_matches_the_words_it_starts_folded() -> None:
    assert text_matches(_query(PartialWord("FRÍED")), ["Imma Friedrich, abbess"])
    assert not text_matches(_query(PartialWord("fried")), ["Gotfried, monk"])
    assert not text_matches(_query(PhraseTerm("fried")), ["Imma Friedrich, abbess"])


def test_a_decomposed_accent_stays_in_its_word() -> None:
    """`I` followed by a combining acute is one letter: the word is not cut in two pieces."""
    query = _query(PartialWord("FRÍED"))
    assert text_matches(query, ["Imma Friedrich, abbess"])
    assert not text_matches(query, ["Edward, scribe"])


def test_a_partial_word_of_several_pieces_matches_any_pieces_start() -> None:
    """As MongoDB Search's `text` takes any of the words its analyzer cuts."""
    query = _query(PartialWord("St.-Victor"))
    assert text_matches(query, ["Abbey of Victorinus"])
    assert marked(text_snippet(query, "Abbey of Victorinus")) == "Abbey of [Victorinus]"


def test_a_partial_word_marks_the_whole_word_it_starts() -> None:
    assert marked(text_snippet(_query(PartialWord("fried")), "Asks Friedrich Erdacht")) == (
        "Asks [Friedrich] Erdacht"
    )


def test_a_partial_hit_names_the_segment_it_matches_in() -> None:
    text = "Konrad, scribe. Asks Friedhelm for protection."
    document = CorpusDocument(
        ItemId.generate(),
        "fiction-1",
        {},
        text,
        Segment("entry", None, 0, len(text), (Segment("subentry", 1, 16, len(text), ()),)),
    )

    located = locate_hit(document, _query(PartialWord("fried")), segment_type=None)

    assert str(located.segment_path) == "subentry.1"
    assert marked(located.snippet) == "Asks [Friedhelm] for protection."


def test_a_snippet_keeps_the_texts_own_brackets_as_text() -> None:
    """#218: matches are spans, so `[sic]` in a text is never read as a highlight."""
    snippet = text_snippet(_query(PartialWord("granted")), "Seal [sic] granted.")

    assert snippet is not None
    assert snippet.text == "Seal [sic] granted."
    assert [snippet.text[start:end] for start, end in snippet.matches] == ["granted"]


def test_a_snippet_at_the_texts_start_keeps_its_first_bracket() -> None:
    """Sol r1 F7: an excerpt that reaches the text's start begins there, not at its first word."""
    snippet = text_snippet(_query(PhraseTerm("[sic] granted")), "[sic] granted")

    assert snippet is not None
    assert marked(snippet) == "[[sic] granted]"
