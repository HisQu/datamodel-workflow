"""Two hundred inputs finish through the ordinary batch, scheduler and run budget."""

import asyncio
from copy import deepcopy
from collections import Counter

import pytest

from datamodel_workflow.core.completion import CompletionResponse, Message
from datamodel_workflow.core.limits import RunLimits
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.pipeline.batch import BatchPorts, BatchService
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.pipeline.runner import RunPorts
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import StepServices
from datamodel_workflow.threads.pipeline import PipelineWorker
from datamodel_workflow.threads.work_scheduler import WorkScheduler, WorkSource
from tests.pipeline.fixtures import Database, accept_result, prepared, source_document


@pytest.mark.asyncio
async def test_two_hundred_ordinary_runs_have_terminal_accounting_and_bounded_calls(
    monkeypatch,
):
    database = Database()
    store = PipelineStore(database)

    # The storage port is disposable in-memory data. Claiming, checkpoints,
    # scheduling, execution and limits are the production implementations.
    async def find_thread(query, **kwargs):
        def matches(row):
            for key, expected in query.items():
                if isinstance(expected, dict):
                    if "$exists" in expected and (key in row) != expected["$exists"]:
                        return False
                    if "$ne" in expected and row.get(key) == expected["$ne"]:
                        return False
                elif row.get(key) != expected:
                    return False
            return True

        return next(
            (deepcopy(row) for row in store.threads.rows.values() if matches(row)), None
        )

    monkeypatch.setattr(store.threads, "find_one", find_thread)
    template = await prepared(REGISTRY, name="annotation")
    recipe = template.recipe.model_copy(
        update={
            "steps": (
                template.recipe.steps[0],
                template.recipe.steps[-1].model_copy(
                    update={"inputs": {"target": "annotate"}}
                ),
            ),
        }
    )
    documents = tuple(source_document(f"doc-{index}") for index in range(200))
    active = peak = 0
    calls = Counter()
    values = {}

    async def create(selected_recipe, selected_documents, automation):
        index = int(selected_documents[0].document.document_id.removeprefix("doc-"))
        limits = RunLimits(
            feedback_limit=0,
            max_total_provider_calls=1,
            max_output_tokens=1024,
            request_token_budget=100_000,
            max_total_estimated_tokens=1 if 180 <= index < 190 else 100_000,
            deadline_seconds=60.0,
        )
        value = await prepared(
            REGISTRY,
            name="annotation",
            recipe=selected_recipe,
            documents=selected_documents,
            automation=automation,
            limits=limits,
        )
        values[value.run_id] = value
        return value

    async def start(value):
        return await store.enqueue(value, branch="main", batch_id="capacity")

    class ScriptedPort:
        def __init__(self, index):
            self.index = index

        def estimate_tokens(self, messages):
            return 100

        def validate_request(self, request):
            pass

        async def __aexit__(self, *args):
            pass

        async def complete(self, request):
            nonlocal active, peak
            calls[self.index] += 1
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep(0)
                if self.index >= 190:
                    raise OSError("scripted unavailable provider")
                name = "Bob" if 170 <= self.index < 180 else "Alice"
                return CompletionResponse(
                    message=Message(
                        role="assistant",
                        content=f'Header:\nEntities: [Person: "{name}"]\nSubentries:',
                    )
                )
            finally:
                active -= 1

    async def ports(value, current, save):
        index = int(value.documents[0].document.document_id.removeprefix("doc-"))
        return RunPorts(
            REGISTRY,
            ProviderExecution(ScriptedPort(index)),
            StepServices(run_bounded, accept=accept_result),
            save,
        )

    members = await BatchService(BatchPorts(create, start)).start_batch(
        recipe, documents, AutomationPolicy(automatic_acceptance=True)
    )
    worker = PipelineWorker(store, ports)
    await WorkScheduler(
        (WorkSource("threads", worker.claim_work, 4),),
        concurrency=4,
        poll_seconds=0.001,
    ).run(stop=asyncio.Event(), until_idle=True)
    terminal = [await store.get(member.thread_id, member) for member in members]
    assert len(terminal) == len({member.thread_id for member in terminal}) == 200
    assert Counter(member.status for member in terminal) == {
        "complete": 170,
        "invalid": 20,
        "failed": 10,
    }
    assert peak == 4 and active == 0
    assert sum(calls.values()) == 190 and max(calls.values()) == 1
    assert not any(calls[index] for index in range(180, 190))
    for member in terminal:
        checkpoints = await store.checkpoints(member)
        value = values[member.thread_id]
        assert member.claim_token is None
        for checkpoint in checkpoints:
            assert checkpoint.calls_used <= value.limits.max_total_provider_calls
            assert (
                checkpoint.estimated_tokens_used
                <= value.limits.max_total_estimated_tokens
            )
        if member.status == "complete":
            assert checkpoints[-1].result.reference.kind == "accepted"
        elif member.status == "invalid":
            assert not checkpoints[-1].report.valid
