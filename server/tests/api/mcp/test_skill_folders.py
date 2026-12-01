"""Spec (threads.md T-3c, processes.md P-10 item 1): the connector fetches a turn's skills
for the Run's box with the agent session's token: each skill the turn offers or requests,
rendered as `read_skill` renders it, with its digest and every file of its folder; nothing
else, and nothing beyond `maximum_skill_folder_bytes`. Pure: the threads and content modules
are fakes; fictional skills only."""

from __future__ import annotations

from types import SimpleNamespace
from typing import TYPE_CHECKING, Final, cast
from unittest.mock import AsyncMock

import pytest

from dmw.api.mcp.skill_folders import _turn_skills
from dmw.content.process.skill_rendering import RenderedSkill
from dmw.kernel.errors import DmwError, ErrorCode

if TYPE_CHECKING:
    from dmw.accounts import ScopedTokenGrant
    from dmw.api.resources import ApplicationResources

pytestmark = pytest.mark.asyncio

THREAD: Final = "0192f0d0-3333-7000-8000-000000000003"
SESSION: Final = "0192f0d0-5555-7000-8000-000000000001"
CONTENT_VERSION: Final = "0192f0d0-1111-7000-8000-000000000001@" + "c" * 40
SKILL: Final = "0192f0d0-2222-7000-8000-000000000002@" + "d" * 40
RENDERED: Final = RenderedSkill(
    name="harbour-review",
    files={
        "SKILL.md": b"---\nname: harbour-review\n---\nRead the guide.\n",
        "references/guide.md": b"Quay\n",
    },
    digest="sha256:" + "e" * 64,
)


def _resources(limit: int) -> tuple[ApplicationResources, AsyncMock]:
    render = AsyncMock(return_value=RENDERED)
    request = SimpleNamespace(skills=[SimpleNamespace(skill=SKILL, name="harbour-review")])
    threads = SimpleNamespace(
        ensure_storage_ready=AsyncMock(),
        tool_support=SimpleNamespace(
            active_turn=AsyncMock(return_value=SimpleNamespace(request=request))
        ),
        runner=SimpleNamespace(
            load=AsyncMock(
                return_value=SimpleNamespace(
                    view=SimpleNamespace(bindings=SimpleNamespace(content_version=CONTENT_VERSION))
                )
            )
        ),
        settings=SimpleNamespace(mcp_endpoint=SimpleNamespace(maximum_skill_folder_bytes=limit)),
    )
    content = SimpleNamespace(process_items=SimpleNamespace(render_skill=render))
    return cast("ApplicationResources", SimpleNamespace(threads=threads, content=content)), render


GRANT: Final = cast(
    "ScopedTokenGrant",
    SimpleNamespace(
        scope=SimpleNamespace(attributes={"thread_id": THREAD, "session_key": SESSION})
    ),
)


async def test_the_turns_skills_come_rendered_with_every_file_of_their_folder() -> None:
    resources, render = _resources(limit=10_000)

    body = await _turn_skills(resources, GRANT)

    assert [skill.model_dump() for skill in body.skills] == [
        {
            "name": "harbour-review",
            "skill": SKILL,
            "digest": RENDERED.digest,
            "files": {
                "SKILL.md": "---\nname: harbour-review\n---\nRead the guide.\n",
                "references/guide.md": "Quay\n",
            },
        }
    ]
    render.assert_awaited_once()
    assert str(render.await_args_list[0].args[0]) == SKILL, "the turn's pinned version only"


async def test_skills_beyond_the_limit_are_refused_whole() -> None:
    resources, _render = _resources(limit=10)

    with pytest.raises(DmwError) as refused:
        await _turn_skills(resources, GRANT)

    assert refused.value.code is ErrorCode.CONTENT_LIMIT_EXCEEDED
