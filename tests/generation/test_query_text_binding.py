"""Caller query bindings reject stale text before accessing example records."""

from dataclasses import replace

import pytest

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.examples import (
    ExampleSelectionRequest,
    select_examples,
)
from datamodel_workflow.runtime import inputs as runtime_inputs
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.core.scopes import ThreadScope
from tests.support.examples import AcceptedExamplesStore, SNAPSHOT


@pytest.mark.asyncio
async def test_example_selection_rejects_query_text_mismatch_before_retrieval():
    document = document_reference(
        project_id="rg", corpus_id="rg", document_id="q", revision="v1", text="exact"
    )
    store = AcceptedExamplesStore([], {})
    request = ExampleSelectionRequest(
        query=document,
        query_text="changed",
        branch="main",
        task="annotation",
        snapshot_sha256=SNAPSHOT,
    )

    async def current_loader(_references):
        pytest.fail("stale query accessed current sources")

    with pytest.raises(InvalidRequest) as failure:
        await select_examples(
            accepted=store, ranker=None, request=request, current_loader=current_loader
        )
    assert failure.value.code == "examples.query.text_mismatch"
    selected = await select_examples(
        accepted=store,
        ranker=None,
        request=replace(request, query_text="exact"),
        current_loader=current_loader,
    )
    assert selected.reason == "no_accepted_examples"


@pytest.mark.asyncio
async def test_workflow_query_binding_rejects_before_database_access(monkeypatch):
    from MongoDBAPI import database_connector

    document = document_reference(
        project_id="rg", corpus_id="rg", document_id="q", revision="v1", text="exact"
    )
    database_reads = []

    async def database(_name):
        database_reads.append(_name)
        return object()

    monkeypatch.setattr(database_connector, "get_db", database)
    monkeypatch.setattr(
        runtime_inputs,
        "AcceptanceService",
        lambda _database, *, bounded_executor: AcceptedExamplesStore([], {}),
    )
    monkeypatch.setattr(
        runtime_inputs, "_runtime_corpus_source", lambda *_args: object()
    )
    kwargs = dict(
        branch="main",
        requests=(runtime_inputs.WorkflowExampleRequest("annotation", 1),),
        snapshot_sha256=SNAPSHOT,
        scope=ThreadScope(project_id="rg", owner_id="alice"),
        settings=ApplicationSettings(),
    )
    with pytest.raises(InvalidRequest) as failure:
        await runtime_inputs.load_workflow_examples(
            queries=((document, "changed"),), **kwargs
        )
    assert failure.value.code == "examples.query.text_mismatch"
    assert database_reads == []
    result = await runtime_inputs.load_workflow_examples(
        queries=((document, "exact"),), **kwargs
    )
    assert result["annotation"].reason == "no_accepted_examples"
    assert len(database_reads) == 1
