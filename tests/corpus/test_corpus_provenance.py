"""Source correction and activation facts retain the existing HTTP scope rules."""

import json

import pytest
from rdflib import Graph
from rdflib.namespace import PROV, RDF

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.corpus.imports.inputs import ImportLimits
from datamodel_workflow.runtime.corpus.imports.service import ImportService
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from tests.support.corpus import corpus_client

pytest_plugins = ("tests.support.mongo",)
EDITOR = {"x-owner": "alice", "x-level": "1"}


def graph(response):
    assert response.status_code == 200, response.text
    assert utf8_sha256(response.json()["content"]) == response.json()["sha256"]
    return Graph().parse(data=response.json()["content"], format="nt")


@pytest.mark.integration
@pytest.mark.asyncio
async def test_correction_actual_author_parent_and_current_read_grant(disposable_mongo):
    policy = CorpusPolicy(read_user_ids=("alice", "reader"), edit_user_ids=("alice",))
    config = ProjectConfig(
        project_id="archive",
        corpus_id="sources",
        corpus_adapter="versioned",
        corpus_policy=policy,
    )
    service = installed_corpus_source(config, disposable_mongo)
    await service.repository.ensure_indexes()
    first = await service.save(
        "record",
        sections=("private original",),
        expected_revision=None,
        operation_id="first",
        author_id="alice",
        reason="private reason",
    )
    second = await service.save(
        "record",
        sections=("private corrected",),
        expected_revision=first.document.revision,
        operation_id="second",
        author_id="alice",
        reason="private reason",
    )
    params = {"document_id": "record", "revision": second.document.revision}
    async with corpus_client(disposable_mongo, config) as client:
        path = "/api/corpus/source/provenance"
        response = await client.get(path, params=params)
        projected = graph(response)
        assert len(list(projected.triples((None, PROV.wasRevisionOf, None)))) == 1
        assert len(list(projected.subjects(RDF.type, PROV.Person))) == 1
        assert not list(projected.triples((None, PROV.hadPlan, None)))
        assert "private" not in response.json()["content"]
        assert (await client.get(path, params=params)).json() == response.json()
        assert (
            await client.get(path, params=params, headers={"x-owner": "bob"})
        ).status_code == 403
        assert (
            await client.get(path, params={**params, "document_id": "other"})
        ).status_code == 404
    denied = config.model_copy(
        update={"corpus_policy": CorpusPolicy(read_user_ids=("alice",))}
    )
    async with corpus_client(disposable_mongo, denied) as client:
        assert (
            await client.get("/api/corpus/source/provenance", params=params)
        ).status_code == 403
    async with corpus_client(
        disposable_mongo, config.model_copy(update={"corpus_id": "other"})
    ) as client:
        assert (
            await client.get("/api/corpus/source/provenance", params=params)
        ).status_code == 404
    await disposable_mongo.corpus_revisions.update_one(
        {"document.revision": second.document.revision},
        {"$set": {"sections": ["tampered private text"]}},
    )
    async with corpus_client(disposable_mongo, config) as client:
        corrupt = await client.get("/api/corpus/source/provenance", params=params)
        assert corrupt.status_code == 500
        assert "tampered private" not in corrupt.text


@pytest.mark.integration
@pytest.mark.asyncio
async def test_activation_only_committed_receipt_private_owner_and_hash(
    disposable_mongo,
):
    config = ProjectConfig(
        project_id="archive", corpus_id="sources", corpus_adapter="versioned"
    )
    service = installed_corpus_source(config, disposable_mongo)
    await ImportService(service.repository, ImportLimits()).ensure_indexes()
    raw = json.dumps([{"id": "record", "text": "private imported source"}]).encode()
    async with corpus_client(disposable_mongo, config) as client:
        upload = await client.post(
            "/api/corpus/imports/upload",
            headers=EDITOR,
            files={"file": ("private-location.json", raw, "application/json")},
            data={
                "operation_id": "upload",
                "recipe": json.dumps(
                    {
                        "version": 1,
                        "format": "json",
                        "id_field": "id",
                        "text_fields": ["text"],
                    }
                ),
            },
        )
        assert upload.status_code == 201, upload.text
        preview = upload.json()
        path = f"/api/corpus/imports/{preview['import_id']}/provenance"
        assert (await client.get(path, headers=EDITOR)).status_code == 404
        activate = await client.post(
            path.removesuffix("provenance") + "activate",
            headers=EDITOR,
            json={"expected_preview_sha256": preview["preview_sha256"]},
        )
        assert activate.status_code == 200, activate.text
        response = await client.get(path, headers=EDITOR)
        projected = graph(response)
        assert len(list(projected.subjects(RDF.type, PROV.Person))) == 1
        assert list(projected.triples((None, PROV.generatedAtTime, None)))
        assert not list(projected.triples((None, PROV.hadPlan, None)))
        assert "private" not in response.json()["content"]
        assert (await client.get(path, headers=EDITOR)).json() == response.json()
        assert (
            await client.get(path, headers={"x-owner": "bob", "x-level": "1"})
        ).status_code == 404
        assert (await client.get(path)).status_code == 403
        await disposable_mongo.corpus_import_receipts.update_one(
            {"_id": preview["import_id"]}, {"$set": {"preview_sha256": "0" * 64}}
        )
        corrupt = await client.get(path, headers=EDITOR)
        assert corrupt.status_code == 500
        assert "private" not in corrupt.text
