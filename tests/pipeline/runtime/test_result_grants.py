"""Exact grants preserve private producer history and current source authority."""

from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.core.artifacts import SavedArtifactOrigin
from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.pipeline.result_grants import ResultGrant
from datamodel_workflow.pipeline.models import Recipe, RecipeStep
from datamodel_workflow.runtime.result_grants import ResultGrants
from datamodel_workflow.routes.result_grants import create_result_grants_router
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.steps.models import HumanInput, StepServices
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import SOURCE, SCOPE, prepared, source_document
from tests.support.pipeline_recording import checkpoint, execute_recorded, stored_run
from tests.support.accepted_examples import annotations

pytest_plugins = ("tests.support.mongo",)

RECIPIENT = ThreadScope(project_id="project", owner_id="recipient")
THIRD = ThreadScope(project_id="project", owner_id="third")


async def shared_fixture(database=None):
    frozen = await prepared(REGISTRY, name="annotation")
    result = REGISTRY.codec("annotations").encode(
        "annotate", AnnotationDraft(header=(), subentries=()), StageReport(valid=True)
    )
    origin = SavedArtifactOrigin(
        thread_id=frozen.run_id,
        attempt_id=frozen.run_id,
        item_id=f"{frozen.run_id}:annotate",
        stage_id="annotate",
        sha256=result.reference.sha256,
    )
    result = result.model_copy(
        update={"reference": result.reference.model_copy(update={"origin": origin})}
    )
    service, thread = await stored_run(
        frozen, checkpoint=checkpoint(frozen, result=result), database=database
    )
    seen, denied = [], set()

    async def access(scope, references):
        seen.append((scope, references))
        if scope.owner_id in denied:
            raise InvalidRequest("Source access revoked", code="corpus_read_denied")

    grants = ResultGrants(service.store.database, is_enabled=lambda: True)
    results = PipelineResults(
        service.store, REGISTRY, access, grants=grants, readonly_sources=access
    )
    grant = ResultGrant(
        grant_id="grant",
        reference=result.reference,
        producer=SCOPE,
        recipient=RECIPIENT,
    )
    return results, grants, grant, frozen, thread, seen, denied


