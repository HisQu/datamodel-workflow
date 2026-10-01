"""Synthetic engineering proof of shared orchestration, never scientific approval.

The equipment domain and every reviewer action below are fictional test inputs.
Only external model completion and Git transport are replaced; source revisions,
prepared identities, queue execution, review and publication journals are real.
"""

from __future__ import annotations

import asyncio
import json

import pytest
import yaml
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.routes.thread_dependencies import ExtractionPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadServices
from datamodel_workflow.routes.thread_dependencies import ThreadSources

from fastapi import FastAPI, Header
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import ASGITransport, AsyncClient, Request, Response
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, PROV, RDF

from datamodel_workflow.application_settings import (
    ApplicationSettings,
    load_application_settings,
)
from datamodel_workflow.assertion_provenance import OA
from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactRequest,
    ModuleRequest,
    PinnedSource,
    SourceRequest,
)
from datamodel_workflow.extraction.config import ExtractionConfig
from datamodel_workflow.extraction.engine import run_extraction
from datamodel_workflow.extraction.output import encode_extraction_result
from datamodel_workflow.extraction.release import AcceptedExtractionRef
from datamodel_workflow.export.repository import ExportRepository
from datamodel_workflow.export.service import ExportService
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    CheckpointPersistence,
    PreparedModellingRun,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import encode_modelling_result
from datamodel_workflow.generation.prompts import PromptSource, bundled_modelling_prompt
from datamodel_workflow.generation.starters import build_starters
from datamodel_workflow.knowledge.config import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.runtime.corpus.sources import installed_corpus_source
from datamodel_workflow.provenance import (
    PROVENANCE_SERIALIZER_SHA256,
    PROVENANCE_SERIALIZER_VERSION,
    PROVENANCE_TERM_ROLES,
    identity_iri,
)
from datamodel_workflow.publishing.operations import MongoPublicationOperations
from datamodel_workflow.routes.thread_contracts import thread_scope_dependency
from datamodel_workflow.routes.thread_publishing import create_publishing_router
from datamodel_workflow.routes.threads import create_thread_router
from datamodel_workflow.runtime import inputs as runtime_inputs
from datamodel_workflow.runtime import modelling as modelling_runtime
from datamodel_workflow.runtime import (
    extraction as extraction_runtime,
    extraction_publication,
)
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.config import (
    ModellingConfig,
    WorkerPolicy,
    WorkflowConfig,
)
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.extraction.prepared import PreparedExtractionRun
from datamodel_workflow.threads.worker import ThreadWorker
from datamodel_workflow.validation.cq import evaluate_cq
import datamodel_workflow.validation.identity as validation_identity
from tests.support.snapshots import cached_resolver
from tests.support.extraction import PROMPT as EXTRACTION_PROMPT
from tests.support.extraction import provenance_schema_input

pytest_plugins = ("tests.support.mongo",)

PROJECT = "maintenance-engineering-fixture"
CORPUS = "fictional-equipment-log"
OWNER = "synthetic-reviewer"
REPOSITORY = "HisQu/EngineeringFixture"
COMMIT = "a" * 40
RELEASE_COMMIT = "c" * 40
NAMESPACE = "https://engineering.example.test/equipment#"
DOCUMENT_ID = "maintenance/2026:pump-P-17"
TEXT = "Pump P-17 is equipment."
PROVENANCE_ONTOLOGY = "https://engineering.example.test/provenance"


