"""An annotation slot holds one current accepted revision per document, idempotently."""

from types import SimpleNamespace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.runtime.pipeline_acceptance import PipelineAcceptance
from tests.pipeline.fixtures import prepared
from tests.support.knowledge import frozen_guidelines
from tests.support.accepted_examples import annotations

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
async def test_repeated_and_competing_acceptance_keep_one_revision_per_operation(
    disposable_mongo,
):
    guidelines = frozen_guidelines()
    run = await prepared(
        REGISTRY, name="annotation", extra_context={"guidelines": guidelines}
    )
    accept = PipelineAcceptance(
        disposable_mongo,
        run,
        branch="main",
        thread_id="thread",
        access=SimpleNamespace(settings=None),
    )
    first, second = annotations("Alice"), annotations("Alice Smith")
    receipt = await accept(first, "owner", "op-1")
    assert await accept(first, "owner", "op-1") == receipt
    with pytest.raises(InvalidRequest) as conflict:
        await accept(second, "owner", "op-1")
    assert conflict.value.code == "pipeline.accept_operation_conflict"
    await accept(second, "owner", "op-2")
    rows = await disposable_mongo["accepted_results"].find({}).to_list(length=10)
    assert [(row["revision"], row["receipt"]["operation_id"]) for row in rows] == [
        (2, "op-2")
    ]
    assert "guideline_revision_sha256" not in rows[0]
    operations = (
        await disposable_mongo["acceptance_operations"].find({}).to_list(length=10)
    )
    assert all("guideline_revision_sha256" not in row for row in operations)
    assert len(operations) == 2
    with pytest.raises(InvalidRequest) as invalid:
        await accept(annotations("Bob", valid=False), "owner", "op-3")
    assert invalid.value.code == "pipeline.accept_invalid"
    with pytest.raises(InvalidRequest):
        await accept(first, "intruder", "op-4")
    assert await disposable_mongo["acceptance_operations"].count_documents({}) == 2


@pytest.mark.integration
@pytest.mark.asyncio
async def test_annotation_head_replaces_source_and_snapshot_but_retains_receipts(
    disposable_mongo,
):
    from datamodel_workflow.core.scopes import ThreadScope
    from tests.pipeline.fixtures import source_document

    first_run = await prepared(REGISTRY, name="annotation")
    source = source_document()
    revised = source.document.model_copy(update={"revision": "v2"})
    next_run = first_run.model_copy(
        update={
            "run_id": "next-run",
            "documents": (source.model_copy(update={"document": revised}),),
            "snapshot": first_run.snapshot.model_copy(
                update={"closure_sha256": "b" * 64}
            ),
        }
    )

    def acceptance(run, branch="main"):
        return PipelineAcceptance(
            disposable_mongo,
            run,
            branch=branch,
            thread_id="thread",
            access=SimpleNamespace(settings=None),
        )

    old = await acceptance(first_run)(annotations("Alice"), "owner", "old")
    new = await acceptance(next_run)(annotations("Alice Smith"), "owner", "new")
    rows = await disposable_mongo["accepted_results"].find({}).to_list(length=10)
    assert len(rows) == 1
    assert "guideline_revision_sha256" not in rows[0]
    assert rows[0]["revision"] == 2
    assert rows[0]["documents"] == [revised.model_dump(mode="json")]
    assert rows[0]["snapshot_sha256"] == "b" * 64
    assert rows[0]["receipt"] == new.model_dump(mode="json")
    journal = (
        await disposable_mongo["acceptance_operations"].find({}).to_list(length=10)
    )
    assert len(journal) == 2
    assert journal[0]["receipt"] == old.model_dump(mode="json")
    assert journal[0]["documents"] == [source.document.model_dump(mode="json")]
    assert journal[0]["snapshot_sha256"] == first_run.snapshot.closure_sha256
    assert "supersedes" not in old.model_dump(mode="json")
    assert new.supersedes.target == old.target
    assert new.supersedes.run_id == first_run.run_id
    assert new.supersedes.operation_id == old.operation_id
    assert await acceptance(first_run)(annotations("Alice"), "owner", "old") == old
    assert await acceptance(next_run)(annotations("Alice Smith"), "owner", "new") == new
    third = await acceptance(next_run)(annotations("Alice Jones"), "owner", "third")
    assert third.supersedes.operation_id == "new"
    assert await acceptance(next_run)(annotations("Alice Smith"), "owner", "new") == new
    with pytest.raises(InvalidRequest) as conflict:
        await acceptance(first_run, "other")(annotations("Alice"), "owner", "old")
    assert conflict.value.code == "pipeline.accept_operation_conflict"
    foreign = next_run.model_copy(
        update={"scope": ThreadScope(project_id="other", owner_id="owner")}
    )
    with pytest.raises(InvalidRequest) as conflict:
        await acceptance(foreign)(annotations("Alice"), "owner", "foreign")
    assert conflict.value.code == "pipeline.accept_document_scope"