async def shared_edit_fixture(results, grant):
    selected = (await results.lookup(grant.reference, RECIPIENT)).result
    recipe = Recipe(
        id="edit-shared",
        source=SOURCE,
        steps=(
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.shared"}),
        ),
        external_inputs={"shared": "annotations"},
    )
    consumer = await prepared(
        REGISTRY,
        recipe=recipe,
        scope=RECIPIENT,
        documents=(source_document("edit-source"),),
        bound_inputs={"external.shared": selected},
    )
    outcome, _runtime, _thread = await execute_recorded(
        consumer,
        StepServices(run_bounded, result_check=results.checker(RECIPIENT)),
        database=results.store.database,
        human_inputs={
            "edit": HumanInput(
                step_id="edit",
                actor_id=RECIPIENT.owner_id,
                reason="Keep the exact shared annotations",
                payload=selected.payload,
            )
        },
    )
    assert outcome.status == "complete"
    produced = outcome.checkpoints[-1].result
    return ResultGrant(
        grant_id="derived",
        reference=produced.reference,
        producer=RECIPIENT,
        recipient=THIRD,
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("offsets", "valid"),
    [
        ({}, True),
        ({"start": 0, "end": 5}, True),
        ({"start": -1, "end": 999}, False),
        ({"start": 1, "end": 5}, False),
        ({"start": 0}, False),
    ],
    ids=("inferred", "explicit", "out-of-range", "wrong-quote", "incomplete"),
)
async def test_shared_edit_uses_original_context_and_checks_supplied_spans(
    offsets, valid
):
    from datamodel_workflow.pipeline.models import AutomationPolicy
    from datamodel_workflow.steps.kinds.context import GuidelinesContext

    results, _grants, grant, _frozen, _thread, _seen, _denied = await shared_fixture()
    await results.grant_result(grant, SCOPE)
    selected = (await results.lookup(grant.reference, RECIPIENT)).result
    annotation = (await prepared(REGISTRY, name="annotation")).recipe.steps[0]
    recipe = Recipe(
        id="edit-with-colliding-producer",
        source=SOURCE,
        external_inputs={"shared": "annotations"},
        steps=(
            annotation,
            RecipeStep(id="review-local", kind="review", inputs={"target": "annotate"}),
            RecipeStep(id="edit", kind="edit", inputs={"target": "external.shared"}),
        ),
    )
    consumer = await prepared(
        REGISTRY,
        recipe=recipe,
        scope=RECIPIENT,
        documents=(source_document("consumer-source"),),
        bound_inputs={"external.shared": selected},
        automation=AutomationPolicy(human_steps=("annotate",)),
        extra_context={
            "guidelines": GuidelinesContext(
                allowed_labels=("Organization",), text="Other labels"
            )
        },
    )
    payloads = {
        "annotate": {"header": [], "subentries": []},
        "review-local": {"decision": "accept"},
        "edit": annotations("Alice").payload,
    }
    payloads["edit"]["header"][0].update(offsets)
    outcome, _runtime, _thread = await execute_recorded(
        consumer,
        StepServices(run_bounded, result_check=results.checker(RECIPIENT)),
        database=results.store.database,
        human_inputs={
            step: HumanInput(
                step_id=step,
                actor_id=RECIPIENT.owner_id,
                reason="Checked",
                payload=payload,
            )
            for step, payload in payloads.items()
        },
    )
    assert outcome.status == ("complete" if valid else "invalid")
    assert outcome.checkpoints[-1].report.valid is valid
    if not valid:
        assert "missing_exact_span" in {
            issue.code for issue in outcome.checkpoints[-1].report.issues
        }
    assert outcome.checkpoints[-1].result.payload["header"][0]["type"] == "Person"
    assert outcome.checkpoints[-1].calls_used == 0
    with pytest.raises(ResourceNotFound):
        await results.history(
            grant.reference, RECIPIENT, check_sources=results.readonly_sources
        )


@pytest.mark.asyncio
async def test_revoking_a_grant_during_edit_checks_prevents_a_successful_checkpoint(
    monkeypatch,
):
    from dataclasses import replace

    results, grants, grant, _frozen, _thread, _seen, _denied = await shared_fixture()
    await results.grant_result(grant, SCOPE)
    codec = REGISTRY.codec("annotations")

    async def check_and_revoke(value, frame):
        report = await codec.check(value, frame)
        await grants.revoke(grant.grant_id, SCOPE)
        return report

    registry = replace(
        REGISTRY,
        specs={
            **REGISTRY.specs,
            "annotate": replace(
                REGISTRY.get("annotate"), output=replace(codec, check=check_and_revoke)
            ),
        },
    )
    monkeypatch.setattr(results, "registry", registry)
    with pytest.raises(ResourceNotFound) as failure:
        await shared_edit_fixture(results, grant)
    assert failure.value.code == "pipeline.grant_unavailable"
    recipient_threads = [
        row
        for row in results.store.database["threads"].rows.values()
        if row["owner_id"] == RECIPIENT.owner_id
    ]
    assert len(recipient_threads) == 1
    assert all(
        item["body"]["type"] != "checkpoint" for item in recipient_threads[0]["items"]
    )


