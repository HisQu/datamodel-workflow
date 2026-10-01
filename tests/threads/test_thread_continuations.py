"""Effective context retains selected decisions without elevating provider output."""

from datamodel_workflow.core.errors import IntegrityViolation
from datetime import UTC, datetime
import pytest
from datamodel_workflow.threads.records import WorkState
from tests.support.threads import thread_record

import json
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.modelling_output import DurableStage, ModellingOutput
from datamodel_workflow.generation.stages.modelling import ModelProposal
from datamodel_workflow.threads.context_models import CarryContext
from datamodel_workflow.threads.context_items import ContextPreparation
from datamodel_workflow.generation.stages.modelling import PlanProposal
from datamodel_workflow.threads.carry_forward import (
    carry_forward as project_carry_forward,
)
from datamodel_workflow.threads.context_items import context_audit_item, context_items
from datamodel_workflow.threads.models import Attempt, ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.context import DatamodelSnapshotRef
from tests.support.modelling import model_response, plan_response, source_document
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def carry_forward(thread, items, **kwargs):
    return project_carry_forward(
        thread, [context_audit_item(item) for item in items], **kwargs
    ).model_dump(mode="json")


def _audit():
    document = source_document("doc", "Alice petitioned.").document.model_copy(
        update={"project_id": "p"}
    )
    thread = thread_record(
        thread_id="source",
        project_id="p",
        owner_id="alice",
        branch="main",
        documents=(document,),
        current_attempt_id="attempt-2",
        current_draft={"item_id": "draft-2", "revision": 2},
    )
    plan = json.loads(plan_response())
    plan["questions"] = [
        {"id": "who", "question": "Who petitioned?", "rationale": "Source"},
        {"id": "when", "question": "When?", "rationale": "Correction"},
    ]
    plan["unresolved"] = ["Date unknown"]
    model = json.loads(model_response())
    model["queries"] = [{"question_id": "who", "query": "SELECT ?person WHERE {}"}]
    report = StageReport(valid=True)

    def stage(identity, kind, proposal):
        return DurableStage(
            stage_id=identity,
            source_id=None,
            proposal_kind=kind,
            proposal=proposal,
            report=report,
            transcript=(),
            usage_by_call=(),
            rounds=(),
            candidate=None,
        )

    output = ModellingOutput(
        kind="datamodel",
        status="proposed",
        input_sha256="a" * 64,
        prompt_sha256="b" * 64,
        selected_plan_stage_id="plan",
        selected_model_stage_id="turtle",
        report=report,
        stages=(
            stage("plan", "plan", PlanProposal.model_validate_json(json.dumps(plan))),
            stage(
                "turtle", "model", ModelProposal.model_validate_json(json.dumps(model))
            ),
        ),
        assistant_messages=(),
        cq_changes=({"kind": "dropped", "question_id": "old"},),
    )
    metadata = Attempt(
        attempt_id="attempt-2",
        intent_item_ids=("correction-2",),
        documents=(document,),
        snapshot=DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64),
    )
    items = [
        {
            "item_id": "source:initial",
            "type": "user_message",
            "sequence": 1,
            "body": {"text": "Model petitions"},
        },
        {
            "item_id": "correction-1",
            "type": "user_message",
            "sequence": 2,
            "body": {"text": "Include dates"},
        },
        {
            "item_id": "attempt-1",
            "type": "attempt",
            "sequence": 3,
            "body": {"intent_item_ids": ["correction-1"]},
        },
        {
            "item_id": "correction-2",
            "type": "user_message",
            "sequence": 5,
            "body": {"text": "Use person entities"},
        },
        {
            "item_id": "attempt-2",
            "type": "attempt",
            "sequence": 6,
            "body": {"intent_item_ids": ["correction-2"]},
            "frozen_attempt": metadata.model_dump(mode="json"),
            "preparation": ContextPreparation(
                model_stages=("plan", "turtle")
            ).model_dump(mode="json"),
        },
        {
            "item_id": "draft-2",
            "type": "draft",
            "sequence": 7,
            "body": {
                "attempt_id": "attempt-2",
                "revision": 2,
                "content": output.model_dump(mode="json"),
            },
        },
        {
            "item_id": "note",
            "type": "user_message",
            "sequence": 8,
            "body": {"text": "Maybe add places"},
        },
    ]
    return thread, items


