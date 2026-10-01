"""Offline request preparation with real pinned vectors and source-aware context."""

from __future__ import annotations

from collections import defaultdict
from types import SimpleNamespace


from tests.support.snapshots import cached_resolver
from embedding.document_index import write_index
from datamodel_workflow.generation.example_index import index_document
from datamodel_workflow.runtime.inputs import source_document

import datamodel_workflow.runtime.generation as runtime
import datamodel_workflow.runtime.inputs as workflow_inputs
from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.datamodel_snapshots.builder import build_snapshot
from datamodel_workflow.datamodel_snapshots.config import SnapshotCatalog
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactSource,
    ModuleSource,
    PinnedSource,
    git_blob_sha,
)
from datamodel_workflow.datamodel_snapshots.models import (
    ArtifactRequest,
    ModuleRequest,
    SourceRequest,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.generation.examples import document_vector_id
from datamodel_workflow.generation.prompts import bundled_annotation_prompt
from datamodel_workflow.knowledge import KnowledgeConfig, ModuleOwnership
from datamodel_workflow.threads.commands import StartAnnotation
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.threads.config import WorkflowConfig
from datamodel_workflow.core.scopes import ThreadScope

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
                "revision": 2,
                "content": {
                    "section_spans": [[0, 7]],
                    "draft": {
                        "header": [
                            {"type": "Person", "value": "Abardus", "start": 0, "end": 7}
                        ],
                        "subentries": [],
                    },
                    "report": {"valid": True, "issues": []},
                },
                "provenance": {
                    "snapshot": {"closure_sha256": self.closure},
                    "thread_id": "accepted-thread",
                    "attempt_id": "accepted-attempt",
                    "draft_item_id": "accepted-draft",
                    "draft_revision": 3,
                    "operation_id": "accepted-operation",
                },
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


def configure_annotation_runtime(
    tmp_path, monkeypatch, *, guidelines=True, knowledge_path="core.ttl"
):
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
        references={
            document_vector_id(document): index_document(
                source_document(document, (text,)),
            ).reference()
            for document, text in ((query, "Target"), (candidate, "Abardus"))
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

    resolver = cached_resolver(files.values())
    monkeypatch.setattr(
        resolver, "resolve", lambda **kwargs: SimpleNamespace(build=build)
    )
    monkeypatch.setattr(
        runtime, "SnapshotResolver", lambda source, *, bounded_executor: resolver
    )
    monkeypatch.setattr(runtime, "get_snapshot_source", lambda: None)
    monkeypatch.setattr(
        runtime, "read_pinned_prompt", lambda source: bundled_annotation_prompt()
    )
    from MongoDBAPI import database_connector

    async def database(name):
        return defaultdict(lambda: None, {"RG_raw": collection})

    # These preparation tests inject source persistence; actual first-read
    # capture and managed revisions are verified against Mongo in corpus tests.
    from datamodel_workflow.corpus.service import CorpusService

    async def fixture_sources(service, identifiers):
        return await service.fallback.read_current_many(identifiers)

    monkeypatch.setattr(CorpusService, "read_current_many", fixture_sources)

    monkeypatch.setattr(database_connector, "get_db", database)
    collection = Collection(
        [
            {"id": "target", "header": "Target", "subentries": []},
            {"id": "accepted", "header": "Abardus", "subentries": []},
        ]
    )
    accepted = Accepted(candidate, build.closure_sha256)
    monkeypatch.setattr(
        workflow_inputs, "AcceptanceService", lambda db, *, bounded_executor: accepted
    )
    body = StartAnnotation(
        thread_id="t1",
        document_id="target",
        branch="main",
        intent="Identify people",
        selection=CompletionSelection(provider="test", model="test"),
    )
    scope = ThreadScope(project_id="rg", owner_id="one")
    return settings, body, scope, accepted, collection
