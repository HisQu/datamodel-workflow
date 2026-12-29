"""Reviewed fictional plans run through the existing runner and a fake connector."""

from __future__ import annotations

import json
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.content.public.process import ArtifactContent, BatchPlanContent, PromptContent, StepContent
from dmw.kernel.errors import DmwError
from dmw.kernel.ids import AgentSessionKey, ThreadId
from dmw.kernel.json_forms import compact_json_text, jcs_digest
from dmw.kernel.refs import CollectionVersionRef, VersionRef
from dmw.threads.batches import BatchRequest, BatchSettings, HumanStepHandling, PerItemChangeSets
from dmw.threads.batches.domain.source import PlanBatchSource
from dmw.threads.batches.domain.states import BatchItemState
from dmw.threads.batches.persistence.batches import BatchRepository
from dmw.threads.domain.lifecycles import TurnState
from tests.api.draft_support import parsed_draft
from tests.support import at
from tests.threads.batch_support import finish, settle, started_turns
from tests.threads.fictional_threads import instance_data_step
from tests.threads.hub_support import connected
from tests.threads.process_support import TOOL_RUNS, Proposal, use, workflow
from tests.threads.services.tool_turns.test_batch_tools import _content, _plan
from tests.threads.waiting import turn_in_state, wait_until

if TYPE_CHECKING:
    from datetime import datetime

    from dmw.threads import LoadedThread
    from dmw.threads.batches import BatchRecord
    from tests.threads.support import FakeConnectorSocket, World

pytestmark = [pytest.mark.mongo_integration, pytest.mark.asyncio]


async def unit_pipeline(proposal: Proposal, *, review: bool, session: str = "isolated") -> str:
    """A fictional unit Workflow: extract one unit's instance data from its selection and
    earlier parts, in the agent session `session`, then, with `review`, review it."""
    prompt = await proposal.add(
        PromptContent(kind="prompt", name="Extract fictional units", text="{document}\n{earlier}")
    )
    step = instance_data_step(prompt, prompt.split("@")[0]).model_dump(mode="json")
    definition = step["definition"]
    definition["placeholders"] = {
        "document": {
            "source": "selector",
            "selector": {
                "kind": "subject_text",
                "version": 1,
                "scope": "selection",
                "render": "numbered_segments",
            },
        },
        "earlier": {"source": "selector", "selector": {"kind": "earlier_results", "version": 1}},
    }
    definition["context_compaction"]["parameters"]["reduce_in_order"] = []
    definition["session"] = {"mode": session}
    extraction = await proposal.add(StepContent.model_validate(step))
    steps = [use("extract", extraction)]
    if review:
        review_step = await proposal.add(
            StepContent.model_validate(
                {
                    "kind": "step",
                    "definition": {
                        "kind": "human",
                        "name": "Check the extraction",
                        "description": "Review fictional results.",
                        "instructions": "Confirm the checked data.",
                        "inputs": {"data": {"accepts": ["instance_data"], "required": True}},
                        "response": {
                            "kind": "review_output",
                            "input": "data",
                            "comment": "optional",
                        },
                    },
                }
            )
        )
        steps.append(
            use(
                "review", review_step, bindings={"data": {"from_step": "extract", "part": "result"}}
            )
        )
    return await proposal.add(workflow(steps))


