"""Installed source capture retries without modifying accepted questions or originals."""

import json
from types import SimpleNamespace

import pytest

from datamodel_workflow.runtime.settings.deployment import load_database_settings
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.datamodel.design.proposals import CQProposal
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.runtime.pipeline_acceptance import PipelineAcceptance
from datamodel_workflow.steps.kinds.installed import REGISTRY
from tests.pipeline.fixtures import plan_response, prepared, source_document

pytest_plugins = ("tests.support.mongo",)


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("interruption", ["candidate", "head", "activated", "cleared"])
async def test_source_bootstrap_retry_preserves_originals_and_accepted_cqs(
    disposable_mongo,
    interruption,
):
    source = source_document("10100001")
    reference = source.document.model_copy(
        update={
            "project_id": "rg",
            "corpus_id": "rg",
            "revision": utf8_sha256(source.text),
        }
    )
    source = SourceDocument(
        source_id=source.source_id,
        document=reference,
        text=source.text,
        segments=tuple(
            s.model_copy(update={"document": reference}) for s in source.segments
        ),
    )
    value = await prepared(
        REGISTRY,
        "cq_shacl",
        documents=(source,),
        scope=ThreadScope(project_id="rg", owner_id="owner"),
    )
    questions = REGISTRY.codec("cqs").encode(
        "cq",
        CQProposal.model_validate_json(
            json.dumps({"questions": plan_response()["questions"]})
        ),
        StageReport(valid=True),
    )
    accept = PipelineAcceptance(
        disposable_mongo,
        value,
        branch="main",
        thread_id="questions",
        access=SimpleNamespace(settings=None),
    )
    receipt = await accept(questions, "owner", "accepted-cqs")
    raw = disposable_mongo[load_database_settings().raw_collection]
    await raw.insert_many(
        [
            {"_id": "first", "id": "10100001", "header": source.text, "subentries": []},
            {
                "_id": "second",
                "id": "10100002",
                "header": "Bob",
                "subentries": ["Exact entry"],
            },
        ]
    )
    await disposable_mongo["annotations"].insert_one(
        {"_id": "unreviewed", "text": "Original annotation"}
    )
    protected = (
        raw,
        disposable_mongo["annotations"],
        accept.accepted,
        accept.operations,
        disposable_mongo["dmw_snapshot_blobs"],
    )
    before = [
        await collection.find({}).sort("_id", 1).to_list(10) for collection in protected
    ]
    corpus = installed_corpus_source(ProjectConfig(), disposable_mongo)
    await corpus.repository.ensure_indexes()

    def fail(step):
        if step == interruption:
            raise RuntimeError("Interrupted source capture")

    corpus.repository.after_step = fail
    with pytest.raises(RuntimeError, match="Interrupted source capture"):
        await corpus.read_current_many(("10100001", "10100002"))
    corpus = installed_corpus_source(ProjectConfig(), disposable_mongo)
    captured = await corpus.read_current_many(("10100001", "10100002"))
    assert await corpus.read_current_many(tuple(captured)) == captured
    assert (await corpus.current("10100001")).document == reference
    assert captured["10100002"].sections == ("Bob", "Exact entry")
    assert await accept(questions, "owner", "accepted-cqs") == receipt
    assert before == [
        await collection.find({}).sort("_id", 1).to_list(10) for collection in protected
    ]
    assert await disposable_mongo["corpus_heads"].count_documents({}) == 2
    assert await disposable_mongo["corpus_revisions"].count_documents({}) == 2
    assert await accept.accepted.count_documents({}) == 1
