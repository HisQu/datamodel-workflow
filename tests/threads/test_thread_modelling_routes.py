"""Two-source modelling through HTTP, one queue, and the shared proposal engine."""

from __future__ import annotations

import json

import pytest
import yaml

from datamodel_workflow.threads.repository import DraftCompletion
from datamodel_workflow.threads.queue import QueueSchedule

from MongoDBAPI import database_connector
from datamodel_workflow.application_settings import load_application_settings
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    AnnotationEntity,
    AnnotationInput,
    CompletionSelection,
    SourceSection,
)
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.engine import prepare_annotation
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    PromptSource,
)
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.runtime import modelling as modelling_runtime
from datamodel_workflow.generation.prompts import PersonalPromptChoice
from datamodel_workflow.connections.models import ConnectionUnavailable
from datamodel_workflow.threads.worker import ThreadWorker
from datamodel_workflow.threads.queue import ThreadQueue
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.models import AcceptCommand, Draft, ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import (
    document_reference,
    segment_reference,
)
from tests.support.modelling import (
    model_response,
    modelling_inputs,
    plan_response,
    source_document,
    typed_modelling_recipe,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    saved_search_model_draft,
    start_model_thread,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
SELECTION = {"provider": "test", "model": "test"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_selected_accepted_annotation_is_public_but_run_rechecks_slot_and_grant(
    model_http,
    monkeypatch,
    tmp_path,
) -> None:
    client, service, database, state = model_http
    corpus = CorpusRepository(database)
    await corpus.ensure_indexes()
    saved = await corpus.save(
        CorpusScope("rg", "rg"),
        "s1",
        sections=("Alice petitioned.",),
        expected_revision=None,
        operation_id="source-s1",
        author_id="alice",
        reason="Research source",
    )
    document = saved.document
    state["sources"] = {
        "s1": SourceDocument(
            source_id="s1",
            document=document,
            text="Alice petitioned.",
            segments=(
                segment_reference(
                    document=document,
                    segment_id="all",
                    text="Alice petitioned.",
                    start=0,
                    end=17,
                ),
            ),
        )
    }
    snapshot = modelling_inputs().scope.snapshot
    policy_file = tmp_path / "current-project.yml"

    def permit(*owners: str) -> None:
        policy_file.write_text(
            yaml.safe_dump(
                {
                    "project": {"corpus_policy": {"read_user_ids": list(owners)}},
                }
            ),
            encoding="utf-8",
        )

    permit("alice", "bob")
    monkeypatch.setenv("DMW_PROJECT_CONFIG", str(policy_file))

    async def get_db(_name: str):
        return database

    monkeypatch.setattr(database_connector, "get_db", get_db)
    settings = load_application_settings(
        environ={"DMW_PROJECT_CONFIG": str(policy_file)}
    )

    async def select_annotations(sources, branch: str, owner: ThreadScope):
        return await modelling_runtime._selected_source_annotations(
            sources,
            branch=branch,
            snapshot_sha256=snapshot.closure_sha256,
            scope=owner,
            settings=settings,
        )

    state["select_annotations"] = select_annotations
    recipe = yaml.safe_load(typed_modelling_recipe())
    recipe["stages"][0]["inputs"] = {"annotations": "prepared.annotations"}
    recipe["stages"][0]["messages"][-1]["template"] += "\n{input.annotations}"
    state["prompt_yaml"] = yaml.safe_dump(recipe)

    async def publish(revision: int) -> None:
        producer_id = f"private-annotation-{revision}"
        owner = ThreadScope(project_id="rg", owner_id="alice")
        await service.repository.create(
            ThreadCreate(
                thread_id=producer_id,
                project_id="rg",
                owner_id="alice",
                task="annotation",
                branch="proposal",
                documents=(document,),
                initial_message=f"PRIVATE_PRODUCER_INTENT_{revision}",
            )
        )
        current = await service.repository.get(producer_id, owner)
        queue = ThreadQueue(service.repository)
        prepared = prepare_annotation(
            AnnotationInput(
                document=document,
                document_text="Alice petitioned.",
                intent="Find people",
                header=SourceSection(text="Alice petitioned.", start=0, end=17),
                subentries=(),
                snapshot=DatamodelSnapshotRef(
                    commit_sha=snapshot.commit_sha,
                    closure_sha256=snapshot.closure_sha256,
                ),
                selection=CompletionSelection(provider="test", model="test"),
                guidelines="#### Label: Person",
                feedback_limit=0,
                configuration_sha256="d" * 64,
                max_output_tokens=2048,
            ),
            prompt_yaml=bundled_annotation_prompt(),
            source=PromptSource(
                repository="HisQu/test",
                commit_sha="c" * 40,
                path="annotation.yaml",
                scope="default",
            ),
        )
        await queue.enqueue(
            producer_id,
            owner,
            make_attempt(prepared, (f"{producer_id}:initial",)).model_copy(
                update={"attempt_id": f"{producer_id}:attempt"},
            ),
            prepared,
            current.revision,
            schedule=QueueSchedule(policy=WorkerPolicy()),
        )
        current = await queue.claim()
        assert current is not None and current.thread_id == producer_id
        draft = AnnotationDraft(
            header=(
                AnnotationEntity(
                    type="Person",
                    value="Alice",
                    start=0,
                    end=5,
                ),
            ),
            subentries=(),
        )
        await service.repository.add_draft(
            producer_id,
            owner,
            Draft(
                attempt_id=f"{producer_id}:attempt",
                revision=1,
                content={
                    "draft": draft.model_dump(mode="json"),
                    "report": StageReport(valid=True).model_dump(mode="json"),
                    "section_spans": [[0, len("Alice petitioned.")]],
                },
            ),
            current.revision,
            item_id=f"{producer_id}:draft",
            completion=DraftCompletion(
                token=current.require_claim_token(), status="needs_review"
            ),
        )
        await service.accept(
            AcceptCommand(
                project_id="rg",
                owner_id="alice",
                thread_id=producer_id,
                operation_id=f"accept-annotation-{revision}",
                draft_item_id=f"{producer_id}:draft",
                draft_revision=1,
                expected_accepted_revision=revision - 1,
                document=document,
            )
        )

    await publish(1)
    created = await client.post(
        "/api/threads/intents",
        headers={"x-test-owner": "bob"},
        json={
            "thread_id": "bob-model",
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": ["s1"],
            "intent": "Model the person in this source.",
        },
    )
    assert created.status_code == 201, created.text
    assert (
        await client.get(
            "/api/threads/private-annotation-1", headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    body = {
        "expected_revision": created.json()["revision"],
        "selection": SELECTION,
        "document_ids": ["s1"],
        "intent_item_id": "bob-model:initial",
    }
    route = "/api/threads/bob-model"
    preview = await client.post(
        f"{route}/model-preview", headers={"x-test-owner": "bob"}, json=body
    )
    assert preview.status_code == 200, preview.text
    first = preview.json()
    assert [item["accepted_revision"] for item in first["selected_annotations"]] == [1]
    assert "private-annotation-1" not in preview.text
    assert "PRIVATE_PRODUCER_INTENT" not in preview.text

    await publish(2)
    stale = await client.post(
        f"{route}/model",
        headers={"x-test-owner": "bob"},
        json={
            **body,
            "expected_prepared_sha256": first["prepared_input_sha256"],
        },
    )
    assert stale.status_code == 409, stale.text
    assert (
        await database.thread_items.count_documents(
            {
                "thread_id": "bob-model",
                "type": "attempt",
            }
        )
        == 0
    )
    fresh = await client.post(
        f"{route}/model-preview", headers={"x-test-owner": "bob"}, json=body
    )
    assert fresh.status_code == 200, fresh.text
    assert [
        item["accepted_revision"] for item in fresh.json()["selected_annotations"]
    ] == [2]
    assert fresh.json()["prepared_input_sha256"] != first["prepared_input_sha256"]

    permit("alice")
    denied = await client.post(
        f"{route}/model",
        headers={"x-test-owner": "bob"},
        json={
            **body,
            "expected_prepared_sha256": fresh.json()["prepared_input_sha256"],
        },
    )
    assert denied.status_code == 403, denied.text
    permit("alice", "bob")
    queued = await client.post(
        f"{route}/model",
        headers={"x-test-owner": "bob"},
        json={
            **body,
            "expected_prepared_sha256": fresh.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": "bob-model"})
            )
        )
    ).model_dump(mode="json")
    assert [
        item["accepted_revision"]
        for item in frozen["inputs"]["reuse"]["selected_annotations"]
    ] == [2]
    state["fixtures"].append([completion_response("invalid plan")])
    await run_model_worker(service, state)
    failed = (await client.get(route, headers={"x-test-owner": "bob"})).json()
    assert failed["status"] == "needs_input"
    await publish(3)
    retried = await client.post(
        f"{route}/retry",
        headers={"x-test-owner": "bob"},
        json={
            "expected_revision": failed["revision"],
        },
    )
    assert retried.status_code == 202, retried.text
    assert (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": "bob-model"})
            )
        )
    ).model_dump(mode="json") == frozen


@pytest.mark.integration
@pytest.mark.asyncio
async def test_search_draft_revision_freezes_prior_evidence_and_rechecks_after_preview(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread_id = "search-prior"
    current, source, discovered = await saved_search_model_draft(
        client,
        service,
        database,
        state,
        thread_id,
    )
    correction = await client.post(
        f"/api/threads/{thread_id}/messages",
        json={
            "expected_revision": current["revision"],
            "message_id": "revise-search",
            "text": "Review the proposed petitioner relation.",
        },
    )
    assert correction.status_code == 200, correction.text
    body = {
        "expected_revision": correction.json()["revision"],
        "selection": SELECTION,
        "document_ids": ["s1", "s2"],
        "intent_item_id": "revise-search",
        "prior_draft_item_id": source["item_id"],
    }
    preparations = len(state["preparations"])
    state["excluded_sources"] = {discovered.document}
    denied = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert denied.status_code == 403
    assert len(state["preparations"]) == preparations
    state["excluded_sources"] = set()
    preview = await client.post(f"/api/threads/{thread_id}/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    state["excluded_sources"] = {discovered.document}
    refused = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert refused.status_code == 403
    state["excluded_sources"] = set()
    queued = await client.post(
        f"/api/threads/{thread_id}/model",
        json={
            **body,
            "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await database.threads.find_one({"_id": thread_id})
            )
        )
    ).model_dump(mode="json")
    assert (
        discovered.document.model_dump(mode="json")
        in frozen["inputs"]["instruction"]["prior_proposal"]["evidence_documents"]
    )
    assert len(state["calls"]) == 1


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rg_short_id_resolves_for_empty_thread_link_and_intent_replay(
    model_http,
) -> None:
    client, service, _database, state = model_http
    state["sources"]["10100082"] = source_document("10100082", "Regest 82")
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "rg-alias",
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": [],
            "intent": "Discuss this source",
        },
    )
    assert created.status_code == 201, created.text
    linked = await client.put(
        "/api/threads/rg-alias/documents",
        json={
            "expected_revision": created.json()["revision"],
            "document_ids": ["1/82"],
        },
    )
    assert linked.status_code == 200, linked.text
    assert [item["document_id"] for item in linked.json()["documents"]] == ["10100082"]
    duplicate = await client.put(
        "/api/threads/rg-alias/documents",
        json={
            "expected_revision": linked.json()["revision"],
            "document_ids": ["1/82", "10100082"],
        },
    )
    assert duplicate.status_code == 422
    assert duplicate.json()["detail"]["code"] == "thread.sources.id_duplicate"

    intent = {
        "thread_id": "rg-intent",
        "task": "annotation",
        "branch": "proposal",
        "document_ids": ["1/82"],
        "intent": "Find people",
    }
    saved = await client.post("/api/threads/intents", json=intent)
    assert saved.status_code == 201, saved.text
    assert saved.json()["documents"][0]["document_id"] == "10100082"
    replay = await client.post(
        "/api/threads/intents",
        json={
            **intent,
            "document_ids": ["10100082"],
        },
    )
    assert replay.status_code == 201, replay.text
    assert replay.json()["_id"] == saved.json()["_id"]

    await service.repository.create(
        ThreadCreate(
            project_id="rg",
            owner_id="alice",
            thread_id="legacy-alias",
            task="datamodel",
            branch="proposal",
            initial_message="Earlier source",
            initial_status="needs_input",
            documents=(
                document_reference(
                    project_id="rg",
                    corpus_id="rg",
                    document_id="1/82",
                    revision="v1",
                    text="Earlier text",
                ),
            ),
        )
    )
    kept = await client.put(
        "/api/threads/legacy-alias/documents",
        json={
            "expected_revision": 1,
            "document_ids": ["1/82"],
        },
    )
    assert kept.status_code == 200, kept.text
    assert kept.json()["documents"][0]["document_id"] == "1/82"
    refreshed = await client.put(
        "/api/threads/legacy-alias/documents",
        json={
            "expected_revision": kept.json()["revision"],
            "document_ids": ["1/82"],
            "refresh_document_ids": ["1/82"],
        },
    )
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["documents"][0]["document_id"] == "10100082"


