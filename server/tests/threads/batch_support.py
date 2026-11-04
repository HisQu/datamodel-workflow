"""A fictional batch for module C's tests: more invented register entries, Workflows whose
annotations go to project content (optionally with a human review), and a fake connector
that answers the turns it is sent."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Final

from pydantic import TypeAdapter

from dmw.content.public.corpus import (
    CorpusImportRecord,
    CorpusImportRequest,
    ImportMode,
    SourceScope,
)
from dmw.content.public.process import (
    HumanStepDefinition,
    PromptContent,
    StepContent,
    TalkStepDefinition,
    TextResponse,
)
from dmw.kernel.ids import AgentSessionKey, ThreadId, TurnId
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.batches import (
    BatchRequest,
    BatchSettings,
    ChunkedChangeSets,
    HumanStepHandling,
    PerItemChangeSets,
)
from dmw.threads.domain.lifecycles import TurnState
from dmw.threads.domain.turn_entries import TurnRequestedPayload
from dmw.threads.services.output_checks.annotations import AnnotationDraft
from tests.support import at
from tests.threads.fictional_threads import (
    ANNOTATION_PROMPT,
    LABELS,
    annotation_step,
    finished_payload,
)
from tests.threads.process_support import Proposal, use, workflow
from tests.threads.waiting import wait_until

if TYPE_CHECKING:
    from pydantic import JsonValue

    from dmw.kernel.ids import UserId
    from dmw.threads.batches import BatchRecord, ChangeSetGrouping
    from dmw.threads.domain.entries import ThreadEntry
    from dmw.threads.domain.workflow_event_entries import StepAction
    from dmw.threads.services.thread_actions.thread_control import Hosting
    from tests.threads.support import FakeConnectorSocket, World

SCOPES: Final[TypeAdapter[SourceScope]] = TypeAdapter(SourceScope)
REVIEW_STEP: Final = StepContent(
    kind="step",
    definition=HumanStepDefinition(
        kind="human",
        name="Look at the marks",
        description="A participant looks at the fictional marks.",
        instructions="Say whether the marks look right.",
        inputs={},
        response=TextResponse(kind="text"),
    ),
)
REVIEW_OUTPUT_STEP: Final = StepContent.model_validate(
    {
        "kind": "step",
        "definition": {
            "kind": "human",
            "name": "Review the marks",
            "description": "A participant confirms or corrects the fictional marks.",
            "instructions": "Confirm the marks, or correct them.",
            "inputs": {"annotations": {"accepts": ["annotations"], "required": True}},
            "response": {"kind": "review_output", "input": "annotations", "comment": "optional"},
        },
    }
)


async def with_entries(world: World, count: int) -> CollectionVersionRef:
    """The world's corpus with `count` more invented entries; its new version."""
    corpus = CollectionVersionRef.parse(str(world.bindings.corpus_version))
    records = tuple(
        CorpusImportRecord(
            key=f"2/{number}",
            text=f"Wendel Erdacht {number}, an invented scribe of Sonstwo.\n1. Asks for a seal.",
            metadata={"volume": "2"},
        )
        for number in range(1, count + 1)
    )
    imported = await world.content.corpora.import_documents(
        corpus_id=corpus.collection_id,
        request=CorpusImportRequest(records=records, mode=ImportMode.UPSERT, segmentation=None),
        expected_version=corpus.commit,
        actor=world.host,
    )
    return imported.version


async def content_annotation_workflow(
    world: World,
    *,
    review: bool = False,
    review_output: bool = False,
    optional_step: bool = False,
    talk: bool = False,
) -> tuple[VersionRef, CollectionVersionRef]:
    """A merged Workflow whose one agent step proposes its annotations to project content,
    then (with `review`) a human step, or (with `review_output`) one that confirms or edits
    the annotations, offering (with `talk`) a talk with the agent (F105), then (with
    `optional_step`) the same agent step started on request, as the library's Workflows end
    with their assistant; the Workflow and the content version."""
    proposal = Proposal(world)
    prompt = await proposal.add(ANNOTATION_PROMPT)
    labels = await proposal.add(LABELS)
    step = await proposal.add(
        annotation_step(
            prompt, labels.split("@")[0], required=True, destination="content_change_set"
        )
    )
    steps = [use("annotate", step)]
    if review:
        steps.append(use("review", await proposal.add(REVIEW_STEP)))
    if review_output:
        reviewed: JsonValue = {"annotations": {"from_step": "annotate", "part": "result"}}
        review_step = REVIEW_OUTPUT_STEP
        if talk:
            talk_step = await proposal.add(talk_step_content(await proposal.add(TALK_PROMPT)))
            review_step = offering_talk(REVIEW_OUTPUT_STEP, talk_step)
        steps.append(use("review", await proposal.add(review_step), reviewed))
    if optional_step:
        steps.append(use("annotate_more", step, start="on_request"))
    pipeline = await proposal.add(workflow(steps))
    version = await proposal.merge()
    return VersionRef.parse(pipeline), version


TALK_PROMPT: Final = PromptContent(
    kind="prompt",
    name="Talk with the fictional agent",
    text="The review changed:\n{changes}\n\nThe request:\n{request}\n",
)


def talk_step_content(prompt: str) -> StepContent:
    return StepContent(
        kind="step",
        definition=TalkStepDefinition(
            kind="talk",
            name="Talk with the agent",
            description="Send the review's changes and a request to the agent.",
            prompt=prompt,
        ),
    )


def offering_talk(review: StepContent, talk_step: str) -> StepContent:
    """The review step, offering the talk step `talk_step` (F105)."""
    definition = review.definition
    assert isinstance(definition, HumanStepDefinition)
    response = definition.response.model_copy(update={"talk": talk_step})
    return review.model_copy(
        update={"definition": definition.model_copy(update={"response": response})}
    )


