"""A turn's skills as files, for the connector that puts them into its Run's box (threads.md
T-3c, processes.md P-10 item 1).

`GET <mcp path>/skills` with the agent session's MCP token: each skill the turn's step offers
or requests, rendered exactly as `read_skill` renders it (`skill_rendering@1`), with its
digest and every file of its folder. The connector writes them into the harness's own skill
folder in the box before the session opens; on a host with a box the MCP skill reads are not
offered, so a skill reaches the agent one way. Nothing outside the turn's own skills is
readable, and the answer is bounded by `maximum_skill_folder_bytes`.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fastapi import Request, Response
from pydantic import BaseModel, ConfigDict

from dmw.accounts import Action, ProjectResource
from dmw.api.problem_responses import error_response
from dmw.api.request_ids import request_id_of
from dmw.api.resources import resources_of
from dmw.api.threads_ports import skills_are_files
from dmw.content.public.process import SkillUseMode
from dmw.kernel.errors import DmwError, ErrorCode
from dmw.kernel.ids import AgentSessionKey, ThreadId
from dmw.kernel.refs import CollectionVersionRef, VersionRef

if TYPE_CHECKING:
    from collections.abc import Awaitable, Callable

    from fastapi import APIRouter

    from dmw.accounts import ScopedTokenGrant
    from dmw.api.resources import ApplicationResources


class SkillFolderBody(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str
    """The folder's name, equal to the skill's name."""
    skill: str
    """The pinned version reference."""
    digest: str
    """The rendered folder's digest (`skill_rendering@1`)."""
    files: dict[str, str]
    """Relative path in the folder → its text, `SKILL.md` first."""


class TurnSkillsBody(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    skills: list[SkillFolderBody]


def add_skill_folder_route(
    router: APIRouter,
    path: str,
    grant_of: Callable[[Request, ApplicationResources], Awaitable[ScopedTokenGrant | None]],
) -> None:
    @router.get(f"{path}/skills", response_model=TurnSkillsBody)
    async def turn_skills(request: Request) -> Response:
        resources = resources_of(request)
        grant = await grant_of(request, resources)
        if grant is None:
            return _problem(request, DmwError(ErrorCode.AUTHENTICATION_REQUIRED, "Invalid token."))
        try:
            body = await _turn_skills(resources, grant)
        except DmwError as error:
            return _problem(request, error)
        return Response(content=body.model_dump_json(), media_type="application/json")


async def _turn_skills(resources: ApplicationResources, grant: ScopedTokenGrant) -> TurnSkillsBody:
    try:
        thread_id = ThreadId.parse(grant.scope.attributes["thread_id"])
        session_key = AgentSessionKey.parse(grant.scope.attributes["session_key"])
    except KeyError as error:
        raise DmwError(
            ErrorCode.AUTHENTICATION_REQUIRED, "The token names no agent session."
        ) from error
    if not skills_are_files(grant):
        raise DmwError(
            ErrorCode.TOOL_NOT_ALLOWED,
            "This session reads its skills with the MCP skill tools: its connector keeps no "
            "Run's box.",
        )
    await resources.accounts.access.require(
        grant.principal, Action.READ_PROJECT, ProjectResource(grant.project_id)
    )
    threads = resources.threads
    await threads.ensure_storage_ready()
    active = await threads.tool_support.active_turn(thread_id, session_key)
    loaded = await threads.runner.load(thread_id)
    content_version = CollectionVersionRef.parse(loaded.view.bindings.content_version)
    limit = threads.settings.mcp_endpoint.maximum_skill_folder_bytes
    folders: list[SkillFolderBody] = []
    total = 0
    for skill in active.request.skills:
        rendered = await resources.content.process_items.render_skill(
            VersionRef.parse(skill.skill), content_version, use=SkillUseMode(skill.use)
        )
        total += sum(len(content) for content in rendered.files.values())
        if total > limit:
            raise DmwError(
                ErrorCode.CONTENT_LIMIT_EXCEEDED,
                "This turn's skills are larger than a connector may fetch.",
                details={"setting": "threads.mcp_endpoint.maximum_skill_folder_bytes"},
            )
        folders.append(
            SkillFolderBody(
                name=rendered.name,
                skill=skill.skill,
                digest=rendered.digest,
                files={path: content.decode() for path, content in rendered.files.items()},
            )
        )
    return TurnSkillsBody(skills=folders)


def _problem(request: Request, error: DmwError) -> Response:
    return error_response(error, request_id=request_id_of(request), instance=request.url.path)
