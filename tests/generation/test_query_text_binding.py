"""Caller query bindings reject stale text before accessing example records."""

from dataclasses import replace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.generation.examples import (
    ExampleSelectionRequest,
    select_examples,
)
from datamodel_workflow.core.text_references import document_reference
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
