"""Canonical node reads use frozen attempts and never dispatch execution."""

from copy import deepcopy

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.models import (
    AutomationPolicy,
    Checkpoint,
    RecordedRun,
    Recipe,
    RecipeStep,
)
from datamodel_workflow.pipeline.run_projection import RunEvents, project_run_nodes
from datamodel_workflow.pipeline.recipe_graph import GraphNode, recipe_graph
from datamodel_workflow.pipeline.recipe_graph_inputs import (
    GraphInputNode,
    GraphSavedResultInput,
    GraphSourcesInput,
)
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.steps.kinds.human import AcceptedRecord, Decision
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput
from datamodel_workflow.threads.pipeline import CheckpointBody, HumanBody, StatusBody
from datamodel_workflow.datamodel.validation.check_outcome import (
    CheckEvidence,
    CheckOutcome,
)
from tests.pipeline.fixtures import SCOPE, SOURCE, prepared
from tests.support.pipeline_recording import stored_run, visible


def http(service, scope=SCOPE):
    app = FastAPI()

    async def factory():
        return service

    app.include_router(
        create_pipeline_router(service_factory=factory, scope=lambda: scope)
    )
    return TestClient(app)


def saved_checkpoint(frozen, ordinal, kind, value, *, action=None, valid=True):
    step = frozen.steps[ordinal]
    evidence = CheckEvidence(warnings=("Retained checking observation",))
    outcome = CheckOutcome(valid=valid, check_evidence=evidence)
    result = REGISTRY.codec(kind).encode(step.id, value, outcome)
    origin = SavedArtifactOrigin(
        thread_id=frozen.run_id,
        attempt_id=frozen.run_id,
        item_id=f"{frozen.run_id}:{step.id}",
        stage_id=step.id,
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    return Checkpoint(
        run_id=frozen.run_id,
        input_sha256=frozen.input_sha256,
        ordinal=ordinal,
        step_id=step.id,
        result=result,
        report=StageReport(valid=valid),
        check_evidence=evidence,
        actor_id=action.actor_id if action else "dmw",
        actor_mode="person" if action else "software",
        action=action,
        created_at="2026-10-03T00:00:00Z",
        calls_used=0,
        estimated_tokens_used=0,
        elapsed_seconds=0,
    )


async def annotated_run():
    frozen = await prepared(REGISTRY, name="annotation")
    checked = saved_checkpoint(
        frozen, 0, "annotations", AnnotationDraft(header=(), subentries=())
    )
    return RecordedRun(prepared=frozen, checkpoints=(checked,))


async def append_checkpoint(service, thread, checkpoint):
    address = await service.store.blobs.put_blob(checkpoint.model_dump_json().encode())
    return await service.store.append(
        thread,
        CheckpointBody(
            run_id=checkpoint.run_id,
            ordinal=checkpoint.ordinal,
            item_id=f"{checkpoint.run_id}:{checkpoint.step_id}",
            payload_sha256=address,
        ),
        actor_id=checkpoint.actor_id,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status,pending,expected",
    [
        ("queued", None, "queued"),
        ("running", None, "running"),
        ("paused", "review", "needs_input"),
        ("failed", None, "failed"),
        ("cancelled", None, "cancelled"),
    ],
)
async def test_node_progress_retains_done_outputs_and_only_marks_current_node(
    status, pending, expected
):
    recorded = await annotated_run()
    view = project_run_nodes(
        recorded, REGISTRY, RunEvents(status, pending, reason="Recorded status reason")
    )
    first, current, later = view.nodes
    checkpoint = recorded.checkpoints[0]
    assert first.status == "completed" and first.output == checkpoint.result.reference
    assert (
        first.report == checkpoint.report
        and first.check_evidence == checkpoint.check_evidence
    )
    assert first.actor_id == "dmw" and first.actor_mode == "software"
    assert (
        current.status == expected and current.output is None and current.report is None
    )
    assert current.reason == "Recorded status reason" and current.actor_id is None
    assert current.awaiting_actor_id == ("owner" if status == "paused" else None)
    assert later.status == (
        "blocked" if status in {"failed", "cancelled"} else "queued"
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "decision,status",
    [("accept", "completed"), ("change", "changes_requested"), ("reject", "rejected")],
)
async def test_review_outcome_is_not_acceptance_and_keeps_actual_action(
    decision, status
):
    recorded = await annotated_run()
    action = HumanInput(
        step_id="review",
        actor_id="owner",
        reason="Exact reviewed evidence",
        payload={"decision": decision},
    )
    review = saved_checkpoint(
        recorded.prepared,
        1,
        "decision",
        Decision(
            target=recorded.checkpoints[0].result.reference,
            decision=decision,
            actor_id=action.actor_id,
            reason=action.reason,
        ),
        action=action,
    )
    view = project_run_nodes(
        recorded.model_copy(update={"checkpoints": (*recorded.checkpoints, review)}),
        REGISTRY,
        RunEvents("complete"),
    )
    assert view.nodes[1].status == status
    assert view.nodes[1].action == action and view.nodes[1].actor_mode == "person"
    assert view.nodes[0].status == "completed" and view.nodes[-1].status == "blocked"


@pytest.mark.asyncio
async def test_failed_check_is_retained_and_does_not_mark_unrun_nodes_done():
    recorded = await annotated_run()
    failed = saved_checkpoint(
        recorded.prepared,
        0,
        "annotations",
        AnnotationDraft(header=(), subentries=()),
        valid=False,
    )
    view = project_run_nodes(
        recorded.model_copy(update={"checkpoints": (failed,)}),
        REGISTRY,
        RunEvents("invalid"),
    )
    assert [node.status for node in view.nodes] == ["failed", "blocked", "blocked"]
    assert view.nodes[0].output == failed.result.reference
    assert view.nodes[0].report.valid is False and view.nodes[1].report is None
    with pytest.raises(IntegrityViolation):
        project_run_nodes(recorded, REGISTRY, RunEvents("paused", "accept"))


@pytest.mark.asyncio
async def test_only_recorded_acceptance_marks_its_node_accepted():
    recorded = await annotated_run()
    target = recorded.checkpoints[0].result.reference
    review = saved_checkpoint(
        recorded.prepared,
        1,
        "decision",
        Decision(target=target, decision="accept", actor_id="owner", reason="Reviewed"),
    )
    acceptance = saved_checkpoint(
        recorded.prepared,
        2,
        "accepted",
        AcceptedRecord(target=target, actor_id="owner", operation_id="accept-once"),
    )
    view = project_run_nodes(
        recorded.model_copy(
            update={"checkpoints": (*recorded.checkpoints, review, acceptance)}
        ),
        REGISTRY,
        RunEvents("complete"),
    )
    assert [node.status for node in view.nodes] == [
        "completed",
        "completed",
        "accepted",
    ]


@pytest.mark.asyncio
async def test_mounted_nodes_read_frozen_recipe_and_pause_without_starting_work(
    monkeypatch,
):
    recorded = await annotated_run()
    service, thread = await stored_run(
        recorded.prepared, checkpoint=recorded.checkpoints[0]
    )
    thread = await service.store.append(
        thread,
        StatusBody(status="paused"),
        actor_id="dmw",
        changes={"status": "paused", "pending_step_id": "review"},
    )
    before = deepcopy(service.store.database)
    visible(monkeypatch)

    def forbidden(*args, **kwargs):
        pytest.fail("Node read started work or loaded an installed recipe")

    for collection in service.store.database.values():
        monkeypatch.setattr(collection, "insert_one", forbidden)
        monkeypatch.setattr(collection, "find_one_and_update", forbidden)
    monkeypatch.setattr(service, "prepare", forbidden)
    monkeypatch.setattr("datamodel_workflow.pipeline.runner.run", forbidden)
    changed_installation = recorded.prepared.recipe.model_copy(
        update={
            "id": "changed-installation",
            "steps": tuple(reversed(recorded.prepared.recipe.steps)),
        }
    )
    monkeypatch.setattr(
        "datamodel_workflow.pipeline.recipes.bundled_recipe",
        lambda *args, **kwargs: changed_installation,
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.build_provider_execution", forbidden
    )
    response = http(service).get(f"/api/runs/{thread.thread_id}/nodes")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recipe_sha256"] == recorded.prepared.recipe_sha256
    assert [node["id"] for node in body["nodes"]] != [
        step.id for step in changed_installation.steps
    ]
    assert [node["id"] for node in body["nodes"]] == [
        step.id for step in recorded.prepared.steps
    ]
    assert (
        body["pending_step_id"] == "review"
        and body["nodes"][1]["awaiting_actor_id"] == "owner"
    )
    assert body["nodes"][0]["output"] == recorded.checkpoints[
        0
    ].result.reference.model_dump(mode="json")
    graph = recipe_graph(recorded.prepared.recipe, REGISTRY, prepared=recorded.prepared)
    assert {node["id"] for node in body["inputs"]} == {
        node.id for node in graph.nodes if isinstance(node, GraphInputNode)
    }
    assert all(node["node_type"] == "function" for node in body["nodes"])
    assert all(
        node["node_type"] == "input" and node["status"] == "frozen"
        for node in body["inputs"]
    )
    assert body["edges"] == [edge.model_dump(mode="json") for edge in graph.edges]
    source_input = next(
        node for node in body["inputs"] if node["id"] == "context.sources"
    )
    assert source_input["config"]["documents"] == [
        source.document.model_dump(mode="json")
        for source in recorded.prepared.documents
    ]
    assert {
        name: collection.rows
        for name, collection in service.store.database.items()
        if collection.rows
    } == {
        name: collection.rows for name, collection in before.items() if collection.rows
    }


@pytest.mark.asyncio
async def test_historical_nodes_never_inherit_current_pending_step_or_status(
    monkeypatch,
):
    recorded = await annotated_run()
    service, thread = await stored_run(
        recorded.prepared, checkpoint=recorded.checkpoints[0]
    )
    action = HumanInput(
        step_id="review",
        actor_id="owner",
        reason="Reject this exact proposal",
        payload={"decision": "reject"},
    )
    thread = await service.store.append(
        thread,
        HumanBody(run_id=recorded.prepared.run_id, input=action),
        actor_id="owner",
    )
    review = saved_checkpoint(
        recorded.prepared,
        1,
        "decision",
        Decision(
            target=recorded.checkpoints[0].result.reference,
            decision="reject",
            actor_id="owner",
            reason=action.reason,
        ),
        action=action,
    )
    thread = await append_checkpoint(service, thread, review)
    thread = await service.store.append(
        thread,
        StatusBody(status="complete"),
        actor_id="dmw",
        changes={"status": "complete"},
    )
    newer = await prepared(
        REGISTRY,
        name="annotation",
        automation=AutomationPolicy(human_steps=("annotate",)),
    )
    thread = await service.store.save_prepared(thread, newer)
    await service.store.append(
        thread,
        StatusBody(status="paused"),
        actor_id="dmw",
        changes={"status": "paused", "pending_step_id": "annotate"},
    )
    visible(monkeypatch)
    client = http(service)
    historical = client.get(
        f"/api/runs/{thread.thread_id}/nodes",
        params={"run_id": recorded.prepared.run_id},
    )
    assert historical.status_code == 200, historical.text
    assert (
        historical.json()["status"] == "complete"
        and historical.json()["pending_step_id"] is None
    )
    assert historical.json()["nodes"][1]["status"] == "rejected"
    assert historical.json()["nodes"][1]["action"]["reason"] == action.reason
    latest = client.get(f"/api/runs/{thread.thread_id}/nodes")
    assert latest.status_code == 200 and latest.json()["run_id"] == newer.run_id
    assert latest.json()["pending_step_id"] == "annotate"
    foreign = client.get(
        f"/api/runs/{thread.thread_id}/nodes", params={"run_id": "foreign-run"}
    )
    assert foreign.status_code == 404


@pytest.mark.asyncio
async def test_submitted_human_action_remains_queued_until_a_checkpoint_exists(
    monkeypatch,
):
    recorded = await annotated_run()
    service, thread = await stored_run(
        recorded.prepared, checkpoint=recorded.checkpoints[0]
    )
    action = HumanInput(
        step_id="review",
        actor_id="owner",
        reason="Reviewed the exact evidence",
        payload={"decision": "accept"},
    )
    await service.store.append(
        thread,
        HumanBody(run_id=recorded.prepared.run_id, input=action),
        actor_id="owner",
        changes={"status": "queued", "pending_step_id": None},
    )
    visible(monkeypatch)
    client = http(service)
    for _ in range(2):
        response = client.get(f"/api/runs/{thread.thread_id}/nodes")
        assert response.status_code == 200, response.text
        node = response.json()["nodes"][1]
        assert node["status"] == "queued" and node["action"] == action.model_dump(
            mode="json"
        )
        assert (
            node["output"] is None
            and node["actor_id"] is None
            and node["report"] is None
        )
    assert (
        await service.store.checkpoints(
            await service.store.get(thread.thread_id, SCOPE)
        )
        == recorded.checkpoints
    )


@pytest.mark.asyncio
async def test_node_read_bounds_later_recording_to_the_initial_thread_snapshot(
    monkeypatch,
):
    recorded = await annotated_run()
    service, thread = await stored_run(
        recorded.prepared, checkpoint=recorded.checkpoints[0]
    )
    await service.store.append(
        thread,
        StatusBody(status="paused"),
        actor_id="dmw",
        changes={"status": "paused", "pending_step_id": "review"},
    )
    review = saved_checkpoint(
        recorded.prepared,
        1,
        "decision",
        Decision(
            target=recorded.checkpoints[0].result.reference,
            decision="accept",
            actor_id="owner",
            reason="Later action",
        ),
    )
    authority = service.recording

    async def concurrent_recording(*args):
        exact = await authority(*args)
        return exact.model_copy(update={"checkpoints": (*exact.checkpoints, review)})

    monkeypatch.setattr(service, "recording", concurrent_recording)
    visible(monkeypatch)
    response = http(service).get(f"/api/runs/{thread.thread_id}/nodes")
    assert response.status_code == 200, response.text
    assert response.json()["pending_step_id"] == "review"
    assert [node["status"] for node in response.json()["nodes"]] == [
        "completed",
        "needs_input",
        "queued",
    ]


@pytest.mark.asyncio
async def test_node_reads_recheck_source_access_and_keep_foreign_threads_private(
    monkeypatch,
):
    recorded = await annotated_run()
    service, thread = await stored_run(
        recorded.prepared, checkpoint=recorded.checkpoints[0]
    )
    seen = visible(monkeypatch, denied=(recorded.prepared.documents[0].document,))
    assert http(service).get(f"/api/runs/{thread.thread_id}/nodes").status_code == 403
    assert seen == [recorded.prepared.documents[0].document]
    seen.clear()
    assert (
        http(service, SCOPE.model_copy(update={"owner_id": "other"}))
        .get(f"/api/runs/{thread.thread_id}/nodes")
        .status_code
        == 404
    )
    assert seen == []


@pytest.mark.asyncio
async def test_output_type_and_human_overrides_come_from_registry_and_frozen_policy():
    annotations = REGISTRY.codec("annotations").encode(
        "source", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    recipe = Recipe(
        id="edit-annotations",
        source=SOURCE,
        external_inputs={"source": "annotations"},
        steps=(
            RecipeStep(id="revise", kind="edit", inputs={"target": "external.source"}),
            RecipeStep(
                id="record_acceptance", kind="accept", inputs={"target": "revise"}
            ),
        ),
    )
    frozen = await prepared(
        REGISTRY,
        name="annotation",
        recipe=recipe,
        bound_inputs={"external.source": annotations},
        automation=AutomationPolicy(automatic_acceptance=True),
    )
    view = project_run_nodes(
        RecordedRun(prepared=frozen, checkpoints=()), REGISTRY, RunEvents("queued")
    )
    assert [node.output_type for node in view.nodes] == ["annotations", "accepted"]
    assert [node.mode for node in view.nodes] == ["human", "human"]
    assert [node.automatic_when_valid for node in view.nodes] == [False, True]
    saved_input = next(node for node in view.inputs if node.id == "external.source")
    assert saved_input.status == "frozen"
    assert isinstance(saved_input.config, GraphSavedResultInput)
    assert saved_input.config.reference == annotations.reference
    overridden = await prepared(
        REGISTRY,
        name="annotation",
        automation=AutomationPolicy(human_steps=("annotate",)),
    )
    manual = project_run_nodes(
        RecordedRun(prepared=overridden, checkpoints=()),
        REGISTRY,
        RunEvents("paused", "annotate"),
    )
    assert (
        manual.nodes[0].mode == "human" and manual.nodes[0].awaiting_actor_id == "owner"
    )


@pytest.mark.asyncio
async def test_run_inputs_match_frozen_graph_without_becoming_executable_steps():
    recorded = await annotated_run()
    frozen = recorded.prepared
    graph = recipe_graph(frozen.recipe, REGISTRY, prepared=frozen)
    view = project_run_nodes(recorded, REGISTRY, RunEvents("paused", "review"))
    assert [node.id for node in view.nodes] == [
        node.id for node in graph.nodes if isinstance(node, GraphNode)
    ]
    assert [node.ordinal for node in view.nodes] == list(range(len(frozen.steps)))
    assert {node.id for node in view.inputs}.isdisjoint(node.id for node in view.nodes)
    assert view.edges == graph.edges
    assert [node.model_dump(exclude={"status"}) for node in view.inputs] == [
        node.model_dump() for node in graph.nodes if isinstance(node, GraphInputNode)
    ]
    sources = next(node.config for node in view.inputs if node.id == "context.sources")
    assert isinstance(sources, GraphSourcesInput)
    assert sources.documents == tuple(source.document for source in frozen.documents)
    assert all(node.status == "frozen" for node in view.inputs)
    assert [node.status for node in view.nodes] == [
        "completed",
        "needs_input",
        "queued",
    ]
