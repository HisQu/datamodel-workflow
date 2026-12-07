"""A project adopts an upstream Agent Skills folder at one commit as a pinned skill, and the
import that follows its other pins proposes the next upstream change to the skill or a
reference (M6, built provisionally 2026-12-07; J-XD2, Johannes 3 Dec: "use xdstack now").
All data is fictional; the upstream is a local repository."""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.artifacts import ArtifactContent
from dmw.content.process.definition_values import FloatingItemSelector
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.project.item_files import read_item_file
from dmw.kernel.errors import DmwError
from tests.content.term_alignment.upstream_follow_support import (
    PERSON,
    _followed,
    _merge,
    _pinned_project,
    settings,  # noqa: F401 - the fixture that allows a local upstream
)
from tests.source_control.git_harness import GitUpstream

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.project.item_contents import AnyItemContent
    from dmw.content.public.project import ChangeSetView
    from dmw.kernel.ids import ProjectId

pytestmark = pytest.mark.asyncio

FOLDER: Final = "skills/fictional-extraction"
SKILL: Final = (
    "---\nname: fictional-extraction\ndescription: Extract a fictional entry.\n"
    "license: Fictional\n---\n\n# Fictional extraction\n\nRead references/terms.md first.\n"
)
TERMS: Final = "# Terms\n\nUse the head's words.\n"


async def _adopt(
    content: ContentModule, project: ProjectId, upstream: GitUpstream
) -> ChangeSetView:
    version = await content.project_content.latest_version(project)
    line = f"{Path(upstream.remote).as_uri()} main"
    return await content.upstream_imports.proposed_adoption(
        project, version, line, FOLDER, actor=PERSON, person=PERSON
    )


def _text(item: AnyItemContent) -> object:
    assert isinstance(item, ArtifactContent)
    return item.content


async def _read(content: ContentModule, view: ChangeSetView) -> dict[str, AnyItemContent]:
    """The items the change set writes, as at its head, by item ID."""
    read: dict[str, AnyItemContent] = {}
    for item in view.diff.items:
        if item.new is not None:
            stored = read_item_file(await content.project_content.item_file(item.new)).content
            read[str(item.item_id)] = stored
    return read


async def test_an_adopted_skill_bundles_its_references_and_follows_upstream(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module = await _pinned_project(content_module, upstream)
    upstream.commit(
        "main",
        {f"{FOLDER}/SKILL.md": SKILL.encode(), f"{FOLDER}/references/terms.md": TERMS.encode()},
    )

    adopted = await _adopt(content_module, project, upstream)
    items = await _read(content_module, adopted)
    ((skill_id, skill),) = [(key, i) for key, i in items.items() if isinstance(i, SkillContent)]
    (bundled,) = skill.files
    assert isinstance(bundled, BundledArtifact)
    assert isinstance(bundled.artifact, FloatingItemSelector)
    reference_id = str(bundled.artifact.item)
    assert bundled.path == "references/terms.md"
    assert _text(items[reference_id]) == TERMS, "the reference is its own artifact"
    again = await _adopt(content_module, project, upstream)
    assert again.record.change_set_id == adopted.record.change_set_id, "one per commit"
    await _merge(content_module, adopted)
    retried = await _adopt(content_module, project, upstream)
    assert retried.record.change_set_id == adopted.record.change_set_id, "a retry finds it merged"
    assert not retried.record.open_for_commits

    upstream.commit(
        "main",
        {
            f"{FOLDER}/SKILL.md": SKILL.replace("first", "before you extract").encode(),
            f"{FOLDER}/references/terms.md": (TERMS + "Keep the order.\n").encode(),
        },
    )
    followed = await _followed(content_module, project)

    assert followed is not None
    changed = await _read(content_module, followed)
    new_skill = changed[skill_id]
    assert isinstance(new_skill, SkillContent)
    assert new_skill.body.endswith("before you extract.\n")
    assert new_skill.files == skill.files, "the bundled references stay bound"
    assert _text(changed[reference_id]) == TERMS + "Keep the order.\n"


async def test_a_skill_folder_with_a_script_is_refused_before_anything_is_proposed(
    content_module: ContentModule, tmp_path: Path
) -> None:
    upstream = GitUpstream(tmp_path / "upstream")
    project, _module = await _pinned_project(content_module, upstream)
    upstream.commit(
        "main", {f"{FOLDER}/SKILL.md": SKILL.encode(), f"{FOLDER}/scripts/run.py": b"print()\n"}
    )

    with pytest.raises(DmwError) as refused:
        await _adopt(content_module, project, upstream)

    assert "scripts/run.py" in refused.value.message