def _configured_domain():
    """Build a versioned source and frozen snapshot for a second research domain."""

    def request(path: str) -> SourceRequest:
        return SourceRequest(REPOSITORY, "commit", COMMIT, path)

    source = PromptSource(
        repository=REPOSITORY,
        commit_sha=COMMIT,
        path="workflows/model.yaml",
        scope="default",
    )
    starter = next(
        item
        for item in build_starters(source, bundled_modelling_prompt())
        if item.id == "rg_cq_shacl_v1"
    )
    recipe = starter.prompt_set.model_copy(update={"id": "maintenance_composed_v1"})
    prompt = yaml.safe_dump(recipe.model_dump(mode="json"), sort_keys=False)
    ontology = (
        f"@prefix eq: <{NAMESPACE}> .\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        f"eq: a owl:Ontology ; owl:imports <{PROVENANCE_ONTOLOGY}> . "
        'eq:Equipment a owl:Class ; rdfs:label "Equipment" .'
    )
    vocabulary = (
        f"<{PROVENANCE_ONTOLOGY}> a <{OWL.Ontology}> .\n"
        + provenance_schema_input().content.decode()
    )
    contents = {
        "equipment/core.ttl": ontology,
        "equipment/shapes.ttl": "@prefix sh: <http://www.w3.org/ns/shacl#> .",
        "equipment/cqs.json": json.dumps(
            {"schema_version": 1, "module_id": "equipment", "cqs": []}
        ),
        "equipment/guidelines.md": "Use explicit equipment types only; this is fictional engineering test data.",
        source.path: prompt,
        "provenance/schema.ttl": vocabulary,
        "workflows/extract.yaml": EXTRACTION_PROMPT.replace(
            "extract_v1", "equipment_extract_v1"
        ),
        "extraction/policy.json": json.dumps(
            {
                "version": 1,
                "mode": "reviewed_only",
                "review_revision": "synthetic-policy-review",
                "validation_scope": "corpus",
            }
        ),
        "extraction/provenance.json": json.dumps(
            {
                "version": 1,
                "revision": "synthetic-symbolic-contract",
                "serializer": PROVENANCE_SERIALIZER_VERSION,
                "serializer_sha256": PROVENANCE_SERIALIZER_SHA256,
                "term_roles": PROVENANCE_TERM_ROLES,
            }
        ),
    }
    sources = [
        PinnedSource(
            repository=REPOSITORY,
            commit_sha=COMMIT,
            path=path,
            content=content.encode("utf-8"),
        )
        for path, content in contents.items()
    ]
    resolver = cached_resolver(sources)
    assert resolver.cache.put_ref(
        REPOSITORY, "commit", COMMIT, commit_sha=COMMIT, etag=None, generation=0
    )
    project = ProjectConfig(
        project_id=PROJECT,
        corpus_id=CORPUS,
        corpus_adapter="versioned",
        corpus_policy=CorpusPolicy(
            read_user_ids=(OWNER, "other-reviewer"), edit_user_ids=(OWNER,)
        ),
    )
    settings = ApplicationSettings(
        project=project,
        snapshot_catalog=SnapshotCatalog(
            root_module_ids=("equipment",),
            modules=(
                ModuleRequest(
                    "equipment",
                    NAMESPACE,
                    request("equipment/core.ttl"),
                    tuple(
                        ArtifactRequest(role, request(path))
                        for role, path in (
                            ("shapes", "equipment/shapes.ttl"),
                            ("cqs", "equipment/cqs.json"),
                            ("guidelines", "equipment/guidelines.md"),
                        )
                    ),
                ),
                ModuleRequest(
                    "provenance", PROVENANCE_ONTOLOGY, request("provenance/schema.ttl")
                ),
            ),
        ),
        workflow=WorkflowConfig(
            feedback_limit=0,
            request_token_budget=100_000,
            knowledge=KnowledgeConfig(
                modules=(
                    ModuleOwnership(
                        module_id="equipment",
                        ontology_iri=NAMESPACE,
                        repository=REPOSITORY,
                        path="equipment/core.ttl",
                        owned_namespaces=(NAMESPACE,),
                    ),
                )
            ),
            modelling=ModellingConfig(
                target_module_id="equipment",
                prompt_source=request(source.path),
                target_shapes_path="equipment/shapes.ttl",
                target_cqs_path="equipment/cqs.json",
            ),
            extraction=ExtractionConfig(
                prompt_source=request("workflows/extract.yaml"),
                acceptance_policy_source=request("extraction/policy.json"),
                provenance_mapping_source=request("extraction/provenance.json"),
            ),
        ),
    )
    return settings, resolver, contents


class _OfflineGit:
    """External Git transport only; published bytes remain available at exact commit."""

    def __init__(self, contents):
        self.current = COMMIT
        self.files = {
            path: content.encode("utf-8") for path, content in contents.items()
        }
        self.tags: dict[str, str] = {}
        self.commits = 0

    def head(self, repository, branch):
        assert (repository, branch) == (REPOSITORY, "proposal")
        return self.current

    def commit(self, candidate, files, commit_time):
        assert candidate.project_id == PROJECT and candidate.owner_id == OWNER
        assert candidate.expected_head == self.current == COMMIT
        assert commit_time
        self.files.update(files)
        self.commits += 1
        return RELEASE_COMMIT

    def advance(self, repository, branch, commit):
        assert self.head(repository, branch) == COMMIT and commit == RELEASE_COMMIT
        self.current = commit

    def tag(self, repository, tag):
        assert repository == REPOSITORY
        return self.tags.get(tag)

    def create_tag(self, repository, tag, commit):
        assert repository == REPOSITORY and commit == self.current
        self.tags[tag] = commit

    def read_ref(self, url, _headers):
        assert url.startswith(
            f"https://api.github.com/repos/{REPOSITORY}/git/ref/tags/"
        )
        tag = url.rsplit("/", 1)[1]
        return Response(
            200,
            json={"object": {"sha": self.tags[tag], "type": "commit"}},
            request=Request("GET", url),
        )


