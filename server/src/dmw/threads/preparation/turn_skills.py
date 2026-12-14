"""A turn's skills rendered as the connector fetches them (threads.md T-3c, processes.md P-10):
the one place that renders them, for the skills endpoint and for preparation. Preparation
sends no turn whose skills do not render, so a refusal is one problem entry that blocks its
candidate, never a turn that ends before its agent ran and is asked again."""

from __future__ import annotations

from typing import TYPE_CHECKING

from dmw.content.public.process import SkillUseMode
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Sequence

    from dmw.content import ContentModule
    from dmw.content.public.process import RenderedSkill
    from dmw.threads.domain.turn_entries import TurnSkill


async def rendered_turn_skills(
    content: ContentModule, skills: Sequence[TurnSkill], content_version: str, limit: int
) -> tuple[RenderedSkill, ...]:
    """Each skill's folder as of the Run's content version, in order, as its use renders it
    (an offered skill leaves out a file whose role is unbound); refused, as the fetch would
    be, when one does not render or all of them exceed `limit` bytes."""
    version = CollectionVersionRef.parse(content_version)
    rendered: list[RenderedSkill] = []
    for skill in skills:
        reference, use = VersionRef.parse(skill.skill), SkillUseMode(skill.use)
        rendered.append(await content.process_items.render_skill(reference, version, use=use))
        if sum(len(text) for each in rendered for text in each.files.values()) > limit:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "This turn's skills are larger than a connector may fetch.",
                details={"setting": "threads.mcp_endpoint.maximum_skill_folder_bytes"},
            )
    return tuple(rendered)
