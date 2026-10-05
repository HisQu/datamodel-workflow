"""Recorded context is an explicit, live-authorized input to ordinary preparation."""

import json
from dataclasses import dataclass, replace
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from rdflib import Literal
from rdflib.namespace import DCTERMS, PROV

from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.generation.context import WorkflowContextChoice
from datamodel_workflow.pipeline.context import ContextRequest, verify_prepared
from datamodel_workflow.pipeline.models import PrepareCommand, PreparedRun
from datamodel_workflow.pipeline.provenance import build_provenance
from datamodel_workflow.pipeline.recipe_graph import recipe_graph
from datamodel_workflow.pipeline.result_grants import ResultGrant
from datamodel_workflow.pipeline.runner import RunPorts, run
from datamodel_workflow.runtime.pipeline import PipelineExecutor, PipelineRuntime
from datamodel_workflow.runtime.pipeline_context import build_context
from datamodel_workflow.runtime.provider import build_provider_execution
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from datamodel_workflow.steps.registry import StepRegistry
from tests.pipeline.fixtures import (
    SCOPE,
    scripted_service,
    source_document,
    accept_result,
)
from tests.support.result_grants import RECIPIENT, THIRD, shared_result, edited_result
from tests.support.pipeline_recording import execute_recorded, recorded_context_settings
from datamodel_workflow.runtime.pipeline_results import PipelineResults
from datamodel_workflow.runtime.result_grants import ResultGrants
from datamodel_workflow.threads.pipeline import RecipeThread
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import DocumentRef


@dataclass(frozen=True)
class HistoricalReuse:
    results: PipelineResults
    grants: ResultGrants
    grant: ResultGrant
    original: PreparedRun
    runtime: PipelineRuntime
    thread: RecipeThread
    command: PrepareCommand
    seen: list[tuple[ThreadScope, tuple[DocumentRef, ...]]]
    denied: set[str]


async def reuse_fixture(monkeypatch) -> HistoricalReuse:
    (
        results,
        grants,
        grant,
        original,
        _thread,
        seen,
        denied,
    ) = await shared_result()
    await results.grant_result(grant, SCOPE)
    runtime = PipelineRuntime(results.store, recorded_context_settings(), REGISTRY)

    async def allow(*args):
        pass

    async def revision(*args):
        return None

    async def recipe(*args, **kwargs):
        return original.recipe

    def unexpected(*args, **kwargs):
        pytest.fail("Historical context must not read current sources or catalogue")

    runtime.authorize = allow
    runtime._pinned_recipe = recipe
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.resolve_branch_context", allow
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.require_project_permission", allow
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_current_project_revision", revision
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.build_result_resolver",
        lambda *args: (results, None),
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.load_thread_documents", unexpected
    )
    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline_context.get_snapshot_source", unexpected
    )
    thread = await runtime.create(
        "historical-consumer",
        RECIPIENT,
        branch="main",
        recipe_id=original.recipe.id,
        document_ids=(),
        intent="",
    )
    command = PrepareCommand(
        recipe_id=original.recipe.id,
        context_reference=grant.reference,
        selection=original.selection.model_copy(
            update={
                "provider": "openai",
                "model": "new-model",
                "connection_id": "new-connection",
            }
        ),
        intent="New correction",
    )
    return HistoricalReuse(
        results, grants, grant, original, runtime, thread, command, seen, denied
    )