@pytest.mark.asyncio
async def test_derived_grant_and_read_recheck_recipient_access_to_ancestor_sources():
    results, _grants, grant, original, _thread, _seen, _denied = await shared_fixture()
    await results.grant_result(grant, SCOPE)
    derived = await shared_edit_fixture(results, grant)
    denied = True
    seen = []

    async def access(scope, references):
        seen.append((scope, references))
        if denied and scope == THIRD and original.documents[0].document in references:
            raise InvalidRequest("Ancestor source revoked", code="corpus_read_denied")

    results.check_sources = results.readonly_sources = access
    with pytest.raises(InvalidRequest) as failure:
        await results.grant_result(derived, RECIPIENT)
    assert failure.value.code == "corpus_read_denied"
    denied = False
    await results.grant_result(derived, RECIPIENT)
    loaded = await results.lookup(derived.reference, THIRD)
    assert loaded.result.reference == derived.reference
    assert loaded.scope == RECIPIENT and loaded.authorized_consumer_scope == THIRD
    producing = await results.checking_recorded(derived.reference, THIRD)
    assert producing.prepared.run_id == original.run_id
    assert producing.stored.result.reference == grant.reference
    assert (THIRD, (original.documents[0].document,)) in seen
    with pytest.raises(ResourceNotFound):
        await results.recorded(derived.reference, THIRD)
    denied = True
    with pytest.raises(InvalidRequest) as failure:
        await results.lookup(derived.reference, THIRD)
    assert failure.value.code == "corpus_read_denied"


@pytest.mark.asyncio
async def test_exact_grant_retains_producer_scope_and_does_not_expose_private_history():
    results, grants, grant, frozen, thread, seen, _denied = await shared_fixture()
    with pytest.raises(ResourceNotFound) as failure:
        await results.lookup(grant.reference, RECIPIENT)
    assert failure.value.code == ("pipeline.grant_unavailable")
    await results.grant_result(grant, SCOPE)
    loaded = await results.lookup(grant.reference, RECIPIENT)
    assert loaded.scope == SCOPE and loaded.authorized_consumer_scope == RECIPIENT
    assert loaded.result.reference == grant.reference
    assert {scope.owner_id for scope, _ in seen} == {"owner", "recipient"}
    assert (
        await results.resolve(
            grant.reference, RECIPIENT, frozen.snapshot.closure_sha256
        )
        == loaded.result
    )
    with pytest.raises(ResourceNotFound) as failure:
        await results.recorded(grant.reference, RECIPIENT)
    assert failure.value.code == ("not_found")
    with pytest.raises(ResourceNotFound) as failure:
        await results.recording(
            thread.thread_id,
            RECIPIENT,
            run_id=frozen.run_id,
            check_sources=results.readonly_sources,
        )
    assert failure.value.code == ("not_found")
    await grants.revoke(grant.grant_id, SCOPE)
    with pytest.raises(ResourceNotFound) as failure:
        await results.resolve(
            grant.reference, RECIPIENT, frozen.snapshot.closure_sha256
        )
    assert failure.value.code == ("pipeline.grant_unavailable")


@pytest.mark.asyncio
@pytest.mark.parametrize("owner", ["owner", "recipient"])
async def test_each_read_rechecks_both_source_permissions(owner):
    results, _grants, grant, _frozen, _thread, _seen, denied = await shared_fixture()
    await results.grant_result(grant, SCOPE)
    await results.lookup(grant.reference, RECIPIENT)
    denied.add(owner)
    with pytest.raises(InvalidRequest) as failure:
        await results.lookup(grant.reference, RECIPIENT)
    assert failure.value.code == ("corpus_read_denied")


@pytest.mark.asyncio
async def test_grants_default_off_and_do_not_authorize_other_results_or_projects():
    results, grants, grant, _frozen, _thread, _seen, _denied = await shared_fixture()
    results.grants = ResultGrants(results.store.database)
    with pytest.raises(InvalidRequest) as failure:
        await results.grant_result(grant, SCOPE)
    assert failure.value.code == "pipeline.grant_disabled"
    results.grants = grants
    with pytest.raises(InvalidRequest) as failure:
        grant.model_copy(
            update={
                "recipient": ThreadScope(project_id="foreign", owner_id="recipient")
            }
        ).require_recipient(grant.reference, RECIPIENT)
    assert failure.value.code == "pipeline.grant_unavailable"
    with pytest.raises(InvalidRequest) as failure:
        ResultGrant(
            grant_id="foreign",
            reference=grant.reference,
            producer=SCOPE,
            recipient=ThreadScope(project_id="foreign", owner_id="recipient"),
        )
    assert failure.value.code == "pipeline.grant_project"
    with pytest.raises(InvalidRequest) as failure:
        await results.grant_result(grant, RECIPIENT)
    assert failure.value.code == "pipeline.grant_owner"
    await results.grant_result(grant, SCOPE)
    changed = grant.reference.model_copy(update={"sha256": "f" * 64, "origin": None})
    with pytest.raises(InvalidRequest) as failure:
        await results.lookup(changed, RECIPIENT)
    assert failure.value.code == ("pipeline.result_origin")
    with pytest.raises(ResourceNotFound) as failure:
        await grants.revoke(grant.grant_id, RECIPIENT)
    assert failure.value.code == ("not_found")
    grants.is_enabled = lambda: False
    with pytest.raises(ResourceNotFound) as failure:
        await results.lookup(grant.reference, RECIPIENT)
    assert failure.value.code == ("pipeline.grant_unavailable")


