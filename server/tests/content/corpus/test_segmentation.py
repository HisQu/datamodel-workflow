"""User-defined segmentation (FR-CORPUS-2): RG-like hierarchy and a flat corpus, by
configuration only."""

from __future__ import annotations

import time

import pytest
from pydantic import ValidationError

from dmw.content.corpus.segmenter import prepare_segmentation, segment_text
from dmw.content.domain.documents import segment_paths
from dmw.content.domain.segmentation import SegmentationLimits, check_segmentation_limits
from dmw.content.public.corpus import SegmentationConfiguration, SplitRule
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError
from dmw.kernel.refs import SegmentPath
from tests.content.fictional_corpora import (
    FLAT_SEGMENTATION,
    REGISTER_ENTRY_TEXT,
    REGISTER_SEGMENTATION,
    REGISTER_WITH_SENTENCES_SEGMENTATION,
)


def _texts_by_path(text: str, configuration: SegmentationConfiguration) -> dict[str, str]:
    root = segment_text(text, prepare_segmentation(configuration))
    texts: dict[str, str] = {}
    for path in segment_paths(root):
        segment = root.descendant(path)
        assert segment is not None
        texts[str(path)] = text[segment.start : segment.end]
    return texts


def test_register_entry_splits_into_head_and_numbered_subentries() -> None:
    assert _texts_by_path(REGISTER_ENTRY_TEXT, REGISTER_SEGMENTATION) == {
        "head": "Ortwin Fabelmann, cleric of the invented diocese of Nirgendwo.",
        "subentry.1": "1. Asks for a benefice in Sonstwo; granted.",
        "subentry.2": "2. Asks for a dispensation; refused.",
    }


def test_segments_nest_as_deep_as_the_configuration_says() -> None:
    texts = _texts_by_path(REGISTER_ENTRY_TEXT, REGISTER_WITH_SENTENCES_SEGMENTATION)

    assert texts["subentry.1/clause.1"] == "1. Asks for a benefice in Sonstwo;"
    assert texts["subentry.1/clause.2"] == "granted."
    assert texts["subentry.2/clause.2"] == "refused."


def test_entry_without_subentries_is_all_head() -> None:
    assert _texts_by_path("Konrad Beispiel, layman.", REGISTER_SEGMENTATION) == {
        "head": "Konrad Beispiel, layman."
    }


def test_flat_corpus_is_one_segment_per_document() -> None:
    root = segment_text("A note.\n1. Not split.", prepare_segmentation(FLAT_SEGMENTATION))

    assert (root.segment_type, root.start, root.end, root.children) == ("note", 0, 21, ())


def test_spans_count_code_points_and_lie_inside_their_parent() -> None:
    text = "Kopf mit Umlauten: äöü ß 0001D11E.\n1. Erste Bitte."
    root = segment_text(text, prepare_segmentation(REGISTER_SEGMENTATION))
    head = root.descendant(SegmentPath.parse("head"))
    subentry = root.descendant(SegmentPath.parse("subentry.1"))

    assert head is not None
    assert subentry is not None
    assert text[head.start : head.end] == "Kopf mit Umlauten: äöü ß 0001D11E."
    assert 0 <= head.start <= head.end <= subentry.start <= subentry.end <= root.end == len(text)


@pytest.mark.parametrize(
    "rules",
    [
        pytest.param(
            {
                "entry": {
                    "boundary_pattern": "(",
                    "leading_segment_type": None,
                    "repeated_segment_type": "part",
                    "trim_whitespace": False,
                }
            },
            id="pattern does not compile",
        ),
        pytest.param(
            {
                "lost": {
                    "boundary_pattern": "x",
                    "leading_segment_type": None,
                    "repeated_segment_type": "part",
                    "trim_whitespace": False,
                }
            },
            id="rule for a type no document contains",
        ),
        pytest.param(
            {
                "entry": {
                    "boundary_pattern": "x",
                    "leading_segment_type": None,
                    "repeated_segment_type": "part",
                    "trim_whitespace": False,
                },
                "part": {
                    "boundary_pattern": "y",
                    "leading_segment_type": None,
                    "repeated_segment_type": "entry",
                    "trim_whitespace": False,
                },
            },
            id="cycle",
        ),
    ],
)
def test_malformed_configuration_is_rejected(rules: dict[str, dict[str, object]]) -> None:
    with pytest.raises(ValidationError):
        SegmentationConfiguration.model_validate(
            {"format": "dmw-segmentation/1", "document_segment_type": "entry", "rules": rules}
        )


def test_configuration_beyond_the_limits_is_rejected() -> None:
    limits = SegmentationLimits(maximum_segment_depth=2, maximum_boundary_pattern_length=500)

    check_segmentation_limits(REGISTER_SEGMENTATION, limits)
    with pytest.raises(DmwError) as raised:
        check_segmentation_limits(REGISTER_WITH_SENTENCES_SEGMENTATION, limits)

    assert raised.value.code is ErrorCode.SEGMENTATION_CONFIGURATION_INVALID
    long_pattern = SegmentationConfiguration(
        format="dmw-segmentation/1",
        document_segment_type="entry",
        rules={
            "entry": SplitRule(
                boundary_pattern="a" * 501,
                leading_segment_type=None,
                repeated_segment_type="part",
                trim_whitespace=False,
            )
        },
    )
    with pytest.raises(DmwError):
        check_segmentation_limits(long_pattern, limits)


def _rule_splitting_entries_by(boundary_pattern: str) -> SegmentationConfiguration:
    return SegmentationConfiguration(
        format="dmw-segmentation/1",
        document_segment_type="entry",
        rules={
            "entry": SplitRule(
                boundary_pattern=boundary_pattern,
                leading_segment_type=None,
                repeated_segment_type="part",
                trim_whitespace=False,
            )
        },
    )


def test_pattern_that_backtracks_catastrophically_in_python_re_runs_in_linear_time() -> None:
    # Python's `re` needs seconds for this pattern on 30 characters, and doubles per character.
    text = "a" * 200_000 + "b"
    started = time.perf_counter()

    root = segment_text(text, prepare_segmentation(_rule_splitting_entries_by(r"(a+)+$")))

    assert time.perf_counter() - started < 2
    assert root.children == ()


@pytest.mark.parametrize("pattern", [r"(?<=; )\S", r"(?=\S)", r"(\w)\1"])
def test_lookarounds_and_backreferences_are_rejected_with_the_alternative(pattern: str) -> None:
    with pytest.raises(ValidationError) as raised:
        _rule_splitting_entries_by(pattern)

    message = str(raised.value)
    assert "not a valid RE2 regular expression" in message
    assert "(?P<start>" in message


def test_named_start_group_starts_the_child_inside_the_match() -> None:
    texts = _texts_by_path("ä; öh; ß", _rule_splitting_entries_by(r"(?:^|; )(?P<start>\S)"))

    assert texts == {"part.1": "ä; ", "part.2": "öh; ", "part.3": "ß"}