async def planned_batch(
    world: World,
    corpus_version: CollectionVersionRef,
    *,
    concurrency: int | None = 2,
    scope: object | None = None,
    workflow_version: tuple[VersionRef, CollectionVersionRef] | None = None,
    human_steps: HumanStepHandling = HumanStepHandling.QUEUE,
    change_sets: ChangeSetGrouping | None = None,
    client_key: str = "batch",
) -> BatchRecord:
    chosen_workflow, content_version = workflow_version or (
        world.workflow,
        CollectionVersionRef.parse(world.bindings.content_version),
    )
    return await world.threads.batches.planning.create(
        BatchRequest(
            project_id=world.project_id,
            title="Fictional batch",
            workflow=chosen_workflow,
            content_version=content_version,
            corpus_version=corpus_version,
            scope=SCOPES.validate_python(scope or {"corpus": "bound"}),
            settings=BatchSettings(
                concurrency=concurrency,
                human_steps=human_steps,
                change_sets=change_sets or PerItemChangeSets(mode="per_item"),
            ),
            thread_settings=world.settings(),
            connector_id=world.connector_id,
            actor=world.host,
            client_key=client_key,
        )
    )


def chunked(items_per_change_set: int) -> ChunkedChangeSets:
    return ChunkedChangeSets(mode="chunked", items_per_change_set=items_per_change_set)


def started_turns(socket: FakeConnectorSocket) -> list[dict[str, object]]:
    starts = [at(message, "payload") for message in socket.of_type("turn.start")]
    return [start for start in starts if isinstance(start, dict)]


def started_turn_ids(socket: FakeConnectorSocket) -> list[str]:
    return [str(start["turn_id"]) for start in started_turns(socket)]


async def finish(
    socket: FakeConnectorSocket,
    turn_id: str,
    *,
    outcome: str = "completed",
    contact: str = "confirmed",
    code: str | None = None,
) -> None:
    """Accept and finish one turn; a failure is `turn_interrupted` unless `code` names
    another problem."""
    acknowledged = len(socket.of_type("turn.finished.ack"))
    payload = finished_payload(turn_id, outcome=outcome, provider_contact=contact)
    problem = payload["problem"]
    if code is not None and isinstance(problem, dict):
        payload["problem"] = {**problem, "code": code, "type": f"urn:dmw:error:{code}"}
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
    socket.push("turn.finished", payload)
    await socket.wait_for("turn.finished.ack", count=acknowledged + 1)


async def annotate_and_finish(
    world: World, socket: FakeConnectorSocket, start: dict[str, object], *, place: str = "Sonstwo"
) -> None:
    """Submit one mark of `place` in the entry's head through the agent's tool, then finish
    the turn."""
    thread_id = ThreadId.parse(str(start["thread_id"]))
    session = at(start, "agent_session", "key")
    turn_id = str(start["turn_id"])
    socket.push("turn.accepted", {"turn_id": turn_id, "attempt": 1})
    await _until_running(world, turn_id)
    active = await world.threads.tool_support.active_turn(
        thread_id, AgentSessionKey.parse(str(session))
    )
    await world.threads.tool_support.submit_annotations(
        active, [AnnotationDraft("head", place, 1, "place", "")], document=None
    )
    await finish(socket, turn_id)


async def _until_running(world: World, turn_id: str, within: float = 5) -> None:
    async def running() -> bool | None:
        turn = await world.threads.storage.turns.find(TurnId.parse(turn_id))
        return True if turn is not None and turn.state is TurnState.RUNNING else None

    await wait_until(running, f"turn {turn_id} to run", within=within)


async def settle(world: World, socket: FakeConnectorSocket | None = None) -> None:
    """Wait until the hub has handled what the fake connector sent, and nothing is left in
    the background: neither the work a batch round left there nor a runner advance woken
    meanwhile, such as the one a batch's step skip wakes (F162). Each can start the other."""
    if socket is not None:
        await socket.until_handled()
    threads = world.threads
    async with asyncio.timeout(5):
        while not (threads.batches.background.idle and threads.wakes.idle):
            await threads.batches.background.wait()
            await threads.wakes.settled()


def turn_requests(path: list[ThreadEntry]) -> list[TurnRequestedPayload]:
    return [entry.payload for entry in path if isinstance(entry.payload, TurnRequestedPayload)]


class HeldSkips:
    """The batch's hosting port, holding each step skip until the test lets it go."""

    def __init__(self, hosting: Hosting) -> None:
        self._hosting = hosting
        self.reached = asyncio.Event()
        self.release = asyncio.Event()
        self.skipped: list[str | None] = []

    async def workflow_action(
        self,
        thread_id: ThreadId,
        *,
        event: StepAction,
        step_key: str | None,
        expected_last_entry: int,
        actor: UserId,
    ) -> ThreadEntry:
        self.reached.set()
        await self.release.wait()
        entry = await self._hosting.workflow_action(
            thread_id,
            event=event,
            step_key=step_key,
            expected_last_entry=expected_last_entry,
            actor=actor,
        )
        self.skipped.append(step_key)
        return entry

    def __getattr__(self, name: str) -> object:
        return getattr(self._hosting, name)


def held_skips(world: World) -> HeldSkips:
    """From now on the batch's step skips wait for the test's `release`."""
    items = world.threads.batches.scheduler._items  # noqa: SLF001 - the round's hosting port
    held = HeldSkips(items._hosting)  # noqa: SLF001
    items._hosting = held  # type: ignore[assignment]  # noqa: SLF001
    return held
