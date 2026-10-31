"""Agent capability, pinned skill and bundled-file definition checks (processes.md P-7/P-8)."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

from dmw.content.process.skills import SkillContent
from tests.content.process.item_checks import support

if TYPE_CHECKING:
    from pydantic import JsonValue


def test_an_agent_step_pins_skills_and_item_tools_of_their_kinds() -> None:
    assert support.paths(support.step(support.agent_step())) == set()
    assert "content.definition.skills.0.skill" in support.paths(
        support.step(support.agent_step(skills=[{"skill": str(support.PROMPT), "use": "offered"}]))
    )
    assert "content.definition.tools.item_tools.0" in support.paths(
        support.step(
            support.agent_step(
                tools={
                    "dmw": ["read_skill"],
                    "item_tools": [str(support.SKILL)],
                    "skill_servers": [],
                }
            )
        )
    )


def test_an_agent_step_with_skills_requires_the_tools_capability() -> None:
    skills_only = support.agent_step(tools={"dmw": [], "item_tools": [], "skill_servers": []})
    support.step(skills_only)
    with pytest.raises(ValueError, match="'tools'"):
        support.step({**skills_only, "requirements": []})


def test_a_skill_bundles_pinned_tools_and_existing_artifacts() -> None:
    def skill(files: list[JsonValue]) -> SkillContent:
        return SkillContent.model_validate(
            {
                "kind": "skill",
                "name": "lookup",
                "description": "Look up.",
                "files": files,
                "body": "",
            }
        )

    valid = skill(
        [
            {"path": "scripts/expand.mjs", "tool": str(support.TOOL)},
            {"path": "references/guide.md", "artifact": {"item": str(support.ARTIFACT_ITEM)}},
        ]
    )
    assert support.paths(valid) == set()
    assert "content.files.0.tool" in support.paths(
        skill([{"path": "scripts/x.mjs", "tool": str(support.PROMPT)}])
    )
    assert "content.files.0.artifact.item" in support.paths(
        skill(
            [{"path": "references/x.md", "artifact": {"item": str(support.reference(50).item_id)}}]
        )
    )
