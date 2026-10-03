"""An authenticated generic upload reaches the canonical checked recipe pipeline."""

import json
from importlib import resources

import httpx
import pytest
from fastapi import FastAPI
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV

from MongoDBAPI import database_connector
from datamodel_workflow.datamodel.snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel.snapshots.models import PinnedSource
from datamodel_workflow.http_transport import auth_routes
from datamodel_workflow.pipeline.models import PreparedRun
from datamodel_workflow.routes.corpus import create_corpus_router
from datamodel_workflow.routes.pipeline import create_pipeline_router
from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.runtime import (
    authentication,
    ontology_branches,
    pipeline_context,
    snapshots,
)
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.runtime.pipeline import PipelineRuntime
from datamodel_workflow.runtime.pipeline_storage import PipelineStore
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.threads.pipeline import PipelineWorker
from tests.pipeline.fixtures import EX, TBOX
from tests.support.pipeline_human_http import HumanHttpJourney, human_ports
from tests.support.snapshots import cached_resolver

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def generic_application(monkeypatch, database):
    """Inject local persistence and pinned source bytes at existing runtime ports."""

    async def collection(_database, name):
        return database[name]

    async def db(_database):
        return database

    monkeypatch.setattr(authentication, "get_collection", collection)
    monkeypatch.setattr(ontology_branches, "get_collection", collection)
    monkeypatch.setattr(database_connector, "get_db", db)
    account = authentication.prepare_registration(
        "historian", "historian@example.org", "fictional-corpus-password"
    )
    account.update(permission_level=2, email_verified=True)
    owner = str((await database.users.insert_one(account)).inserted_id)
    await database.ontology_branches.insert_one(
        {
            "branch_slug": "fictional",
            "branch_name": "Fictional",
            "github_branch": "fictional",
            "annotation_collection": "unused_annotations",
            "ontology_collection": "unused_ontologies",
        }
    )
    recipe = (
        resources.files("datamodel_workflow.generation")
        .joinpath("prompt_sets/annotation_recipe.yaml")
        .read_bytes()
    )
    files = {
        "model.ttl": TBOX.encode(),
        "guidelines.md": b"#### Label: Person\n",
        "annotation.yaml": recipe,
    }
    resolver = cached_resolver(
        tuple(
            PinnedSource(
                repository="HisQu/Fixture",
                commit_sha="a" * 40,
                path=path,
                content=content,
            )
            for path, content in files.items()
        )
    )
    assert resolver.source.cache.put_ref(
        "HisQu/Fixture",
        "commit",
        "a" * 40,
        commit_sha="a" * 40,
        etag=None,
        generation=0,
    )
    monkeypatch.setattr(snapshots, "get_snapshot_source", lambda: resolver.source)
    monkeypatch.setattr(
        pipeline_context, "get_snapshot_source", lambda: resolver.source
    )
    pinned = {"repository": "HisQu/Fixture", "ref_type": "commit", "ref_name": "a" * 40}
    settings = ApplicationSettings(
        project={
            "project_id": "harbor",
            "corpus_id": "fictional-documents",
            "corpus_adapter": "versioned",
        },
        workflow={"prompt_source": {**pinned, "path": "annotation.yaml"}},
        snapshot_catalog=SnapshotCatalog.model_validate(
            {
                "root_module_ids": ["core"],
                "modules": [
                    {
                        "module_id": "core",
                        "ontology_iri": EX + "ontology",
                        "tbox": {**pinned, "path": "model.ttl"},
                        "artifacts": [
                            {
                                "role": "guidelines",
                                "source": {**pinned, "path": "guidelines.md"},
                            }
                        ],
                    }
                ],
            }
        ),
    )
    runtime = PipelineRuntime(PipelineStore(database), settings, REGISTRY)

    async def factory():
        return runtime

    async def corpus():
        return installed_corpus_source(settings.project, database)

    access = CurrentCorpusAccess(settings, database)
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/auth")
    app.include_router(
        create_corpus_router(
            service_factory=corpus,
            policy=settings.project.corpus_policy,
            imports=settings.project.corpus_imports,
        )
    )
    app.include_router(
        create_pipeline_router(
            service_factory=factory,
            scope=thread_scope_dependency(
                project_id="harbor", corpus_policy=access.allows_read
            ),
        )
    )
    app.include_router(
        create_thread_router(
            project_id="harbor",
            service_factory=factory,
            check_branch=ontology_branches.resolve_branch_context,
            corpus_policy=access.allows_read,
        )
    )
    return app, runtime, owner


