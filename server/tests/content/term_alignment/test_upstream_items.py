"""A pinned item takes its upstream file where its kind keeps it, and keeps the rest; an item
of a kind that keeps no file is refused by its ID (M6, built provisionally 2026-12-03; skills
2026-12-07). Pure; fictional items."""

from __future__ import annotations

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.skills import SkillContent
from dmw.content.project.item_contents import FewShotExampleContent
from dmw.content.term_alignment.upstream_items import with_upstream_file
from dmw.kernel.errors import DmwError, ErrorCode

REFERENCE_ID = "0192f0e2-0000-7000-8000-000000000002"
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


def test_a_skill_takes_its_name_description_and_instructions_and_keeps_its_files() -> None:
    skill = SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "old-name",
            "description": "Old.",
            "files": [{"path": "references/terms.md", "artifact": {"item": REFERENCE_ID}}],
            "body": "# Old\n",
        }
    )
    file = "---\nname: fictional-intake\ndescription: Take a modelling task.\n---\n\n# Intake\n"

    taken = with_upstream_file("skill", skill, file)

    assert taken == skill.model_copy(
        update={
            "name": "fictional-intake",
            "description": "Take a modelling task.",
            "body": "# Intake\n",
        }
    )


def test_a_skill_file_with_a_name_a_skill_may_not_hold_is_refused_by_the_item() -> None:
    skill = SkillContent(kind="skill", name="old-name", description="Old.", files=(), body="")
    file = "---\nname: Fictional Intake\ndescription: Take a modelling task.\n---\n"

    with pytest.raises(DmwError) as refused:
        with_upstream_file("skill", skill, file)

    assert refused.value.details == {"rule": "skill_file", "item": "skill"}
