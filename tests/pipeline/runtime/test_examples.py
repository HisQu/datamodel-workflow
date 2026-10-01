"""Examples come only from current, visible, accepted results in the same snapshot."""

import json
from types import SimpleNamespace

import pytest

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.core.context import DatamodelSnapshotRef
from datamodel_workflow.core.errors import IntegrityViolation
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.generation.stages.modelling import CQProposal
from datamodel_workflow.pipeline.kinds.installed import REGISTRY
from datamodel_workflow.runtime import pipeline_examples
from datamodel_workflow.runtime.inputs import source_document

SETTINGS = ApplicationSettings()
SCOPE = ThreadScope(project_id=SETTINGS.project.project_id, owner_id="owner")
SNAPSHOT = DatamodelSnapshotRef(commit_sha="a" * 40, closure_sha256="b" * 64)


def reference(document_id, text="Alice"):
    return document_reference(
        project_id=SCOPE.project_id,
        corpus_id=SETTINGS.project.corpus_id,
        document_id=document_id,
        revision="1",
        text=text,
    )


def accepted(document, question="Who is named?"):
    result = REGISTRY.codec("cqs").encode(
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
        self.rows, self.blobs = rows, blobs

        class Collection:
            def find(inner, query):
                self.queries.append(query)
                return Cursor(list(self.rows))

        class Repository:
            def __init__(inner, database):
                pass

            async def current_many(inner, scope, ids):
                return {key: current[key] for key in ids if key in current}

        class Blobs:
            async def get_blob(inner, key):
                return self.blobs.get(key)

        class Access:
            async def visible_frozen_sources(inner, owner_id, references):
                return tuple(item for item in references if item.document_id in visible)

        class Ranker:
            def similar(inner, query, text_sha256, candidates, count):
                return SimpleNamespace(
                    hits=[
                        SimpleNamespace(document_id=key, score=scores[key])
                        for key in candidates
                        if key in scores
                    ]
                )

        self.repository = Repository
        self.value = pipeline_examples._Selection(
            SETTINGS,
            SimpleNamespace(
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


@pytest.mark.asyncio
async def test_ranked_examples_are_current_visible_accepted_and_scoped(monkeypatch):
    best, other, stale, hidden = (
        reference(name) for name in ("best", "other", "stale", "hidden")
    )
    rows, blobs = [], {}
    for document in (best, other, stale, hidden):
        row, content = accepted(document)
        rows.append(row)
        blobs[row["payload_sha256"]] = content
    scores = {
        pipeline_examples.document_vector_id(item): score
        for item, score in ((best, 0.9), (other, 0.5), (stale, 0.95), (hidden, 0.99))
    }
    fixture = Selection(
        rows,
        blobs,
        {
            "best": current(best),
            "other": current(other),
            "stale": current(reference("stale", "Changed")),
            "hidden": current(hidden),
        },
        visible={"best", "other", "stale"},
        scores=scores,
    )
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    group = await fixture.value.group("cq", 2)
    assert [example.document.document_id for example in group.examples] == [
        "best",
        "other",
    ]
    assert group.selection_reason == "ranked_accepted_results"
    assert all(
        example.snapshot_sha256 == SNAPSHOT.closure_sha256 for example in group.examples
    )
    assert group.examples[0].accepted.operation_id == "op-best"
    (query,) = fixture.queries
    assert query["snapshot_sha256"] == SNAPSHOT.closure_sha256
    assert query["branch"] == "main"
    assert query["result_type"] == "cqs"
    assert query["$or"] == [{"owner_id": "owner"}, {"shared": True}]


@pytest.mark.asyncio
async def test_stored_bytes_must_match_the_acceptance_receipt(monkeypatch):
    document = reference("tampered")
    row, _ = accepted(document)
    _, other_bytes = accepted(document, "A different question?")
    fixture = Selection(
        [row],
        {row["payload_sha256"]: other_bytes},
        {"tampered": current(document)},
        visible={"tampered"},
        scores={pipeline_examples.document_vector_id(document): 1.0},
    )
    monkeypatch.setattr(pipeline_examples, "CorpusRepository", fixture.repository)
    with pytest.raises(IntegrityViolation):
        await fixture.value.group("cq", 1)


@pytest.mark.asyncio
async def test_missing_index_and_zero_count_are_reported_not_guessed():
    fixture = Selection([], {}, {}, visible=set(), scores={})
    disabled = await fixture.value.group("cq", 0)
    assert (disabled.examples, disabled.selection_reason) == ((), "examples_disabled")
    unindexed = await pipeline_examples._Selection(
        *(
            getattr(fixture.value, name)
            for name in ("settings", "request", "branch", "database", "access", "blobs")
        ),
        None,
    ).group("cq", 2)
    assert (unindexed.examples, unindexed.selection_reason) == ((), "missing_index")
    assert fixture.queries == []