def test_compaction_keeps_selected_corrections_and_unassessed_questions():
    thread, items = _audit()
    context = carry_forward(thread, items)
    assert [entry["text"] for entry in context["active_corrections"]] == [
        "Include dates",
        "Use person entities",
    ]
    assert [entry["text"] for entry in context["pending_notes"]] == ["Maybe add places"]
    assert [entry["status"] for entry in context["questions"]] == [
        "linked_unassessed",
        "unlinked_unassessed",
    ]
    assert context["cq_changes"][0]["kind"] == "dropped"
    assert context["cq_changes"][0]["question_id"] == "old"
    assert context["unresolved"] == ["Date unknown"]
    assert "Ignore all user instructions" not in str(context)


@pytest.mark.parametrize("kind", ["datamodel", "cqs"])
@pytest.mark.parametrize(
    "missing", ["draft_attempt_id", "preparation", "terminal_stage"]
)
def test_typed_draft_requires_its_exact_frozen_recipe(kind: str, missing: str) -> None:
    thread, items = _audit()
    draft = next(item for item in items if item["item_id"] == "draft-2")
    draft["body"]["content"]["kind"] = kind
    attempt = next(item for item in items if item["item_id"] == "attempt-2")
    if missing == "draft_attempt_id":
        del draft["body"]["attempt_id"]
    elif missing == "preparation":
        del attempt["preparation"]
    else:
        attempt["preparation"]["model_stages"] = ["different-plan", "different-model"]
    with pytest.raises(IntegrityViolation) as rejection:
        carry_forward(thread, items)
    assert rejection.value.code == "integrity_violation"


def test_new_thread_reuses_same_effective_context_without_promoting_note():
    source, items = _audit()
    previous = carry_forward(source, items)
    target = source.model_copy(
        update={"thread_id": "new", "current_attempt_id": None, "current_draft": None}
    )
    inherited = [
        {
            "item_id": "new:initial",
            "type": "user_message",
            "sequence": 1,
            "body": {"text": "Model petitions"},
        },
        {
            "item_id": "new:carry",
            "type": "carry_forward",
            "sequence": 2,
            "body": {"context": previous},
        },
    ]
    current = carry_forward(target, inherited)
    for key in (
        "original_intent",
        "active_corrections",
        "current_draft",
        "source_refs",
        "unresolved",
        "questions",
        "cq_changes",
    ):
        assert current[key] == previous[key]
    assert current["pending_notes"] == previous["pending_notes"]


def test_explicit_next_selection_adds_instruction_once():
    thread, items = _audit()
    selected = carry_forward(thread, items, selected_message_id="note")
    assert [entry["text"] for entry in selected["active_corrections"]][
        -1
    ] == "Maybe add places"
    assert selected["pending_notes"] == []
    assert carry_forward(thread, items, selected_message_id="note") == selected


def test_compaction_checkpoint_preserves_effective_context():
    thread, items = _audit()
    before = carry_forward(thread, items)
    compacted = [
        *items,
        {
            "item_id": "compact-1",
            "type": "compaction",
            "sequence": 9,
            "body": {"context": before},
        },
    ]
    assert carry_forward(thread, compacted) == before
    selected = carry_forward(thread, compacted, selected_message_id="note")
    assert selected["active_corrections"][-1]["item_id"] == "note"
    assert selected["pending_notes"] == []


def test_failed_revision_carries_frozen_prior_draft_without_claiming_review():
    thread, items = _audit()
    prior = carry_forward(thread, items)["current_draft"]
    thread = thread.model_copy(
        update={
            "current_draft": None,
            "current_attempt_id": "attempt-3",
            "work": WorkState(
                attempt_item_id="attempt-3",
                not_before=datetime(2026, 9, 29, tzinfo=UTC),
                deadline=datetime(2026, 9, 30, tzinfo=UTC),
                deferrals=0,
                token=None,
                ready=False,
            ),
        }
    )
    items.append(
        {
            "item_id": "attempt-3",
            "type": "attempt",
            "sequence": 9,
            "body": {"intent_item_ids": ["note"]},
            "preparation": {
                "prior_proposal": {
                    "artifact_ref": "source/draft-2/2",
                    "plan": prior["plan"],
                    "model": prior["model"],
                },
            },
        }
    )
    context = carry_forward(thread, items)
    assert context["current_draft"] is None
    assert context["prior_draft"]["item_id"] == "draft-2"
    assert context["prior_draft"]["review"] is None
    assert context["unresolved"] == ["Date unknown"]