async def test_login_generic_upload_activation_recipe_review_accept_and_provenance(
    monkeypatch, disposable_mongo
):
    app, runtime, owner = await generic_application(monkeypatch, disposable_mongo)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        assert (await client.get("/api/corpus/records")).status_code == 401
        login = await client.post(
            "/auth/login",
            json={"login": "historian", "password": "fictional-corpus-password"},
        )
        assert login.status_code == 200
        client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
        document_id = "harbor-log/001"
        uploaded = await client.post(
            "/api/corpus/imports/upload",
            files={
                "file": (
                    "fictional.json",
                    json.dumps([{"id": document_id, "text": "Orin Vale"}]).encode(),
                    "application/json",
                )
            },
            data={
                "recipe": json.dumps(
                    {
                        "version": 1,
                        "format": "json",
                        "id_field": "id",
                        "text_fields": ["text"],
                    }
                ),
                "operation_id": "fictional-upload",
            },
        )
        assert uploaded.status_code == 201, uploaded.text
        preview = uploaded.json()
        activated = await client.post(
            f"/api/corpus/imports/{preview['import_id']}/activate",
            json={"expected_preview_sha256": preview["preview_sha256"]},
        )
        assert activated.status_code == 200 and activated.json()["state"] == "activated"
        source = await client.get(
            "/api/corpus/source", params={"document_id": document_id}
        )
        reference = source.json()["revision"]["document"]
        assert (
            reference["project_id"],
            reference["corpus_id"],
            reference["document_id"],
        ) == ("harbor", "fictional-documents", document_id)
        created = await client.post(
            "/api/threads",
            json={
                "thread_id": "generic-workflow",
                "recipe_id": "annotation",
                "recipe_source": {
                    "repository": "HisQu/Fixture",
                    "commit_sha": "a" * 40,
                    "path": "annotation.yaml",
                    "scope": "default",
                },
                "branch": "fictional",
                "document_ids": [document_id],
                "intent": "",
            },
        )
        assert created.status_code == 200, created.text
        body = {
            "thread_id": "generic-workflow",
            "expected_revision": created.json()["revision"],
            "recipe_id": "annotation",
            "document_ids": [document_id],
            "selection": {"provider": "test", "model": "test"},
        }
        response = await client.post("/api/runs/preview", json=body)
        assert response.status_code == 200, response.text
        frozen = PreparedRun.model_validate_json(response.content)
        initial = await runtime.store.get("generic-workflow", frozen.scope)
        assert initial.intent == initial.items[0].body.intent == ""
        assert (
            initial.recipe_source
            == initial.items[0].body.recipe_source
            == frozen.recipe.source
        )
        assert frozen.documents[0].document.model_dump(mode="json") == reference
        assert frozen.documents[0].text == "Orin Vale"
        started = await client.post(
            "/api/runs", json={**body, "expected_prepared_sha256": frozen.input_sha256}
        )
        assert started.status_code == 202, started.text
        current = await runtime.store.get("generic-workflow", frozen.scope)
        actual = await runtime.store.prepared_for(current)
        assert actual.input_sha256 == frozen.input_sha256
        journey = HumanHttpJourney(
            runtime,
            actual,
            None,
            client,
            {"_id": owner},
            thread_id=current.thread_id,
            scripted_reply='Header:\nEntities: [Person: "Orin Vale"]\nSubentries:',
        )
        journey.worker = PipelineWorker(runtime.store, human_ports(journey))
        annotated = await journey.advance()
        assert annotated.status == "paused" and annotated.pending_step_id == "review"
        assert (
            await journey.submit(
                "review",
                {"decision": "accept"},
                reason="Fictional source and exact spans checked",
            )
        ).status_code == 202
        assert (await journey.advance()).pending_step_id == "accept"
        assert (
            await journey.submit(
                "accept",
                {"operation_id": "fictional-accept"},
                reason="Accept this reviewed source annotation",
            )
        ).status_code == 202
        assert (await journey.advance()).status == "complete"
        accepted = await disposable_mongo.accepted_results.find_one({})
        assert accepted["documents"] == [reference] and accepted["owner_id"] == owner
        recording = await client.get("/api/runs/generic-workflow/recording")
        assert (
            recording.status_code == 200
            and recording.json()["prepared"]["documents"][0]["document"] == reference
        )
        annotation = annotated.checkpoints[0].result
        provenance = await client.get(
            f"/api/threads/generic-workflow/drafts/{annotation.reference.origin.item_id}/provenance",
            params={"revision": 1},
        )
        assert provenance.status_code == 200, provenance.text
        graph = Graph().parse(data=provenance.json()["content"], format="nt")
        label = (
            f"harbor/fictional-documents/{document_id}"
            f"@{reference['revision']}#{reference['text_sha256']}"
        )
        documents = tuple(graph.subjects(DCTERMS.identifier, Literal(label)))
        assert len(documents) == 1
        assert tuple(graph.subjects(PROV.wasDerivedFrom, documents[0]))
        assert tuple(graph.subjects(PROV.used, documents[0]))
