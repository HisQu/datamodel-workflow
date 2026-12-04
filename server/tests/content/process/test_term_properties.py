"""Term properties bound as data (processes.md, As built: Bindings): the
`dmw-term-properties/1` artifact schema and the `ontology_terms@3` selector field that
reads it. Pure; fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import TypeAdapter, ValidationError

from dmw.content.process.artifacts import ArtifactContent, artifact_content_as
from dmw.content.process.definition_values import FloatingItemSelector
from dmw.content.process.selectors import Selector, item_selectors_of
from dmw.content.process.term_properties import TERM_PROPERTIES_SCHEMA, TermProperties
from dmw.kernel.error_codes import ErrorCode
from dmw.kernel.errors import DmwError

if TYPE_CHECKING:
    from pydantic import JsonValue

PROPERTIES_ITEM: Final = "0192f0d2-7b1e-7c4d-9b1a-3f5e6d7c8b9a"
CUE: Final = "http://example.invalid/fictional#cue"
EXAMPLE: Final = "http://www.w3.org/2004/02/skos/core#example"
SELECTORS: Final = TypeAdapter[Selector](Selector)


def _artifact(content: JsonValue, schema: str = TERM_PROPERTIES_SCHEMA) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Term properties",
            "media_type": "application/json",
            "schema": schema,
            "derived_from": [],
            "content": content,
        }
    )


def _terms_selector(version: int, **changes: JsonValue) -> JsonValue:
    return {
        "kind": "ontology_terms",
        "version": version,
        "term_kinds": ["class"],
        "modules": [],
        "filter": "all",
        "render": "term_cards",
        **changes,
    }


def test_the_properties_of_every_role_are_read_once_each_in_order() -> None:
    artifact = _artifact({"roles": {"example": [EXAMPLE], "trigger": [CUE, EXAMPLE]}})

    properties = artifact_content_as(artifact, TERM_PROPERTIES_SCHEMA, TermProperties)

    assert properties.properties == (EXAMPLE, CUE)


@pytest.mark.parametrize(
    "content",
    [
        {"roles": {}},
        {"roles": {"trigger": []}},
        {"roles": {"Trigger": [CUE]}},
        {"roles": {"trigger": ["not an iri"]}},
        {"roles": {"trigger": [CUE]}, "unknown": True},
        {
            "roles": {f"role_{n}": [f"{CUE}{n}"] for n in range(6)}
            | {"more": [f"{CUE}x{n}" for n in range(45)]}
        },
    ],
)
def test_a_term_properties_artifact_that_does_not_fit_its_schema_is_refused(
    content: JsonValue,
) -> None:
    with pytest.raises(ValidationError):
        _artifact(content)


def test_an_artifact_of_another_schema_holds_no_term_properties() -> None:
    with pytest.raises(DmwError) as raised:
        artifact_content_as(
            _artifact({"roles": {"trigger": [CUE]}}, schema="markdown"),
            TERM_PROPERTIES_SCHEMA,
            TermProperties,
        )

    assert raised.value.code is ErrorCode.DEFINITION_INVALID


def test_properties_from_an_artifact_need_ontology_terms_version_3() -> None:
    bound: dict[str, JsonValue] = {"annotation_properties_from": {"item": PROPERTIES_ITEM}}

    with pytest.raises(ValidationError, match="version 3"):
        SELECTORS.validate_python(_terms_selector(2, **bound))
    selector = SELECTORS.validate_python(_terms_selector(3, **bound))

    assert item_selectors_of(selector) == (FloatingItemSelector(item=PROPERTIES_ITEM),)
    assert SELECTORS.dump_python(selector, mode="json")["annotation_properties_from"] == {
        "item": PROPERTIES_ITEM
    }


def test_a_selector_without_bound_properties_keeps_its_stored_form() -> None:
    written = _terms_selector(2, annotation_properties=[CUE])

    assert SELECTORS.dump_python(SELECTORS.validate_python(written), mode="json") == written
