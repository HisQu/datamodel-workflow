"""Spec: the product lead, 31 Oct (PK-4+5 1a taste round, T1): an empty value is never checked
against a pattern. A required field reports it missing, which the web words as „Erforderlich.“;
an optional field takes its default and reports nothing; a wrong value that isn't empty still
fails its pattern. Fictional content only."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.bindings import ExampleCutOff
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


def test_a_field_with_its_own_pattern_is_missing_when_empty() -> None:
    """Sol r7, T1-01: a pattern given as `Field(pattern=…)`, as a bindings artifact's cut-off."""
    with pytest.raises(ValidationError) as raised:
        ExampleCutOff.model_validate(
            {"module": "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a", "version": ""}
        )

    assert [(problem["type"], problem["loc"]) for problem in raised.value.errors()] == [
        ("missing", ("version",))
    ]


def test_an_empty_key_that_another_key_shadows_stays_an_extra() -> None:
    """Sol r8, T1-03: with the alias given, the name is an extra key, empty or not."""
    artifact = {
        "kind": "artifact",
        "name": "Fictional",
        "media_type": "text/markdown",
        "schema": "markdown",
        "schema_name": "",
        "derived_from": [],
        "content": "",
    }
    with pytest.raises(ValidationError) as raised:
        ArtifactContent.model_validate(artifact)

    assert [(problem["type"], problem["loc"]) for problem in raised.value.errors()] == [
        ("extra_forbidden", ("schema_name",))
    ]


def test_a_field_given_under_both_its_keys_keeps_the_errors_it_had() -> None:
    """Sol r9, T1-04: both keys empty: the extra key still fails, and neither is promoted."""
    artifact = {
        "kind": "artifact",
        "name": "Fictional",
        "media_type": "text/markdown",
        "schema": "",
        "schema_name": "",
        "derived_from": [],
        "content": "",
    }
    with pytest.raises(ValidationError) as raised:
        ArtifactContent.model_validate(artifact)

    assert sorted((problem["type"], problem["loc"]) for problem in raised.value.errors()) == [
        ("extra_forbidden", ("schema_name",)),
        ("string_pattern_mismatch", ("schema",)),
    ]


@pytest.mark.parametrize("key", ["schema", "schema_name"])
def test_an_empty_field_is_missing_by_either_name_a_model_accepts(key: str) -> None:
    """Sol r7, T1-02: an artifact accepts its schema by alias and by field name."""
    with pytest.raises(ValidationError) as raised:
        ArtifactContent.model_validate({"kind": "artifact", key: ""})

    schema = [
        problem["type"]
        for problem in raised.value.errors()
        if problem["loc"][0] in {"schema", "schema_name"}
    ]
    assert schema == ["missing"]
