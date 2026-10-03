"""Both mounted human URLs drive checked immutable history and one acceptance."""

import pytest
from rdflib import Literal
from rdflib.namespace import PROV, RDF

from datamodel_workflow.annotation.models import AnnotationDraft, AnnotationEntity
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import HumanBody

pytest_plugins = ("tests.support.mongo", "tests.support.pipeline_human_http")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def edit_payload(**fields):
    return (
        REGISTRY.codec("annotations")
        .encode(
            "edit",
            AnnotationDraft(
                header=(
                    AnnotationEntity(
                        type="Place", value="Alice", start=0, end=5
                    ).model_copy(update=fields),
                ),
                subentries=(),
            ),
            StageReport(valid=True),
        )
        .model_dump(mode="json")
    )


@pytest.mark.parametrize("alias", ["runs", "threads"])
async def test_checked_edit_review_accept_preserve_source_and_record_human_provenance(
    human_http, alias
):
    journey = human_http
    first = await journey.advance()
    assert first.status == "paused" and first.pending_step_id == "edit"
    original = first.checkpoints[0]
    old_revision = (await journey.current()).revision
    edited = await journey.submit("edit", edit_payload(), alias=alias)
    assert edited.status_code == 202
    queued = await journey.current()
    assert queued.revision == old_revision + 1 and queued.status == "queued"
    request = queued.items[-1].body
    assert isinstance(request, HumanBody)
    assert (
        request.input.actor_id == "owner"
        and request.input.reason == "Historian checked edit"
    )
    stale = await journey.submit(
        "edit", edit_payload(), alias=alias, revision=old_revision
    )
    assert (
        stale.status_code == 409
        and stale.json()["detail"]["code"] == "thread.revision_conflict"
    )
    assert await journey.current() == queued
    after_edit = await journey.advance()
    assert (
        after_edit.pending_step_id == "review" and after_edit.checkpoints[0] == original
    )
    edited_result = after_edit.checkpoints[1].result
    assert (
        edited_result.report.valid
        and edited_result.reference.sha256 != original.result.reference.sha256
    )
    assert edited_result.reference.origin.stage_id == "edit"
    assert (
        await journey.submit("review", {"decision": "accept"}, alias=alias)
    ).status_code == 202
    assert (await journey.advance()).pending_step_id == "accept"
    assert (
        await journey.submit("accept", {"operation_id": "accept-once"}, alias=alias)
    ).status_code == 202
    completed = await journey.advance()
    assert completed.status == "complete" and completed.checkpoints[0] == original
    assert all(checkpoint.calls_used == 1 for checkpoint in completed.checkpoints)
    assert [checkpoint.actor_mode for checkpoint in completed.checkpoints] == [
        "software",
        "person",
        "person",
        "person",
    ]
    assert [checkpoint.action.reason for checkpoint in completed.checkpoints[1:]] == [
        "Historian checked edit",
        "Historian checked review",
        "Historian checked accept",
    ]
    accepted = completed.checkpoints[-1].result
    assert accepted.payload["target"] == edited_result.reference.model_dump(mode="json")
    database = journey.runtime.store.database
    assert await database.accepted_results.count_documents({}) == 1
    assert await database.acceptance_operations.count_documents({}) == 1
    graph = build_provenance(
        journey.frozen, completed.checkpoints, REGISTRY, bounded_executor=run_bounded
    )
    assert len(tuple(graph.subjects(RDF.type, PROV.Person))) == 1
    for checkpoint in completed.checkpoints[1:]:
        facts = tuple(graph.subjects(PROV.value, Literal(checkpoint.model_dump_json())))
        assert len(facts) == 1
        action = graph.value(facts[0], PROV.wasGeneratedBy)
        actor = graph.value(action, PROV.wasAssociatedWith)
        assert (actor, RDF.type, PROV.Person) in graph
    # The public recording contains the exact submitted reason and retained input.
    recording = await journey.http.get(f"/api/runs/{journey.frozen.run_id}/recording")
    assert recording.status_code == 200
    recorded = recording.json()["checkpoints"]
    assert recorded[0]["result"]["payload"] == original.result.payload
    assert recorded[1]["action"]["reason"] == "Historian checked edit"


