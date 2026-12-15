"""A turn whose skills cannot render is never sent (threads.md T-3c; processes.md P-10;
process-governance.md row 639). The connector fetches a turn's skills before its agent starts;
a refused fetch ended each turn unpaid, and the runner asked a new one every second and a
half (the walk of 14 Dec, 489 refused fetches in twelve minutes). Preparation now renders
them as the fetch would: one problem entry names the unbound role, the step's candidate
waits, and nothing is sent or asked again. Fictional data only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.process import PromptContent, SkillContent, StepStart
from dmw.content.public.project import OntologyModuleContent
from dmw.kernel.refs import VersionRef
from dmw.threads.domain.entries import ProblemPayload
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from tests.threads.hub_support import connected
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.services.mcp_calls.process_tools_support import MODEL, agent_step

if TYPE_CHECKING:
    from tests.threads.support import World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]

ROLE: Final = "fictional_harbour_conventions"


async def test_a_requested_skill_that_cannot_render_sends_no_turn(world: World) -> None:
    proposal = Proposal(world)
    await proposal.add(
        OntologyModuleContent(kind="ontology_module", name="Fictional core", turtle=MODEL)
    )
    skill = await proposal.add(
        SkillContent.model_validate(
            {
                "kind": "skill",
                "name": "harbour-review",
                "description": "Review a fictional harbour book.",
                "files": [{"path": "references/conventions.md", "artifact": {"role": ROLE}}],
                "body": "Read references/conventions.md.",
            }
        )
    )
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Review", text="Review this entry: {document}")
    )
    step = await proposal.add(agent_step(prompt, skill))
    pipeline = await proposal.add(workflow([use("review", step, start=StepStart.AUTOMATIC.value)]))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Review the fictional harbour book",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="skill-refusal",
    )
    thread_id = loaded.thread.thread_id
    async with connected(world) as socket:
        await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
        await world.threads.runner.advance(thread_id)
        await world.threads.runner.advance(thread_id)
        await socket.until_handled()
        sent = socket.of_type("turn.start")

    entries = await world.threads.reads.entries(thread_id, after=0, limit=200)
    payloads = [entry.payload for entry in entries]
    problems = [payload for payload in payloads if isinstance(payload, ProblemPayload)]
    assert sent == []
    assert not any(isinstance(payload, TurnRequestedPayload) for payload in payloads)
    (problem,) = problems
    assert problem.problem.code == "resource_not_found"
    assert problem.problem.details == {"resource_kind": "role", "role": ROLE}
    assert problem.concerns.candidate == "step:review", "the step waits for a person"