@pytest.mark.asyncio
async def test_historical_prepare_preview_start_and_resume_share_exact_context(
    monkeypatch,
):
    case = await reuse_fixture(monkeypatch)
    value = await case.runtime.prepare(case.thread.thread_id, RECIPIENT, case.command)
    verify_prepared(value)
    assert value.scope == RECIPIENT and value.run_id != case.original.run_id
    assert (
        value.selection == case.command.selection
        and value.selection != case.original.selection
    )
    assert value.context_reference == case.grant.reference
    assert value.project_configuration is not None
    assert (
        value.documents == case.original.documents
        and value.snapshot == case.original.snapshot
    )
    frozen = value.steps[0].context
    for name in ("sources", "ontology", "guidelines", "policy", "examples"):
        assert frozen[name] == case.original.steps[0].context[name]
    assert frozen["instruction"]["intent"] == "New correction"
    assert (RECIPIENT, (case.original.documents[0].document,)) in case.seen

    async def factory():
        return case.runtime

    app = FastAPI()
    app.include_router(
        create_pipeline_router(service_factory=factory, scope=lambda: RECIPIENT)
    )
    body = {
        **case.command.model_dump(mode="json"),
        "thread_id": case.thread.thread_id,
        "expected_revision": case.thread.revision,
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        preview = await client.post("/api/runs/preview", json=body)
        assert preview.status_code == 200, preview.text
        assert preview.json()["input_sha256"] == value.input_sha256
        started = await client.post(
            "/api/runs", json={**body, "expected_prepared_sha256": value.input_sha256}
        )
        assert started.status_code == 202, started.text
    queued = await case.results.store.get(case.thread.thread_id, RECIPIENT)
    saved = await case.results.store.prepared_for(queued)
    assert saved.input_sha256 == value.input_sha256
    checkpoints = []

    async def save(checkpoint):
        checkpoints.append(checkpoint)

    async with scripted_service(
        ['Header:\nEntities: [Person: "Alice"]\nSubentries:']
    ) as service:
        ports = RunPorts(
            REGISTRY,
            build_provider_execution(service),
            StepServices(lambda *args: None, accept=accept_result),
            save,
        )
        paused = await run(saved, ports)
        assert paused.status == "paused" and paused.checkpoints[0].report.valid
        completed = await run(
            saved,
            ports,
            resume=paused.checkpoints,
            human_inputs={
                "review": HumanInput(
                    step_id="review",
                    actor_id=RECIPIENT.owner_id,
                    reason="Checked again",
                    payload={"decision": "accept"},
                ),
                "accept": HumanInput(
                    step_id="accept",
                    actor_id=RECIPIENT.owner_id,
                    reason="Accept this new result",
                    payload={"operation_id": "new-accept"},
                ),
            },
        )
    assert completed.status == "complete"
    assert completed.checkpoints[0] == paused.checkpoints[0]
    assert completed.checkpoints[-1].calls_used == 1
    assert completed.checkpoints[-1].actor_id == RECIPIENT.owner_id
    graph = recipe_graph(saved.recipe, REGISTRY, prepared=saved)
    assert all(
        node.context_reference == case.grant.reference
        for node in graph.nodes
        if node.node_type == "input" and node.id.startswith("context.")
    )
    provenance = build_provenance(
        saved, completed.checkpoints, REGISTRY, bounded_executor=lambda *args: None
    )
    entity = next(
        provenance.subjects(
            DCTERMS.description,
            Literal(
                json.dumps(
                    case.grant.reference.model_dump(mode="json"),
                    sort_keys=True,
                    separators=(",", ":"),
                )
            ),
        )
    )
    assert list(provenance.subjects(PROV.used, entity))
    frame = await case.results.checking_frame(
        case.grant.reference, RECIPIENT, StepServices(lambda *args: None)
    )
    assert frame.context == case.original.steps[0].context


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "change,code",
    [
        ({"document_ids": ("different",)}, "pipeline.context_sources"),
        ({"context_choice": WorkflowContextChoice()}, "pipeline.context_choices"),
    ],
)
async def test_explicit_historical_selection_conflicts_fail_before_current_reads(
    monkeypatch, change, code
):
    case = await reuse_fixture(monkeypatch)
    with pytest.raises(InvalidRequest) as failure:
        await case.runtime._prepare_for(
            case.thread, case.command.model_copy(update=change)
        )
    assert failure.value.code == code


@pytest.mark.asyncio
async def test_historical_material_and_required_context_have_no_current_fallback(
    monkeypatch,
):
    case = await reuse_fixture(monkeypatch)
    selected = await case.results.recorded_context(case.grant.reference, RECIPIENT)
    material = source_document("material").model_copy(update={"source_id": "material"})
    sources = selected.sources.model_copy(update={"materials": (material,)})
    selected = replace(
        selected, values={**selected.values, "sources": sources.model_dump(mode="json")}
    )
    snapshot, providers = await build_context(
        case.runtime.settings, RECIPIENT, selected.documents, recorded=selected
    )
    request = ContextRequest(
        case.original.recipe.steps[0],
        selected.documents,
        RECIPIENT,
        snapshot,
        {"context": material.document},
    )
    assert await providers["sources"](request) == sources.model_dump(mode="json")
    assert await providers["materials"](request) == {
        "documents": [material.model_dump(mode="json")]
    }
    _, incomplete = await build_context(
        case.runtime.settings,
        RECIPIENT,
        selected.documents,
        recorded=replace(
            selected,
            values={
                name: value
                for name, value in selected.values.items()
                if name != "guidelines"
            },
        ),
    )
    with pytest.raises(InvalidRequest) as failure:
        await incomplete["guidelines"](request)
    assert failure.value.code == "pipeline.context_unavailable"


@pytest.mark.asyncio
async def test_model_authority_cannot_mix_with_recorded_context(monkeypatch):
    case = await reuse_fixture(monkeypatch)
    selected = await case.results.recorded_context(case.grant.reference, RECIPIENT)
    authority = SimpleNamespace(candidate=SimpleNamespace(execution_policy=None))
    with pytest.raises(InvalidRequest) as failure:
        await build_context(
            case.runtime.settings,
            RECIPIENT,
            selected.documents,
            recorded=selected,
            release=authority,
        )
    assert failure.value.code == "pipeline.context_conflict"