async def planned(
    world: World,
    *,
    budget: int = 2000,
    review: bool = False,
    corpus_version: str | None = None,
    legacy: bool = False,
    plan: BatchPlanContent | None = None,
) -> BatchRecord:
    if plan is None:
        _, _, value = await _plan(world)
        plan = BatchPlanContent.model_validate(_content(value))
    raw = plan.model_dump(mode="json")
    if legacy:
        raw.pop("corpus_version", None)
    elif corpus_version is not None:
        raw["corpus_version"] = corpus_version
    raw["budget"]["context_tokens"] += budget
    raw["budget"]["earlier_context_tokens"] = budget
    plain = {key: raw[key] for key in ("format", "budget", "units", "unplannable")}
    plain = json.loads(compact_json_text(plain))
    for unit in plain["units"]:
        for vita in unit["vitae"]:
            vita.pop("head_role")
    raw["plan_digest"] = jcs_digest(plain)
    plan = BatchPlanContent.model_validate(raw)
    proposal = Proposal(world)
    pipeline = await unit_pipeline(proposal, review=review)
    artifact = await proposal.add(
        ArtifactContent.model_validate(
            {
                "kind": "artifact",
                "name": "Reviewed fictional plan",
                "media_type": "application/json",
                "schema": "dmw-batch-plan/1",
                "derived_from": [],
                "content": plan.model_dump(mode="json"),
            }
        )
    )
    await proposal.merge()
    return await world.threads.batches.planning.create(
        BatchRequest(
            project_id=world.project_id,
            title="Planned fictional extraction",
            workflow=VersionRef.parse(pipeline),
            content_version=CollectionVersionRef.parse(plan.model),
            corpus_version=CollectionVersionRef.parse(str(world.bindings.corpus_version)),
            scope=None,
            source=PlanBatchSource(kind="plan", reference=artifact),
            settings=BatchSettings(
                concurrency=2,
                human_steps=HumanStepHandling.QUEUE,
                change_sets=PerItemChangeSets(mode="per_item"),
            ),
            thread_settings=world.settings(),
            connector_id=world.connector_id,
            actor=world.host,
            client_key="plan-executor",
        )
    )


async def submit(world: World, socket: FakeConnectorSocket, start: dict[str, object]) -> None:
    turn = str(start["turn_id"])
    socket.push("turn.accepted", {"turn_id": turn, "attempt": 1})
    await turn_in_state(world, turn, TurnState.RUNNING)
    thread = ThreadId.parse(str(start["thread_id"]))
    loaded = await world.threads.runner.load(thread)
    active = await world.threads.tool_support.active_turn(
        thread, AgentSessionKey.parse(str(at(start, "agent_session", "key")))
    )
    documents = list(dict.fromkeys(ref.split("#")[0] for ref in loaded.view.bindings.selection))
    draft = parsed_draft(
        [
            {
                "turtle": f'entity:person <{RDFS_LABEL}> "Fictional person" .',
                "evidence": [{"segment_path": "head", "quote": "Invented", "document": document}],
            }
            for document in documents
        ]
    )
    await world.threads.tool_support.instance_data.submit(active, draft, document=None)
    await finish(socket, turn)
    await settle(world, socket)


RDFS_LABEL = "http://www.w3.org/2000/01/rdf-schema#label"


def _lose_one_assembly_write(monkeypatch: pytest.MonkeyPatch) -> list[bool]:
    original_update = BatchRepository.update
    raced: list[bool] = []

    async def concurrent_update(
        repository: BatchRepository,
        batch: BatchRecord,
        changes: dict[str, object],
        *,
        now: datetime,
    ) -> BatchRecord | None:
        manifests = changes.get("assemblies")
        if (
            not raced
            and isinstance(manifests, list)
            and manifests
            and all(
                isinstance(manifest, dict) and manifest.get("complete") is True
                for manifest in manifests
            )
        ):
            raced.append(True)
            await original_update(repository, batch, {"title": batch.title}, now=now)
            return None
        return await original_update(repository, batch, changes, now=now)

    monkeypatch.setattr(BatchRepository, "update", concurrent_update)
    return raced