@pytest.mark.asyncio
@pytest.mark.parametrize("source_change", ("document_id", "revision"))
async def test_revision_comes_only_from_actual_producing_step_context(source_change):
    from datamodel_workflow.core.errors import ResourceNotFound
    from datamodel_workflow.pipeline.models import AutomationPolicy
    from datamodel_workflow.runtime.pipeline_results import PipelineResults
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.steps.models import HumanInput, StepServices
    from tests.support.pipeline_recording import execute_recorded

    guidelines = frozen_guidelines()
    run = await prepared(
        REGISTRY,
        name="annotation",
        extra_context={"guidelines": guidelines},
        automation=AutomationPolicy(human_steps=("annotate",)),
    )
    outcome, runtime, thread = await execute_recorded(
        run,
        StepServices(run_bounded),
        human_inputs={
            "annotate": HumanInput(
                step_id="annotate",
                actor_id="owner",
                reason="Exact annotation",
                payload=annotations("Alice").payload,
            )
        },
    )
    assert outcome.status == "paused"

    async def access(scope, references):
        assert scope == run.scope
        assert run.documents[0].document in references

    accept = PipelineAcceptance(
        runtime.store.database,
        run,
        branch="main",
        thread_id=thread.thread_id,
        access=SimpleNamespace(settings=None),
    )
    accept.results = PipelineResults(runtime.store, REGISTRY, access)
    result = outcome.checkpoints[0].result
    assert result.reference.origin.attempt_id == run.run_id
    assert await accept.guideline_revision(result) == guidelines.revision_sha256
    assert await accept.guideline_revision(annotations("Alice")) is None
    current = await prepared(
        REGISTRY,
        name="annotation",
        extra_context={"guidelines": frozen_guidelines(text="Different guidelines")},
    )
    accept.prepared = current
    assert await accept.guideline_revision(result) == guidelines.revision_sha256
    forged = result.model_copy(
        update={
            "reference": result.reference.model_copy(
                update={
                    "origin": result.reference.origin.model_copy(
                        update={"thread_id": "missing-thread"}
                    )
                }
            )
        }
    )
    with pytest.raises(ResourceNotFound):
        await accept.guideline_revision(forged)
    source = run.documents[0]
    different_reference = source.document.model_copy(
        update={source_change: "different"}
    )
    different_source = source.model_copy(
        update={
            "document": different_reference,
            "segments": tuple(
                segment.model_copy(update={"document": different_reference})
                for segment in source.segments
            ),
        }
    )
    accept.prepared = await prepared(
        REGISTRY,
        name="annotation",
        documents=(different_source,),
        extra_context={"guidelines": guidelines},
    )
    with pytest.raises(InvalidRequest) as mismatched_source:
        await accept(result, "owner", "reused-annotation")
    assert mismatched_source.value.code == "pipeline.accept_annotation_sources"
    assert not accept.accepted.rows
    assert not accept.operations.rows


