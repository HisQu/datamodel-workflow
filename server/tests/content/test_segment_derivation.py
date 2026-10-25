"""Artifacts retain the exact segment they were derived from, including deep paths."""

import pytest
from pydantic import ValidationError

from dmw.content.public.process import ArtifactContent
from dmw.kernel.ids import ItemId


@pytest.mark.parametrize("path", ["act.1/scene.2", "/".join(["section" * 8] * 5)])
def test_an_artifact_keeps_its_pinned_segment_source(path: str) -> None:
    reference = f"{ItemId.generate()}@{'a' * 40}#{path}"
    artifact = ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Annotations",
            "media_type": "application/json",
            "schema": "dmw-annotation-set/1",
            "derived_from": [reference],
            "content": {},
        }
    )
    assert artifact.derived_from == (reference,)
    assert ArtifactContent.model_validate_json(artifact.model_dump_json()) == artifact


def test_an_artifact_rejects_an_invalid_segment_path() -> None:
    with pytest.raises(ValidationError):
        ArtifactContent.model_validate(
            {
                "kind": "artifact",
                "name": "Annotations",
                "media_type": "application/json",
                "schema": "dmw-annotation-set/1",
                "derived_from": [f"{ItemId.generate()}@{'a' * 40}#scene.0"],
                "content": {},
            }
        )
