"""A skill's file bundled by role in a project that binds nothing to that role
(core-skills.md, process-governance.md PG-5 and row 639): an OFFERED skill still renders,
the file replaced by a one-line note naming the role, so a new project's agent step gets its
skills; a REQUESTED skill's unbound role is refused as role_unbound, which step preparation
checks before any turn. Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.skills import SkillContent
from dmw.content.public.process import ArtifactContent, SkillUseMode
from dmw.content.public.project import CreateItem, ProjectItemKind
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ProjectId
from dmw.kernel.refs import VersionRef
from tests.content.fictional_definitions import new_reference
from tests.content.process.test_project_libraries import merged

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.kernel.refs import CollectionVersionRef

ROLE: Final = "harbour_conventions"
GUIDE: Final = ArtifactContent.model_validate(
    {
        "kind": "artifact",
        "name": "Harbour guide",
        "description": "How the fictional harbour books are read.",
        "media_type": "text/markdown",
        "schema": "markdown",
        "derived_from": [],
        "content": "Read each quay entry top down.\n",
    }
)


async def _new_project_with_skill(
    content: ContentModule,
) -> tuple[VersionRef, CollectionVersionRef]:
    """A new project that binds no role, with a skill bundling a pinned guide and a file by
    the role `ROLE`."""
    project = ProjectId.generate()
    added = await merged(content, project, [CreateItem(GUIDE)])
    guide = new_reference(added, ProjectItemKind.ARTIFACT, GUIDE.name)
    skill = SkillContent.model_validate(
        {
            "kind": "skill",
            "name": "harbour-review",
            "description": "Review a fictional harbour book.",
            "files": [
                {"path": "references/guide.md", "artifact": {"version": guide}},
                {"path": "references/conventions.md", "artifact": {"role": ROLE}},
            ],
            "body": "Read references/guide.md and references/conventions.md.",
        }
    )
    added = await merged(content, project, [CreateItem(skill)])
    reference = VersionRef.parse(new_reference(added, ProjectItemKind.SKILL, skill.name))
    return reference, await content.project_content.latest_version(project)


@pytest.mark.asyncio
async def test_a_new_projects_agent_step_gets_its_offered_skills(
    content_module: ContentModule,
) -> None:
    skill, version = await _new_project_with_skill(content_module)

    rendered = await content_module.process_items.render_skill(
        skill, version, use=SkillUseMode.OFFERED
    )

    assert rendered.files["references/guide.md"] == b"Read each quay entry top down.\n"
    note = rendered.files["references/conventions.md"].decode()
    assert note.count("\n") == 1, "one line in the file's place"
    assert f"'{ROLE}'" in note


@pytest.mark.asyncio
async def test_a_requested_skills_unbound_role_is_refused_before_any_turn(
    content_module: ContentModule,
) -> None:
    skill, version = await _new_project_with_skill(content_module)

    with pytest.raises(DmwError) as refused:
        await content_module.process_items.require_skill_roles(skill, version)
    with pytest.raises(DmwError) as rendering:
        await content_module.process_items.render_skill(skill, version, use=SkillUseMode.REQUESTED)

    for error in (refused.value, rendering.value):
        assert error.code is ErrorCode.RESOURCE_NOT_FOUND
        assert error.details == {"resource_kind": "role", "role": ROLE}
