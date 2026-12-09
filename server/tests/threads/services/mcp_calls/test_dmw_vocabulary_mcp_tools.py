"""`search_dmw_vocabulary` and `read_dmw_term` (mcp-endpoint.md, DMW vocabularies): an
agent finds the DMW class a project term extends, within a budget, and every result names
the exact vocabulary versions it read."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Final, cast

import pytest

from dmw.accounts import AccountRole, Principal
from dmw.api.mcp.tool_framework import ToolContext
from dmw.api.mcp.tools.dmw_vocabularies import (
    ReadDmwTerm,
    ReadDmwTermInput,
    SearchDmwVocabulary,
    SearchDmwVocabularyInput,
)
from dmw.content.public.reviews import ReferenceTermKind
from dmw.kernel.ids import TurnId
from tests.support import FakeMergeRules, FakePins

if TYPE_CHECKING:
    from dmw.kernel.ids import ProjectId
    from dmw.threads import ActiveTurn, LoadedThread
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

DMWP: Final = "https://w3id.org/hisqu/dmw/process#"


@dataclass(frozen=True)
class _Turn:
    turn_id: TurnId


@dataclass(frozen=True)
class _Active:
    turn: _Turn


@dataclass(frozen=True)
class _Thread:
    project_id: ProjectId


@dataclass(frozen=True)
class _Bindings:
    content_version: str


@dataclass(frozen=True)
class _View:
    bindings: _Bindings


@dataclass(frozen=True)
class _Loaded:
    thread: _Thread
    view: _View


def _tool_context(world: World) -> ToolContext:
    """Only what the vocabulary tools read: the Thread's content version and the settings."""
    loaded = _Loaded(_Thread(world.project_id), _View(_Bindings(world.bindings.content_version)))
    return ToolContext(
        content=world.content,
        threads=world.threads,
        loaded=cast("LoadedThread", loaded),
        active=cast("ActiveTurn", _Active(_Turn(TurnId.generate()))),
        principal=Principal(user_id=world.host, account_role=AccountRole.MEMBER),
        pins=FakePins(),
        merge_rules=FakeMergeRules(),
        settings=world.threads.settings.mcp_endpoint,
    )


async def test_an_agent_finds_the_dmw_class_a_project_workflow_extends(world: World) -> None:
    context = _tool_context(world)
    found = await SearchDmwVocabulary().run(
        context,
        SearchDmwVocabularyInput(
            query="workflow", kinds=[ReferenceTermKind.CLASS], token_budget=200
        ),
    )
    body = found.output.model_dump()
    assert body["cards"][0]["iri"] == f"{DMWP}Workflow"
    assert body["total_matches"] >= len(body["cards"])
    versions = [vocabulary["version"] for vocabulary in body["vocabularies"]]
    assert found.references_read == tuple(versions)

    read = await ReadDmwTerm().run(context, ReadDmwTermInput(iri=f"{DMWP}versionOf"))
    term = read.output.model_dump()["term"]
    assert term["kind"] == "object_property"
    assert f"{DMWP}ItemVersion" in {domain["iri"] for domain in term["domain"]}
    missing = await ReadDmwTerm().run(context, ReadDmwTermInput(iri=f"{DMWP}Unicorn"))
    assert missing.output.model_dump()["term"] is None
