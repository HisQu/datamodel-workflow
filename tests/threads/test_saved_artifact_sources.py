"""Exact saved-stage source lookup under the existing thread and corpus scopes."""

from __future__ import annotations

from datamodel_workflow.threads.saved_artifacts import SavedArtifactContext

from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)

import pytest
import yaml

from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.scopes import ThreadScope
import datamodel_workflow.threads.saved_artifacts as saved_sources
from datamodel_workflow.threads.saved_artifacts import (
    SavedArtifactSelector,
    resolve_saved_artifact,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    saved_model_draft,
    saved_search_model_draft,
    start_model_thread,
)
from tests.support.modelling import (
    artifact_response,
    artifact_stage,
    cq_only_recipe,
    cq_response,
    model_response,
    plan_response,
)

from tests.support.threads import decode_fixture_item, hydrated_item_document

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


def _selector(thread_id: str, draft: dict, stage: dict) -> SavedArtifactSelector:
    return SavedArtifactSelector(
        thread_id=thread_id,
        item_id=draft["item_id"],
        stage_id=stage["stage_id"],
        sha256=json_sha256(stage["proposal"]),
    )


async def test_saved_stage_menu_and_exact_private_resolution(model_http) -> None:
    client, service, database, state = model_http
    current, source = await saved_model_draft(client, service, state, "saved-source")
    changed = await client.post(
        "/api/threads/saved-source/review",
        json={
            "expected_revision": current["revision"],
            "draft_item_id": source["item_id"],
            "draft_revision": source["revision"],
            "decision": "changes_requested",
        },
    )
    assert changed.status_code == 200, changed.text
    correction = await client.post(
        "/api/threads/saved-source/messages",
        json={
            "expected_revision": changed.json()["revision"],
            "message_id": "new-turn",
            "text": "Revise the proposed petitioner model.",
        },
    )
    assert correction.status_code == 200, correction.text
    state["fixtures"].append(
        [
            completion_response(plan_response()),
            completion_response(model_response()),
        ]
    )
    newer = await client.post(
        "/api/threads/saved-source/model",
        json={
            "expected_revision": correction.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "new-turn",
            "prior_draft_item_id": source["item_id"],
        },
    )
    assert newer.status_code == 202, newer.text
    await run_model_worker(service, state)
    head = (await client.get("/api/threads/saved-source")).json()
    assert head["current_attempt_id"] != current["current_attempt_id"]
    assert head["current_draft"]["item_id"] != source["item_id"]
    draft = await database.thread_items.find_one(
        {
            "thread_id": "saved-source",
            "item_id": source["item_id"],
        }
    )
    stage = next(
        stage
        for stage in (await hydrated_item_document(service.repository, draft))["body"][
            "content"
        ]["stages"]
        if stage["proposal_kind"] == "plan"
    )
    selector = _selector("saved-source", draft, stage)
    menu = await client.get(
        "/api/threads/saved-source/saved-artifacts",
        params={
            "kind": "plan",
            "limit": 1,
        },
    )
    assert menu.status_code == 200, menu.text
    assert selector.model_dump(mode="json") in [
        item["selector"] for item in menu.json()["items"]
    ]
    assert all(item["kind"] == "plan" for item in menu.json()["items"])
    assert menu.json()["next_after_sequence"] is not None
    denied_menu = await client.get(
        "/api/threads/saved-source/saved-artifacts", headers={"x-test-owner": "bob"}
    )
    assert denied_menu.status_code == 404

    scope = ThreadScope(project_id="rg", owner_id="alice")
    attempt = await database.thread_items.find_one(
        {
            "thread_id": "saved-source",
            "item_id": current["current_attempt_id"],
        }
    )
    prepared = await service.repository.prepared_for(
        await service.repository.get("saved-source", scope),
        attempt["item_id"],
    )
    primary = tuple(source.document for source in prepared.inputs.evidence.sources)

    async def check_sources(_repository, _scope, references):
        if any(
            reference in state.get("excluded_sources", set())
            for reference in references
        ):
            raise CorpusReadAccessDenied("source excluded")

    async def resolve(
        chosen=selector,
        *,
        owner=scope,
        branch="proposal",
        snapshot=prepared.inputs.scope.snapshot.closure_sha256,
        documents=primary,
    ):
        resolved = await resolve_saved_artifact(
            service.repository,
            owner,
            SavedArtifactContext(
                branch=branch, snapshot_sha256=snapshot, primary_sources=documents
            ),
            alias="seed",
            kind="plan",
            selector=chosen,
            check_frozen_sources=check_sources,
        )
        return resolved.selected

    selected = await resolve()
    assert selected.origin.thread_id == "saved-source"
    assert selected.origin.attempt_id == current["current_attempt_id"]
    assert selected.origin.item_id == draft["item_id"]
    assert selected.origin.created_at is not None
    assert selected.proposal.model_dump(mode="json") == stage["proposal"]
    with pytest.raises(InvalidRequest) as rejection:
        await resolve(selector.model_copy(update={"sha256": "0" * 64}))
    assert rejection.value.code == "thread.saved_artifact.hash_mismatch"
    with pytest.raises(InvalidRequest) as rejection:
        await resolve(branch="other")
    assert rejection.value.code == "thread.saved_artifact.scope_mismatch"
    with pytest.raises(InvalidRequest) as rejection:
        await resolve(snapshot="0" * 64)
    assert rejection.value.code == "thread.saved_artifact.snapshot_mismatch"
    with pytest.raises(InvalidRequest) as rejection:
        await resolve(documents=primary[:1])
    assert rejection.value.code == "thread.saved_artifact.source_mismatch"
    with pytest.raises(ResourceNotFound):
        await resolve(owner=ThreadScope(project_id="rg", owner_id="bob"))
    with pytest.raises(ResourceNotFound):
        await resolve(owner=ThreadScope(project_id="other", owner_id="alice"))
    with pytest.raises(InvalidRequest) as rejection:
        await resolve(selector.model_copy(update={"stage_id": "not-a-stage"}))
    assert rejection.value.code == "thread.saved_artifact.stage_missing"
    with pytest.raises(ResourceNotFound):
        await resolve(selector.model_copy(update={"item_id": "not-an-item"}))
    with pytest.raises(InvalidRequest) as rejection:
        await resolve(documents=tuple(reversed(primary)))
    assert rejection.value.code == "thread.saved_artifact.source_mismatch"
    state["excluded_sources"] = {primary[0]}
    with pytest.raises(CorpusReadAccessDenied):
        await resolve()


