"""A project's view profile as data (abox-view.md AB-5): the `dmw-abox-view/1` artifact schema,
which names the evidence layer of the project's instance data. Pure; fictional terms only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest
from pydantic import ValidationError

from dmw.content.process.artifacts import ArtifactContent

if TYPE_CHECKING:
    from pydantic import JsonValue

SCHEMA: Final = "dmw-abox-view/1"
MENTION: Final = "http://example.invalid/fictional#Mention"
STATUS: Final = "http://example.invalid/fictional#status"


def _artifact(content: JsonValue) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "View profile",
            "media_type": "application/json",
            "schema": SCHEMA,
            "derived_from": [],
            "content": content,
        }
    )


def test_a_profile_that_names_its_evidence_classes_and_properties_is_kept_as_written() -> None:
    written: JsonValue = {"evidence": {"classes": [MENTION], "properties": [STATUS]}}

    assert _artifact(written).content == written


@pytest.mark.parametrize(
    "content",
    [
        {},
        {"evidence": {}},
        {"evidence": {"classes": [], "properties": []}},
        {"evidence": {"classes": [MENTION, MENTION]}},
        {"evidence": {"classes": ["Mention"]}},
        {"evidence": {"classes": [MENTION]}, "sections": []},
        {"evidence": {"classes": [f"{MENTION}{n}" for n in range(51)]}},
    ],
)
def test_a_profile_that_does_not_fit_its_schema_is_refused(content: JsonValue) -> None:
    with pytest.raises(ValidationError):
        _artifact(content)