async def _model_worker(service, prepared):
    source = prepared.inputs.evidence.sources[0]
    evidence = [
        {
            "subject_iri": NAMESPACE + "pump-P-17",
            "predicate_iri": str(RDF.type),
            "object": {"kind": "uri", "value": NAMESPACE + "Equipment"},
            "source_id": source.source_id,
            "segment_id": "header",
            "start": 0,
            "end": 9,
            "quote": "Pump P-17",
            "basis": "explicit",
        }
    ]
    proposals = [
        {
            "summary": "Fictional equipment inventory.",
            "questions": [
                {
                    "id": "equipment",
                    "question": "Is equipment recorded?",
                    "rationale": "The synthetic request asks for equipment.",
                },
                {
                    "id": "equipment_any",
                    "question": "Does the fictional corpus contain equipment?",
                    "rationale": "Exercise the checked prospective dataset.",
                    "scope": "corpus",
                },
            ],
        },
        {
            "summary": "Equipment vocabulary.",
            "tbox": prepared.inputs.target.base.modules[0].content.decode(),
        },
        {
            "summary": "Exact fictional equipment type.",
            "abox": f"<{NAMESPACE}pump-P-17> a <{NAMESPACE}Equipment> .",
            "evidence": evidence,
        },
        {
            "summary": "Proposed fictional equipment requirement.",
            "shapes": (
                f"@prefix eq: <{NAMESPACE}> . @prefix sh: <http://www.w3.org/ns/shacl#> . "
                "eq:EquipmentShape a sh:NodeShape ; sh:targetClass eq:Equipment ."
            ),
        },
        {
            "summary": "Fictional equipment model.",
            "queries": [
                {
                    "question_id": question,
                    "query": f"ASK {{ ?item a <{NAMESPACE}Equipment> }}",
                }
                for question in ("equipment", "equipment_any")
            ],
        },
    ]
    calls = []

    async def execute(payload, context):
        assert isinstance(payload, PreparedModellingRun)
        frozen = payload
        adapter = MockAdapter(
            [
                CompletionResponse(
                    message=Message(role="assistant", content=json.dumps(item))
                )
                for item in proposals
            ]
        )
        async with CompletionService(adapter) as completion:
            result = await run_modelling(
                frozen,
                execution=ProviderExecution(completion),
                checkpoint=CheckpointPersistence(
                    run_id=context.attempt_id, on_checkpoint=context.on_checkpoint
                ),
                bounded_executor=run_bounded,
            )
        calls.extend(adapter.requests)
        output = encode_modelling_result(frozen, result)
        return output.model_dump(mode="json"), output.report.valid

    worker = ThreadWorker(service.queue, execute, policy=service.policy)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)
    assert len(calls) == 5
    assert "Is equipment recorded?" in str(calls[-1].messages)


async def _extraction_worker(service, *, present: bool):
    """Only the external completion is fictional; frozen checking/worker stay real."""

    async def execute(payload, _context):
        assert isinstance(payload, PreparedExtractionRun)
        prepared = payload
        evidence = (
            [
                {
                    "subject_iri": NAMESPACE + "pump-P-17",
                    "predicate_iri": str(RDF.type),
                    "object": {"kind": "uri", "value": NAMESPACE + "Equipment"},
                    "source_id": prepared.source.source_id,
                    "segment_id": "header",
                    "start": 0,
                    "end": 9,
                    "quote": "Pump P-17",
                    "basis": "explicit",
                }
            ]
            if present
            else []
        )
        reply = {
            "summary": "Synthetic equipment present."
            if present
            else "Synthetic empty inventory.",
            "abox": f"<{NAMESPACE}pump-P-17> a <{NAMESPACE}Equipment> ."
            if present
            else "",
            "evidence": evidence,
        }
        adapter = MockAdapter(
            [
                CompletionResponse(
                    message=Message(role="assistant", content=json.dumps(reply))
                )
            ]
        )
        async with CompletionService(adapter) as completion:
            result = await run_extraction(
                prepared, service=completion, bounded_executor=run_bounded
            )
        assert len(adapter.requests) == 1
        output = encode_extraction_result(prepared, result)
        return output.model_dump(mode="json"), output.report.valid

    worker = ThreadWorker(service.queue, execute, policy=service.policy)
    await worker.recover()
    await worker.run(stop=asyncio.Event(), until_idle=True)


class _OfflineGraphStore:
    """External immutable-graph transport with real shared CQ evaluation."""

    configuration_sha256 = "e" * 64

    def __init__(self):
        self.graphs = {}
        self.writes = 0

    def close(self):
        pass

    async def replace(self, graph):
        self.graphs[graph.descriptor.graph_iri] = graph.content
        self.writes += 1

    async def check_cq(self, cq, graph_iri, policy):
        return evaluate_cq(
            cq, self.graphs[graph_iri].decode(), policy, bounded_executor=run_bounded
        )[0]


def _assert_provenance_vocabulary(graph):
    registered = set(PROVENANCE_TERM_ROLES.values())
    emitted = {str(predicate) for predicate in graph.predicates()}
    emitted.update(str(value) for value in graph.objects(None, RDF.type))
    emitted.update(
        str(value.datatype)
        for value in graph.objects()
        if isinstance(value, Literal) and value.datatype
    )
    assert emitted <= registered