def _model_run_body(
    revision: int, *, message_id: str, prior: str | None = None
) -> dict[str, object]:
    return {
        "expected_revision": revision,
        "selection": SELECTION,
        "document_ids": ["s1", "s2"],
        "intent_item_id": message_id,
        "prior_draft_item_id": prior,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_revoked_connection_can_start_new_model_attempt_without_new_message(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "revoked-model")
    first = await client.post(
        "/api/threads/revoked-model/model",
        json={
            **_model_run_body(thread["revision"], message_id="revoked-model:initial"),
            "selection": {
                "provider": "openai",
                "model": "same-model",
                "connection_id": "revoked-key",
            },
        },
    )
    assert first.status_code == 202, first.text
    old_attempt = first.json()["current_attempt_id"]
    claimed = await service.queue.claim()
    assert claimed is not None

    async def unavailable(_payload, _owner):
        raise ConnectionUnavailable(
            "connection_unavailable", code="connection.unavailable"
        )

    await ThreadWorker(service.queue, unavailable, policy=service.policy)._execute(
        claimed
    )
    failed = (await client.get("/api/threads/revoked-model")).json()
    assert failed["status"] == "needs_input" and failed["current_draft"] is None
    assert failed["last_error"] == "connection_unavailable"
    second = await client.post(
        "/api/threads/revoked-model/model",
        json={
            **_model_run_body(failed["revision"], message_id="revoked-model:initial"),
            "selection": {
                "provider": "test",
                "model": "test",
                "connection_id": "installation",
            },
        },
    )
    assert second.status_code == 202, second.text
    assert second.json()["current_attempt_id"] != old_attempt
    attempts = await database.thread_items.find(
        {
            "thread_id": "revoked-model",
            "type": "attempt",
        }
    ).to_list(None)
    assert len(attempts) == 2
    assert {item["body"]["connection_id"] for item in attempts} == {
        "revoked-key",
        "installation",
    }
    assert state["calls"] == []


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_route_freezes_selected_personal_recipe(model_http) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "personal-recipe")
    choice = {
        "owner_id": "colleague",
        "set_id": "rg_modelling_v1",
        "commit_sha": "e" * 40,
    }
    response = await client.post(
        "/api/threads/personal-recipe/model",
        json={
            **_model_run_body(thread["revision"], message_id="personal-recipe:initial"),
            "personal_prompt": choice,
        },
    )
    assert response.status_code == 202, response.text
    assert state["choices"] == [PersonalPromptChoice.model_validate(choice)]
    stored = await database.threads.find_one({"_id": "personal-recipe"})
    prepared = (
        await service.repository.prepared_for(
            await service.repository.get(
                stored["_id"],
                ThreadScope(
                    project_id=stored["project_id"], owner_id=stored["owner_id"]
                ),
            )
        )
    ).model_dump(mode="json")
    assert prepared["prompt_source"]["scope"] == "personal"
    assert (
        prepared["prompt_source"]["path"]
        == "prompts/personal/colleague/rg_modelling_v1.yaml"
    )
    assert prepared["prompt_source"]["commit_sha"] == "e" * 40
    assert "Help a researcher develop a model" in prepared["prompt_yaml"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_two_source_correction_keeps_first_draft_and_review_receipt(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "historian")
    assert thread["status"] == "needs_input"
    assert state["calls"] == []
    rejection = await client.post(
        "/api/threads/historian/model",
        json={
            **_model_run_body(thread["revision"], message_id="historian:initial"),
            "document_ids": ["s1", "missing"],
        },
    )
    assert rejection.status_code == 422, rejection.text
    assert rejection.json()["detail"]["code"] == "thread.modelling.document_not_linked"
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append(
        [completion_response(plan_response()), completion_response(model_response())]
    )
    queued = await client.post(
        "/api/threads/historian/model",
        json=_model_run_body(thread["revision"], message_id="historian:initial"),
    )
    assert queued.status_code == 202, queued.text
    assert queued.json()["status"] == "queued"
    await run_model_worker(service, state)
    first = (await client.get("/api/threads/historian")).json()
    assert first["status"] == "needs_review"
    first_id = first["current_draft"]["item_id"]
    items = (await client.get("/api/threads/historian/items")).json()
    draft = next(item for item in items if item["item_id"] == first_id)
    content = draft["body"]["content"]
    assert content["kind"] == "datamodel" and content["report"]["valid"]
    assert [
        source["source_id"] for source in content["stages"][1]["proposal"]["evidence"]
    ] == ["s1"]
    assert (
        content["assistant_messages"][0]["text"]
        == json.loads(plan_response())["summary"]
    )
    assert content["stages"][-1]["candidate"]["tbox_patch"]["additions_nt"]
    search = await client.get("/api/threads", params={"q": "petitioner relation"})
    assert search.status_code == 200 and [row["_id"] for row in search.json()] == [
        "historian"
    ]
    assert (
        await client.get(
            "/api/threads",
            params={
                "q": "petitioner relation",
            },
            headers={"x-test-owner": "bob"},
        )
    ).json() == []
    assert (
        await client.get(
            "/api/threads",
            params={
                "q": "SHACL requirements are review proposals",
            },
        )
    ).json() == []
    assert await database.accepted_results.count_documents({}) == 0
    assert (
        await client.post(
            "/api/threads/historian/accept",
            json={
                "operation_id": "annotation-accept",
                "draft_item_id": first_id,
                "draft_revision": 1,
                "expected_accepted_revision": 0,
            },
        )
    ).status_code == 409

    reviewed = await client.post(
        "/api/threads/historian/review",
        json={
            "expected_revision": first["revision"],
            "draft_item_id": first_id,
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    assert reviewed.json()["status"] == "accepted"
    assert await database.accepted_results.count_documents({}) == 0
    continued = await client.post(
        "/api/threads/historian/continue",
        json={
            "expected_revision": reviewed.json()["revision"],
        },
    )
    assert continued.status_code == 200, continued.text
    assert continued.json()["status"] == "needs_input"
    assert (
        await client.post(
            "/api/threads/historian/review",
            json={
                "expected_revision": continued.json()["revision"],
                "draft_item_id": first_id,
                "draft_revision": 1,
                "decision": "reviewed",
            },
        )
    ).status_code == 409
    note = await client.post(
        "/api/threads/historian/messages",
        json={
            "expected_revision": continued.json()["revision"],
            "message_id": "correction-1",
            "text": "Also ask when the petition happened and specify people.",
        },
    )
    assert note.status_code == 200, note.text
    assert len(state["calls"]) == 1  # saving prose alone never invokes a provider
    changed_plan = json.loads(plan_response())
    changed_plan["questions"][0]["question"] = "Which people petitioned?"
    changed_plan["questions"][0]["rationale"] = "The correction specifies people."
    changed_plan["questions"].append(
        {
            "id": "q2",
            "question": "When was the petition?",
            "rationale": "The correction asks for timing.",
        }
    )
    changed_model = json.loads(model_response())
    changed_model["queries"].append(
        {
            "question_id": "q2",
            "query": "ASK { ?p a <https://example.org/own#Petition> }",
        }
    )
    fixtures.append(
        [
            completion_response(json.dumps(changed_plan)),
            completion_response(json.dumps(changed_model)),
        ]
    )
    second = await client.post(
        "/api/threads/historian/model",
        json=_model_run_body(
            note.json()["revision"],
            message_id="correction-1",
            prior=first_id,
        ),
    )
    assert second.status_code == 202, second.text
    await run_model_worker(service, state)
    latest = (await client.get("/api/threads/historian")).json()
    assert latest["status"] == "needs_review"
    assert latest["current_draft"]["item_id"] != first_id
    new_items = (await client.get("/api/threads/historian/items")).json()
    current = next(
        item
        for item in new_items
        if item["item_id"] == latest["current_draft"]["item_id"]
    )
    assert {change["kind"] for change in current["body"]["content"]["cq_changes"]} == {
        "added",
        "revised",
    }
    assert (
        next(item for item in new_items if item["item_id"] == first_id)["body"][
            "content"
        ]
        == content
    )
    receipts = [item for item in new_items if item["type"] == "model_review"]
    assert len(receipts) == 1 and receipts[0]["body"]["draft_item_id"] == first_id
    assert await database.accepted_results.count_documents({}) == 0
    wrong_review = await client.post(
        "/api/threads/historian/review",
        json={
            "expected_revision": latest["revision"],
            "draft_item_id": first_id,
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert wrong_review.status_code == 409
    correction = await client.post(
        "/api/threads/historian/messages",
        json={
            "expected_revision": latest["revision"],
            "message_id": "correction-2",
            "text": "Clarify the second draft.",
        },
    )
    assert correction.status_code == 200
    assert (
        await client.post(
            "/api/threads/historian/model",
            json=_model_run_body(
                correction.json()["revision"],
                message_id="correction-2",
                prior=first_id,
            ),
        )
    ).status_code == 409


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_scope_source_guards_and_frozen_retry(model_http) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "guarded")
    body = _model_run_body(thread["revision"], message_id="guarded:initial")
    assert (
        await client.post(
            "/api/threads/guarded/model", json=body, headers={"x-test-owner": "bob"}
        )
    ).status_code == 404
    assert (
        await client.post(
            "/api/threads/guarded/model",
            json={
                **body,
                "expected_revision": 99,
            },
        )
    ).status_code == 409
    rejection = await client.post(
        "/api/threads/guarded/model",
        json={
            **body,
            "intent_item_id": "another:initial",
        },
    )
    assert rejection.status_code == 422, rejection.text
    assert rejection.json()["detail"]["code"] == "thread.intent.message_invalid"
    rejection = await client.post(
        "/api/threads/guarded/model",
        json={
            **body,
            "prior_draft_item_id": "another-draft",
        },
    )
    assert rejection.status_code == 422, rejection.text
    assert (
        rejection.json()["detail"]["code"] == "thread.modelling.prior_draft_forbidden"
    )
    rejection = await client.post(
        "/api/threads/guarded/model",
        json={
            **body,
            "document_ids": ["s1", "unlinked"],
        },
    )
    assert rejection.status_code == 422, rejection.text
    assert rejection.json()["detail"]["code"] == "thread.modelling.document_not_linked"
    sources = state["sources"]
    assert isinstance(sources, dict)
    sources["s1"] = source_document("s1", "Alice changed the source.")
    assert (
        await client.post("/api/threads/guarded/model", json=body)
    ).status_code == 409
    sources["s1"] = source_document("s1", "Alice petitioned.")
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([completion_response("invalid plan")])
    queued = await client.post("/api/threads/guarded/model", json=body)
    assert queued.status_code == 202, queued.text
    saved = await database.threads.find_one({"_id": "guarded"})
    frozen = (
        await service.repository.prepared_for(
            await service.repository.get(
                saved["_id"],
                ThreadScope(project_id=saved["project_id"], owner_id=saved["owner_id"]),
            )
        )
    ).model_dump(mode="json")
    assert (
        await client.post(
            "/api/threads/guarded/messages",
            json={
                "expected_revision": queued.json()["revision"],
                "message_id": "queued-note",
                "text": "A note cannot alter a queued attempt.",
            },
        )
    ).status_code == 409
    await run_model_worker(service, state)
    failed_draft = (await client.get("/api/threads/guarded")).json()
    assert failed_draft["status"] == "needs_input"
    review = await client.post(
        "/api/threads/guarded/review",
        json={
            "expected_revision": failed_draft["revision"],
            "draft_item_id": failed_draft["current_draft"]["item_id"],
            "draft_revision": 1,
            "decision": "reviewed",
        },
    )
    assert review.status_code == 409
    sources["s1"] = source_document("s1", "Further changed source.")
    state["allowed_branches"] = set()
    assert (
        await client.post(
            "/api/threads/guarded/retry",
            json={
                "expected_revision": failed_draft["revision"],
            },
        )
    ).status_code == 403
    state["allowed_branches"] = {"proposal"}
    retry = await client.post(
        "/api/threads/guarded/retry",
        json={
            "expected_revision": failed_draft["revision"],
        },
    )
    assert retry.status_code == 202, retry.text
    repeated = await database.threads.find_one({"_id": "guarded"})
    assert (
        await service.repository.prepared_for(
            await service.repository.get(
                repeated["_id"],
                ThreadScope(
                    project_id=repeated["project_id"], owner_id=repeated["owner_id"]
                ),
            )
        )
    ).model_dump(mode="json") == frozen
    assert state["preparations"] == [
        (("s1", "s2"), "Model petitioners in both documents.", "proposal", "alice"),
        (("s1", "s2"), "Model petitioners in both documents.", "proposal", "alice"),
    ]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_failed_attempt_without_draft_can_take_explicit_correction(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "interrupted")
    assert (
        await client.post(
            "/api/threads/intents",
            json={
                "thread_id": "forbidden",
                "task": "datamodel",
                "branch": "private",
                "document_ids": ["s1"],
                "intent": "Question",
            },
        )
    ).status_code == 403
    first = await client.post(
        "/api/threads/interrupted/model",
        json=_model_run_body(
            thread["revision"],
            message_id="interrupted:initial",
        ),
    )
    assert first.status_code == 202
    # No fixture makes the injected mock executor fail before producing a draft.
    await run_model_worker(service, state)
    failed = (await client.get("/api/threads/interrupted")).json()
    assert failed["status"] == "failed" and failed["current_draft"] is None
    rejection = await client.post(
        "/api/threads/interrupted/model",
        json=_model_run_body(
            failed["revision"],
            message_id="interrupted:initial",
        ),
    )
    assert rejection.status_code == 422, rejection.text
    assert (
        rejection.json()["detail"]["code"]
        == "thread.modelling.failed_instruction_required"
    )
    note = await client.post(
        "/api/threads/interrupted/messages",
        json={
            "expected_revision": failed["revision"],
            "message_id": "new-instruction",
            "text": "Use the same evidence and add dates.",
        },
    )
    assert note.status_code == 200
    second = await client.post(
        "/api/threads/interrupted/model",
        json=_model_run_body(
            note.json()["revision"],
            message_id="new-instruction",
        ),
    )
    assert second.status_code == 202, second.text
    stored = await database.threads.find_one({"_id": "interrupted"})
    inputs = (
        await service.repository.prepared_for(
            await service.repository.get(
                stored["_id"],
                ThreadScope(
                    project_id=stored["project_id"], owner_id=stored["owner_id"]
                ),
            )
        )
    ).model_dump(mode="json")["inputs"]
    assert inputs["instruction"]["intent"] == "Model petitioners in both documents."
    assert inputs["instruction"]["correction"] == "Use the same evidence and add dates."
    assert inputs["instruction"]["prior_proposal"] is None


@pytest.mark.integration
@pytest.mark.asyncio
async def test_invalid_plan_draft_can_take_new_correction_without_replaying_it(
    model_http,
) -> None:
    client, service, database, state = model_http
    thread = await start_model_thread(client, "invalid-plan")
    fixtures = state["fixtures"]
    assert isinstance(fixtures, list)
    fixtures.append([completion_response("not a JSON plan")])
    first = await client.post(
        "/api/threads/invalid-plan/model",
        json=_model_run_body(
            thread["revision"],
            message_id="invalid-plan:initial",
        ),
    )
    assert first.status_code == 202, first.text
    await run_model_worker(service, state)
    failed = (await client.get("/api/threads/invalid-plan")).json()
    assert failed["status"] == "needs_input"
    prior_id = failed["current_draft"]["item_id"]
    prior_item = next(
        item
        for item in (await client.get("/api/threads/invalid-plan/items")).json()
        if item["item_id"] == prior_id
    )
    assert prior_item["body"]["content"]["stages"][0]["proposal"] is None
    note = await client.post(
        "/api/threads/invalid-plan/messages",
        json={
            "expected_revision": failed["revision"],
            "message_id": "clarify-plan",
            "text": "Ask which person petitioned, then propose the relation.",
        },
    )
    assert note.status_code == 200, note.text
    next_run = await client.post(
        "/api/threads/invalid-plan/model",
        json=_model_run_body(
            note.json()["revision"],
            message_id="clarify-plan",
            prior=prior_id,
        ),
    )
    assert next_run.status_code == 202, next_run.text
    stored = await database.threads.find_one({"_id": "invalid-plan"})
    inputs = (
        await service.repository.prepared_for(
            await service.repository.get(
                stored["_id"],
                ThreadScope(
                    project_id=stored["project_id"], owner_id=stored["owner_id"]
                ),
            )
        )
    ).model_dump(mode="json")["inputs"]
    assert inputs["instruction"]["intent"] == "Model petitioners in both documents."
    assert (
        inputs["instruction"]["correction"]
        == "Ask which person petitioned, then propose the relation."
    )
    assert inputs["instruction"]["prior_proposal"]["artifact_ref"].startswith(
        f"invalid-plan/{prior_id}/"
    )
    assert inputs["instruction"]["prior_proposal"]["plan"] is None
    assert (
        len(state["calls"]) == 1
    )  # enqueue does not replay the failed provider response
