"""A corpus's own names for its kinds of segment and the citations that name one segment
(D-6; Johannes, 26 Nov 13:28 and 13:40). All data is fictional."""

from __future__ import annotations

from typing import Final

import pytest
from pydantic import ValidationError

from dmw.content.public.corpus import (
    CitationForm,
    KeyForm,
    SegmentationConfiguration,
    SegmentLabel,
    SegmentSource,
)
from tests.content.fictional_corpora import FLAT_SEGMENTATION, REGISTER_SEGMENTATION

_FROM_ZERO: Final = (
    CitationForm(short="{document}/{segment}", first=0),
    CitationForm(short="{document}-{segment}", first=0),
)
_CITED: Final = REGISTER_SEGMENTATION.model_copy(
    update={
        "key_forms": (KeyForm(short="{volume}/{entry}", key="1{volume:2}{entry:5}"),),
        "citation_forms": _FROM_ZERO,
    }
)


def _cited(configuration: SegmentationConfiguration, written: str) -> list[tuple[str, str]]:
    return [
        (citation.document, str(citation.segment_path))
        for citation in configuration.cited_segments(written)
    ]


def test_a_citation_counts_the_documents_parts_as_its_corpus_declares() -> None:
    """Johannes, 26 Nov 13:28: "search for for example 1/234/5 for the subentries", "or with
    10100234-5"; 13:40: count as the edition does. An edition that numbers its head 0 and
    its subentries from 1 declares `first: 0`: 0 is the leading part, n the n-th repeated
    one. The document part is any written key, short or full."""
    assert _cited(_CITED, "3/58/0") == [("3/58", "head")]
    assert _cited(_CITED, " 3 / 58 / 1 ") == [("3 / 58", "subentry.1")]
    assert _cited(_CITED, "10300058-12") == [("10300058", "subentry.12")]
    assert _cited(_CITED, "10300058") == []
    assert _cited(_CITED, "3/58/x") == []
    assert _cited(_CITED, "/5") == []


def test_a_corpus_that_counts_from_one_or_has_no_leading_part_cites_its_repeated_parts() -> None:
    """The count is the corpus's setting, never code: from 1, the leading part has no number
    below the first repeated one; without a leading part, `first` names the first repeated
    part."""
    from_one = _CITED.model_copy(
        update={"citation_forms": (CitationForm(short="{document}#{segment}", first=1),)}
    )
    assert _cited(from_one, "3/58#1") == [("3/58", "head")]
    assert _cited(from_one, "3/58#2") == [("3/58", "subentry.1")]
    assert _cited(from_one, "3/58#0") == []
    rule = REGISTER_SEGMENTATION.rules["entry"].model_copy(update={"leading_segment_type": None})
    headless = _CITED.model_copy(
        update={
            "rules": {"entry": rule},
            "citation_forms": (CitationForm(short="{document}/{segment}", first=1),),
        }
    )
    assert _cited(headless, "3/58/1") == [("3/58", "subentry.1")]


def test_a_citation_form_is_a_document_a_separator_and_a_number() -> None:
    """Each form reads one way: the written document, then a separator that is no digit,
    space or brace, then the number."""
    for short in (
        "{segment}/{document}",
        "{document}{segment}",
        "{document}/{segment}x",
        "{document} 1 {segment}",
        "{document}/{entry}",
    ):
        with pytest.raises(ValidationError):
            CitationForm(short=short, first=0)


def test_citations_need_the_rule_that_parts_the_document() -> None:
    """A citation counts the document's parts by its rule, so a flat corpus or one whose
    segments come with each document (Q-31) declares none."""
    forms = [form.model_dump() for form in _FROM_ZERO]
    with pytest.raises(ValidationError, match="citation"):
        SegmentationConfiguration.model_validate(
            {**FLAT_SEGMENTATION.model_dump(), "citation_forms": forms}
        )
    with pytest.raises(ValidationError, match="citation"):
        SegmentationConfiguration(
            format="dmw-segmentation/1",
            document_segment_type="entry",
            rules={},
            source=SegmentSource.INPUT,
            citation_forms=_FROM_ZERO,
        )


def test_segment_types_carry_the_corpus_own_names_per_language() -> None:
    """Johannes, 26 Nov 13:28: "head in german kopf and subentry being regest": the corpus
    names its kinds of segment per language; a name for a kind its rules never make is
    refused, and one language is named once per kind."""
    labelled = REGISTER_SEGMENTATION.model_validate(
        {
            **REGISTER_SEGMENTATION.model_dump(),
            "segment_labels": {
                "head": [{"language": "de", "text": "Kopf"}, {"language": "en", "text": "Head"}],
                "subentry": [{"language": "de", "text": "Regest"}],
            },
        }
    )
    assert labelled.segment_labels["head"][0] == SegmentLabel(language="de", text="Kopf")
    for wrong in (
        {"sentence": [{"language": "de", "text": "Satz"}]},
        {"head": [{"language": "de", "text": "Kopf"}, {"language": "de", "text": "Haupt"}]},
    ):
        with pytest.raises(ValidationError):
            REGISTER_SEGMENTATION.model_validate(
                {**REGISTER_SEGMENTATION.model_dump(), "segment_labels": wrong}
            )


def test_a_corpus_without_names_or_citations_keeps_its_stored_bytes() -> None:
    """Johannes, 26 Nov 13:40: both fields are optional and unwritten when unset, so every
    corpus stored before keeps its configuration and its hash."""
    written = REGISTER_SEGMENTATION.model_dump(mode="json")
    assert "segment_labels" not in written
    assert "citation_forms" not in written
    assert "citation_forms" in _CITED.model_dump(mode="json")