@pytest.mark.parametrize(
    "fields,issue",
    [
        ({"type": "UnknownLabel"}, "invalid_label"),
        ({"value": "absent quote"}, "missing_exact_span"),
        ({"start": -1, "end": 999}, "missing_exact_span"),
    ],
)
async def test_edited_payload_claiming_validity_is_rechecked_before_acceptance(
    human_http, fields, issue
):
    journey = human_http
    first = await journey.advance()
    assert (await journey.submit("edit", edit_payload(**fields))).status_code == 202
    invalid = await journey.advance()
    assert invalid.status == "invalid"
    assert invalid.checkpoints[0] == first.checkpoints[0]
    assert issue in {value.code for value in invalid.checkpoints[-1].report.issues}
    assert not invalid.checkpoints[-1].result.report.valid
    assert (
        await journey.runtime.store.database.accepted_results.count_documents({}) == 0
    )
    assert (
        await journey.runtime.store.database.acceptance_operations.count_documents({})
        == 0
    )
    before = await journey.current()
    response = await journey.submit("accept", {"operation_id": "forbidden"})
    assert (
        response.status_code == 422
        and response.json()["detail"]["code"] == "thread.human_input"
    )
    assert await journey.current() == before


@pytest.mark.parametrize("alias", ["runs", "threads"])
async def test_private_scope_and_actor_mismatch_reject_before_recording(
    human_http, alias
):
    journey = human_http
    await journey.advance()
    before = await journey.current()
    forged = await journey.submit("edit", edit_payload(), alias=alias, actor="other")
    assert (
        forged.status_code == 422
        and forged.json()["detail"]["code"] == "thread.human_input"
    )
    journey.identity["_id"] = "other"
    private = await journey.submit("edit", edit_payload(), alias=alias)
    assert (
        private.status_code == 404 and private.json()["detail"]["code"] == "not_found"
    )
    journey.identity["_id"] = "owner"
    assert await journey.current() == before


async def queue_acceptance(journey, **fields):
    assert (await journey.advance()).pending_step_id == "edit"
    assert (await journey.submit("edit", edit_payload(**fields))).status_code == 202
    assert (await journey.advance()).pending_step_id == "review"
    assert (await journey.submit("review", {"decision": "accept"})).status_code == 202
    assert (await journey.advance()).pending_step_id == "accept"
    assert (
        await journey.submit("accept", {"operation_id": "accept-once"})
    ).status_code == 202


async def test_http_retry_replays_persisted_acceptance_and_new_payload_conflicts(
    human_http,
):
    journey = human_http
    await queue_acceptance(journey)
    journey.lose_acceptance_response = True
    with pytest.raises(RuntimeError, match="Lost response after persisted acceptance"):
        await journey.advance()
    database = journey.runtime.store.database
    original_receipt = await database.acceptance_operations.find_one({})
    assert original_receipt is not None
    await journey.runtime.store.recover_interrupted()
    failed = await journey.current()
    assert failed.status == "failed"
    retry = await journey.http.post(
        f"/api/threads/{failed.thread_id}/retry",
        json={"expected_revision": failed.revision},
    )
    assert retry.status_code == 202
    completed = await journey.advance()
    assert completed.status == "complete"
    assert completed.checkpoints[-1].result.payload == original_receipt["receipt"]
    assert journey.acceptance_requests[0] == journey.acceptance_requests[1]
    assert await database.acceptance_operations.find_one({}) == original_receipt
    assert await database.accepted_results.count_documents({}) == 1
    assert await database.acceptance_operations.count_documents({}) == 1
    assert all(checkpoint.calls_used == 1 for checkpoint in completed.checkpoints)

    # A second HTTP journey reuses the operation id for a different checked edit.
    previous = await journey.current()
    journey.frozen = journey.frozen.model_copy(update={"run_id": "changed-target-run"})
    await journey.runtime.store.enqueue(journey.frozen, branch="main")
    await queue_acceptance(journey, type="Person")
    with pytest.raises(InvalidRequest) as conflict:
        await journey.advance()
    assert conflict.value.code == "pipeline.accept_operation_conflict"
    assert await database.accepted_results.count_documents({}) == 1
    assert await database.acceptance_operations.find_one({}) == original_receipt
    assert await journey.runtime.store.get(previous.thread_id, previous) == previous
    competing = await journey.current()
    assert all(
        checkpoint.step_id != "accept"
        for checkpoint in await journey.runtime.store.checkpoints(competing)
    )
