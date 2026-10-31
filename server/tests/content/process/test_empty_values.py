"""Spec: the product lead, 31 Oct (PK-4+5 1a taste round, T1): an empty value is never checked
against a pattern. A required field reports it missing, which the web words as „Erforderlich.“;
an optional field takes its default and reports nothing; a wrong value that isn't empty still
fails its pattern. Fictional content only."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dmw.content.process.label_lists import LabelListContent
from dmw.content.process.lifecycle import ItemLifecycle, LifecycleState

LIST = {
    "kind": "label_list",
    "description": "Fictional labels.",
    "labels": [{"key": "person", "name": "Person", "description": "", "ontology_terms": []}],
}


def _name_problems(name: str) -> list[str]:
    try:
        LabelListContent.model_validate({**LIST, "name": name})
    except ValidationError as error:
        return [problem["type"] for problem in error.errors() if problem["loc"] == ("name",)]
    return []


def test_an_empty_required_field_is_missing_not_malformed() -> None:
    assert _name_problems("") == ["missing"]


def test_an_empty_optional_field_takes_its_default_and_reports_nothing() -> None:
    lifecycle = ItemLifecycle.model_validate({"state": LifecycleState.DEPRECATED, "reason": ""})

    assert lifecycle.reason is None


@pytest.mark.parametrize("name", [" Fictional", "Fictional\nlist"])
def test_a_wrong_value_that_is_not_empty_still_fails_its_pattern(name: str) -> None:
    assert _name_problems(name) == ["string_pattern_mismatch"]
