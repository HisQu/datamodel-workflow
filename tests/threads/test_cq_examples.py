"""Explicit CQ sharing uses the accepted slot and freezes only reviewed questions."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from tests.support.modelling import modelling_evidence, modelling_reuse
from datamodel_workflow.generation.examples import ExampleSelectionRequest

from dataclasses import replace
from types import SimpleNamespace

import pytest
import yaml
from gta.completion import CompletionService, MockAdapter

from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.core.errors import (
    IntegrityViolation,
    InvalidRequest,
    ResourceNotFound,
)
from datamodel_workflow.generation.examples import (
    AcceptedExampleGroup,
    document_vector_id,
    select_examples,
    validate_cq_example,
)
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    first_modelling_stage_messages,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.threads.acceptance import AcceptanceConflict
from datamodel_workflow.threads.models import AcceptCommand
from datamodel_workflow.core.scopes import AcceptedScope
from tests.support.modelling import (
    SOURCE,
    cq_only_recipe,
    cq_response,
    modelling_inputs,
)
from tests.support.modelling_actions import completion_response, run_model_worker

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def _cq_draft(model_http):
    client, service, _database, state = model_http

    async def check(_repository, _scope, references):
        if any(
            reference in state.get("excluded_sources", set())
            for reference in references
        ):
            raise CorpusReadAccessDenied("source excluded")

    service.acceptance.check_sources = check
    state["modelling_input_overrides"] = {
        "evidence": modelling_evidence(
            sources=(state["sources"]["s1"],),
            reference_materials=(state["sources"]["s2"],),
        )
    }
    created = await client.post(
        "/api/threads/intents",
        json={
            "thread_id": "cq-example",
            "task": "datamodel",
            "branch": "proposal",
            "document_ids": ["s1"],
            "intent": "Suggest proposed questions for this petition.",
        },
    )
    assert created.status_code == 201, created.text
    state["prompt_yaml"] = cq_only_recipe()
    state["fixtures"].append([completion_response(cq_response())])
    queued = await client.post(
        "/api/threads/cq-example/model",
        json={
            "expected_revision": created.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": ["s1"],
            "intent_item_id": "cq-example:initial",
        },
    )
    assert queued.status_code == 202, queued.text
    await run_model_worker(service, state)
    return (await client.get("/api/threads/cq-example")).json()


def _command(thread):
    return AcceptCommand(
        project_id="rg",
        owner_id="alice",
        thread_id="cq-example",
        operation_id="share-questions",
        draft_item_id=thread["current_draft"]["item_id"],
        draft_revision=thread["current_draft"]["revision"],
        expected_accepted_revision=0,
        document=modelling_inputs().evidence.sources[0].document,
    )


async def _review(client, thread):
    reviewed = await client.post(
        "/api/threads/cq-example/review",
        json={
            "expected_revision": thread["revision"],
            "draft_item_id": thread["current_draft"]["item_id"],
            "draft_revision": thread["current_draft"]["revision"],
            "decision": "reviewed",
        },
    )
    assert reviewed.status_code == 200, reviewed.text
    return reviewed.json()


async def test_reviewed_cq_is_private_until_shared_then_ranked_and_frozen(model_http):
    client, service, database, state = model_http
    thread = await _cq_draft(model_http)
    command = _command(thread)
    with pytest.raises(AcceptanceConflict):
        await service.acceptance.share_cq(command)
    reviewed = await _review(client, thread)
    assert reviewed["status"] == "accepted"
    assert await database.accepted_results.count_documents({}) == 0
    route = "/api/threads/cq-example/share-example"
    assert (await client.get(route)).json() == {
        "eligible": True,
        "shared": False,
        "accepted_revision": 0,
    }
    with pytest.raises(ResourceNotFound):
        await service.acceptance.share_cq(
            command.model_copy(update={"owner_id": "bob"})
        )
    with pytest.raises(ResourceNotFound):
        await service.acceptance.share_cq(
            command.model_copy(update={"draft_revision": 2})
        )
    state["excluded_sources"] = {command.document}
    with pytest.raises(CorpusReadAccessDenied):
        await service.acceptance.share_cq(command)
    state["excluded_sources"] = set()
    shared = await client.post(
        route,
        json=command.model_dump(
            exclude={"project_id", "owner_id", "thread_id", "document"}
        ),
    )
    assert shared.status_code == 200, shared.text
    result = shared.json()
    assert result["accepted_revision"] == 1
    assert await service.acceptance.share_cq(command) == result
    scope = AcceptedScope.model_validate(result["scope"])
    assert scope.task == "cq"
    public = await service.acceptance.accepted_only(scope)
    assert set(public["content"]) == {"questions", "unresolved"}
    assert public["content"]["questions"][0]["question"] == "Who petitioned?"
    assert set(public["provenance"]) == {
        "thread_id",
        "attempt_id",
        "draft_item_id",
        "draft_revision",
        "operation_id",
        "review_item_id",
        "output_sha256",
        "snapshot",
        "evidence_documents",
    }
    query = state["sources"]["s2"]

    class Ranker:
        def similar(self, key, text_sha256, candidates, count):
            assert key == document_vector_id(query.document)
            assert text_sha256 == query.document.text_sha256
            assert candidates == {
                document_vector_id(command.document): command.document.text_sha256
            }
            assert count == 1
            return SimpleNamespace(
                hits=(SimpleNamespace(document_id=next(iter(candidates)), score=0.9),),
                reason=None,
            )

    async def current(references):
        return {
            source.document: source.text
            for source in state["sources"].values()
            if source.document in references
            and source.document not in state["excluded_sources"]
        }

    async def select():
        async def visible(references):
            return set(await current(references))

        return await select_examples(
            accepted=service.acceptance,
            ranker=Ranker(),
            request=ExampleSelectionRequest(
                query=query.document,
                query_text=query.text,
                branch="proposal",
                task="cq",
                snapshot_sha256=scope.snapshot_sha256,
                max_examples=1,
            ),
            current_loader=current,
            check_evidence=visible,
        )

    selected = await select()
    assert len(selected.examples) == 1
    example = selected.examples[0]
    assert example.accepted.thread_id == command.thread_id
    assert example.accepted.draft_item_id == command.draft_item_id
    validate_cq_example(example)
    recipe = yaml.safe_load(cq_only_recipe())
    recipe["stages"][0]["messages"][-1]["template"] += "\n{examples.cq:1}"
    prepared = prepare_modelling(
        modelling_inputs(
            evidence=modelling_evidence(sources=(query,)),
            reuse=modelling_reuse(
                example_groups=(
                    AcceptedExampleGroup(
                        task="cq",
                        examples=(example,),
                        requested_count=1,
                        selection_reason="selected",
                    ),
                )
            ),
        ),
        prompt_yaml=yaml.safe_dump(recipe, sort_keys=False),
        source=SOURCE,
    )
    frozen_messages = first_modelling_stage_messages(prepared)[0][1]
    rendered = "\n".join(message.content for message in frozen_messages)
    assert "[REVIEWED PROPOSED QUESTIONS]" in rendered and "Who petitioned?" in rendered
    assert "share-questions" not in rendered and command.draft_item_id not in rendered
    adapter = MockAdapter([completion_response(cq_response())])
    async with CompletionService(adapter) as completion:
        executed = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    assert executed.status == "proposed" and executed.stages[0].report.valid
    assert tuple(adapter.requests[0].messages) == frozen_messages
    assert (
        prepared.inputs.reuse.example_groups[0].examples[0].accepted == example.accepted
    )
    state["excluded_sources"] = {command.document}
    unavailable = await select()
    assert (
        unavailable.examples == ()
        and unavailable.reason == "no_current_accepted_examples"
    )
    state["excluded_sources"] = {query.document}
    hidden_auxiliary = await select()
    assert (
        hidden_auxiliary.examples == ()
        and hidden_auxiliary.reason == "selected_examples_unavailable"
    )
    with pytest.raises(InvalidRequest) as rejection:
        validate_cq_example(
            replace(
                example,
                accepted_output={**dict(example.accepted_output), "queries": []},
            )
        )
    assert rejection.value.code == "examples.cq_content_or_revision_invalid"


async def test_cq_sharing_recovery_rechecks_sources_and_wrong_review_is_not_approval(
    model_http,
):
    client, service, database, state = model_http
    thread = await _cq_draft(model_http)
    await _review(client, thread)
    command = _command(thread)
    receipt = await database.thread_items.find_one(
        {"thread_id": command.thread_id, "type": "cq_review"}
    )
    await database.thread_items.update_one(
        {"_id": receipt["_id"]}, {"$set": {"body.reviewer_id": "bob"}}
    )
    with pytest.raises(AcceptanceConflict):
        await service.acceptance.share_cq(command)
    await database.thread_items.update_one(
        {"_id": receipt["_id"]}, {"$set": {"body.reviewer_id": "alice"}}
    )
    await database.thread_items.update_one(
        {"_id": receipt["_id"]}, {"$set": {"body.cq_sha256": "0" * 64}}
    )
    with pytest.raises(IntegrityViolation) as rejection:
        await service.acceptance.share_cq(command)
    assert rejection.value.code == "integrity_violation"
    await database.thread_items.update_one(
        {"_id": receipt["_id"]},
        {"$set": {"body.cq_sha256": receipt["body"]["cq_sha256"]}},
    )

    def crash(step):
        if step == "slot_written":
            raise RuntimeError("simulated interrupted sharing")

    with pytest.raises(RuntimeError):
        await service.acceptance.share_cq(command, after_step=crash)
    scope = AcceptedScope(
        project_id="rg",
        branch="proposal",
        task="cq",
        snapshot_sha256=modelling_inputs().scope.snapshot.closure_sha256,
        document=command.document,
    )
    assert await service.acceptance.accepted_only(scope) is None
    state["excluded_sources"] = {state["sources"]["s2"].document}
    with pytest.raises(AcceptanceConflict):
        await service.acceptance.recover(command.operation_id, command)
    assert await service.acceptance.accepted_only(scope) is None
    state["excluded_sources"] = set()
    restored = await service.acceptance.recover(command.operation_id, command)
    assert restored["accepted_revision"] == 1
    assert await service.acceptance.accepted_only(scope) is not None
