"""The rules format: the defaults parse and fit the JSON Schema, and the parser and the
schema refuse the same mistakes."""

from __future__ import annotations

import json
from importlib.resources import files
from typing import TYPE_CHECKING

import pytest
from jsonschema import Draft202012Validator

from dmw_text_corpus.formats import FORMAT_BY_SUFFIX
from dmw_text_corpus.rules import (
    SUPPORTED_SUFFIXES,
    RulesError,
    SplitKind,
    default_rules_value,
    rules_from_value,
)

if TYPE_CHECKING:
    from collections.abc import Callable

SCHEMA = json.loads(
    files("dmw_text_corpus").joinpath("segmentation_rules.schema.json").read_text("utf-8")
)
VALIDATOR = Draft202012Validator(SCHEMA)


def _changed(change: Callable[[dict[str, object]], None]) -> dict[str, object]:
    value = default_rules_value()
    assert isinstance(value, dict)
    change(value)
    return value


def test_the_schema_names_the_formats_the_readers_take() -> None:
    suffixes = SCHEMA["properties"]["file_suffixes"]["items"]["enum"]
    assert set(suffixes) == set(FORMAT_BY_SUFFIX) == SUPPORTED_SUFFIXES


def test_the_defaults_parse_and_fit_the_schema() -> None:
    Draft202012Validator.check_schema(SCHEMA)
    value = default_rules_value()
    VALIDATOR.validate(value)
    rules = rules_from_value(value)
    assert [level.split.kind for level in rules.levels] == [
        SplitKind.HEADINGS,
        SplitKind.HEADINGS,
        SplitKind.HEADINGS,
        SplitKind.PARAGRAPHS,
    ]


MISTAKES = {
    "unknown field": lambda value: value.update(extra=1),
    "wrong format": lambda value: value.update(format="dmw-text-segmentation/2"),
    "bad segment type": lambda value: value.update(document_segment_type="Document"),
    "headings without a level": lambda value: value.update(
        levels=[{"segment_type": "section", "split": "headings"}]
    ),
    "pattern without a pattern": lambda value: value.update(
        levels=[{"segment_type": "entry", "split": "pattern"}]
    ),
    "paragraphs make no documents": lambda value: value.update(documents={"split": "paragraphs"}),
    "too many levels": lambda value: value.update(
        levels=[{"segment_type": f"level_{n}", "split": "paragraphs"} for n in range(7)]
    ),
    "unsupported suffix": lambda value: value.update(file_suffixes=[".pptx"]),
}


@pytest.mark.parametrize("mistake", sorted(MISTAKES))
def test_the_parser_and_the_schema_refuse_the_same_mistakes(mistake: str) -> None:
    value = _changed(MISTAKES[mistake])
    assert not VALIDATOR.is_valid(value)
    with pytest.raises(RulesError):
        rules_from_value(value)


def test_a_pattern_that_does_not_compile_is_named() -> None:
    value = _changed(
        lambda value: value.update(
            levels=[{"segment_type": "entry", "split": "pattern", "pattern": "("}]
        )
    )
    with pytest.raises(RulesError, match=r"levels\[0\]\.pattern"):
        rules_from_value(value)