async def test_valid_plan_in_failed_terminal_draft_remains_an_exact_candidate(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "partial-source")
    state["fixtures"].append(
        [
            completion_response(plan_response()),
            completion_response("not a model proposal"),
        ]
    )
    response = await client.post(
        "/api/threads/partial-source/model",
        json={
            "expected_revision": thread["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "partial-source:initial",
        },
    )
    assert response.status_code == 202, response.text
    await run_model_worker(service, state)
    draft = await database.thread_items.find_one(
        {
            "thread_id": "partial-source",
            "type": "draft",
        }
    )
    assert (await hydrated_item_document(service.repository, draft))["body"]["content"][
        "report"
    ]["valid"] is False
    menu = await client.get(
        "/api/threads/partial-source/saved-artifacts",
        params={
            "kind": "plan",
        },
    )
    assert menu.status_code == 200, menu.text
    assert len(menu.json()["items"]) == 1
    assert menu.json()["items"][0]["selector"]["stage_id"] == "plan"
    failed = await client.get(
        "/api/threads/partial-source/saved-artifacts",
        params={
            "kind": "model",
        },
    )
    assert failed.status_code == 200
    assert failed.json()["items"] == []


async def _resolve(service, prepared, selector, kind, check):
    resolved = await resolve_saved_artifact(
        service.repository,
        ThreadScope(project_id="rg", owner_id="alice"),
        SavedArtifactContext(
            branch=prepared.inputs.scope.branch,
            snapshot_sha256=prepared.inputs.scope.snapshot.closure_sha256,
            primary_sources=tuple(
                source.document for source in prepared.inputs.evidence.sources
            ),
        ),
        alias="seed",
        kind=kind,
        selector=selector,
        check_frozen_sources=check,
    )
    return resolved.selected


async def test_cq_parser_maps_to_typed_saved_cqs_without_fabricated_time(
    model_http,
) -> None:
    client, service, database, state = model_http
    state["prompt_yaml"] = cq_only_recipe()
    thread = await start_model_thread(client, "cq-source")
    state["fixtures"].append([completion_response(cq_response())])
    queued = await client.post(
        "/api/threads/cq-source/model",
        json={
            "expected_revision": thread["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "cq-source:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    draft = await database.thread_items.find_one(
        {"thread_id": "cq-source", "type": "draft"}
    )
    await database.thread_items.update_one(
        {"_id": draft["_id"]},
        {"$unset": {"created_at": ""}},
    )
    menu = await client.get(
        "/api/threads/cq-source/saved-artifacts", params={"kind": "cqs"}
    )
    assert menu.status_code == 200, menu.text
    (candidate,) = menu.json()["items"]
    assert candidate["kind"] == "cqs"
    assert candidate["draft_revision"] == 1
    assert "created_at" not in candidate
    selector = SavedArtifactSelector.model_validate(candidate["selector"])
    attempt = await database.thread_items.find_one(
        {
            "thread_id": "cq-source",
            "item_id": draft["body"]["attempt_id"],
        }
    )
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
        attempt["item_id"],
    )
    checked = []

    async def check(_repository, _scope, references):
        checked.append(references)

    selected = await _resolve(service, prepared, selector, "cqs", check)
    assert selected.origin.created_at is None
    assert selected.proposal.questions[0].question == "Who petitioned?"
    assert checked == [
        tuple(source.document for source in prepared.inputs.evidence.sources)
    ]
    with pytest.raises(InvalidRequest) as rejection:
        await _resolve(service, prepared, selector, "plan", check)
    assert rejection.value.code == "thread.saved_artifact.kind_invalid"
    with pytest.raises(CorpusReadAccessDenied):
        await _resolve(service, prepared, selector, "cqs", None)
    assert len(checked) == 1


async def test_checkpoint_history_pages_verify_one_prefix_and_reject_broken_chain(
    model_http,
    monkeypatch,
) -> None:
    client, service, database, state = model_http
    stages = [artifact_stage(kind) for kind in ("tbox", "abox", "shacl")]
    stages[1]["inputs"] = {"tbox": "tbox"}
    stages[1]["messages"][-1]["template"] += "\nTBox: {input.tbox}"
    stages[2]["inputs"] = {"tbox": "tbox", "abox": "abox"}
    stages[2]["messages"][-1]["template"] += "\nTBox: {input.tbox}\nABox: {input.abox}"
    stages[-1]["review_after"] = True
    state["prompt_yaml"] = yaml.safe_dump(
        {
            "schema_version": 2,
            "id": "checkpoint_sources",
            "stages": stages,
        }
    )
    thread = await start_model_thread(client, "checkpoint-source")
    state["fixtures"].append(
        [
            completion_response(artifact_response(kind))
            for kind in ("tbox", "abox", "shacl")
        ]
    )
    queued = await client.post(
        "/api/threads/checkpoint-source/model",
        json={
            "expected_revision": thread["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1", "s2"],
            "intent_item_id": "checkpoint-source:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    original_restore = saved_sources.restore_checkpoint_prefix
    restores = []

    def restore(*args, **kwargs):
        restores.append(len(kwargs["leaves"]))
        return original_restore(*args, **kwargs)

    monkeypatch.setattr(saved_sources, "restore_checkpoint_prefix", restore)
    menu = await client.get("/api/threads/checkpoint-source/saved-artifacts")
    assert menu.status_code == 200, menu.text
    candidates = menu.json()["items"]
    assert [item["kind"] for item in candidates] == ["tbox", "abox", "shacl"]
    assert restores == [3]
    assert all(item["source_type"] == "stage_checkpoint" for item in candidates)
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "checkpoint-source",
                "type": "draft",
            }
        )
        == 0
    )
    first = await client.get(
        "/api/threads/checkpoint-source/saved-artifacts",
        params={
            "kind": "shacl",
            "limit": 1,
        },
    )
    assert first.status_code == 200, first.text
    assert first.json()["items"] == []
    after = first.json()["next_after_sequence"]
    second = await client.get(
        "/api/threads/checkpoint-source/saved-artifacts",
        params={
            "after_sequence": after,
            "limit": 1,
        },
    )
    assert second.json()["items"][0]["kind"] == "abox"
    last = await client.get(
        "/api/threads/checkpoint-source/saved-artifacts",
        params={
            "after_sequence": second.json()["next_after_sequence"],
            "limit": 1,
        },
    )
    assert last.json()["items"][0]["kind"] == "shacl"
    assert last.json()["next_after_sequence"] is None
    candidate = candidates[-1]
    selector = SavedArtifactSelector.model_validate(candidate["selector"])
    checkpoint = await database.thread_items.find_one(
        {
            "thread_id": "checkpoint-source",
            "item_id": selector.item_id,
        }
    )
    attempt = await database.thread_items.find_one(
        {
            "thread_id": "checkpoint-source",
            "item_id": checkpoint["body"]["run_id"],
        }
    )
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
        attempt["item_id"],
    )

    async def check(_repository, _scope, _references):
        pass

    selected = await _resolve(service, prepared, selector, "shacl", check)
    assert selected.origin.attempt_id == checkpoint["body"]["run_id"]
    assert selected.origin.created_at == candidate["created_at"]
    assert selected.origin.draft_revision is None
    broken = (await hydrated_item_document(service.repository, checkpoint))["body"]
    broken["previous_checkpoint_sha256"] = "0" * 64
    broken["checkpoint_sha256"] = json_sha256(
        {key: value for key, value in broken.items() if key != "checkpoint_sha256"}
    )
    await database.thread_items.update_one(
        {"_id": checkpoint["_id"]},
        {
            "$set": {
                "body": (
                    await service.repository.storage.freeze(
                        await decode_fixture_item({**checkpoint, "body": broken}),
                    )
                )["body"]
            }
        },
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await _resolve(service, prepared, selector, "shacl", check)
    assert rejection.value.code == "integrity_violation"


async def test_search_backed_history_stays_readable_but_new_use_rechecks_all_evidence(
    model_http,
) -> None:
    client, service, database, state = model_http
    current, source, discovered = await saved_search_model_draft(
        client,
        service,
        database,
        state,
        "search-source",
    )
    draft = await database.thread_items.find_one(
        {
            "thread_id": "search-source",
            "item_id": source["item_id"],
        }
    )
    stage = next(
        stage
        for stage in (await hydrated_item_document(service.repository, draft))["body"][
            "content"
        ]["stages"]
        if stage["proposal_kind"] == "plan"
    )
    selector = _selector("search-source", draft, stage)
    attempt = await database.thread_items.find_one(
        {
            "thread_id": "search-source",
            "item_id": current["current_attempt_id"],
        }
    )
    prepared = await service.repository.prepared_for(
        await service.repository.get(
            attempt["thread_id"], ThreadScope(project_id="rg", owner_id="alice")
        ),
        attempt["item_id"],
    )
    state["excluded_sources"] = {discovered.document}
    menu = await client.get(
        "/api/threads/search-source/saved-artifacts", params={"kind": "plan"}
    )
    assert menu.status_code == 200, menu.text
    assert selector.model_dump(mode="json") in [
        item["selector"] for item in menu.json()["items"]
    ]
    checked = []

    async def check(_repository, _scope, references):
        checked.append(references)
        if discovered.document in state["excluded_sources"]:
            raise CorpusReadAccessDenied("discovered source excluded")

    with pytest.raises(CorpusReadAccessDenied):
        await _resolve(service, prepared, selector, "plan", check)
    assert discovered.document in checked[-1]
    state["excluded_sources"] = set()
    selected = await _resolve(service, prepared, selector, "plan", check)
    assert discovered.document in selected.evidence_documents
    state["excluded_sources"] = {discovered.document}
    with pytest.raises(CorpusReadAccessDenied):
        await _resolve(service, prepared, selector, "plan", check)
    assert selected.proposal.model_dump(mode="json") == stage["proposal"]
