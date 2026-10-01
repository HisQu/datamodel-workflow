"""Saved-thread previews freeze the same input that their guarded run enqueues."""

from __future__ import annotations

from tests.support.modelling import (
    modelling_context,
    modelling_evidence,
    modelling_execution,
)
from datamodel_workflow.generation.limits import RunLimits

import json

import pytest
from pydantic import ValidationError
from datamodel_workflow.core.errors import InvalidRequest
import yaml

from datamodel_workflow.corpus.config import CorpusSearchPolicy
from datamodel_workflow.generation.modelling import prepare_modelling
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from datamodel_workflow.knowledge.config import KnowledgeConfig
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.run_preview import (
    prepared_input_sha256,
    prepared_preview,
)
from tests.support.annotation_routes import WORKFLOW
from tests.support.modelling import (
    SOURCE,
    model_response,
    modelling_inputs,
    plan_response,
    source_document,
    typed_modelling_recipe,
)
from tests.support.modelling_actions import (
    completion_response,
    run_model_worker,
    start_model_thread,
)

pytest_plugins = (
    "tests.support.mongo",
    "tests.support.modelling_routes",
    "tests.support.annotation_routes",
)

SELECTION = {"provider": "test", "model": "test"}


def test_tool_enabled_preview_uses_execution_budget_estimate() -> None:
    recipe = yaml.safe_load(bundled_modelling_prompt())
    recipe["stages"][0]["tools"] = ["term_search"]
    knowledge = KnowledgeConfig.model_validate(
        {
            "modules": [
                {
                    "module_id": "own",
                    "ontology_iri": "https://example.org/own#",
                    "repository": "HisQu/test",
                    "path": "own.ttl",
                    "owned_namespaces": ["https://example.org/own#"],
                }
            ],
        }
    )
    text = yaml.safe_dump(recipe, sort_keys=False)
    prepared = prepare_modelling(
        modelling_inputs(
            context=modelling_context(knowledge_config=knowledge),
            execution=modelling_execution(
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_output_tokens": 1,
                    }
                )
            ),
        ),
        prompt_yaml=text,
        source=SOURCE,
    )
    root = prepared_preview(prepared).stages[0]
    assert root.estimated_request_tokens > root.estimated_prompt_tokens
    assert root.tools == ["term_search"]
    constrained = prepare_modelling(
        modelling_inputs(
            context=modelling_context(knowledge_config=knowledge),
            execution=modelling_execution(
                limits=RunLimits(
                    **{
                        **modelling_execution().limits.model_dump(),
                        "max_output_tokens": 1,
                        "request_token_budget": root.estimated_prompt_tokens + 1,
                    }
                )
            ),
        ),
        prompt_yaml=text,
        source=SOURCE,
    )
    with pytest.raises(InvalidRequest) as failure:
        prepared_preview(constrained)
    assert failure.value.code == "thread.preparation.token_budget"

    recipe["stages"][0]["tools"] = ["corpus_search"]
    searched = prepare_modelling(
        modelling_inputs(
            evidence=modelling_evidence(corpus_search_policy=CorpusSearchPolicy()),
            context=modelling_context(knowledge_config=knowledge),
        ),
        prompt_yaml=yaml.safe_dump(recipe, sort_keys=False),
        source=SOURCE,
    )
    search_view = prepared_preview(searched)
    assert search_view.stages[0].tools == ["corpus_search"]
    assert search_view.corpus_search.query_mode == "terms_any"
    assert prepared_preview(prepared).corpus_search is None