@pytest.mark.asyncio
async def test_thin_grant_routes_read_only_selected_result_and_revoke():
    results, _grants, grant, _frozen, _thread, _seen, _denied = await shared_fixture()

    class Service:
        pass

    service = Service()
    service.results = results
    owner = SCOPE

    async def factory():
        return service

    app = FastAPI()
    app.include_router(
        create_result_grants_router(service_factory=factory, scope=lambda: owner)
    )
    client = TestClient(app)
    body = {
        "grant_id": "grant",
        "reference": grant.reference.model_dump(mode="json"),
        "recipient": RECIPIENT.model_dump(),
    }
    assert client.post("/api/results/grants", json=body).status_code == 200
    owner = RECIPIENT
    response = client.post("/api/results/read", json={"reference": body["reference"]})
    assert response.status_code == 200
    assert response.json()["reference"] == body["reference"]
    assert "prepared" not in response.json() and "transcript" not in response.json()
    with pytest.raises(ResourceNotFound):
        await results.history(
            grant.reference, RECIPIENT, check_sources=results.readonly_sources
        )
    owner = THIRD
    assert (
        client.post(
            "/api/results/read", json={"reference": body["reference"]}
        ).status_code
        == 404
    )
    owner = RECIPIENT.model_copy(update={"project_id": "foreign"})
    assert (
        client.post(
            "/api/results/read", json={"reference": body["reference"]}
        ).status_code
        == 404
    )
    owner = RECIPIENT
    assert client.post("/api/results/grants/grant/revoke").status_code == 404
    owner = SCOPE
    assert client.post("/api/results/grants/grant/revoke").json()["revoked"] is True
    owner = RECIPIENT
    assert (
        client.post(
            "/api/results/read", json={"reference": body["reference"]}
        ).status_code
        == 404
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("revoked_owner", ["owner", "recipient"])
async def test_result_read_selects_readonly_authority_and_rechecks_revocation(
    revoked_owner,
):
    results, _grants, grant, _run, _thread, seen, denied = await shared_fixture()
    await results.grant_result(grant, SCOPE)

    async def execution_only(*_args):
        raise AssertionError("Historical reads must not enter source recovery")

    results.check_sources = execution_only
    app = FastAPI()

    async def factory():
        return SimpleNamespace(results=results)

    app.include_router(
        create_result_grants_router(service_factory=factory, scope=lambda: RECIPIENT)
    )
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test"
    ) as client:
        body = {"reference": grant.reference.model_dump(mode="json")}
        seen.clear()
        response = await client.post("/api/results/read", json=body)
        assert response.status_code == 200, response.text
        assert {scope for scope, _ in seen} == {SCOPE, RECIPIENT}
        denied.add(revoked_owner)
        response = await client.post("/api/results/read", json=body)
        assert response.status_code == 422
        assert response.json()["detail"]["code"] == "corpus_read_denied"


