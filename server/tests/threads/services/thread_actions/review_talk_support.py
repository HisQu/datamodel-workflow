"""A Run whose review of an agent's work offers Talk with the agent (E2), for the change-set
and result-decision talk tests: the review step, the library-like talk step, starting the Run
on a connector, the waiting request, and the talk itself. Fictional entries only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Final

from dmw.content.public.process import StepContent
from dmw.kernel.refs import VersionRef
from dmw.threads import TalkRequest
from dmw.threads.domain.entries import HumanStepRequestedPayload
from dmw.threads.protocol.turns import TurnKind
from tests.threads.batch_support import TALK_PROMPT, talk_step_content
from tests.threads.process_support import workflow

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import ThreadId
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.settings import ThreadSettings
    from dmw.threads.domain.turn_entries import AnnotationSet, ChangeSetResult
    from tests.threads.process_support import Proposal
    from tests.threads.support import World

REQUEST: Final = "Mark the abbot as a person, not as a place."


def review_step(response: JsonValue, inputs: JsonValue) -> StepContent:
    """A person step reviewing `inputs` with `response`, such as a change-set review."""
    return StepContent.model_validate(
        {
            "kind": "step",
            "definition": {
                "kind": "human",
                "name": "Review the fictional result",
                "description": "",
                "instructions": "Review the fictional result.",
                "inputs": inputs,
                "response": response,
            },
        }
    )


async def talk_step(proposal: Proposal) -> str:
    """A talk step and its prompt, added to `proposal`: its pinned reference."""
    return await proposal.add(talk_step_content(await proposal.add(TALK_PROMPT)))


async def start_run(
    world: World, proposal: Proposal, steps: list[JsonValue], settings: ThreadSettings | None = None
) -> ThreadId:
    """Merge `proposal` with a Workflow of `steps`, start a Run of it with `settings` (the
    world's by default) and attach the connector, so its first step starts."""
    pipeline = await proposal.add(workflow(steps))
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="A fictional review with talk",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=settings or world.settings(),
        actor=world.host,
        client_key="start",
    )
    thread_id = loaded.thread.thread_id
    await world.threads.hosting.attach(thread_id, world.connector_id, world.host)
    return thread_id


async def waiting_request(
    world: World, thread_id: ThreadId
) -> tuple[int, HumanStepRequestedPayload]:
    """The person step request that waits now, and its entry number."""
    loaded = await world.threads.runner.load(thread_id)
    waiting = loaded.view.open_human_step
    assert waiting is not None
    (payload,) = (
        entry.payload
        for entry in loaded.path
        if entry.number == waiting.request_entry
        and isinstance(entry.payload, HumanStepRequestedPayload)
    )
    return waiting.request_entry, payload


async def talk(
    world: World,
    thread_id: ThreadId,
    review_entry: int,
    reviewed: AnnotationSet | ChangeSetResult | None,
    *,
    key: str = "talk",
) -> ThreadEntry:
    """The host's talk with the agent while the review `review_entry` waits."""
    return await world.threads.conversation.request_turn(
        thread_id,
        turn_kind=TurnKind.STEP,
        step_key=None,
        step=None,
        input_entries={},
        client_key=key,
        actor=world.host,
        talk=TalkRequest(review_entry=review_entry, request=REQUEST, reviewed=reviewed),
    )


def reviewed_of(payload: HumanStepRequestedPayload) -> tuple[int, object]:
    """The entry the request's reviewed input came from, and its value."""
    reviewed = payload.reviewed_input()
    assert reviewed is not None
    assert reviewed.from_entry is not None
    return reviewed.from_entry, reviewed.value
