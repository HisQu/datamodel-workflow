"""An annotation slot holds one current accepted revision per document, idempotently."""

import json
from types import SimpleNamespace

import pytest

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.generation.context import AnnotationDraft
from datamodel_workflow.pipeline.kinds.installed import REGISTRY
from datamodel_workflow.runtime.pipeline_acceptance import PipelineAcceptance
from tests.pipeline.fixtures import prepared

pytest_plugins = ("tests.support.mongo",)


def annotations(value, valid=True):
    return REGISTRY.codec("annotations").encode(
        "annotate",
        AnnotationDraft.model_validate_json(
            json.dumps(
                {"header": [{"type": "Person", "value": value}], "subentries": []}
            )
        ),
        StageReport(valid=valid),
    )


@pytest.mark.integration
@pytest.mark.asyncio
async def test_repeated_and_competing_acceptance_keep_one_revision_per_operation(
    disposable_mongo,
):
    run = await prepared(REGISTRY, name="annotation")
    accept = PipelineAcceptance(
        disposable_mongo,
        run,
        branch="main",
        thread_id="thread",
        access=SimpleNamespace(settings=None),
    )
    first, second = annotations("Alice"), annotations("Alice Smith")
    receipt = await accept(first, "owner", "op-1")
    assert await accept(first, "owner", "op-1") == receipt
    with pytest.raises(InvalidRequest) as conflict:
        await accept(second, "owner", "op-1")
    assert conflict.value.code == "pipeline.accept_operation_conflict"
    await accept(second, "owner", "op-2")
    rows = await disposable_mongo["accepted_results"].find({}).to_list(length=10)
    assert [(row["revision"], row["receipt"]["operation_id"]) for row in rows] == [
        (2, "op-2")
    ]
    assert await disposable_mongo["acceptance_operations"].count_documents({}) == 2
    with pytest.raises(InvalidRequest) as invalid:
        await accept(annotations("Bob", valid=False), "owner", "op-3")
    assert invalid.value.code == "pipeline.accept_invalid"
    with pytest.raises(InvalidRequest):
        await accept(first, "intruder", "op-4")
    assert await disposable_mongo["acceptance_operations"].count_documents({}) == 2