@pytest.mark.integration
@pytest.mark.asyncio
async def test_result_http_reads_historical_source_without_recovery_and_denies_revoked_reader(
    disposable_mongo, monkeypatch
):
    from datamodel_workflow.corpus.models import CorpusScope
    from datamodel_workflow.corpus.sources import SourceRecord
    from datamodel_workflow.projects.administration import ProjectMember
    from datamodel_workflow.projects.permissions import ProjectRole
    from datamodel_workflow.projects.service import ProjectCommand
    from datamodel_workflow.runtime.corpus.repository import CorpusRepository
    from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
    from datamodel_workflow.runtime.pipeline_acceptance import build_result_resolver
    from datamodel_workflow.runtime.project_settings import build_project_service
    from datamodel_workflow.runtime.settings.application import ApplicationSettings
    from datamodel_workflow.runtime.settings.deployment import load_database_settings

    results, _grants, grant, frozen, _thread, _seen, _denied = await shared_fixture(
        disposable_mongo
    )
    settings = ApplicationSettings(
        project={
            "project_id": "project",
            "corpus_id": "corpus",
            "corpus_policy": {"read_user_ids": ["owner", "recipient"]},
        },
        workflow={"result_sharing_enabled": True},
    )
    for identity, level in (("owner", 2), ("recipient", 1)):
        await disposable_mongo[load_database_settings().users_collection].insert_one(
            {"_id": identity, "permission_level": level}
        )
    projects = build_project_service(settings, disposable_mongo)
    await projects.mutate(
        "project",
        "owner",
        ProjectCommand(
            expected_revision=0, operation_id="init", reason="Fictional test members"
        ),
        "member",
        ProjectMember(user_id="recipient", role=ProjectRole.READER),
    )
    repository = CorpusRepository(disposable_mongo)
    corpus = CorpusScope("project", "corpus")
    source = frozen.documents[0]
    original = await repository.bootstrap(
        corpus,
        SourceRecord(
            source.document.document_id, source.document.revision, (source.text,)
        ),
        origin="fictional-notebook",
    )
    access = CurrentCorpusAccess(settings, disposable_mongo)
    results, _release = build_result_resolver(results.store, REGISTRY, access)
    await results.grant_result(grant, SCOPE)
    changed = await repository.save(
        corpus,
        source.document.document_id,
        sections=("Alice Smith",),
        expected_revision=original.document.revision,
        operation_id="correct",
        author_id="owner",
        reason="Fictional correction",
    )

    async def no_recovery(*_args, **_kwargs):
        raise AssertionError(
            "Readonly historical results must not invoke source_view recovery"
        )

    monkeypatch.setattr(CorpusRepository, "source_view", no_recovery)
    owner = SCOPE

    async def factory():
        return SimpleNamespace(results=results)

    app = FastAPI()
    app.include_router(
        create_result_grants_router(service_factory=factory, scope=lambda: owner)
    )
    async with AsyncClient(
        transport=ASGITransport(app), base_url="http://test"
    ) as client:
        body = {"reference": grant.reference.model_dump(mode="json")}
        response = await client.post("/api/results/read", json=body)
        assert response.status_code == 200, response.text
        assert response.json()["reference"] == body["reference"]
        owner = RECIPIENT
        assert (await client.post("/api/results/read", json=body)).status_code == 200
        with pytest.raises(ResourceNotFound):
            await results.history(
                grant.reference, RECIPIENT, check_sources=results.readonly_sources
            )
        assert (await repository.current_many(corpus, (source.document.document_id,)))[
            source.document.document_id
        ].document == changed.document
        await projects.mutate(
            "project",
            "owner",
            ProjectCommand(
                expected_revision=1,
                operation_id="revoke",
                reason="Revoke fictional reader",
            ),
            "remove",
            "recipient",
        )
        response = await client.post("/api/results/read", json=body)
        assert response.status_code == 403, response.text
        assert "payload" not in response.json()
        owner = SCOPE
        assert (await client.post("/api/results/read", json=body)).status_code == 200


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "revocation",
    [
        "grant",
        "producer_source",
        "consumer_source",
        "ancestor_source",
        "feature_switch",
    ],
)
async def test_mid_run_revocation_keeps_checkpoint_and_stops_before_meter_and_transport(
    monkeypatch, revocation
):
    async def permitted(*args):
        pass

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_project_permission", permitted
    )

    import json
    from gta.completion import (
        CompletionResponse,
        CompletionService,
        Credentials,
        Message,
    )
    from datamodel_workflow.corpus.models import CorpusReadAccessDenied
    from datamodel_workflow.generation.context import CompletionSelection
    from datamodel_workflow.projects.config import ProjectConfig
    from datamodel_workflow.runtime.pipeline import PipelineExecutor
    from datamodel_workflow.runtime.settings.application import ApplicationSettings
    from datamodel_workflow.threads.pipeline import (
        PipelineWorker,
        StatusBody,
        CheckpointBody,
    )
    from tests.pipeline.fixtures import plan_response

    (
        results,
        grants,
        grant,
        _producer_run,
        _thread,
        _seen,
        _denied,
    ) = await shared_fixture()
    await results.grant_result(grant, SCOPE)
    selected_grant, consumer_scope = grant, RECIPIENT
    if revocation == "ancestor_source":
        selected_grant = await shared_edit_fixture(results, grant)
        await results.grant_result(selected_grant, RECIPIENT)
        consumer_scope = THIRD
    result = (await results.lookup(selected_grant.reference, consumer_scope)).result
    base = (await prepared(REGISTRY)).recipe
    plan = base.steps[1].model_copy(
        update={
            "inputs": {"annotations": "external.shared"},
            "messages": tuple(
                message.model_copy(
                    update={
                        "template": message.template.replace(
                            "stage.annotate", "input.annotations"
                        )
                    }
                )
                for message in base.steps[1].messages
            ),
        }
    )
    recipe = base.model_copy(
        update={
            "steps": (plan, *base.steps[2:]),
            "external_inputs": {"shared": "annotations"},
        }
    )
    consumer = await prepared(
        REGISTRY,
        recipe=recipe,
        scope=consumer_scope,
        documents=(source_document("run-source"),),
        bound_inputs={"external.shared": result},
        selection=CompletionSelection(
            provider="openai", model="fixture", connection_id="installation"
        ),
    )
    database = results.store.database
    thread = await results.store.enqueue(consumer, branch="main")
    thread = await results.store.append(
        thread,
        StatusBody(status="running"),
        actor_id="dmw",
        changes={"status": "running", "claim_token": "claim"},
    )
    events, denied = [], set()
    append = results.store.append

    async def append_and_revoke(current, body, **kwargs):
        updated = await append(current, body, **kwargs)
        if isinstance(body, CheckpointBody):
            if revocation == "grant":
                await grants.revoke(grant.grant_id, SCOPE)
            elif revocation == "feature_switch":
                configuration = Access.settings
                Access.settings = configuration.model_copy(
                    update={
                        "workflow": configuration.workflow.model_copy(
                            update={"result_sharing_enabled": False}
                        )
                    }
                )
            else:
                denied.add(
                    "owner"
                    if revocation == "producer_source"
                    else consumer_scope.owner_id
                )
        return updated

    monkeypatch.setattr(results.store, "append", append_and_revoke)
    configuration = ApplicationSettings(
        project={"project_id": "project", "corpus_id": "corpus"},
        workflow={"result_sharing_enabled": True},
    )

    class Access:
        settings = configuration

        def __init__(self):
            self.database = database

        async def require_readonly_sources(self, owner, references):
            if owner in denied and (
                revocation != "ancestor_source"
                or _producer_run.documents[0].document in references
            ):
                raise CorpusReadAccessDenied("source revoked")

        async def require_frozen_sources(self, owner, references):
            await self.require_readonly_sources(owner, references)

    class Usage:
        async def reserve(self, *args, **kwargs):
            events.append("reserve")

        async def finalize(self, *args, **kwargs):
            events.append("finalize")

    class Transport:
        async def complete(self, request, credentials):
            events.append("transport")
            return CompletionResponse(
                message=Message(
                    role="assistant",
                    content=json.dumps(plan_response(annotations=False)),
                )
            )

        async def close(self):
            events.append("close")

    def factory(provider, *, wrap):
        return CompletionService(wrap(Transport()))

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.create_api_completion_service", factory
    )
    executor = PipelineExecutor(
        REGISTRY,
        project=ProjectConfig(
            project_id="project",
            corpus_id="corpus",
            connection_policy={"allowed_routes": ["installation"]},
        ),
        connections=None,
        usage=Usage(),
        access=Access(),
        installation={"openai": Credentials(api_key="fixture")},
    )
    worker = PipelineWorker(results.store, executor)
    outcome = await worker.execute(thread)
    current = await results.store.get(thread.thread_id, consumer_scope)
    assert current.status == "draft" and current.claim_token is None
    assert current.items[-1].body.reason == "result_unavailable"
    assert events == ["reserve", "transport", "finalize", "close"]
    assert len(outcome.checkpoints) == 1 and outcome.checkpoints[0].report.valid
    assert outcome.checkpoints[0].step_id == "plan"
    assert outcome.checkpoints[0].calls_used == 1
    assert (
        consumer.bound_inputs["external.shared"].reference == selected_grant.reference
    )
    from datamodel_workflow.runtime.pipeline_acceptance import build_result_resolver

    authority, _ = build_result_resolver(results.store, REGISTRY, Access())
    with pytest.raises((ResourceNotFound, CorpusReadAccessDenied)) as failure:
        await authority.check_bound_results(consumer)
    assert failure.value.code == (
        "corpus_read_denied"
        if revocation in {"producer_source", "consumer_source", "ancestor_source"}
        else "pipeline.grant_unavailable"
    )