async def test_units_dependencies_context_assemblies_and_resume(
    processes_world: World, monkeypatch: pytest.MonkeyPatch
) -> None:
    raced = _lose_one_assembly_write(monkeypatch)
    world = processes_world
    batch = await planned(world)
    async with connected(world) as socket:
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        items = await world.threads.batches.storage.items.all_of(batch.batch_id)
        assert [item.state for item in items] == [
            BatchItemState.RUNNING,
            BatchItemState.PENDING,
            BatchItemState.RUNNING,
        ]
        assert items[2].thread_id is not None
        assert items[2].plan_unit is not None
        grouped = await world.threads.runner.load(items[2].thread_id)
        assert grouped.view.bindings.corpus_version == world.bindings.corpus_version
        assert len({ref.split("#")[0] for ref in grouped.view.bindings.selection}) == 2
        assert items[2].heads == tuple(v.head for v in items[2].plan_unit.vitae)
        await world.threads.batches.controls.pause(batch.batch_id, world.host)
        await submit(world, socket, started_turns(socket)[0])
        partial = await world.threads.batches.reads.batch(batch.batch_id)
        assert not partial.assemblies[0].complete
        assert partial.assemblies[0].missing_units == ("u2",)
        await submit(world, socket, started_turns(socket)[1])
        completed_turns = {str(turn["turn_id"]) for turn in started_turns(socket)}
    # A new module and connector session after a stop must preserve completed calls.
    restarted = world.restarted()
    await restarted.recover()
    world.threads = restarted
    async with connected(world) as socket:
        await restarted.batches.controls.resume(batch.batch_id, world.host)
        await restarted.batches.scheduler.sweep()
        await socket.wait_for("turn.start")
        items = await restarted.batches.storage.items.all_of(batch.batch_id)
        assert items[1].thread_id is not None
        later = await restarted.runner.load(items[1].thread_id)
        assert later.view.bindings.corpus_version == world.bindings.corpus_version
        assert len(later.view.bindings.context_outputs) == 1
        start = started_turns(socket)[0]
        assert str(start["turn_id"]) not in completed_turns
        assert "Earlier parts of this vita (context, not a source to quote)" in str(start)
        assert "urn:dmw:entity:person" in str(start)
        await submit(world, socket, start)
        await restarted.batches.scheduler.sweep()
        final = await restarted.batches.reads.batch(batch.batch_id)
        assert len(final.assemblies) == 3
        assert all(manifest.complete for manifest in final.assemblies)
        assert raced, "a conflicting manifest write is retried before the batch finishes"
        await restarted.batches.scheduler.sweep()
        for item in await restarted.batches.storage.items.all_of(batch.batch_id):
            assert item.thread_id is not None
            path = (await restarted.runner.load(item.thread_id)).path
            assert sum(entry.payload.kind == "turn_requested" for entry in path) == 1


@pytest.mark.parametrize("failure", ["predecessor_failed", "context_limit_exceeded"])
async def test_failed_dependency_or_context_never_requests_a_turn(
    processes_world: World, failure: str
) -> None:
    world = processes_world
    batch = await planned(world, budget=0 if failure == "context_limit_exceeded" else 2000)
    async with connected(world) as socket:
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        if failure == "predecessor_failed":
            await finish(socket, str(started_turns(socket)[0]["turn_id"]), outcome="failed")
        else:
            await submit(world, socket, started_turns(socket)[0])
        await submit(world, socket, started_turns(socket)[1])
        await settle(world, socket)
        await world.threads.batches.scheduler.sweep()
        items = await world.threads.batches.storage.items.all_of(batch.batch_id)
        assert items[1].state is BatchItemState.FAILED
        assert items[1].problem is not None
        assert items[1].problem.code == failure
        assert items[1].thread_id is None
        assert len(started_turns(socket)) == 2


async def test_earlier_context_uses_the_human_review_result(processes_world: World) -> None:
    world = processes_world
    batch = await planned(world, review=True)
    async with connected(world) as socket:
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        await submit(world, socket, started_turns(socket)[0])
        items = await world.threads.batches.storage.items.all_of(batch.batch_id)
        first = items[0]
        assert first.thread_id is not None
        loaded = await world.threads.runner.load(first.thread_id)
        assert loaded.view.open_human_step is not None
        result = loaded.view.outputs[("extract", "result")].structured
        reviewed = await world.threads.conversation.record_human_input(
            first.thread_id,
            answers_entry=loaded.view.open_human_step.request_entry,
            comment=None,
            choice=None,
            result=result,
            client_key="review-first",
            actor=world.host,
        )
        await socket.wait_for("turn.start", count=3)
        later_items = await world.threads.batches.storage.items.all_of(batch.batch_id)
        assert later_items[1].thread_id is not None
        later = await world.threads.runner.load(later_items[1].thread_id)
        assert later.view.bindings.context_outputs == (f"{first.thread_id}#{reviewed.number}",)


