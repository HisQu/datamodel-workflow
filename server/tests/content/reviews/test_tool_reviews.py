"""Four eyes on executable items (reviews.md R-2, security review H-1): in a shared project
a tool needs a curator other than the change set's author; alone, the creator merges it.
Fictional content only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.process.artifacts import ArtifactContent, ArtifactMediaType
from dmw.content.process.definition_values import FloatingItemSelector
from dmw.content.process.skills import BundledArtifact, SkillContent
from dmw.content.process.tools import parse_tool
from dmw.content.public.project import CreateItem, ItemLocation, ProjectItemKind
from dmw.content.public.reviews import (
    ReviewDecisionKind,
    SecondReviewerRequired,
    no_author,
    review_actions,
)
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import ItemId, ProjectId, UserId
from tests.content.process.test_process_item_formats import TOOL_FILE
from tests.support import admit_any_pins, in_a_team_by_default

if TYPE_CHECKING:
    from dmw.content import ContentModule
    from dmw.content.public.project import ChangeSetView

AUTHOR: Final = UserId.generate()
OTHER_CURATOR: Final = UserId.generate()


async def _tool_change_set(content: ContentModule) -> tuple[ChangeSetView, ItemLocation]:
    view = await content.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="A fictional tool",
        edits=[CreateItem(parse_tool(TOOL_FILE.encode()).content)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    tool = next(item for item in view.diff.items if item.kind is ProjectItemKind.TOOL)
    return view, ItemLocation(kind=ProjectItemKind.TOOL, item_id=tool.item_id)


async def _merge(
    content: ContentModule,
    view: ChangeSetView,
    tool: ItemLocation,
    *,
    actor: UserId,
    four_eyes: SecondReviewerRequired,
) -> object:
    return await content.reviews.merge(
        view.record.change_set_id,
        reviewed_head=view.diff.head,
        covered_items=frozenset({tool}),
        acknowledgement=None,
        reason="Reviewed the fictional tool.",
        actor=actor,
        second_reviewer_required=four_eyes,
    )


@pytest.mark.asyncio
async def test_the_author_cannot_merge_their_own_tool_in_a_shared_project(
    content_module: ContentModule,
) -> None:
    view, tool = await _tool_change_set(content_module)
    await content_module.reviews.decide(
        view.record.change_set_id,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=view.diff.head,
        covered_items=frozenset({tool}),
        comment="",
        actor=AUTHOR,
        second_reviewer_required=in_a_team_by_default,
    )

    with pytest.raises(DmwError) as raised:
        await _merge(content_module, view, tool, actor=AUTHOR, four_eyes=in_a_team_by_default)

    assert raised.value.code is ErrorCode.REVIEW_APPROVALS_MISSING
    assert raised.value.details["second_reviewer_items"] == [str(tool.item_id)]
    review = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset({tool}),
        caller=AUTHOR,
        second_reviewer_required=in_a_team_by_default,
    )
    assert review.summary.uncovered == (tool,)
    assert not review.summary.caller_can_merge


@pytest.mark.asyncio
async def test_another_curators_approval_lets_the_author_merge_the_tool(
    content_module: ContentModule,
) -> None:
    view, tool = await _tool_change_set(content_module)
    approved = await content_module.reviews.decide(
        view.record.change_set_id,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=view.diff.head,
        covered_items=frozenset({tool}),
        comment="Read the fictional tool's code.",
        actor=OTHER_CURATOR,
        second_reviewer_required=in_a_team_by_default,
    )
    assert approved.summary.uncovered == ()
    as_author = await content_module.reviews.review_view(
        view.record.change_set_id,
        caller_covered=frozenset({tool}),
        caller=AUTHOR,
        second_reviewer_required=in_a_team_by_default,
    )
    allowed = {
        action.action
        for action in review_actions(as_author, may_propose=True, may_comment=True, answering=None)
        if action.allowed
    }
    assert "merge" in allowed, "offered to the author, as the merge below accepts it"

    await _merge(content_module, view, tool, actor=AUTHOR, four_eyes=in_a_team_by_default)


@pytest.mark.asyncio
async def test_alone_in_a_project_the_author_merges_their_own_tool(
    content_module: ContentModule,
) -> None:
    view, tool = await _tool_change_set(content_module)

    await _merge(content_module, view, tool, actor=AUTHOR, four_eyes=no_author)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "path",
    [
        "scripts/run.py",
        "assets/run.js",
        "references/run.ps1",
        "scripts/run",
        "references/guide.MD",
        None,
    ],
)
async def test_skill_review_depends_on_bundled_files(
    content_module: ContentModule, path: str | None
) -> None:
    artifact_id = ItemId.generate()
    artifact = ArtifactContent(
        kind="artifact",
        name="Fictional file",
        media_type=ArtifactMediaType.MARKDOWN,
        schema="markdown",
        derived_from=(),
        content="Fictional file.",
    )
    skill = SkillContent(
        kind="skill",
        name="fictional-skill",
        description="Fictional instructions.",
        body="Read the guide.",
        files=()
        if path is None
        else (BundledArtifact(path=path, artifact=FloatingItemSelector(item=str(artifact_id))),),
    )
    view = await content_module.project_change_sets.propose_change_set(
        project_id=ProjectId.generate(),
        title="Fictional skill",
        edits=[CreateItem(artifact, item_id=artifact_id), CreateItem(skill)],
        actor=AUTHOR,
        admit_pins=admit_any_pins,
    )
    item = next(item for item in view.diff.items if item.kind is ProjectItemKind.SKILL)
    location = ItemLocation(kind=item.kind, item_id=item.item_id)
    review = await content_module.reviews.decide(
        view.record.change_set_id,
        kind=ReviewDecisionKind.APPROVE,
        reviewed_head=view.diff.head,
        covered_items=frozenset({location}),
        comment="",
        actor=AUTHOR,
        second_reviewer_required=in_a_team_by_default,
    )
    executable = path is not None and not path.lower().endswith(".md")
    assert (location in review.summary.uncovered) is executable
    assert (location in review.summary.caller_covered) is not executable
    if executable:
        with pytest.raises(DmwError) as raised:
            await _merge(
                content_module, view, location, actor=AUTHOR, four_eyes=in_a_team_by_default
            )
        assert raised.value.details["second_reviewer_items"] == [str(location.item_id)]
        approved = await content_module.reviews.decide(
            view.record.change_set_id,
            kind=ReviewDecisionKind.APPROVE,
            reviewed_head=view.diff.head,
            covered_items=frozenset({location}),
            comment="",
            actor=OTHER_CURATOR,
            second_reviewer_required=in_a_team_by_default,
        )
        assert location not in approved.summary.uncovered