@pytest.mark.integration
@pytest.mark.asyncio
async def test_batch_acceptance_retry_and_reconnect_keep_one_record_per_member(
    disposable_mongo,
):
    """W21-AC4: reconnect reads recorded state; interrupted acceptance retries once."""
    from datamodel_workflow.pipeline.batch import BatchPorts, BatchService
    from datamodel_workflow.pipeline.models import AutomationPolicy, Recipe, RecipeStep
    from datamodel_workflow.pipeline.runner import RunPorts
    from datamodel_workflow.runtime.bounded_execution import run_bounded
    from datamodel_workflow.runtime.pipeline_storage import PipelineStore
    from datamodel_workflow.runtime.provider import build_provider_execution
    from datamodel_workflow.steps.models import HumanInput, StepServices
    from datamodel_workflow.threads.pipeline import PipelineService, PipelineWorker
    from tests.pipeline.fixtures import SOURCE, scripted_service, source_document

    store = PipelineStore(disposable_mongo)
    recipe = Recipe(
        id="batch-reviewed-annotations",
        source=SOURCE,
        external_inputs={"annotations": "annotations"},
        steps=(
            RecipeStep(
                id="review", kind="review", inputs={"target": "external.annotations"}
            ),
            RecipeStep(
                id="accept",
                kind="accept",
                inputs={
                    "target": "external.annotations",
                    "review": "review",
                },
            ),
        ),
    )
    target = annotations("Alice")

    async def prepare(recipe_value, documents, automation):
        return await prepared(
            REGISTRY,
            name="annotation",
            recipe=recipe_value,
            documents=documents,
            automation=automation,
            bound_inputs={"external.annotations": target},
        )

    async def start(run):
        return await store.enqueue(run, branch="main", batch_id="reviewed-batch")

    members = await BatchService(BatchPorts(prepare, start)).start_batch(
        recipe,
        tuple(source_document(f"doc-{i}") for i in range(3)),
        AutomationPolicy(),
    )
    lose_response = True

    async def ports(preparation, current, save):
        accept = PipelineAcceptance(
            disposable_mongo,
            preparation,
            branch="main",
            thread_id=current.thread_id,
            access=SimpleNamespace(settings=None),
        )

        async def acceptance(result, actor, operation):
            nonlocal lose_response
            receipt = await accept(result, actor, operation)
            if current.thread_id == members[1].thread_id and lose_response:
                lose_response = False
                raise RuntimeError("lost acceptance response")
            return receipt

        return RunPorts(
            REGISTRY,
            build_provider_execution(scripted_service([])),
            StepServices(run_bounded, accept=acceptance),
            save,
        )

    # Recreate the read/service adapters between every human action, as reconnect does.
    for step in ("review", "accept"):
        for _ in members:
            claimed = await store.claim()
            worker = PipelineWorker(store, ports)
            paused = await worker.execute(claimed)
            assert paused.pending_step_id == step
        for member in members:
            current = await PipelineStore(disposable_mongo).get(
                member.thread_id, member
            )
            await PipelineService(PipelineStore(disposable_mongo)).human(
                current.thread_id,
                member,
                current.revision,
                HumanInput(
                    step_id=step,
                    actor_id="owner",
                    reason="Reviewed exact source",
                    payload={"decision": "accept"}
                    if step == "review"
                    else {
                        "operation_id": f"accept-{member.thread_id}",
                    },
                ),
            )
    for _ in members:
        claimed = await store.claim()
        worker = PipelineWorker(store, ports)
        if claimed.thread_id == members[1].thread_id:
            with pytest.raises(RuntimeError, match="lost acceptance response"):
                await worker.execute(claimed)
        else:
            assert (await worker.execute(claimed)).status == "complete"
    store = PipelineStore(disposable_mongo)
    await store.recover_interrupted()
    failed = await store.get(members[1].thread_id, members[1])
    assert failed.status == "failed"
    await PipelineService(store).retry(failed.thread_id, failed, failed.revision)
    done = await PipelineWorker(store, ports).execute(await store.claim())
    assert done.status == "complete"
    for member in members:
        reconnected = await PipelineStore(disposable_mongo).get(
            member.thread_id, member
        )
        assert reconnected.status == "complete"
        checkpoints = await store.checkpoints(reconnected)
        assert all(checkpoint.calls_used == 0 for checkpoint in checkpoints)
        run = await store.prepared_for(reconnected)
        reconnect_accept = PipelineAcceptance(
            disposable_mongo,
            run,
            branch="main",
            thread_id=member.thread_id,
            access=SimpleNamespace(settings=None),
        )
        assert await reconnect_accept(
            target, "owner", f"accept-{member.thread_id}"
        ) == REGISTRY.codec("accepted").decode(checkpoints[-1].result)
    rows = await disposable_mongo["accepted_results"].find({}).to_list(length=10)
    assert len(rows) == 3
    assert {row["documents"][0]["document_id"] for row in rows} == {
        f"doc-{i}" for i in range(3)
    }
    assert all(row["revision"] == 1 for row in rows)
    assert await disposable_mongo["acceptance_operations"].count_documents({}) == 3