async def test_plan_source_accepts_confirmed_review_entry(processes_world: World) -> None:
    world = processes_world
    original, _, _ = await _plan(world)
    assert original.outline is not None
    planner = str(original.outline.steps[0].step)
    proposal = Proposal(world)
    review = await proposal.add(
        StepContent.model_validate(
            {
                "kind": "step",
                "definition": {
                    "kind": "human",
                    "name": "Confirm the plan",
                    "description": "Check fictional units.",
                    "instructions": "Confirm the plan before extraction.",
                    "inputs": {"plan": {"accepts": ["item"], "required": True}},
                    "response": {"kind": "review_output", "input": "plan", "comment": "optional"},
                },
            }
        )
    )
    pipeline = await proposal.add(
        workflow(
            [
                use("plan", planner),
                use("review", review, {"plan": {"from_step": "plan", "part": "plan"}}),
            ]
        )
    )
    version = await proposal.merge()
    loaded = await world.threads.starts.start(
        project_id=world.project_id,
        title="Review plan",
        workflow=VersionRef.parse(pipeline),
        bindings=world.bindings.model_copy(update={"content_version": str(version)}),
        settings=world.settings(),
        actor=world.host,
        client_key="review-plan",
    )
    async with connected(world, features=[TOOL_RUNS]):
        await world.threads.hosting.attach(loaded.thread.thread_id, world.connector_id, world.host)
        thread_id = loaded.thread.thread_id

        async def at_review() -> LoadedThread | None:
            current = await world.threads.runner.load(thread_id)
            return current if current.view.open_human_step is not None else None

        loaded = await wait_until(at_review, "the plan's review step to open")
        assert loaded.view.open_human_step is not None
        result = loaded.view.outputs[("plan", "plan")].structured
        assert result is not None
        reviewed = await world.threads.conversation.record_human_input(
            loaded.thread.thread_id,
            answers_entry=loaded.view.open_human_step.request_entry,
            comment=None,
            choice=None,
            result=result,
            client_key="confirm-plan",
            actor=world.host,
        )
    request = BatchRequest(
        project_id=world.project_id,
        title="Confirmed plan batch",
        workflow=world.workflow,
        content_version=version,
        corpus_version=CollectionVersionRef.parse(str(world.bindings.corpus_version)),
        scope=None,
        source=PlanBatchSource(
            kind="plan", reference=f"{loaded.thread.thread_id}#{reviewed.number}"
        ),
        settings=BatchSettings(
            concurrency=2,
            human_steps=HumanStepHandling.QUEUE,
            change_sets=PerItemChangeSets(mode="per_item"),
        ),
        thread_settings=world.settings(),
        connector_id=world.connector_id,
        actor=world.host,
        client_key="confirmed-plan-batch",
    )
    batch = await world.threads.batches.planning.create(request)
    assert batch.plan is not None
    assert batch.plan_source == request.source
    assert batch.unit_count == 3

    raw_entry = loaded.view.outputs[("plan", "plan")].entry
    with pytest.raises(DmwError):
        await world.threads.batches.planning.create(
            replace(
                request,
                source=PlanBatchSource(
                    kind="plan",
                    reference=f"{loaded.thread.thread_id}#{raw_entry}",
                ),
            )
        )


async def test_plan_refuses_a_different_corpus_version(processes_world: World) -> None:
    world = processes_world
    corpus = str(world.bindings.corpus_version)
    other = corpus.split("@", maxsplit=1)[0] + "@" + "b" * 40
    with pytest.raises(DmwError) as caught:
        await planned(world, corpus_version=other)
    assert caught.value.code.identifier == "invalid_value"
    assert str(world.bindings.corpus_version) in str(caught.value)
    assert other in str(caught.value)


async def test_legacy_plan_accepts_request_corpus_version(processes_world: World) -> None:
    world = processes_world
    batch = await planned(world, legacy=True)
    expected_corpus = world.bindings.corpus_version
    batch = await world.threads.batches.reads.batch(batch.batch_id)
    assert batch.plan is not None
    assert batch.plan.corpus_version is None
    assert batch.corpus_version == expected_corpus
    async with connected(world) as socket:
        await world.threads.batches.controls.start(batch.batch_id, world.host)
        await socket.wait_for("turn.start", count=2)
        items = await world.threads.batches.storage.items.all_of(batch.batch_id)
        assert items[0].thread_id is not None
        child = await world.threads.runner.load(items[0].thread_id)
        assert child.view.bindings.corpus_version == expected_corpus
