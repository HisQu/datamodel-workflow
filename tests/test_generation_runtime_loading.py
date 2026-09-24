"""Offline request preparation with real pinned vectors and source-aware context."""

from __future__ import annotations

from types import SimpleNamespace

import pytest
from embedding.document_index import write_index
from fastapi import HTTPException

import src.datamodel_workflow.generation_runtime as runtime
import src.datamodel_workflow.workflow_inputs as workflow_inputs
from src.datamodel_workflow.application_settings import ApplicationSettings
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from src.datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from src.datamodel_workflow.datamodel_snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from src.datamodel_workflow.datamodel_snapshots.resolver import (
    ArtifactRequest,
    ModuleRequest,
    SourceRequest,
)
from src.datamodel_workflow.generation.context import CompletionSelection
from src.datamodel_workflow.generation.examples import document_vector_id
from src.datamodel_workflow.generation.prompts import bundled_annotation_prompt
from src.datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from src.datamodel_workflow.projects.config import ProjectConfig
from src.datamodel_workflow.routes.threads import StartAnnotation
from src.datamodel_workflow.text_references import document_reference
from src.datamodel_workflow.threads.config import WorkflowConfig
from src.datamodel_workflow.threads.models import ThreadScope

COMMIT = "a" * 40
PROMPT_COMMIT = "b" * 40
IRI = "https://example.test/model#"


class Collection:
    def __init__(self, rows):
        self.rows = rows
        self.calls = 0

    def find(self, query, projection):
        self.calls += 1
        assert projection == {"id": 1, "header": 1, "subentries": 1}
        self.selected = [row for row in self.rows if row["id"] in query["id"]["$in"]]
        self.bound = len(query["id"]["$in"]) + 1
        return self

    def limit(self, size):
        assert size == self.bound
        return self

    async def to_list(self, size):
        assert size == self.bound
        return self.selected


class Accepted:
    def __init__(self, candidate, closure):
        self.candidate = candidate
        self.closure = closure
        self.eligibility_calls = 0
        self.batch_calls = 0

    async def eligible_document_refs(self, **kwargs):
        self.eligibility_calls += 1
        return [self.candidate] if kwargs["branch"] == "main" else []

    async def accepted_many(self, scopes):
        self.batch_calls += 1
        assert len(scopes) == 1 and scopes[0].document == self.candidate
        return [
            {
                "content": {
                    "section_spans": [[0, 7]],
                    "draft": {
                        "header": [{"type": "Person", "value": "Abardus"}],
                        "subentries": [],
                    },
                },
                "provenance": {"snapshot": {"closure_sha256": self.closure}},
            }
        ]


def _pinned(path, content):
    raw = content.encode()
    return PinnedSource(
        repository="owner/model",
        commit_sha=COMMIT,
        path=path,
        content=raw,
        expected_blob_sha=git_blob_sha(raw),
    )


