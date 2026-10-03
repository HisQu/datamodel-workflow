"""Shared offline accepted-example storage and ranking boundaries."""

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.pipeline.models import RecipeStep
from datamodel_workflow.datamodel.design.proposals import CQProposal
from datamodel_workflow.annotation.models import AnnotationDraft
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.runtime import pipeline_examples
from datamodel_workflow.runtime.inputs import source_document

SETTINGS = ApplicationSettings()
SCOPE = ThreadScope(project_id=SETTINGS.project.project_id, owner_id="owner")
SNAPSHOT = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)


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


def reference(document_id, text="Alice"):
    return document_reference(
        project_id=SCOPE.project_id,
        corpus_id=SETTINGS.project.corpus_id,
        document_id=document_id,
        revision="1",
        text=text,
    )


def accepted(document, question="Who is named?", *, result=None):
    result = result or REGISTRY.codec("cqs").encode(
        "cq",
        CQProposal.model_validate_json(
            json.dumps(
                {
                    "questions": [
                        {"id": "q1", "question": question, "rationale": "Source"}
                    ]
                }
            )
        ),
        StageReport(valid=True),
    )
    row = {
        "_id": document.document_id,
        "documents": [document.model_dump(mode="json")],
        "payload_sha256": document.document_id,
        "reference": result.reference.model_dump(mode="json"),
        "receipt": {"operation_id": "op-" + document.document_id, "actor_id": "owner"},
        "run_id": "run-" + document.document_id,
    }
    return row, result.model_dump_json().encode()


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, *_):
        return self

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    async def to_list(self, length):
        return self.rows[:length]


class Selection:
    def __init__(self, rows, blobs, current, visible, scores):
        self.queries = []
        self.rank_counts = []
        self.rows, self.blobs = rows, blobs

        class Collection:
            def find(inner, query):
                self.queries.append(query)
                return Cursor(
                    [
                        row
                        for row in self.rows
                        if "guideline_revision_sha256" not in query
                        or row.get("guideline_revision_sha256")
                        == query["guideline_revision_sha256"]
                    ]
                )

        class Repository:
            def __init__(inner, database):
                pass

            async def current_many(inner, scope, ids):
                return {key: current[key] for key in ids if key in current}

        class Blobs:
            async def get_blob(inner, key):
                return self.blobs.get(key)

        class Access:
            async def require_read(inner, owner_id, project_id, corpus_id):
                pass

            async def visible_frozen_sources(inner, owner_id, references):
                return tuple(item for item in references if item.document_id in visible)

        class Ranker:
            def similar(inner, query, text_sha256, candidates, count):
                self.rank_counts.append(count)
                return SimpleNamespace(
                    reason=None,
                    hits=[
                        SimpleNamespace(document_id=key, score=scores[key])
                        for key in candidates
                        if key in scores
                    ],
                )

        self.repository = Repository
        self.value = pipeline_examples._Selection(
            SETTINGS,
            SimpleNamespace(
                step=RecipeStep(id="cq", kind="cq_propose"),
                scope=SCOPE,
                snapshot=SNAPSHOT,
                documents=(source_document(reference("query"), ("Alice",)),),
            ),
            "main",
            {"accepted_results": Collection()},
            Access(),
            Blobs(),
            Ranker(),
        )


def current(document):
    return SimpleNamespace(document=document, sections=("Alice",))


def install_example_loading(monkeypatch, fixture):
    from MongoDBAPI import database_connector

    get_db = AsyncMock(return_value=fixture.value.database)
    monkeypatch.setattr(database_connector, "get_db", get_db)
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    monkeypatch.setattr(
        pipeline_examples, "CurrentCorpusAccess", lambda *_: fixture.value.access
    )
    monkeypatch.setattr(
        pipeline_examples, "AsyncSnapshotBlobs", lambda *_: fixture.value.blobs
    )
    monkeypatch.setattr(
        pipeline_examples, "_ranker", AsyncMock(return_value=fixture.value.ranker)
    )
    return get_db