@pytest.mark.asyncio
async def test_revoking_an_input_grant_blocks_derived_result_sharing_and_owned_history():
    results, grants, grant, _original, _thread, _seen, _denied = await shared_fixture()
    await results.grant_result(grant, SCOPE)
    derived = await shared_edit_fixture(results, grant)
    await results.grant_result(derived, RECIPIENT)
    assert (await results.lookup(derived.reference, THIRD)).scope == RECIPIENT
    await grants.revoke(grant.grant_id, SCOPE)
    with pytest.raises(ResourceNotFound) as failure:
        await results.lookup(derived.reference, THIRD)
    assert failure.value.code == ("pipeline.grant_unavailable")
    with pytest.raises(ResourceNotFound) as failure:
        await results.history(
            derived.reference, RECIPIENT, check_sources=results.readonly_sources
        )
    assert failure.value.code == ("pipeline.grant_unavailable")
    with pytest.raises(ResourceNotFound) as failure:
        await results.lineage(
            derived.reference, RECIPIENT, check_sources=results.readonly_sources
        )
    assert failure.value.code == ("pipeline.grant_unavailable")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_grant_operation_replay_conflicts_and_revocation_use_existing_mongo_metadata(
    disposable_mongo,
):
    results, grants, grant, _run, _thread, _seen, _denied = await shared_fixture(
        disposable_mongo
    )
    assert await results.grant_result(grant, SCOPE) == grant
    assert await results.grant_result(grant, SCOPE) == grant
    with pytest.raises(InvalidRequest) as failure:
        await results.grant_result(
            grant.model_copy(
                update={
                    "recipient": ThreadScope(project_id="project", owner_id="third")
                }
            ),
            SCOPE,
        )
    assert failure.value.code == "pipeline.grant_conflict"
    assert (await results.lookup(grant.reference, RECIPIENT)).scope == SCOPE
    assert (await grants.revoke(grant.grant_id, SCOPE)).revoked
    assert (await grants.revoke(grant.grant_id, SCOPE)).revoked
    with pytest.raises(ResourceNotFound) as failure:
        await results.lookup(grant.reference, RECIPIENT)
    assert failure.value.code == ("pipeline.grant_unavailable")
    with pytest.raises(InvalidRequest) as failure:
        await results.grant_result(grant, SCOPE)
    assert failure.value.code == "pipeline.grant_conflict"
    assert await disposable_mongo["result_grants"].count_documents({}) == 1
