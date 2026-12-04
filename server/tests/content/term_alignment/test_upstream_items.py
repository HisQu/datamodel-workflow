"""A pinned item takes its upstream file where its kind keeps it, and keeps the rest; an item
of a kind that keeps no file is refused by its ID (M6, built provisionally 2026-12-03). Pure;
fictional items."""

from __future__ import annotations

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.project.item_contents import FewShotExampleContent
from dmw.content.term_alignment.upstream_items import with_upstream_file
from dmw.kernel.errors import DmwError, ErrorCode

FILE = "# Fictional guide\n\nRule 2: the head names the supplicant.\n"


def _artifact(media_type: str, content: object) -> ArtifactContent:
    return ArtifactContent.model_validate(
        {
            "kind": "artifact",
            "name": "Fictional guide",
            "description": "What an extraction takes.",
            "media_type": media_type,
            "schema": "markdown" if media_type == "text/markdown" else "fictional/1",
            "derived_from": [],
            "content": content,
        }
    )


def test_a_guide_takes_the_file_as_its_text_and_keeps_its_name_and_description() -> None:
    guide = with_upstream_file("guide", _artifact("text/markdown", "# Old\n"), FILE)

    assert guide == _artifact("text/markdown", FILE)


def test_a_worked_example_takes_the_file_as_its_output_and_keeps_its_input_and_notes() -> None:
    example = FewShotExampleContent(
        kind="few_shot_example",
        name="A fictional vita",
        input_text="Fictional head (supplic.).",
        source=None,
        output_turtle="",
        notes="Kept.",
        tags=("mockup",),
    )

    taken = with_upstream_file("example", example, FILE)

    assert taken == example.model_copy(update={"output_turtle": FILE})


def test_an_item_whose_kind_keeps_no_file_is_refused_by_its_id() -> None:
    with pytest.raises(DmwError) as refused:
        with_upstream_file("fictional-json", _artifact("application/json", {"a": 1}), FILE)

    assert refused.value.code is ErrorCode.INVALID_VALUE
    assert refused.value.details == {"rule": "pinned_kind", "item": "fictional-json"}
