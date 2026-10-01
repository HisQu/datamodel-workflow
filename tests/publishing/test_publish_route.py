"""HTTP publication requires a reviewed model and rechecks its exact content."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from gta.completion import CompletionResponse, CompletionService, Message, MockAdapter
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.generation.execution import ProviderExecution
from datamodel_workflow.generation.modelling import (
    PreparedModellingRun,
    prepare_modelling,
    run_modelling,
)
from datamodel_workflow.generation.modelling_output import (
    ModellingOutput,
    encode_modelling_result,
)
from datamodel_workflow.core.content_hash import json_sha256
from datamodel_workflow.generation.prompts import bundled_modelling_prompt
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.validation.identity import digest
from datamodel_workflow.routes.thread_publishing import create_publishing_router
from datamodel_workflow.validation.review import query_details as _query_details
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.records import ThreadRecord, stored_item
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.core.errors import ResourceNotFound
from tests.support.threads import stored_preparation, thread_record
from tests.support.modelling import (
    SOURCE,
    artifact_recipe,
    artifact_response,
    assessment_recipe,
    assessment_response,
    cq_only_recipe,
    cq_response,
    verification_recipe,
    model_response as _model,
    plan_response as _plan,
    release_inputs,
    search_output,
)
from tests.support.publication import FakeGit, FakeOperations


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("SELECT ?s WHERE { ?s ?p ?o }", ("SELECT", ["s"])),
        ("ASK { ?s ?p ?o }", ("ASK", [])),
        (
            "SELECT ?s WHERE { SERVICE <https://example.test/sparql> { ?s ?p ?o } }",
            ("unsupported", []),
        ),
        (
            "SELECT ?s FROM <https://example.test/graph> WHERE { ?s ?p ?o }",
            ("unsupported", []),
        ),
        ("ASK {}" + " " * 50_000, ("unsupported", [])),
    ],
    ids=["select", "ask", "service", "dataset", "overlimit"],
)
def test_readiness_uses_checker_readonly_query_contract(
    query: str,
    expected: tuple[str, list[str]],
) -> None:
    assert _query_details(query) == expected


class Collection:
    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    async def update_one(
        self, query: dict, update: dict, *, upsert: bool = False
    ) -> None:
        if upsert and query["_id"] not in self.rows:
            self.rows[query["_id"]] = {**query, **update["$setOnInsert"]}

    async def find_one(self, query: dict) -> dict | None:
        return next(
            (
                row
                for row in self.rows.values()
                if all(row.get(key) == value for key, value in query.items())
            ),
            None,
        )


class Repository:
    def __init__(self, prepared: PreparedModellingRun, output: ModellingOutput) -> None:
        self.prepared = prepared
        stored = stored_preparation(prepared)
        content = output.model_dump(mode="json", exclude_unset=True)
        attempt = make_attempt(prepared, ("initial",)).model_copy(
            update={"attempt_id": "attempt"}
        )
        now = datetime(2026, 9, 30, tzinfo=UTC)
        self.thread = {
            "_id": "thread",
            "project_id": "rg",
            "owner_id": "alice",
            "task": "datamodel",
            "status": "accepted",
            "branch": "proposal",
            "revision": 3,
            "current_draft": {"item_id": "draft", "revision": 1},
            "current_attempt_id": "attempt",
            "documents": attempt.documents,
            "work": {
                "attempt_item_id": "attempt",
                "not_before": now,
                "deadline": now,
                "deferrals": 0,
                "ready": False,
                "token": None,
            },
        }
        self.items = Collection()
        self.items.rows = {
            "draft": {
                "thread_id": "thread",
                "item_id": "draft",
                "type": "draft",
                "body.revision": 1,
                "body": {"revision": 1, "attempt_id": "attempt", "content": content},
            },
            "attempt": {
                "thread_id": "thread",
                "item_id": "attempt",
                "type": "attempt",
                "body.kind": "datamodel",
                "body": {
                    **attempt.model_dump(mode="json"),
                    "prepared": stored.model_dump(mode="json"),
                    "kind": "datamodel",
                    "input_sha256": prepared.input_sha256,
                    "prompt_sha256": prepared.prompt_sha256,
                },
            },
            "review": {
                "thread_id": "thread",
                "type": "model_review",
                "body.draft_item_id": "draft",
                "body.draft_revision": 1,
                "body.decision": "reviewed",
                "body.reviewer_id": "alice",
                "body": {
                    "draft_item_id": "draft",
                    "draft_revision": 1,
                    "decision": "reviewed",
                    "reviewer_id": "alice",
                    "input_sha256": prepared.input_sha256,
                    "prompt_sha256": prepared.prompt_sha256,
                    "output_sha256": json_sha256(content),
                },
            },
        }
        if output.kind not in {"datamodel", "cqs"}:
            self.items.rows["review"]["body"]["artifact_kind"] = output.kind
        for sequence, (item_id, row) in enumerate(self.items.rows.items(), start=1):
            row.update(
                {
                    "_id": item_id,
                    "item_id": item_id,
                    "sequence": sequence,
                    "created_at": now,
                }
            )
        self.threads = SimpleNamespace(
            database={"publication_preparations": Collection()}
        )

    async def recover_item(self, thread_id: str, scope: ThreadScope) -> None:
        return None

    async def get(self, thread_id: str, scope: ThreadScope) -> ThreadRecord:
        if thread_id != "thread" or scope.owner_id != "alice":
            raise ResourceNotFound("thread absent")
        return thread_record(
            **{key: value for key, value in self.thread.items() if key != "_id"},
            thread_id=thread_id,
        )

    async def item_for(self, thread: ThreadRecord, item_id: str):
        row = await self.items.find_one(
            {"thread_id": thread.thread_id, "item_id": item_id}
        )
        return stored_item(row) if row is not None else None

    async def prepared_for(
        self, thread: ThreadRecord, attempt_id: str | None = None
    ) -> PreparedModellingRun:
        assert (thread.thread_id, thread.project_id, thread.owner_id) == (
            "thread",
            "rg",
            "alice",
        )
        assert (attempt_id or thread.require_attempt_id()) == "attempt"
        return self.prepared

    review_decision_item = ThreadRepository.review_decision_item


def publication_app(
    repository: Repository, git: FakeGit, check_frozen_sources=None
) -> FastAPI:
    service = SimpleNamespace(repository=repository)
    operations = FakeOperations()

    async def factory():
        return service

    async def check_branch(branch: str) -> None:
        assert branch == "proposal"

    def scope() -> ThreadScope:
        return ThreadScope(project_id="rg", owner_id="alice")

    app = FastAPI()
    app.include_router(
        create_publishing_router(
            bounded_executor=run_bounded,
            scope=scope,
            service_factory=factory,
            check_branch=check_branch,
            repository="HisQu/test",
            git=git,
            operations_factory=lambda _: operations,
            check_frozen_sources=check_frozen_sources,
        ),
        prefix="/api/threads",
    )
    return app


@pytest.mark.asyncio
async def test_search_evidence_is_rechecked_at_readiness_prepare_and_publish() -> None:
    prepared, output, discovered = await search_output(model=True)
    repository = Repository(prepared, output)
    git = FakeGit()
    allowed = False
    checked = []

    async def check(_service, scope, references):
        checked.append(references)
        assert scope.owner_id == "alice"
        assert references == (
            *(source.document for source in prepared.inputs.evidence.sources),
            discovered.document,
        )
        if not allowed:
            raise CorpusReadAccessDenied("discovered source excluded")

    app = publication_app(repository, git, check)
    review = {
        "expected_revision": 3,
        "draft_item_id": "draft",
        "draft_revision": 1,
        "expected_head_sha": "a" * 40,
        "shapes_review_revision": "shape:1",
        "reviewed_cqs": [
            {"question_id": "q1", "reviewed_revision": "cq:1", "ask": True}
        ],
        "current_sample_cqs": [
            {"question_id": "known", "reviewed_revision": "current:1", "ask": True}
        ],
        "reviewed_fixture_cqs": [
            {
                "fixture_id": "accepted-1",
                "question_id": "q1",
                "reviewed_revision": "fixture:1",
                "ask": True,
            }
        ],
    }
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        denied_readiness = await client.get("/api/threads/thread/publication/readiness")
        assert denied_readiness.status_code == 403, denied_readiness.text
        assert denied_readiness.json()["detail"]["code"] == "corpus_read_denied"
        denied_preparation = await client.post(
            "/api/threads/thread/publication/prepare", json=review
        )
        assert denied_preparation.status_code == 403, denied_preparation.text
        assert denied_preparation.json()["detail"]["code"] == "corpus_read_denied"
        allowed = True
        ready = await client.get("/api/threads/thread/publication/readiness")
        assert ready.status_code == 200, ready.text
        prepared_response = await client.post(
            "/api/threads/thread/publication/prepare", json=review
        )
        assert prepared_response.status_code == 200, prepared_response.text
        allowed = False
        publish = await client.post(
            "/api/threads/thread/publish",
            json={
                "expected_revision": 3,
                "draft_item_id": "draft",
                "draft_revision": 1,
                "expected_head_sha": "a" * 40,
                "acknowledgement_sha256": prepared_response.json()[
                    "acknowledgement_sha256"
                ],
                "operation_id": "searched-release",
                "version": "1.0.0",
            },
        )
        assert publish.status_code == 403, publish.text
        assert publish.json()["detail"]["code"] == "corpus_read_denied"
    assert len(checked) == 5
    assert git.commits == git.advances == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("linked", [False, True])
async def test_http_prepare_and_publish_rechecks_real_candidate(linked: bool) -> None:
    inputs = release_inputs(linked=linked)
    prepared = prepare_modelling(
        inputs, prompt_yaml=bundled_modelling_prompt(), source=SOURCE
    )
    responses = [
        CompletionResponse(message=Message(role="assistant", content=value))
        for value in (_plan(), _model())
    ]
    async with CompletionService(MockAdapter(responses)) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    assert result.status == "proposed" and all(
        stage.report.valid for stage in result.stages
    )
    output = encode_modelling_result(prepared, result)
    repository = Repository(prepared, output)
    git = FakeGit()
    app = publication_app(repository, git)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        ready = await client.get("/api/threads/thread/publication/readiness")
        assert ready.status_code == 200, ready.text
        assert ready.json()["questions"][0]["query_kind"] == "ASK"
        assert [item["question_id"] for item in ready.json()["existing_questions"]] == [
            "known"
        ]
        review = {
            "expected_revision": 3,
            "draft_item_id": "draft",
            "draft_revision": 1,
            "expected_head_sha": "a" * 40,
            "shapes_review_revision": "shape:1",
            "reviewed_cqs": [
                {"question_id": "q1", "reviewed_revision": "cq:1", "ask": True}
            ],
            "current_sample_cqs": [
                {"question_id": "known", "reviewed_revision": "current:1", "ask": True}
            ],
            "reviewed_fixture_cqs": [
                {
                    "fixture_id": "accepted-1",
                    "question_id": "q1",
                    "reviewed_revision": "fixture:1",
                    "ask": True,
                }
            ],
        }
        missing_current = await client.post(
            "/api/threads/thread/publication/prepare",
            json={**review, "current_sample_cqs": []},
        )
        assert missing_current.status_code == 422
        assert "known" in missing_current.text
        unknown_current = await client.post(
            "/api/threads/thread/publication/prepare",
            json={
                **review,
                "current_sample_cqs": [
                    *review["current_sample_cqs"],
                    {
                        "question_id": "unknown",
                        "reviewed_revision": "current:1",
                        "ask": False,
                    },
                ],
            },
        )
        assert unknown_current.status_code == 422
        assert "unknown" in unknown_current.text
        duplicate_current = await client.post(
            "/api/threads/thread/publication/prepare",
            json={**review, "current_sample_cqs": review["current_sample_cqs"] * 2},
        )
        assert duplicate_current.status_code == 422
        assert "duplicate" in duplicate_current.text
        prepared_response = await client.post(
            "/api/threads/thread/publication/prepare", json=review
        )
        assert prepared_response.status_code == 200, prepared_response.text
        payload = {
            "expected_revision": 3,
            "draft_item_id": "draft",
            "draft_revision": 1,
            "expected_head_sha": "a" * 40,
            "acknowledgement_sha256": prepared_response.json()[
                "acknowledgement_sha256"
            ],
            "operation_id": "release-1",
            "version": "1.0.0",
        }
        repository.thread["revision"] = 4
        stale = await client.post("/api/threads/thread/publish", json=payload)
        assert stale.status_code == 409
        repository.thread["revision"] = 3
        git.current = "d" * 40
        moved = await client.post("/api/threads/thread/publish", json=payload)
        assert moved.status_code == 422 and "branch moved" in moved.text
        git.current = "a" * 40
        released = await client.post("/api/threads/thread/publish", json=payload)
        assert released.status_code == 200, released.text
        assert released.json()["tag"] == "proposal_v1.0.0"
        assert git.commits == git.advances == 1
        assert "imported.ttl" not in git.last_files
        assert "import-shapes.ttl" not in git.last_files
        assert "imported-cqs.json" not in git.last_files
        receipt = json.loads(git.last_files["publication/receipt.json"])
        assert receipt["current_sample_expectations"]["known"] == {
            "reviewed_revision": "current:1",
            "ask": True,
            "rows": None,
        }
        assert any(
            key.startswith("proposal:")
            for key in receipt["current_sample_expectations"]
        )
        if linked:
            linked_url = "https://linked.test/ontology"
            assert linked_url not in git.last_files
            assert receipt["linked_dependency_hashes"][linked_url] == digest(
                inputs.target.base.modules[-1].content
            )
            assert linked_url not in receipt["file_hashes"]


@pytest.mark.asyncio
async def test_reviewed_questions_cannot_authorize_ontology_publication() -> None:
    prepared = prepare_modelling(
        release_inputs(), prompt_yaml=cq_only_recipe(), source=SOURCE
    )
    reply = CompletionResponse(message=Message(role="assistant", content=cq_response()))
    async with CompletionService(MockAdapter([reply])) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    output = encode_modelling_result(prepared, result)
    assert output.kind == "cqs" and output.report.valid
    repository = Repository(prepared, output)
    repository.items.rows["review"]["type"] = "cq_review"
    git = FakeGit()
    app = publication_app(repository, git)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        ready = await client.get("/api/threads/thread/publication/readiness")
        assert ready.status_code == 200, ready.text
        assert ready.json()["questions"] == []
        assert ready.json()["blockers"] == [
            "independent cqs draft cannot be published as an ontology"
        ]
        denied = await client.post(
            "/api/threads/thread/publication/prepare",
            json={
                "expected_revision": 3,
                "draft_item_id": "draft",
                "draft_revision": 1,
                "expected_head_sha": "a" * 40,
                "shapes_review_revision": "shape:1",
                "reviewed_cqs": [],
            },
        )
        assert denied.status_code == 409, denied.text
    assert git.commits == git.advances == 0
    assert not repository.threads.database["publication_preparations"].rows


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["tbox", "abox", "shacl"])
async def test_reviewed_partial_artifact_cannot_authorize_ontology_publication(
    kind: str,
) -> None:
    prepared = prepare_modelling(
        release_inputs(), prompt_yaml=artifact_recipe(kind), source=SOURCE
    )
    response = CompletionResponse(
        message=Message(role="assistant", content=artifact_response(kind))
    )
    async with CompletionService(MockAdapter([response])) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    output = encode_modelling_result(prepared, result)
    assert output.kind == kind and output.report.valid
    repository = Repository(prepared, output)
    repository.items.rows["review"]["type"] = "artifact_review"
    git = FakeGit()
    app = publication_app(repository, git)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        ready = await client.get("/api/threads/thread/publication/readiness")
        assert ready.status_code == 200, ready.text
        assert ready.json()["questions"] == []
        assert ready.json()["blockers"] == [
            f"independent {kind} draft cannot be published as an ontology",
        ]
        denied = await client.post(
            "/api/threads/thread/publication/prepare",
            json={
                "expected_revision": 3,
                "draft_item_id": "draft",
                "draft_revision": 1,
                "expected_head_sha": "a" * 40,
                "shapes_review_revision": "shape:1",
                "reviewed_cqs": [],
            },
        )
        assert denied.status_code == 409, denied.text
    assert git.commits == git.advances == 0
    assert not repository.threads.database["publication_preparations"].rows


@pytest.mark.asyncio
@pytest.mark.parametrize("kind", ["verification", "assessment"])
async def test_reviewed_report_or_ai_findings_cannot_authorize_publication(
    kind: str,
) -> None:
    recipe = verification_recipe() if kind == "verification" else assessment_recipe()
    prepared = prepare_modelling(release_inputs(), prompt_yaml=recipe, source=SOURCE)
    responses = [
        CompletionResponse(message=Message(role="assistant", content=payload))
        for payload in (
            _plan(),
            *(artifact_response(part) for part in ("tbox", "abox", "shacl")),
        )
    ]
    if kind == "assessment":
        responses.append(
            CompletionResponse(
                message=Message(
                    role="assistant",
                    content=assessment_response(),
                )
            )
        )
    async with CompletionService(MockAdapter(responses)) as completion:
        result = await run_modelling(
            prepared,
            execution=ProviderExecution(completion),
            bounded_executor=run_bounded,
        )
    output = encode_modelling_result(prepared, result)
    assert output.kind == kind and output.report.valid
    repository = Repository(prepared, output)
    repository.items.rows["review"]["type"] = "artifact_review"
    git = FakeGit()
    app = publication_app(repository, git)
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        ready = await client.get("/api/threads/thread/publication/readiness")
        assert ready.status_code == 200, ready.text
        assert ready.json()["questions"] == []
        assert ready.json()["blockers"] == [
            f"independent {kind} draft cannot be published as an ontology",
        ]
        denied = await client.post(
            "/api/threads/thread/publication/prepare",
            json={
                "expected_revision": 3,
                "draft_item_id": "draft",
                "draft_revision": 1,
                "expected_head_sha": "a" * 40,
                "shapes_review_revision": "shape:1",
                "reviewed_cqs": [],
            },
        )
        assert denied.status_code == 409, denied.text
    assert git.commits == git.advances == 0
    assert not repository.threads.database["publication_preparations"].rows