@pytest.mark.asyncio
async def test_edited_result_selects_original_checker_context_and_live_ancestor_grant(
    monkeypatch,
):
    case = await reuse_fixture(monkeypatch)
    edited = await edited_result(case.results, case.grant)
    consumer = await case.results.recorded(edited.reference, RECIPIENT)
    assert consumer.prepared.documents != case.original.documents
    selected = await case.results.recorded_context(edited.reference, RECIPIENT)
    assert selected.documents == case.original.documents
    assert selected.snapshot == case.original.snapshot
    assert selected.values == {
        name: value
        for name, value in case.original.steps[0].context.items()
        if name != "instruction"
    }
    command = case.command.model_copy(update={"context_reference": edited.reference})
    value = await case.runtime._prepare_for(case.thread, command)
    assert value.documents == case.original.documents
    with pytest.raises(InvalidRequest) as failure:
        await case.runtime._prepare_for(
            case.thread, command.model_copy(update={"document_ids": ("edit-source",)})
        )
    assert failure.value.code == "pipeline.context_sources"
    await case.grants.revoke(case.grant.grant_id, SCOPE)
    with pytest.raises(ResourceNotFound) as failure:
        await case.results.recorded_context(edited.reference, RECIPIENT)
    assert failure.value.code == "pipeline.grant_unavailable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "revocation", ["grant", "producer", "recipient", "scope", "missing"]
)
async def test_historical_preparation_rechecks_live_authority(monkeypatch, revocation):
    case = await reuse_fixture(monkeypatch)
    if revocation == "grant":
        await case.grants.revoke(case.grant.grant_id, SCOPE)
    elif revocation in {"producer", "recipient"}:
        case.denied.add(
            SCOPE.owner_id if revocation == "producer" else RECIPIENT.owner_id
        )
    elif revocation == "scope":
        case = replace(
            case,
            thread=case.thread.model_copy(update={"owner_id": THIRD.owner_id}),
        )
    else:
        origin = case.grant.reference.origin.model_copy(update={"item_id": "missing"})
        command = case.command.model_copy(
            update={
                "context_reference": case.grant.reference.model_copy(
                    update={"origin": origin}
                )
            }
        )
        case = replace(case, command=command)
    with pytest.raises((InvalidRequest, ResourceNotFound)) as failure:
        await case.runtime._prepare_for(case.thread, case.command)
    assert failure.value.code == (
        "corpus_read_denied"
        if revocation in {"producer", "recipient"}
        else "pipeline.grant_unavailable"
    )


@pytest.mark.asyncio
async def test_context_only_grant_revocation_blocks_later_result_reuse(monkeypatch):
    case = await reuse_fixture(monkeypatch)
    value = await case.runtime._prepare_for(case.thread, case.command)
    async with scripted_service(
        ['Header:\nEntities: [Person: "Alice"]\nSubentries:']
    ) as service:
        outcome, _runtime, _thread = await execute_recorded(
            value,
            StepServices(lambda *args: None),
            database=case.results.store.database,
            execution=build_provider_execution(service),
        )
    produced = outcome.checkpoints[0].result.reference
    derived = ResultGrant(
        grant_id="derived-context",
        reference=produced,
        producer=RECIPIENT,
        recipient=THIRD,
    )
    await case.results.grant_result(derived, RECIPIENT)
    assert (await case.results.lookup(produced, THIRD)).result.reference == produced
    await case.grants.revoke(case.grant.grant_id, SCOPE)
    with pytest.raises(ResourceNotFound) as failure:
        await case.results.lookup(produced, THIRD)
    assert failure.value.code == "pipeline.grant_unavailable"
    with pytest.raises(ResourceNotFound):
        await case.results.recording(
            _thread.thread_id,
            RECIPIENT,
            run_id=value.run_id,
            check_sources=case.results.readonly_sources,
        )


@pytest.mark.asyncio
async def test_resume_uses_selected_recipe_checker_ceiling(monkeypatch):
    case = await reuse_fixture(monkeypatch)
    selected = await case.results.recorded_context(case.grant.reference, RECIPIENT)
    selected = replace(
        selected,
        values={
            **selected.values,
            "ontology": selected.ontology.model_copy(
                update={
                    "base": replace(
                        selected.ontology.base,
                        policy=replace(selected.ontology.base.policy, max_seconds=5),
                    )
                }
            ).model_dump(mode="json"),
        },
    )
    registry = StepRegistry(
        {
            **REGISTRY.specs,
            "annotate": replace(
                REGISTRY.get("annotate"), execution_policy="extraction"
            ),
        },
        REGISTRY.external_codecs,
    )
    executor = PipelineExecutor(
        registry,
        project=case.runtime.settings.project,
        connections=None,
        usage=None,
        access=SimpleNamespace(settings=case.runtime.settings),
    )
    value = case.original.model_copy(
        update={"context_reference": case.grant.reference, "scope": RECIPIENT}
    )

    async def current(*args):
        return case.runtime.settings

    async def context(*args):
        return selected

    async def allow(*args):
        pass

    monkeypatch.setattr(
        "datamodel_workflow.runtime.pipeline.effective_application_settings",
        current,
    )
    with pytest.raises(InvalidRequest) as failure:
        await executor._check_access(
            value,
            case.thread,
            SimpleNamespace(discovered=()),
            SimpleNamespace(check_bound_results=allow, recorded_context=context),
            case.results.store.database,
        )
    assert failure.value.code == "pipeline.context_limits"