def _fixture(tmp_path, monkeypatch, *, guidelines=True, knowledge_path="core.ttl"):
    turtle = (
        f"@prefix m: <{IRI}> .\n"
        "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
        "@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .\n"
        'm: a owl:Ontology . m:Person a owl:Class ; rdfs:label "Person" .'
    )
    tbox = _pinned("core.ttl", turtle)
    guideline = _pinned("labels.md", "### Kategorie: Names\n#### Label: Person")
    artifacts = (
        (ArtifactSource(role="guidelines", source=guideline),) if guidelines else ()
    )
    build = build_snapshot(
        root_module_ids=("core",),
        modules=(
            ModuleSource(
                module_id="core",
                ontology_iri=IRI,
                tbox=tbox,
                artifacts=artifacts,
            ),
        ),
    )
    tbox_ref = SourceRequest("owner/model", "commit", COMMIT, "core.ttl")
    catalog = SnapshotCatalog(
        root_module_ids=("core",),
        modules=(
            ModuleRequest(
                module_id="core",
                ontology_iri=IRI,
                tbox=tbox_ref,
                artifacts=(
                    ArtifactRequest(
                        "guidelines",
                        SourceRequest("owner/model", "commit", COMMIT, "labels.md"),
                    ),
                )
                if guidelines
                else (),
            ),
        ),
    )
    knowledge = KnowledgeConfig(
        modules=(
            ModuleOwnership(
                module_id="core",
                ontology_iri=IRI,
                repository="owner/model",
                path=knowledge_path,
                owned_namespaces=(IRI,),
            ),
        )
    )
    query = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="target",
        revision=utf8_sha256("Target"),
        text="Target",
    )
    candidate = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id="accepted",
        revision=utf8_sha256("Abardus"),
        text="Abardus",
    )
    index_path = tmp_path / "index.json"
    revision = write_index(
        index_path,
        model_id="offline",
        model_version="1",
        preprocessing_version="plain",
        dimension=2,
        text_hashes={
            document_vector_id(query): query.text_sha256,
            document_vector_id(candidate): candidate.text_sha256,
        },
        vectors={
            document_vector_id(query): (1.0, 0.0),
            document_vector_id(candidate): (0.8, 0.6),
        },
    )
    settings = ApplicationSettings(
        snapshot_catalog=catalog,
        workflow=WorkflowConfig(
            prompt_source=SourceRequest(
                "owner/prompts", "commit", PROMPT_COMMIT, "annotation.yaml"
            ),
            knowledge=knowledge,
            index_path=str(index_path),
            index_revision=revision,
        ),
    )
    files = {"core.ttl": tbox, "labels.md": guideline}

    class Source:
        def read_pinned_file(self, repository, commit_sha, path):
            return files[path]

    resolver = SimpleNamespace(
        source=Source(), resolve=lambda **kwargs: SimpleNamespace(build=build)
    )
    monkeypatch.setattr(runtime, "SnapshotResolver", lambda source: resolver)
    monkeypatch.setattr(runtime, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(
        runtime, "read_pinned_prompt", lambda source: bundled_annotation_prompt()
    )
    from MongoDBAPI import database_connector

    async def database(name):
        return {"RG_raw": collection, "corpus_heads": None,
                "corpus_revisions": None, "corpus_visibility": None}

    # These preparation tests inject source persistence; actual first-read
    # capture and managed revisions are verified against Mongo in corpus tests.
    from src.datamodel_workflow.corpus.service import CorpusService

    async def fixture_sources(service, identifiers):
        return await service.fallback.read_current_many(identifiers)

    monkeypatch.setattr(CorpusService, "read_current_many", fixture_sources)

    monkeypatch.setattr(database_connector, "get_db", database)
    collection = Collection([
        {"id": "target", "header": "Target", "subentries": []},
        {"id": "accepted", "header": "Abardus", "subentries": []},
    ])
    accepted = Accepted(candidate, build.closure_sha256)
    monkeypatch.setattr(workflow_inputs, "AcceptanceService", lambda db: accepted)
    body = StartAnnotation(
        thread_id="t1",
        document_id="target",
        branch="main",
        intent="Identify people",
        selection=CompletionSelection(provider="test", model="test"),
    )
    scope = ThreadScope(project_id="rg", owner_id="one")
    return settings, body, scope, accepted, collection


@pytest.mark.asyncio
async def test_runtime_prepares_real_index_example_and_pinned_context(
    tmp_path, monkeypatch
):
    settings, body, scope, accepted, collection = _fixture(tmp_path, monkeypatch)
    result = await runtime.prepare_request(body, scope, settings)
    assert result.context_identity_sha256 is not None
    assert result.example_selection_reason is None
    assert len(result.example_documents) == 1
    assert "Abardus" in result.messages[1].content
    assert "Person <https://example.test/model#Person>" in result.messages[1].content
    assert accepted.eligibility_calls == accepted.batch_calls == 1
    assert collection.calls == 2


@pytest.mark.asyncio
async def test_runtime_branch_isolated_and_source_mismatch_fails(tmp_path, monkeypatch):
    settings, body, scope, accepted, collection = _fixture(tmp_path, monkeypatch)
    other_branch = body.model_copy(update={"branch": "feature"})
    result = await runtime.prepare_request(other_branch, scope, settings)
    assert result.example_documents == ()
    assert result.example_selection_reason == "no_accepted_examples"
    assert accepted.eligibility_calls == 1 and collection.calls == 1
    wrong, body, scope, _, _ = _fixture(
        tmp_path,
        monkeypatch,
        knowledge_path="other.ttl",
    )
    with pytest.raises(HTTPException, match="knowledge source differs"):
        await runtime.prepare_request(body, scope, wrong)


@pytest.mark.asyncio
async def test_runtime_missing_guidelines_is_explicit(tmp_path, monkeypatch):
    settings, body, scope, _, _ = _fixture(tmp_path, monkeypatch, guidelines=False)
    with pytest.raises(HTTPException, match="needs annotation guidelines"):
        await runtime.prepare_request(body, scope, settings)


@pytest.mark.asyncio
async def test_configured_missing_index_has_distinct_reason(tmp_path, monkeypatch):
    settings, body, scope, accepted, collection = _fixture(tmp_path, monkeypatch)
    index_path = tmp_path / "index.json"
    index_path.unlink()
    result = await runtime.prepare_request(body, scope, settings)
    assert result.example_documents == ()
    assert result.example_selection_reason == "configured_index_missing"
    assert accepted.eligibility_calls == 1 and collection.calls == 2
    assert accepted.batch_calls == 0


@pytest.mark.asyncio
async def test_shared_example_selection_reuses_one_scoped_candidate_read(
    tmp_path, monkeypatch,
):
    settings, _, scope, accepted, collection = _fixture(tmp_path, monkeypatch)
    first = document_reference(
        project_id="rg", corpus_id="rg", document_id="target",
        revision=utf8_sha256("Target"), text="Target",
    )
    second = document_reference(
        project_id="rg", corpus_id="rg", document_id="other",
        revision=utf8_sha256("Other"), text="Other",
    )
    result = await workflow_inputs.load_workflow_examples(
        queries=((first, "Target"), (second, "Other")), branch="main",
        task="annotation", snapshot_sha256=accepted.closure,
        scope=scope, settings=settings,
    )
    assert [example.document.document_id for example in result.examples] == ["accepted"]
    assert accepted.eligibility_calls == collection.calls == 1


@pytest.mark.asyncio
async def test_linked_documents_use_one_read_and_preserve_requested_order(tmp_path, monkeypatch):
    settings, _, scope, _, collection = _fixture(tmp_path, monkeypatch)
    loaded = await workflow_inputs.load_thread_documents(("accepted", "target"), scope, settings)
    assert [document.document_id for document, _ in loaded] == ["accepted", "target"]
    assert collection.calls == 1
    with pytest.raises(LookupError, match="not found"):
        await workflow_inputs.load_thread_documents(("target", "missing"), scope, settings)
    with pytest.raises(ValueError, match="distinct"):
        await workflow_inputs.load_thread_documents(("target", "target"), scope, settings)


@pytest.mark.asyncio
async def test_rg_collection_cannot_be_relabelled_as_another_corpus(tmp_path, monkeypatch):
    settings, _, _, _, _ = _fixture(tmp_path, monkeypatch)
    other = settings.model_copy(update={
        "project": ProjectConfig(project_id="finance", corpus_id="reports"),
    })
    scope = ThreadScope(project_id="finance", owner_id="one")
    with pytest.raises(HTTPException, match="not installed"):
        await workflow_inputs.load_thread_documents(("target",), scope, other)


@pytest.mark.asyncio
async def test_corpus_read_grant_is_checked_before_source_io(tmp_path, monkeypatch):
    from src.datamodel_workflow.corpus.config import CorpusPolicy

    settings, _, scope, _, collection = _fixture(tmp_path, monkeypatch)
    settings = settings.model_copy(update={
        "project": settings.project.model_copy(update={
            "corpus_policy": CorpusPolicy(read_user_ids=("another-user",)),
        }),
    })
    with pytest.raises(HTTPException) as denied:
        await workflow_inputs.load_thread_documents(("target",), scope, settings)
    assert denied.value.status_code == 403
    assert collection.calls == 0


@pytest.mark.asyncio
async def test_shared_inputs_reject_wrong_project_and_unbounded_selection_before_io(
    tmp_path, monkeypatch,
):
    settings, _, scope, _, collection = _fixture(tmp_path, monkeypatch)
    other = ThreadScope(project_id="other", owner_id=scope.owner_id)
    with pytest.raises(HTTPException) as denied:
        await workflow_inputs.load_thread_documents(("target",), other, settings)
    assert denied.value.status_code == 403
    with pytest.raises(ValueError, match="one to twenty"):
        await workflow_inputs.load_thread_documents(tuple(str(n) for n in range(21)), scope, settings)
    foreign = document_reference(
        project_id="other", corpus_id="rg", document_id="target",
        revision=utf8_sha256("Target"), text="Target",
    )
    with pytest.raises(HTTPException) as denied:
        await workflow_inputs.load_workflow_examples(
            queries=((foreign, "Target"),), branch="main", task="annotation",
            snapshot_sha256="a" * 64, scope=scope, settings=settings,
        )
    assert denied.value.status_code == 403
    assert collection.calls == 0
