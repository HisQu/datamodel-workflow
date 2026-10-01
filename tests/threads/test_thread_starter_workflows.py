"""A saved starter runs through the ordinary pinned modelling thread path."""

from __future__ import annotations

import yaml
import pytest
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.threads.models import ThreadScope
from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.datamodel_snapshots.models import SourceRequest, git_blob_sha
from datamodel_workflow.generation.prompt_repository import (
    BranchPrompt,
    PromptWriteReceipt,
)
from datamodel_workflow.routes.prompts import create_prompt_router
from tests.support.modelling import (
    artifact_response,
    model_response,
    plan_response,
    source_document,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)
from datamodel_workflow.generation.prompts import (
    bundled_annotation_prompt,
    bundled_modelling_prompt,
)

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")

MODEL_DIRECTIVE = (
    "Preserve the petition-versus-grant distinction in every proposed assertion."
)


def _prompt_client(monkeypatch):
    saved: dict[str, str] = {}
    modelling = yaml.safe_load(bundled_modelling_prompt())
    modelling["stages"][1]["messages"][0]["template"] += "\n" + MODEL_DIRECTIVE
    modelling_text = yaml.safe_dump(modelling, sort_keys=False, allow_unicode=True)

    def pinned(source):
        return (
            bundled_annotation_prompt()
            if source.repository == "HisQu/Prompts"
            else modelling_text
        )

    def reader(_repository, _branch, path):
        content = saved.get(path)
        return BranchPrompt(
            commit_sha="e" * 40,
            content=content,
            blob_sha=git_blob_sha(content.encode("utf-8")) if content else None,
        )

    def writer(_repository, _branch, path, content, expected_blob):
        assert expected_blob is None
        saved[path] = content
        return PromptWriteReceipt("e" * 40, git_blob_sha(content.encode("utf-8")))

    monkeypatch.setattr("datamodel_workflow.routes.prompts.read_pinned_prompt", pinned)
    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = (
        lambda x_test_owner=Header(default="alice"): {"_id": x_test_owner}
    )
    app.include_router(
        create_prompt_router(
            default_source=SourceRequest(
                "HisQu/Prompts",
                "commit",
                "a" * 40,
                "prompts/default.yaml",
            ),
            modelling_source=SourceRequest(
                "HisQu/Models",
                "commit",
                "c" * 40,
                "prompts/modelling.yaml",
            ),
            write_branch="main",
            reader=reader,
            writer=writer,
            date_reader=lambda source: "2026-09-23T00:00:00Z",
        )
    )
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test"), saved


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "starter_id,expected_calls",
    [
        ("rg_ner_opa_v2", 4),
        ("rg_cq_shacl_v1", 5),
    ],
)
async def test_saved_starter_preview_run_and_frozen_retry(
    model_http,
    monkeypatch,
    starter_id,
    expected_calls,
):
    thread_client, service, db, state = model_http
    prompt_client, saved = _prompt_client(monkeypatch)
    async with prompt_client:
        catalogue = await prompt_client.get("/api/prompt-sets/starters?task=datamodel")
        assert catalogue.status_code == 200, catalogue.text
        selected = next(
            item for item in catalogue.json()["items"] if item["id"] == starter_id
        )
        assert selected["prompt_set"]["based_on"]["components"]
        content = yaml.safe_dump(
            selected["prompt_set"], sort_keys=False, allow_unicode=True
        )
        saved_response = await prompt_client.put(
            f"/api/prompt-sets/personal/{starter_id}?task=datamodel",
            json={"content": content, "expected_blob_sha": None},
        )
        assert saved_response.status_code == 200, saved_response.text
    personal = saved_response.json()["source"]
    assert saved[personal["path"]] == content
    assert personal["scope"] == "personal"

    state["personal_prompt_bytes"] = saved[personal["path"]]
    state["personal_prompt_repository"] = personal["repository"]
    if starter_id == "rg_ner_opa_v2":
        # Explicit synthetic Core labels exercise real annotation validation.
        state["annotation_labels"] = ("Person",)
    thread = await start_model_thread(thread_client, f"run-{starter_id}")
    body = {
        "expected_revision": thread["revision"],
        "selection": {"provider": "test", "model": "test"},
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"run-{starter_id}:initial",
        "personal_prompt": {
            "owner_id": "alice",
            "set_id": starter_id,
            "commit_sha": personal["commit_sha"],
        },
    }
    before = await db.thread_items.count_documents({"thread_id": f"run-{starter_id}"})
    preview = await thread_client.post(
        f"/api/threads/run-{starter_id}/model-preview", json=body
    )
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert view["prompt"]["source"] == personal
    assert view["stages"][0]["status"] == "ready"
    assert (
        await db.thread_items.count_documents({"thread_id": f"run-{starter_id}"})
        == before
    )
    assert state["calls"] == []
    assert (
        await thread_client.post(
            f"/api/threads/run-{starter_id}/model",
            json={
                **body,
                "expected_prepared_sha256": "0" * 64,
            },
        )
    ).status_code == 409
    assert (
        await db.thread_items.count_documents(
            {
                "thread_id": f"run-{starter_id}",
                "type": "attempt",
            }
        )
        == 0
    )
    queued = await thread_client.post(
        f"/api/threads/run-{starter_id}/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    queued_thread = await service.repository.get(
        f"run-{starter_id}", ThreadScope(project_id="rg", owner_id="alice")
    )
    frozen = (await service.repository.prepared_for(queued_thread)).model_dump(
        mode="json"
    )
    assert frozen["prompt_yaml"] == content
    assert frozen["prompt_source"] == personal
    if starter_id == "rg_ner_opa_v2":
        assert [stage["parser"] for stage in selected["prompt_set"]["stages"]] == [
            "annotation",
            "plan",
            "model",
        ]
        state["fixtures"].append(
            [
                completion_response(
                    'Header:\nEntities: [Person: "Alice"]\nSubentries:\n'
                ),
                completion_response(
                    'Header:\nEntities: [Person: "Bob"]\nSubentries:\n'
                ),
                completion_response(plan_response()),
                completion_response(model_response()),
            ]
        )
    else:
        assert [stage["parser"] for stage in selected["prompt_set"]["stages"]] == [
            "plan",
            "tbox",
            "abox",
            "shacl",
            "model",
        ]
        state["fixtures"].append(
            [
                completion_response(plan_response()),
                *(
                    completion_response(artifact_response(kind))
                    for kind in ("tbox", "abox", "shacl", "model")
                ),
            ]
        )
    await run_model_worker(service, state)
    assert len(state["calls"]) == 1
    calls = state["calls"][0]
    assert len(calls) == expected_calls
    first_messages = [
        {"role": message.role, "content": message.content}
        for message in calls[0].messages
    ]
    if starter_id == "rg_ner_opa_v2":
        assert view["stages"][0]["sources"][0]["messages"] == first_messages
        assert "Alice petitioned." in str(calls[0].messages)
        assert "Bob petitioned." in str(calls[1].messages)
        assert "Alice" in str(calls[2].messages) and "Bob" in str(calls[2].messages)
    else:
        assert view["stages"][0]["messages"] == first_messages
    assert "Who petitioned?" in str(calls[-1].messages)
    assert (MODEL_DIRECTIVE in str(calls[-1].messages)) == (
        starter_id == "rg_ner_opa_v2"
    )
    draft = await db.thread_items.find_one(
        {
            "thread_id": f"run-{starter_id}",
            "type": "draft",
        }
    )
    assert draft is not None
    hydrated_draft = await service.repository.decode_item(draft)
    assert hydrated_draft.type == "draft"
    content_result = hydrated_draft.body.content.model_dump(mode="json")
    assert content_result["stages"][-1]["candidate"]["contract_report"]["report_sha256"]
    assert content_result["stages"][-1]["candidate"]["tbox_patch"] is not None

    state["personal_prompt_bytes"] = bundled_modelling_prompt()
    state["sources"]["s1"] = source_document("s1", "Later source revision.")
    latest = (await thread_client.get(f"/api/threads/run-{starter_id}")).json()
    retry = await thread_client.post(
        f"/api/threads/run-{starter_id}/retry",
        json={
            "expected_revision": latest["revision"],
        },
    )
    assert retry.status_code == 202, retry.text
    retried_thread = await service.repository.get(
        f"run-{starter_id}",
        ThreadScope(project_id="rg", owner_id="alice"),
    )
    assert (await service.repository.prepared_for(retried_thread)).model_dump(
        mode="json"
    ) == frozen