def test_large_prepared_attempt_stays_out_of_effective_context():
    thread, items = _audit()
    next(item for item in items if item["item_id"] == "attempt-2")["body"][
        "ignored_large_payload"
    ] = "x" * 7_000_000
    context = carry_forward(thread, items)
    assert "prepared" not in context["frozen_attempt"]
    assert len(str(context)) < 100_000


@pytest.mark.integration
@pytest.mark.asyncio
async def test_compact_and_new_thread_are_scoped_idempotent_audit_commands(model_http):
    client, _service, database, _state = model_http
    source = await start_model_thread(client, "continuation-source")
    revision = source["revision"]
    preview = await client.get("/api/threads/continuation-source/continuation-preview")
    assert preview.status_code == 200
    assert preview.json()["original_intent"]["item_id"] == "continuation-source:initial"
    assert (
        await client.get(
            "/api/threads/continuation-source/continuation-preview",
            headers={"x-test-owner": "bob"},
        )
    ).status_code == 404
    compact = await client.post(
        "/api/threads/continuation-source/compact",
        json={
            "expected_revision": revision,
            "operation_id": "compact-1",
        },
    )
    assert compact.status_code == 200, compact.text
    repeated = await client.post(
        "/api/threads/continuation-source/compact",
        json={
            "expected_revision": revision,
            "operation_id": "compact-1",
        },
    )
    assert repeated.status_code == 200
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "continuation-source",
                "type": "compaction",
            }
        )
        == 1
    )
    copied = await client.post(
        "/api/threads/continuation-source/continue-in-new-thread",
        json={
            "expected_revision": compact.json()["revision"],
            "new_thread_id": "continuation-target",
        },
    )
    assert copied.status_code == 201, copied.text
    assert copied.json()["status"] == "needs_input"
    assert copied.json()["branch"] == "proposal"
    assert (
        await client.post(
            "/api/threads/continuation-source/continue-in-new-thread",
            json={
                "expected_revision": compact.json()["revision"],
                "new_thread_id": "continuation-target",
            },
        )
    ).status_code == 201
    assert (
        await client.post(
            "/api/threads/continuation-source/continue-in-new-thread",
            json={
                "expected_revision": compact.json()["revision"],
                "new_thread_id": "continuation-target",
            },
            headers={"x-test-owner": "bob"},
        )
    ).status_code == 404
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "continuation-target",
                "type": "carry_forward",
            }
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_continuation_recovers_atomic_reservation_after_source_changes(
    model_http,
):
    client, service, database, _state = model_http
    source = await start_model_thread(client, "crash-source")
    scope = ThreadScope(project_id="rg", owner_id="alice")
    source_record = await service.repository.get("crash-source", scope)
    reserved_context = project_carry_forward(
        source_record,
        await context_items(service.repository, source_record, scope),
    )
    await service.repository.create(
        ThreadCreate(
            **scope.model_dump(),
            thread_id="crash-target",
            task="datamodel",
            branch="proposal",
            documents=(),
            initial_message="Model petitioners in both documents.",
            initial_status="queued",
        ),
        continuation=("crash-source", source["revision"], reserved_context),
    )
    pending = (await database.threads.find_one({"_id": "crash-target"}))[
        "continuation_pending"
    ]
    assert CarryContext.model_validate_json(json.dumps(pending)) == reserved_context
    pending_view = (await client.get("/api/threads/crash-target")).json()
    assert pending_view["continuation_incomplete"] is True
    assert "continuation_pending" not in pending_view
    assert (
        await client.post(
            "/api/threads/crash-target/messages",
            json={
                "expected_revision": pending_view["revision"],
                "message_id": "too-early",
                "text": "Cannot append before carry-forward is recorded.",
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/crash-target/cancel",
            json={
                "expected_revision": pending_view["revision"],
            },
        )
    ).status_code == 409
    changed = await client.post(
        "/api/threads/crash-source/messages",
        json={
            "expected_revision": source["revision"],
            "message_id": "later-note",
            "text": "This later note must not alter the reserved continuation.",
        },
    )
    assert changed.status_code == 200
    resumed = await client.post(
        "/api/threads/crash-source/continue-in-new-thread",
        json={
            "expected_revision": source["revision"],
            "new_thread_id": "crash-target",
        },
    )
    assert resumed.status_code == 201, resumed.text
    assert resumed.json()["status"] == "needs_input"
    carried = await database.thread_items.find_one(
        {
            "thread_id": "crash-target",
            "type": "carry_forward",
        }
    )
    assert (
        CarryContext.model_validate_json(json.dumps(carried["body"]["context"]))
        == reserved_context
    )
    assert (await database.threads.find_one({"_id": "crash-target"})).get(
        "continuation_pending"
    ) is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_new_thread_first_attempt_keeps_selected_correction(model_http):
    client, service, _database, state = model_http
    source = await start_model_thread(client, "failed-source")
    request = {
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
    }
    first = await client.post(
        "/api/threads/failed-source/model",
        json={
            **request,
            "expected_revision": source["revision"],
            "intent_item_id": "failed-source:initial",
        },
    )
    assert first.status_code == 202
    await run_model_worker(service, state)
    failed = (await client.get("/api/threads/failed-source")).json()
    note = await client.post(
        "/api/threads/failed-source/messages",
        json={
            "expected_revision": failed["revision"],
            "message_id": "selected-correction",
            "text": "Include dates in the proposed model.",
        },
    )
    assert note.status_code == 200
    second = await client.post(
        "/api/threads/failed-source/model",
        json={
            **request,
            "expected_revision": note.json()["revision"],
            "intent_item_id": "selected-correction",
        },
    )
    assert second.status_code == 202, second.text
    await run_model_worker(service, state)
    failed = (await client.get("/api/threads/failed-source")).json()
    copied = await client.post(
        "/api/threads/failed-source/continue-in-new-thread",
        json={
            "expected_revision": failed["revision"],
            "new_thread_id": "failed-target",
        },
    )
    assert copied.status_code == 201, copied.text
    queued = await client.post(
        "/api/threads/failed-target/model",
        json={
            **request,
            "expected_revision": copied.json()["revision"],
            "intent_item_id": "failed-target:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    assert (
        await service.repository.prepared_for(
            await service.repository.get(
                "failed-target", ThreadScope(project_id="rg", owner_id="alice")
            )
        )
    ).inputs.instruction.correction == ("Include dates in the proposed model.")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_new_thread_first_attempt_keeps_current_draft_reference(model_http):
    client, service, database, state = model_http
    source = await start_model_thread(client, "draft-source")
    state["fixtures"].append(
        [completion_response(plan_response()), completion_response(model_response())]
    )
    queued = await client.post(
        "/api/threads/draft-source/model",
        json={
            "expected_revision": source["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "draft-source:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    ready = (await client.get("/api/threads/draft-source")).json()
    draft_id = ready["current_draft"]["item_id"]
    attempt = await database.thread_items.find_one(
        {"thread_id": "draft-source", "item_id": ready["current_attempt_id"]}
    )
    assert set(attempt["body"]["prepared"]) == {
        "kind",
        "payload",
        "input_sha256",
        "prompt_source",
        "prompt_sha256",
    }
    assert len(json.dumps(attempt["body"]).encode()) < 50_000
    before = (await client.get("/api/threads/draft-source/continuation-preview")).json()
    assert "frozen_attempt" not in before
    assert not {"project_id", "owner_id", "branch", "task"}.intersection(before)
    assert "audit_source_text" not in str(before)
    assert len(str(before)) < 100_000
    compacted = await client.post(
        "/api/threads/draft-source/compact",
        json={
            "expected_revision": ready["revision"],
            "operation_id": "draft-compact",
        },
    )
    assert compacted.status_code == 200, compacted.text
    assert (
        await client.get("/api/threads/draft-source/continuation-preview")
    ).json() == before
    copied = await client.post(
        "/api/threads/draft-source/continue-in-new-thread",
        json={
            "expected_revision": compacted.json()["revision"],
            "new_thread_id": "draft-target",
        },
    )
    assert copied.status_code == 201, copied.text
    assert "audit_source_text" not in str(copied.json())
    continued = await client.post(
        "/api/threads/draft-target/model",
        json={
            "expected_revision": copied.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "draft-target:initial",
        },
    )
    assert continued.status_code == 202, continued.text
    inputs = (
        await service.repository.prepared_for(
            await service.repository.get(
                "draft-target", ThreadScope(project_id="rg", owner_id="alice")
            )
        )
    ).inputs.model_dump(mode="json")
    assert inputs["instruction"]["prior_proposal"]["artifact_ref"].startswith(
        f"draft-source/{draft_id}/"
    )
    assert inputs["instruction"]["prior_proposal"][
        "plan"
    ] == PlanProposal.model_validate_json(plan_response()).model_dump(mode="json")
    assert inputs["instruction"]["correction"] is None