@pytest.mark.integration
@pytest.mark.asyncio
async def test_second_project_composes_releases_extracts_and_exports_exact_offline_bytes(
    disposable_mongo, monkeypatch, tmp_path
):
    settings, resolver, contents = _configured_domain()
    policy_file = tmp_path / "equipment-project.yml"
    policy_file.write_text(
        yaml.safe_dump({"project": settings.project.model_dump(mode="json")}),
        encoding="utf-8",
    )
    settings = load_application_settings(
        overrides=settings.model_dump(exclude={"project"}),
        environ={},
        config_files=[policy_file],
    )
    from MongoDBAPI import database_connector

    async def database(_name):
        return disposable_mongo

    monkeypatch.setattr(database_connector, "get_db", database)
    monkeypatch.setattr(
        modelling_runtime, "get_snapshot_source", lambda: resolver.source
    )
    monkeypatch.setattr(
        extraction_runtime, "get_snapshot_source", lambda: resolver.source
    )
    monkeypatch.setattr(
        extraction_publication, "get_snapshot_source", lambda: resolver.source
    )
    source = installed_corpus_source(settings.project, disposable_mongo)
    await source.repository.ensure_indexes()
    revision = await source.repository.save(
        source.scope,
        DOCUMENT_ID,
        sections=(TEXT,),
        expected_revision=None,
        operation_id="fictional-equipment-source",
        author_id=OWNER,
        reason="synthetic engineering proof",
    )
    policy = WorkerPolicy(poll_seconds=0.01)
    service = ThreadService(
        ThreadRepository(disposable_mongo),
        AcceptanceService(disposable_mongo, bounded_executor=run_bounded),
        policy=policy,
    )
    await service.acceptance.ensure_indexes()
    await disposable_mongo["fixture_branches"].insert_one(
        {"branch_slug": "proposal", "latest_version": None}
    )
    operations = MongoPublicationOperations(
        disposable_mongo, registry_collection="fixture_branches"
    )
    git = _OfflineGit(contents)

    async def factory():
        return service

    async def branch(selected):
        assert selected == "proposal"

    async def authorized(x_owner: str = Header(default=OWNER)):
        return {"_id": x_owner}

    async def documents(ids, scope):
        return await runtime_inputs.load_thread_references(ids, scope, settings)

    async def prepare_model(request, *, scope):
        return await modelling_runtime.prepare_modelling_request(
            request, scope=scope, settings=settings
        )

    async def annotation(*_args):
        raise AssertionError(
            "No annotation variant is needed for the equipment domain."
        )

    async def frozen_sources(_service, scope, refs):
        access = runtime_inputs.CurrentCorpusAccess(settings, disposable_mongo)
        await access.require_frozen_sources(scope.owner_id, refs)

    service.acceptance.check_sources = frozen_sources

    async def candidate(scope):
        return await extraction_runtime.prepare_extraction_candidate(settings, scope)

    async def prepare_extract(
        scope,
        selected,
        document_id,
        intent,
        selection,
        *,
        mapping_recipe=None,
        output_choice=None,
    ):
        assert mapping_recipe is None
        return await extraction_runtime.prepare_extraction_request(
            settings,
            scope,
            selected,
            document_id,
            intent,
            selection,
            output_choice=output_choice,
        )

    async def prepare_publication(
        selected_service, scope, operation_id, selected_branch
    ):
        return await extraction_publication.prepare_published_extraction(
            settings,
            selected_service,
            scope,
            operation_id,
            selected_branch,
            check_frozen_sources=frozen_sources,
        )

    async def prepare_released(
        scope,
        release_sha256,
        document_id,
        intent,
        selection,
        *,
        branch,
        output_choice=None,
    ):
        return await extraction_runtime.prepare_released_extraction_request(
            settings,
            scope,
            release_sha256,
            document_id,
            intent,
            selection,
            branch=branch,
            output_choice=output_choice,
        )

    sink = _OfflineGraphStore()
    export_repository = ExportRepository(disposable_mongo)
    await export_repository.ensure_indexes()
    exports = ExportService(
        export_repository,
        load_accepted=service.acceptance.load_accepted_extraction,
        destination=lambda identifier, _scope: (
            sink if identifier == "offline-fixture" else None
        ),
        bounded_executor=run_bounded,
    )

    async def export_factory():
        return exports

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = authorized
    app.include_router(
        create_publishing_router(
            bounded_executor=run_bounded,
            scope=thread_scope_dependency(
                project_id=PROJECT, corpus_policy=settings.project.corpus_policy
            ),
            service_factory=factory,
            check_branch=branch,
            repository=REPOSITORY,
            git=git,
            operations_factory=lambda _service: operations,
            check_frozen_sources=frozen_sources,
        ),
        prefix="/api/threads",
    )
    app.include_router(
        create_thread_router(
            project_id=PROJECT,
            export_service_factory=export_factory,
            services=ThreadServices(
                service_factory=factory,
                check_branch=branch,
                corpus_policy=settings.project.corpus_policy,
                check_frozen_sources=frozen_sources,
            ),
            preparations=ThreadPreparations(
                annotation=annotation, modelling=prepare_model
            ),
            extraction=ExtractionPreparations(
                candidate=candidate,
                run=prepare_extract,
                released=prepare_released,
                published=prepare_publication,
            ),
            sources=ThreadSources(corpus_id=CORPUS, load_documents=documents),
        )
    )

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        created = await client.post(
            "/api/threads/intents",
            json={
                "thread_id": "equipment-model",
                "task": "datamodel",
                "branch": "proposal",
                "document_ids": [DOCUMENT_ID],
                "intent": "Identify equipment in the fictional log.",
            },
        )
        assert created.status_code == 201, created.text
        body = {
            "expected_revision": created.json()["revision"],
            "selection": {"provider": "test", "model": "test"},
            "document_ids": [DOCUMENT_ID],
            "intent_item_id": "equipment-model:initial",
        }
        preview = await client.post(
            "/api/threads/equipment-model/model-preview", json=body
        )
        assert preview.status_code == 200, preview.text
        assert (
            await disposable_mongo.thread_items.count_documents({"type": "attempt"})
            == 0
        )
        stale_preview = await client.post(
            "/api/threads/equipment-model/model",
            json={
                **body,
                "expected_prepared_sha256": "0" * 64,
            },
        )
        assert stale_preview.status_code == 409, stale_preview.text
        assert (
            await disposable_mongo.thread_items.count_documents({"type": "attempt"})
            == 0
        )
        queued = await client.post(
            "/api/threads/equipment-model/model",
            json={
                **body,
                "expected_prepared_sha256": preview.json()["prepared_input_sha256"],
            },
        )
        assert queued.status_code == 202, queued.text
        queued_thread = await service.repository.get(
            "equipment-model",
            ThreadScope(project_id=PROJECT, owner_id=OWNER),
        )
        prepared = await service.repository.prepared_for(queued_thread)
        assert isinstance(prepared, PreparedModellingRun)
        assert prepared.inputs.scope.project_id == PROJECT
        assert prepared.inputs.evidence.sources[0].document == revision.document
        assert [stage.parser for stage in prepared.resolved_workflow.stages] == [
            "plan",
            "tbox",
            "abox",
            "shacl",
            "model",
        ]
        await _model_worker(service, prepared)
        current = (await client.get("/api/threads/equipment-model")).json()
        assert current["status"] == "needs_review", current
        draft = current["current_draft"]
        publication_request = {
            "expected_revision": current["revision"],
            "draft_item_id": draft["item_id"],
            "draft_revision": draft["revision"],
            "expected_head_sha": COMMIT,
            "shapes_review_revision": "synthetic-shape-review",
            "reviewed_cqs": [
                {
                    "question_id": question,
                    "reviewed_revision": "synthetic-cq-review",
                    "ask": True,
                }
                for question in ("equipment", "equipment_any")
            ],
        }
        unreviewed = await client.post(
            "/api/threads/equipment-model/publication/prepare", json=publication_request
        )
        assert unreviewed.status_code == 409, unreviewed.text
        assert git.commits == 0
        reviewed = await client.post(
            "/api/threads/equipment-model/review",
            json={
                "expected_revision": current["revision"],
                "draft_item_id": draft["item_id"],
                "draft_revision": draft["revision"],
                "decision": "reviewed",
            },
        )
        assert reviewed.status_code == 200, reviewed.text
        publication_request["expected_revision"] = reviewed.json()["revision"]
        publication = await client.post(
            "/api/threads/equipment-model/publication/prepare", json=publication_request
        )
        assert publication.status_code == 200, publication.text
        published = await client.post(
            "/api/threads/equipment-model/publish",
            json={
                **{
                    key: publication_request[key]
                    for key in (
                        "expected_revision",
                        "draft_item_id",
                        "draft_revision",
                        "expected_head_sha",
                    )
                },
                "acknowledgement_sha256": publication.json()["acknowledgement_sha256"],
                "operation_id": "synthetic-equipment-publication",
                "version": "1.0.0",
            },
        )
        assert published.status_code == 200, published.text
        assert published.json()["commit_sha"] == RELEASE_COMMIT
        assert git.tags == {"proposal_v1.0.0": RELEASE_COMMIT}
        assert git.commits == 1
        operation = await disposable_mongo.publication_operations.find_one(
            {"_id": "synthetic-equipment-publication"}
        )
        assert operation["project"] == PROJECT and operation["owner"] == OWNER
        assert operation["tag_created"] and operation["latest_updated"]
        for path, content in publication.json()["owned_source_review"].items():
            assert git.files[path] == content.encode("utf-8")
        provenance = await client.get(
            f"/api/threads/equipment-model/drafts/{draft['item_id']}/provenance",
            params={"revision": draft["revision"]},
        )
        assert provenance.status_code == 200, provenance.text
        graph = Graph().parse(data=provenance.json()["content"], format="nt")
        _assert_provenance_vocabulary(graph)
        assert (None, PROV.wasGeneratedBy, None) in graph
        source_entity = identity_iri(
            PROJECT, "entity:document", revision.document.model_dump(mode="json")
        )
        assertions = tuple(graph.subjects(RDF.subject, URIRef(NAMESPACE + "pump-P-17")))
        assert assertions
        for assertion in assertions:
            assert (assertion, RDF.object, URIRef(NAMESPACE + "Equipment")) in graph
            assert (assertion, PROV.wasDerivedFrom, source_entity) in graph
            action = graph.value(assertion, PROV.wasGeneratedBy)
            assert (action, PROV.used, source_entity) in graph
            annotation_node = next(graph.subjects(OA.hasBody, assertion))
            target = graph.value(annotation_node, OA.hasTarget)
            assert (target, OA.hasSource, source_entity) in graph
            selector = graph.value(target, OA.hasSelector)
            assert graph.value(selector, OA.start).toPython() == 0
            assert graph.value(selector, OA.end).toPython() == 9
        assert DOCUMENT_ID in provenance.json()["content"]
        assert TEXT not in provenance.json()["content"]
        assert (
            await client.get(
                "/api/threads/equipment-model", headers={"x-owner": "other-reviewer"}
            )
        ).status_code == 404

        # Read the exact transport-published files through the production pinned reader.
        for path, content in git.files.items():
            resolver.cache.put_source(
                PinnedSource(
                    repository=REPOSITORY,
                    commit_sha=RELEASE_COMMIT,
                    path=path,
                    content=content,
                )
            )
        assert resolver.cache.put_ref(
            REPOSITORY,
            "tag",
            "proposal_v1.0.0",
            commit_sha=RELEASE_COMMIT,
            etag=None,
            generation=0,
        )
        resolver.source.request = git.read_ref
        release_request = {
            "publication_operation_id": "synthetic-equipment-publication",
            "branch": "proposal",
        }
        release_preview = await client.post(
            "/api/threads/extraction-releases/prepare", json=release_request
        )
        assert release_preview.status_code == 200, release_preview.text
        document_questions = [
            cq for cq in release_preview.json()["cqs"] if cq["scope"] == "document"
        ]
        corpus_questions = [
            cq for cq in release_preview.json()["cqs"] if cq["scope"] == "corpus"
        ]
        assert len(document_questions) == len(corpus_questions) == 1
        document_cq_id, corpus_cq_id = (
            document_questions[0]["question_id"],
            corpus_questions[0]["question_id"],
        )
        assert all("expected" not in cq for cq in release_preview.json()["cqs"])
        candidate_sha256 = release_preview.json()["candidate_sha256"]
        assert release_preview.json()["release_authorized"] is False
        assert candidate_sha256 != operation["candidate"]

        async def extract_and_review(
            thread_id, document_id, *, present, released_sha256=None, assessed=True
        ):
            created = await client.post(
                "/api/threads/intents",
                json={
                    "thread_id": thread_id,
                    "task": "extraction",
                    "branch": "proposal",
                    "document_ids": [document_id],
                    "intent": "Extract only this fictional equipment record.",
                },
            )
            assert created.status_code == 201, created.text
            if released_sha256 is None:
                pilot = await client.post(
                    f"/api/threads/{thread_id}/pilots",
                    json={
                        "pilot_id": "synthetic-pilot-" + thread_id,
                        "expected_revision": created.json()["revision"],
                        "candidate_sha256": candidate_sha256,
                        "publication_operation_id": release_request[
                            "publication_operation_id"
                        ],
                    },
                )
                assert pilot.status_code == 201, pilot.text
            authority = (
                {"release_sha256": released_sha256}
                if released_sha256
                else {
                    "publication_operation_id": release_request[
                        "publication_operation_id"
                    ]
                }
            )
            queued = await client.post(
                f"/api/threads/{thread_id}/extract",
                json={
                    "expected_revision": created.json()["revision"],
                    "document_id": document_id,
                    "intent_item_id": thread_id + ":initial",
                    "candidate_sha256": candidate_sha256,
                    "selection": {"provider": "test", "model": "test"},
                    **authority,
                },
            )
            assert queued.status_code == 202, queued.text
            assert queued.json()["release_authorized"] is bool(released_sha256)
            await _extraction_worker(service, present=present)
            current = (await client.get(f"/api/threads/{thread_id}")).json()
            assert current["status"] == "needs_review", current
            draft = current["current_draft"]
            reviewed = await client.post(
                f"/api/threads/{thread_id}/extraction-review",
                json={
                    "expected_revision": current["revision"],
                    "draft_item_id": draft["item_id"],
                    "draft_revision": draft["revision"],
                    "decision": "reviewed",
                    **(
                        {
                            "current_sample_cqs": [
                                {
                                    "question_id": document_cq_id,
                                    "reviewed_revision": "synthetic-current-"
                                    + thread_id,
                                    "ask": present,
                                }
                            ]
                        }
                        if assessed
                        else {}
                    ),
                },
            )
            assert reviewed.status_code == 200, reviewed.text
            assert reviewed.json()["release_authorized"] is False
            return draft

        approval_request = {
            **release_request,
            "operation_id": "synthetic-equipment-release",
            "pilot_thread_id": "equipment-pilot",
            "pilot_id": "synthetic-pilot-equipment-pilot",
            "candidate_sha256": candidate_sha256,
            "policy_sha256": release_preview.json()["policy_sha256"],
            "mapping_sha256": release_preview.json()["mapping_sha256"],
            "review": {
                "decision": "approved",
                "reviewer_id": OWNER,
                "review_revision": "synthetic-release-decision",
                "rationale": "Fictional engineering test action only; no scientific adoption is claimed.",
            },
        }
        await extract_and_review(
            "equipment-pilot-unassessed", DOCUMENT_ID, present=True, assessed=False
        )
        unassessed = await client.post(
            "/api/threads/extraction-releases/approve",
            json={
                **approval_request,
                "pilot_thread_id": "equipment-pilot-unassessed",
                "pilot_id": "synthetic-pilot-equipment-pilot-unassessed",
            },
        )
        assert unassessed.status_code == 422, unassessed.text
        assert await disposable_mongo.extraction_releases.count_documents({}) == 0
        await extract_and_review("equipment-pilot", DOCUMENT_ID, present=True)
        policy_file.write_text(
            yaml.safe_dump(
                {
                    "project": settings.project.model_copy(
                        update={
                            "corpus_policy": settings.project.corpus_policy.model_copy(
                                update={
                                    "read_user_ids": ("other-reviewer",),
                                    "edit_user_ids": (),
                                }
                            )
                        }
                    ).model_dump(mode="json")
                }
            ),
            encoding="utf-8",
        )
        denied = await client.post(
            "/api/threads/extraction-releases/approve", json=approval_request
        )
        assert denied.status_code == 403, denied.text
        assert await disposable_mongo.extraction_releases.count_documents({}) == 0
        policy_file.write_text(
            yaml.safe_dump({"project": settings.project.model_dump(mode="json")}),
            encoding="utf-8",
        )
        approval = await client.post(
            "/api/threads/extraction-releases/approve", json=approval_request
        )
        assert approval.status_code == 201, approval.text
        released_sha256 = approval.json()["release"]["release_sha256"]
        assert released_sha256 not in {
            candidate_sha256,
            RELEASE_COMMIT,
            operation["candidate"],
        }
        novel = await source.repository.save(
            source.scope,
            "maintenance/2026:empty-inventory",
            sections=("No equipment is recorded.",),
            expected_revision=None,
            operation_id="fictional-empty-source",
            author_id=OWNER,
            reason="synthetic second-source engineering proof",
        )

        references = []
        checked_identities = []
        for dataset_revision, (document, present) in enumerate(
            ((novel.document, False), (revision.document, True))
        ):
            thread_id = "released-equipment-" + str(dataset_revision)
            draft = await extract_and_review(
                thread_id,
                document.document_id,
                present=present,
                released_sha256=released_sha256,
            )
            acceptance_state = await client.get(
                f"/api/threads/{thread_id}/extraction/acceptance"
            )
            assert acceptance_state.status_code == 200, acceptance_state.text
            state = acceptance_state.json()
            assert state["expected_dataset_revision"] == dataset_revision
            assert state["source"] == document.model_dump(mode="json")
            assert state["release_sha256"] == released_sha256
            assert [cq["question_id"] for cq in state["corpus_cqs"]] == [corpus_cq_id]
            corpus_reviews = [
                {
                    "question_id": state["corpus_cqs"][0]["question_id"],
                    "reviewed_revision": "synthetic-prospective-"
                    + str(dataset_revision),
                    "ask": present,
                }
            ]
            prospective_body = {
                "draft_item_id": draft["item_id"],
                "draft_revision": draft["revision"],
                "expected_dataset_revision": state["expected_dataset_revision"],
                "corpus_cqs": corpus_reviews,
            }
            prospective = await client.post(
                f"/api/threads/{thread_id}/extraction/acceptance-preview",
                json=prospective_body,
            )
            assert prospective.status_code == 200, prospective.text
            assert prospective.json()["blocking"] is False
            assert (
                next(
                    cq
                    for cq in prospective.json()["report"]["cqs"]
                    if cq["cq_id"] == corpus_cq_id
                )["observed_ask"]
                is present
            )
            accepted = await client.post(
                f"/api/threads/{thread_id}/extraction/accept",
                json={
                    "operation_id": "synthetic-accept-" + str(dataset_revision),
                    "draft_item_id": draft["item_id"],
                    "draft_revision": draft["revision"],
                    "expected_accepted_revision": state["expected_accepted_revision"],
                    "release_sha256": state["release_sha256"],
                    "expected_dataset_revision": state["expected_dataset_revision"],
                    "dataset_review_revision": "synthetic-dataset-"
                    + str(dataset_revision),
                    "corpus_cqs": corpus_reviews,
                },
            )
            assert accepted.status_code == 200, accepted.text
            checked_identities.append(prospective.json()["check_sha256"])
            references.append(
                AcceptedExtractionRef(
                    project_id=PROJECT,
                    branch="proposal",
                    source=document,
                    accepted_revision=accepted.json()["accepted_revision"],
                    release_sha256=released_sha256,
                )
            )
        # Both immutable accepted revisions remain exportable after the dataset advances.
        owner = ThreadScope(project_id=PROJECT, owner_id=OWNER)
        original_versions = validation_identity.tool_versions()
        monkeypatch.setattr(validation_identity, "CHECKER_VERSION", "future-checker")
        monkeypatch.setattr(
            validation_identity,
            "tool_versions",
            lambda: {
                **original_versions,
                "checker": "future-checker",
                "rdflib": "future-rdflib",
            },
        )

        def no_reprojection(*args, **kwargs):
            raise AssertionError("accepted provenance must use its frozen bytes")

        monkeypatch.setattr(
            "datamodel_workflow.threads.event_provenance.thread_draft_events_input",
            no_reprojection,
        )
        empty = await service.acceptance.load_accepted_extraction(owner, references[0])
        assert empty.dataset_check_sha256 == checked_identities[0]
        assert empty.abox.content == b""
        assert (
            empty.validation_contract.current_sample_expectations[corpus_cq_id].ask
            is False
        )
        equipment = await service.acceptance.load_accepted_extraction(
            owner, references[1]
        )
        assert equipment.dataset_check_sha256 == checked_identities[1]
        accepted_provenance = Graph().parse(
            data=equipment.provenance.content, format="nt"
        )
        _assert_provenance_vocabulary(accepted_provenance)
        assert (None, RDF.type, PROV.Activity) in accepted_provenance
        assert (None, OA.hasSource, source_entity) in accepted_provenance
        assert (
            equipment.validation_contract.current_sample_expectations[corpus_cq_id].ask
            is True
        )
        assert (
            next(
                cq
                for cq in equipment.release.candidate.contract.cqs
                if cq.cq_id == document_cq_id
            ).expected.ask
            is True
        )
        package = await exports.download(owner, references[1])
        manifest = json.loads(package.manifest)
        assert (
            manifest["facts"]["dataset_check_sha256"] == equipment.dataset_check_sha256
        )
        assert manifest["live_dataset_conformance"] is False
        exported = await client.post(
            "/api/threads/extraction-exports",
            json={
                "operation_id": "synthetic-equipment-export",
                "selection": references[1].model_dump(mode="json"),
                "destination_id": "offline-fixture",
                "mode": "immutable_graphs",
            },
        )
        assert exported.status_code == 200, exported.text
        assert exported.json()["state"] == "complete"
        assert exported.json()["manifest_sha256"] == package.manifest_sha256
        assert all(
            result["comparison"]["status"] == "passed"
            for result in exported.json()["cq_results"]
        )
        writes = sink.writes
        retry = await client.post(
            "/api/threads/extraction-exports/synthetic-equipment-export/retry"
        )
        assert retry.status_code == 200, retry.text
        assert sink.writes == writes
        archive = await client.post(
            "/api/threads/extraction-exports/download",
            json=references[1].model_dump(mode="json"),
        )
        assert (
            archive.status_code == 200
            and archive.headers["content-type"] == "application/zip"
        )
        assert archive.headers["etag"] == '"' + package.manifest_sha256 + '"'
        policy_file.write_text(
            yaml.safe_dump(
                {
                    "project": settings.project.model_copy(
                        update={
                            "corpus_policy": settings.project.corpus_policy.model_copy(
                                update={
                                    "read_user_ids": ("other-reviewer",),
                                    "edit_user_ids": (),
                                }
                            )
                        }
                    ).model_dump(mode="json")
                }
            ),
            encoding="utf-8",
        )
        denied = await client.post(
            "/api/threads/extraction-exports/synthetic-equipment-export/retry"
        )
        assert denied.status_code == 403, denied.text
        assert sink.writes == writes
        assert (
            await disposable_mongo.export_operations.find_one(
                {"_id": "synthetic-equipment-export"}
            )
        )["progress"]["state"] == "complete"
