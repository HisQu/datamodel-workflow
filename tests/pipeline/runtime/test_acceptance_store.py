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


@pytest.mark.integration
@pytest.mark.asyncio
async def test_annotation_head_replaces_source_and_snapshot_but_retains_receipts(
    disposable_mongo,
):
    from datamodel_workflow.core.scopes import ThreadScope
    from tests.pipeline.fixtures import source_document

    first_run = await prepared(REGISTRY, name="annotation")
    source = source_document()
    revised = source.document.model_copy(update={"revision": "v2"})
    next_run = first_run.model_copy(
        update={
            "run_id": "next-run",
            "documents": (source.model_copy(update={"document": revised}),),
            "snapshot": first_run.snapshot.model_copy(
                update={"closure_sha256": "b" * 64}
            ),
        }
    )

    def acceptance(run, branch="main"):
        return PipelineAcceptance(
            disposable_mongo,
            run,
            branch=branch,
            thread_id="thread",
            access=SimpleNamespace(settings=None),
        )

    old = await acceptance(first_run)(annotations("Alice"), "owner", "old")
    new = await acceptance(next_run)(annotations("Alice Smith"), "owner", "new")
    rows = await disposable_mongo["accepted_results"].find({}).to_list(length=10)
    assert len(rows) == 1
    assert rows[0]["revision"] == 2
    assert rows[0]["documents"] == [revised.model_dump(mode="json")]
    assert rows[0]["snapshot_sha256"] == "b" * 64
    assert rows[0]["receipt"] == new.model_dump(mode="json")
    journal = (
        await disposable_mongo["acceptance_operations"].find({}).to_list(length=10)
    )
    assert len(journal) == 2
    assert journal[0]["receipt"] == old.model_dump(mode="json")
    assert journal[0]["documents"] == [source.document.model_dump(mode="json")]
    assert journal[0]["snapshot_sha256"] == first_run.snapshot.closure_sha256
    with pytest.raises(InvalidRequest) as conflict:
        await acceptance(first_run, "other")(annotations("Alice"), "owner", "old")
    assert conflict.value.code == "pipeline.accept_operation_conflict"
    foreign = next_run.model_copy(
        update={"scope": ThreadScope(project_id="other", owner_id="owner")}
    )
    with pytest.raises(InvalidRequest) as conflict:
        await acceptance(foreign)(annotations("Alice"), "owner", "foreign")
    assert conflict.value.code == "pipeline.accept_document_scope"