def model_body(thread: dict, *, thread_id: str, **changes: object) -> dict:
    return {
        "expected_revision": thread["revision"],
        "selection": SELECTION,
        "document_ids": ["s1", "s2"],
        "intent_item_id": f"{thread_id}:initial",
        **changes,
    }


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_preview_matches_the_guarded_frozen_run_and_first_provider_call(
    model_http,
):
    client, service, db, state = model_http
    thread = await start_model_thread(client, "preview-model")
    body = model_body(
        thread,
        thread_id="preview-model",
        context_choice={
            "knowledge_mode": "full",
            "example_count": 0,
            "schema_term_mode": "existing_only",
        },
    )
    before = await db.thread_items.count_documents({"thread_id": "preview-model"})
    permissive = await client.post(
        "/api/threads/preview-model/model-preview",
        json={
            **body,
            "context_choice": {"knowledge_mode": "full", "example_count": 0},
        },
    )
    assert permissive.status_code == 200, permissive.text
    preview = await client.post("/api/threads/preview-model/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert view["task"] == "datamodel"
    assert len(view["prepared_input_sha256"]) == 64
    assert view["prepared_input_sha256"] != permissive.json()["prepared_input_sha256"]
    assert view["sources"] and len(view["sources"]) == 2
    assert view["prompt"]["sha256"]
    assert view["context"]["knowledge_mode"] == "full"
    assert view["stages"][0]["status"] == "ready"
    assert view["stages"][0]["messages"]
    assert all(stage["status"] == "awaiting_output" for stage in view["stages"][1:])
    assert (
        await db.thread_items.count_documents({"thread_id": "preview-model"}) == before
    )
    assert (await db.threads.find_one({"_id": "preview-model"}))["revision"] == thread[
        "revision"
    ]
    assert state["calls"] == []

    queued = await client.post(
        "/api/threads/preview-model/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    frozen = await service.repository.prepared_for(
        await service.repository.get(
            "preview-model", ThreadScope(project_id="rg", owner_id="alice")
        )
    )
    assert prepared_input_sha256(frozen) == view["prepared_input_sha256"]
    assert frozen.inputs.context.context_choice.knowledge_mode == "full"
    assert frozen.inputs.context.context_choice.schema_term_mode == "existing_only"
    assert all(not group.examples for group in frozen.inputs.reuse.example_groups)

    state["fixtures"].append([completion_response("not a JSON plan")])
    await run_model_worker(service, state)
    actual = state["calls"][0][0].messages
    assert view["stages"][0]["messages"] == [
        {"role": message.role, "content": message.content} for message in actual
    ]
    finished = (await client.get("/api/threads/preview-model")).json()
    state["sources"]["s1"] = source_document("s1", "This source changed later.")
    retried = await client.post(
        "/api/threads/preview-model/retry",
        json={
            "expected_revision": finished["revision"],
        },
    )
    assert retried.status_code == 202, retried.text
    assert (
        await service.repository.prepared_for(
            await service.repository.get(
                "preview-model", ThreadScope(project_id="rg", owner_id="alice")
            )
        )
        == frozen
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_model_preview_guards_drift_scope_and_correction(model_http):
    client, service, db, state = model_http
    thread = await start_model_thread(client, "preview-guard")
    body = model_body(thread, thread_id="preview-guard")
    assert (
        await client.post(
            "/api/threads/preview-guard/model-preview",
            json=body,
            headers={"x-test-owner": "bob"},
        )
    ).status_code == 404
    state["allowed_branches"] = set()
    assert (
        await client.post("/api/threads/preview-guard/model-preview", json=body)
    ).status_code == 403
    state["allowed_branches"] = {"proposal"}
    view = (
        await client.post("/api/threads/preview-guard/model-preview", json=body)
    ).json()
    assert (
        await client.post(
            "/api/threads/preview-guard/model",
            json={
                **body,
                "expected_prepared_sha256": "0" * 64,
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/preview-guard/model",
            json={
                **body,
                "personal_prompt": {
                    "owner_id": "colleague",
                    "set_id": "rg_modelling_v1",
                    "commit_sha": "e" * 40,
                },
                "expected_prepared_sha256": view["prepared_input_sha256"],
            },
        )
    ).status_code == 409
    assert (
        await db.thread_items.count_documents(
            {"thread_id": "preview-guard", "type": "attempt"}
        )
        == 0
    )

    sources = state["sources"]
    sources["s1"] = source_document("s1", "Alice changed the source.")
    assert (
        await client.post(
            "/api/threads/preview-guard/model",
            json={
                **body,
                "expected_prepared_sha256": view["prepared_input_sha256"],
            },
        )
    ).status_code == 409
    sources["s1"] = source_document("s1", "Alice petitioned.")

    first = await client.post(
        "/api/threads/preview-guard/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert first.status_code == 202, first.text
    state["fixtures"].append([completion_response("not a JSON plan")])
    await run_model_worker(service, state)
    failed = (await client.get("/api/threads/preview-guard")).json()

    note = await client.post(
        "/api/threads/preview-guard/messages",
        json={
            "expected_revision": failed["revision"],
            "message_id": "preview-correction",
            "text": "Include dates in the model.",
        },
    )
    assert note.status_code == 200, note.text
    revised = model_body(
        note.json(),
        thread_id="preview-guard",
        intent_item_id="preview-correction",
        prior_draft_item_id=failed["current_draft"]["item_id"],
    )
    correction_view = (
        await client.post(
            "/api/threads/preview-guard/model-preview",
            json=revised,
        )
    ).json()
    assert correction_view["prepared_input_sha256"] != view["prepared_input_sha256"]
    assert "Include dates" in str(correction_view["stages"][0]["messages"])
    queued = await client.post(
        "/api/threads/preview-guard/model",
        json={
            **revised,
            "expected_prepared_sha256": correction_view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    saved = (
        await service.repository.prepared_for(
            await service.repository.get(
                "preview-guard", ThreadScope(project_id="rg", owner_id="alice")
            )
        )
    ).model_dump(mode="json")
    assert saved["inputs"]["instruction"]["correction"] == "Include dates in the model."


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "output_choice",
    [
        None,
        {"max_output_tokens": None, "estimated_output_tokens": 2000},
    ],
)
async def test_annotation_preview_is_read_only_and_its_hash_guards_run(
    http_workflow, output_choice
):
    client, service, db, _prepared_count = http_workflow
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "preview-annotation",
            "task": "annotation",
            "branch": "main",
            "document_ids": ["source-1"],
            "intent": "Find the named people and places",
        },
    )
    assert created.status_code == 201, created.text
    note = await client.post(
        "/api/threads/preview-annotation/messages",
        json={
            "expected_revision": created.json()["revision"],
            "message_id": "annotation-correction",
            "text": "Also include places from the source.",
        },
    )
    assert note.status_code == 200, note.text
    body = {
        "expected_revision": note.json()["revision"],
        "target_document_id": "source-1",
        "selection": SELECTION,
        "context_choice": {"knowledge_mode": "full", "example_count": 0},
    }
    if output_choice is not None:
        body["output_choice"] = output_choice
    before = await db.thread_items.count_documents({"thread_id": "preview-annotation"})
    preview = await client.post(
        "/api/threads/preview-annotation/annotation-preview", json=body
    )
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert view["task"] == "annotation"
    assert len(view["prepared_input_sha256"]) == 64
    assert view["stages"][0]["status"] == "ready"
    assert view["stages"][0]["messages"]
    assert "Also include places" in str(view["stages"][0]["messages"])
    assert view["sources"]
    assert (
        await db.thread_items.count_documents({"thread_id": "preview-annotation"})
        == before
    )
    assert (await db.threads.find_one({"_id": "preview-annotation"}))[
        "revision"
    ] == body["expected_revision"]
    assert (
        await client.post(
            "/api/threads/preview-annotation/annotation-preview",
            json=body,
            headers={"x-test-owner": "bob"},
        )
    ).status_code == 404
    assert (
        await client.post(
            "/api/threads/preview-annotation/run",
            json={
                **body,
                "expected_prepared_sha256": "0" * 64,
            },
        )
    ).status_code == 409
    assert (
        await client.post(
            "/api/threads/preview-annotation/run",
            json={
                **body,
                "context_choice": {"knowledge_mode": "ranked", "example_count": 0},
                "expected_prepared_sha256": view["prepared_input_sha256"],
            },
        )
    ).status_code == 409
    if output_choice is not None:
        changed = {
            **body,
            "output_choice": {
                "max_output_tokens": None,
                "estimated_output_tokens": 3000,
            },
        }
        changed_preview = await client.post(
            "/api/threads/preview-annotation/annotation-preview", json=changed
        )
        assert changed_preview.status_code == 200, changed_preview.text
        assert (
            changed_preview.json()["prepared_input_sha256"]
            != view["prepared_input_sha256"]
        )
        assert (
            await client.post(
                "/api/threads/preview-annotation/run",
                json={
                    **changed,
                    "expected_prepared_sha256": view["prepared_input_sha256"],
                },
            )
        ).status_code == 409
        assert (
            await client.post(
                "/api/threads/preview-annotation/run",
                json={
                    **body,
                    "output_choice": {"max_output_tokens": None},
                },
            )
        ).status_code == 422
    assert (
        await db.thread_items.count_documents(
            {"thread_id": "preview-annotation", "type": "attempt"}
        )
        == 0
    )
    queued = await client.post(
        "/api/threads/preview-annotation/run",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    frozen = await service.repository.prepared_for(
        await service.repository.get(
            "preview-annotation", ThreadScope(project_id="rg", owner_id="alice")
        )
    )
    if output_choice is None:
        assert (
            frozen.max_output_tokens == WORKFLOW.max_output_tokens
            and frozen.estimated_output_tokens is None
        )
    else:
        assert (
            frozen.max_output_tokens is None and frozen.estimated_output_tokens == 2000
        )
    assert prepared_input_sha256(frozen) == view["prepared_input_sha256"]
    assert [
        {"role": message.role, "content": message.content}
        for message in frozen.messages
    ] == view["stages"][0]["messages"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_typed_four_stage_recipe_binds_the_named_upstream_outputs(model_http):
    client, service, db, state = model_http
    recipe = typed_modelling_recipe()
    state["prompt_yaml"] = recipe
    thread = await start_model_thread(client, "typed-recipe")
    body = model_body(thread, thread_id="typed-recipe")
    preview = await client.post("/api/threads/typed-recipe/model-preview", json=body)
    assert preview.status_code == 200, preview.text
    view = preview.json()
    assert [stage["stage_id"] for stage in view["stages"]] == [
        "plan",
        "model_a",
        "replan",
        "model_b",
    ]
    assert [stage["status"] for stage in view["stages"]] == [
        "ready",
        "awaiting_output",
        "awaiting_output",
        "awaiting_output",
    ]

    revised_plan = json.loads(plan_response())
    revised_plan["questions"] = [
        {
            "id": "q2",
            "question": "When did the petition happen?",
            "rationale": "Reconsider the time of the event.",
        }
    ]
    revised_model = json.loads(model_response())
    revised_model["queries"][0]["question_id"] = "q2"
    state["fixtures"].append(
        [
            completion_response(plan_response()),
            completion_response(model_response()),
            completion_response(json.dumps(revised_plan)),
            completion_response(json.dumps(revised_model)),
        ]
    )
    queued = await client.post(
        "/api/threads/typed-recipe/model",
        json={
            **body,
            "expected_prepared_sha256": view["prepared_input_sha256"],
        },
    )
    assert queued.status_code == 202, queued.text
    original_frozen = (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await db.threads.find_one({"_id": "typed-recipe"})
            )
        )
    ).model_dump(mode="json")
    assert original_frozen["prompt_yaml"] == recipe
    await run_model_worker(service, state)
    calls = state["calls"][0]
    assert len(calls) == 4
    assert view["stages"][0]["messages"] == [
        {"role": message.role, "content": message.content}
        for message in calls[0].messages
    ]
    user_messages = [
        "\n".join(
            message.content or "" for message in call.messages if message.role == "user"
        )
        for call in calls
    ]
    assert "Who petitioned?" in user_messages[1]
    assert "When did the petition happen?" not in user_messages[1]
    assert "Add a petitioner relation" in user_messages[2]
    assert "When did the petition happen?" in user_messages[3]
    assert "Who petitioned?" not in user_messages[3]
    assert "Add a petitioner relation" in user_messages[3]

    # Retry spends the original recipe and sources even when the live recipe changes.
    state["prompt_yaml"] = bundled_modelling_prompt()
    state["sources"]["s1"] = source_document("s1", "Later source revision.")
    finished = (await client.get("/api/threads/typed-recipe")).json()
    retried = await client.post(
        "/api/threads/typed-recipe/retry",
        json={
            "expected_revision": finished["revision"],
        },
    )
    assert retried.status_code == 202, retried.text
    assert (
        await service.repository.prepared_for(
            await service.repository.decode_thread(
                await db.threads.find_one({"_id": "typed-recipe"})
            )
        )
    ).model_dump(mode="json") == original_frozen


@pytest.mark.parametrize(
    "damage, code, validator_message",
    [
        ("wrong_type", "recipe.input_kind_mismatch", None),
        ("unbound", None, "unbound stage input: plan"),
        ("later_stage", None, "stage plan has a later or unknown input producer"),
    ],
)
def test_typed_recipe_rejects_invalid_stage_ports_before_execution(
    damage, code, validator_message
):
    recipe = yaml.safe_load(typed_modelling_recipe())
    stages = recipe["stages"]
    if damage == "wrong_type":
        stages[3]["inputs"]["plan"] = "model_a"
    elif damage == "unbound":
        stages[1]["inputs"] = {}
    elif damage == "later_stage":
        stages[0].setdefault("inputs", {})["prior_model"] = "model_b"
        stages[0]["messages"][-1]["template"] += "\n{input.prior_model}"
    with pytest.raises(InvalidRequest if code else ValidationError) as rejection:
        prepare_modelling(
            modelling_inputs(),
            prompt_yaml=yaml.safe_dump(recipe, sort_keys=False),
            source=SOURCE,
        )
    if code:
        assert rejection.value.code == code
    else:
        errors = rejection.value.errors()
        assert [(error["type"], error["loc"]) for error in errors] == [
            ("value_error", ())
        ]
        assert str(errors[0]["ctx"]["error"]) == validator_message
