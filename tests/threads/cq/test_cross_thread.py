"""Foreign CQ decisions remain private, exact sources of local decisions."""

from __future__ import annotations

from datamodel_workflow.core.errors import IntegrityViolation

from copy import deepcopy

import pytest

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.threads.cq import load_cq_decision_item
from datamodel_workflow.threads.cq.contracts import CQDecisionRequest
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.modelling import cq_question
from tests.support.modelling_actions import saved_model_draft, start_model_thread

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def _body(
    operation_id: str,
    revision: int,
    source: dict,
    action: str,
    question: dict,
    *,
    reason: str = "Keep an exact saved proposal.",
) -> dict:
    return {
        "operation_id": operation_id,
        "expected_revision": revision,
        "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
        "action": action,
        "results": [question],
        "reason": reason,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cross_thread_chain_returns_to_original_thread_without_cycle(
    model_http,
) -> None:
    client, service, database, _state = model_http
    first = await start_model_thread(client, "cq-a")
    second = await start_model_thread(client, "cq-b")
    original = cq_question("q1", "Who petitioned?")
    authored = await client.post(
        "/api/threads/cq-a/cq-decisions",
        json={
            "operation_id": "same-id",
            "expected_revision": first["revision"],
            "source_selections": [
                {
                    "source": {"kind": "intent", "item_id": "cq-a:initial"},
                    "source_question_ids": [],
                }
            ],
            "action": "author",
            "results": [original],
            "reason": "Record the first research question.",
        },
    )
    assert authored.status_code == 200, authored.text
    imported = await client.post(
        "/api/threads/cq-b/cq-decisions",
        json=_body(
            "same-id",
            second["revision"],
            {"kind": "thread_decision", "thread_id": "cq-a", "item_id": "same-id"},
            "keep",
            original,
        ),
    )
    assert imported.status_code == 200, imported.text
    revised = cq_question("q1", "Which people petitioned?")
    returned = await client.post(
        "/api/threads/cq-a/cq-decisions",
        json=_body(
            "return",
            authored.json()["revision"],
            {"kind": "thread_decision", "thread_id": "cq-b", "item_id": "same-id"},
            "reword",
            revised,
            reason="Make the question more precise.",
        ),
    )
    assert returned.status_code == 200, returned.text
    scope = ThreadScope(project_id="rg", owner_id="alice")
    loaded = await load_cq_decision_item(
        service,
        "cq-a",
        scope,
        "return",
        branch="proposal",
    )
    assert [
        question.model_dump(mode="json")
        for question in loaded.item.body.result.questions
    ] == [revised]
    assert [link.model_dump(mode="json") for link in loaded.item.body.links] == [
        {
            "source_selection_index": 0,
            "source_question_id": "q1",
            "result_question_id": "q1",
        }
    ]
    imported_item = await database.thread_items.find_one(
        {
            "thread_id": "cq-b",
            "item_id": "same-id",
        }
    )
    assert imported_item["body"]["sources"][0]["thread_id"] == "cq-a"
    first_item = await database.thread_items.find_one(
        {
            "thread_id": "cq-a",
            "item_id": "same-id",
        }
    )
    assert (
        imported_item["body"]["sources"][0]["source_decision_sha256"]
        == (first_item["body"]["result_sha256"])
    )
    assert loaded.item.body.sources[0].thread_id == "cq-b"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cross_thread_source_scope_and_local_alias_are_rejected(
    model_http,
) -> None:
    client, _service, database, state = model_http
    destination = await start_model_thread(client, "cq-destination")
    bob = await client.post(
        "/api/threads/intents",
        headers={"x-test-owner": "bob"},
        json={
            "thread_id": "cq-bob",
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": ["s1"],
            "intent": "Who petitioned?",
        },
    )
    assert bob.status_code == 201, bob.text
    authored = await client.post(
        "/api/threads/cq-bob/cq-decisions",
        headers={"x-test-owner": "bob"},
        json={
            "operation_id": "bob-decision",
            "expected_revision": bob.json()["revision"],
            "source_selections": [
                {
                    "source": {"kind": "intent", "item_id": "cq-bob:initial"},
                    "source_question_ids": [],
                }
            ],
            "action": "author",
            "results": [cq_question("q1", "Who petitioned?")],
            "reason": "Save the question privately.",
        },
    )
    assert authored.status_code == 200, authored.text
    foreign = await client.post(
        "/api/threads/cq-destination/cq-decisions",
        json=_body(
            "denied",
            destination["revision"],
            {
                "kind": "thread_decision",
                "thread_id": "cq-bob",
                "item_id": "bob-decision",
            },
            "keep",
            cq_question("q1", "Who petitioned?"),
        ),
    )
    assert foreign.status_code == 404
    same = await client.post(
        "/api/threads/cq-bob/cq-decisions",
        headers={
            "x-test-owner": "bob",
        },
        json=_body(
            "bad-alias",
            authored.json()["revision"],
            {
                "kind": "thread_decision",
                "thread_id": "cq-bob",
                "item_id": "bob-decision",
            },
            "keep",
            cq_question("q1", "Who petitioned?"),
        ),
    )
    assert same.status_code == 422
    assert same.json()["detail"]["code"] == "cq.source.local_decision_required"
    state["allowed_branches"].add("other")
    other = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "cq-other-branch",
            "task": "datamodel",
            "branch": "other",
            "document_ids": ["s1"],
            "intent": "Who petitioned?",
        },
    )
    assert other.status_code == 201, other.text
    wrong_branch = await client.post(
        "/api/threads/cq-destination/cq-decisions",
        json=_body(
            "wrong-branch",
            destination["revision"],
            {
                "kind": "thread_decision",
                "thread_id": "cq-other-branch",
                "item_id": "missing",
            },
            "keep",
            cq_question("q1", "Who petitioned?"),
        ),
    )
    assert wrong_branch.status_code == 409
    await database.threads.update_one(
        {"_id": "cq-other-branch"},
        {
            "$set": {
                "branch": "proposal",
                "task": "annotation",
            }
        },
    )
    wrong_task = await client.post(
        "/api/threads/cq-destination/cq-decisions",
        json=_body(
            "wrong-task",
            destination["revision"],
            {
                "kind": "thread_decision",
                "thread_id": "cq-other-branch",
                "item_id": "missing",
            },
            "keep",
            cq_question("q1", "Who petitioned?"),
        ),
    )
    assert wrong_task.status_code == 409
    await database.threads.update_one(
        {"_id": "cq-other-branch"},
        {
            "$set": {
                "project_id": "another-project",
                "task": "datamodel",
            }
        },
    )
    wrong_project = await client.post(
        "/api/threads/cq-destination/cq-decisions",
        json=_body(
            "wrong-project",
            destination["revision"],
            {
                "kind": "thread_decision",
                "thread_id": "cq-other-branch",
                "item_id": "missing",
            },
            "keep",
            cq_question("q1", "Who petitioned?"),
        ),
    )
    assert wrong_project.status_code == 404
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "cq-destination",
                "type": "cq_decision",
            }
        )
        == 0
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_foreign_draft_ancestry_rechecks_current_grant_on_new_use(
    model_http,
) -> None:
    client, service, database, state = model_http
    source_thread, draft_source = await saved_model_draft(
        client,
        service,
        state,
        "draft-owner",
    )
    revised = cq_question("q1", "Which people petitioned?")
    source_decision = await client.post(
        "/api/threads/draft-owner/cq-decisions",
        json=_body(
            "draft-decision",
            source_thread["revision"],
            draft_source,
            "reword",
            revised,
            reason="Make the saved plan question precise.",
        ),
    )
    assert source_decision.status_code == 200, source_decision.text
    destination = await start_model_thread(client, "draft-recipient")
    narrowed = await client.put(
        "/api/threads/draft-recipient/documents",
        json={
            "expected_revision": destination["revision"],
            "document_ids": ["s2"],
        },
    )
    assert narrowed.status_code == 200, narrowed.text
    foreign_source = {
        "kind": "thread_decision",
        "thread_id": "draft-owner",
        "item_id": "draft-decision",
    }
    imported = await client.post(
        "/api/threads/draft-recipient/cq-decisions",
        json=_body(
            "imported",
            narrowed.json()["revision"],
            foreign_source,
            "keep",
            revised,
        ),
    )
    assert imported.status_code == 200, imported.text
    scope = ThreadScope(project_id="rg", owner_id="alice")
    loaded = await load_cq_decision_item(
        service,
        "draft-recipient",
        scope,
        "imported",
        branch="proposal",
    )
    assert loaded.evidence_documents
    source_documents = state["sources"]
    state["excluded_sources"] = {source_documents["s1"].document}
    stale = await client.post(
        "/api/threads/draft-recipient/cq-decisions",
        json=_body(
            "now-denied",
            imported.json()["revision"],
            foreign_source,
            "keep",
            revised,
        ),
    )
    assert stale.status_code == 403
    preview = await client.post(
        "/api/threads/draft-recipient/model-preview",
        json={
            "expected_revision": imported.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s2"],
            "intent_item_id": "draft-recipient:initial",
            "cq_decision_item_id": "imported",
        },
    )
    assert preview.status_code == 403
    history = await client.get("/api/threads/draft-recipient/items")
    assert history.status_code == 200
    assert any(item["item_id"] == "imported" for item in history.json())
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "draft-recipient",
                "type": "cq_decision",
            }
        )
        == 1
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cross_thread_cycle_and_changed_snapshot_fail_on_reuse(
    model_http,
) -> None:
    client, service, database, _state = model_http
    first = await start_model_thread(client, "cycle-a")
    second = await start_model_thread(client, "cycle-b")
    question = cq_question("q1", "Who petitioned?")
    authored = await client.post(
        "/api/threads/cycle-a/cq-decisions",
        json={
            "operation_id": "a0",
            "expected_revision": first["revision"],
            "source_selections": [
                {
                    "source": {"kind": "intent", "item_id": "cycle-a:initial"},
                    "source_question_ids": [],
                }
            ],
            "action": "author",
            "results": [question],
            "reason": "Save the original question.",
        },
    )
    assert authored.status_code == 200, authored.text
    imported = await client.post(
        "/api/threads/cycle-b/cq-decisions",
        json=_body(
            "b1",
            second["revision"],
            {"kind": "thread_decision", "thread_id": "cycle-a", "item_id": "a0"},
            "keep",
            question,
        ),
    )
    assert imported.status_code == 200, imported.text
    scope = ThreadScope(project_id="rg", owner_id="alice")
    saved = await database.thread_items.find_one(
        {"thread_id": "cycle-b", "item_id": "b1"}
    )
    altered = deepcopy(saved["body"]["sources"])
    altered[0]["source_sha256"] = "0" * 64
    await database.thread_items.update_one(
        {"_id": saved["_id"]},
        {
            "$set": {
                "body.sources": altered,
            }
        },
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await load_cq_decision_item(service, "cycle-b", scope, "b1", branch="proposal")
    assert rejection.value.code == "integrity_violation"
    await database.thread_items.update_one(
        {"_id": saved["_id"]},
        {
            "$set": {
                "body.sources": saved["body"]["sources"],
            }
        },
    )
    result = saved["body"]["result"]
    cycle_source = {"kind": "thread_decision", "thread_id": "cycle-b", "item_id": "b1"}
    cycle_snapshot = {
        **cycle_source,
        "collection": result,
        "source_sha256": json_sha256(result),
        "source_decision_sha256": saved["body"]["result_sha256"],
    }
    cycle_request_body = _body(
        "a0",
        first["revision"],
        cycle_source,
        "keep",
        question,
    )
    cycle_request_body.pop("expected_revision")
    cycle_request = CQDecisionRequest.model_validate(cycle_request_body)
    original = await database.thread_items.find_one(
        {"thread_id": "cycle-a", "item_id": "a0"}
    )
    await database.thread_items.update_one(
        {"_id": original["_id"]},
        {
            "$set": {
                "body.request": cycle_request.model_dump(mode="json"),
                "body.sources": [cycle_snapshot],
            }
        },
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await load_cq_decision_item(service, "cycle-b", scope, "b1", branch="proposal")
    assert rejection.value.code == "integrity_violation"


def test_legacy_local_selector_serialization_stays_unchanged() -> None:
    request = CQDecisionRequest.model_validate(
        {
            "operation_id": "legacy",
            "source_selections": [
                {
                    "source": {"kind": "decision", "item_id": "earlier"},
                    "source_question_ids": ["q1"],
                }
            ],
            "action": "keep",
            "results": [cq_question("q1", "Who petitioned?")],
            "reason": "Keep the wording.",
        }
    )
    assert request.model_dump(mode="json")["source_selections"] == [
        {
            "source": {"kind": "decision", "item_id": "earlier"},
            "source_question_ids": ["q1"],
        }
    ]
