"""CQ capture freezes reported evidence through ordinary project source revisions."""

from datetime import UTC, datetime
import io
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
import pytest
import requests

from datamodel_workflow.core.errors import InvalidRequest
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.corpus.cq_capture import (
    CQCaptureRequest,
    CQManagerCaptureConfig,
)
from datamodel_workflow.corpus.models import (
    CorpusReadAccessDenied,
    CorpusScope,
    SourceRevision,
)
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.corpus.revision_encoding import operation_revision
from datamodel_workflow.http_transport.auth_dependencies import get_authorized_user
from datamodel_workflow.routes.cq_capture import create_cq_capture_router
from datamodel_workflow.runtime.cq_capture import (
    CQManagerCapture,
    load_cq_manager_token,
)

QUESTION = UUID("11111111-1111-4111-8111-111111111111")
REMOTE = UUID("22222222-2222-4222-8222-222222222222")
FOREIGN = UUID("33333333-3333-4333-8333-333333333333")
SCOPE = ThreadScope(project_id="project", owner_id="editor")


class Revisions:
    max_characters = 200_000
    max_sections = 1000

    def __init__(self):
        self.rows = {}
        self.revisions = {}
        self.saves = []
        self.generations = SimpleNamespace(removed_ids=AsyncMock(return_value=set()))

    async def current(self, scope, document_id):
        return self.rows.get(document_id)

    async def read_operation_revision(self, scope, document_id, operation_id):
        return self.revisions.get(operation_revision(scope, document_id, operation_id))

    async def current_many(self, scope, document_ids):
        return {key: self.rows[key] for key in document_ids if key in self.rows}

    async def source_view(self, scope, document_id, revision):
        value = self.rows[document_id]
        assert value.document.revision == revision
        return value, value.document, value.document, True

    async def save(self, scope, document_id, **kwargs):
        self.saves.append(kwargs)
        previous = self.rows.get(document_id)
        assert kwargs["expected_revision"] == (
            previous.document.revision if previous else None
        )
        document = document_reference(
            project_id=scope.project_id,
            corpus_id=scope.corpus_id,
            document_id=document_id,
            revision=operation_revision(scope, document_id, kwargs["operation_id"]),
            text="\n".join(kwargs["sections"]),
        )
        value = SourceRevision(
            document=document,
            sections=tuple(kwargs["sections"]),
            parent=previous.document if previous else None,
            author_id=kwargs["author_id"],
            reason=kwargs["reason"],
            created_at=datetime(2026, 10, 2, tzinfo=UTC),
            origin="manual",
        )
        self.rows[document_id] = value
        self.revisions[document.revision] = value
        return value


class Raw:
    status = 200
    connection = None

    def __init__(self, content):
        self.headers = {"Content-Length": str(len(content))}
        self.stream = io.BytesIO(content)

    def read(self, amount, *, decode_content):
        return self.stream.read(amount)


class Session:
    trust_env = True

    def __init__(self, content, status=200):
        self.content, self.status, self.calls = content, status, []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        if isinstance(self.content, Exception):
            raise self.content
        response = requests.Response()
        response.status_code = self.status
        response.raw = Raw(self.content)
        response.raw.close = lambda: None
        response._content_consumed = True
        return response


def detail(*, project=REMOTE, question=QUESTION, version=1):
    return json.dumps(
        {
            "id": str(question),
            "question": "Which office is documented?",
            "group": {"project": {"id": str(project), "name": "Fixture"}},
            "versionNumber": version,
            "author": {"username": "remote-author"},
            "editor": {"username": "remote-editor"},
            "ratings": [5],
            "exampleAnswer": "An illustration, not an expected answer",
            "sparqlQuery": "SELECT ?office WHERE { ?office ?p ?o }",
            "consolidations": [
                {"sourceQuestionIds": [str(QUESTION)], "targetQuestionId": str(FOREIGN)}
            ],
        },
        indent=2,
    ).encode()


def request(**kwargs):
    return CQCaptureRequest(
        question_id=QUESTION,
        operation_id="capture-one",
        visibility="project",
        reason="Capture selected project evidence",
        **kwargs,
    )


def configured():
    return CQManagerCaptureConfig(
        enabled=True, base_url="https://cq.example/api", remote_project_id=REMOTE
    )


def service(content=None, *, config=None, policy=None, status=200):
    repo = Revisions()
    corpus = CorpusService(repo, CorpusScope("project", "corpus"), search=AsyncMock())
    session = Session(detail() if content is None else content, status)
    capture = CQManagerCapture(
        corpus,
        config=lambda: configured() if config is None else config,
        policy=AsyncMock(
            return_value=(
                CorpusPolicy(edit_user_ids=("editor",)) if policy is None else policy
            )
        ),
        token=lambda: SecretStr("opaque-accessToken"),
        session=session,
    )
    return capture, repo, session


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["disabled", "project", "editor"])
async def test_denied_capture_never_reads_credentials_or_http(mode):
    config = CQManagerCaptureConfig() if mode == "disabled" else configured()
    capture, repo, session = service(config=config)
    capture.token = lambda: pytest.fail("denied capture read credentials")
    scope = (
        SCOPE.model_copy(update={"project_id": "other"}) if mode == "project" else SCOPE
    )
    if mode == "editor":
        scope = scope.model_copy(update={"owner_id": "reader"})
    with pytest.raises((InvalidRequest, CorpusReadAccessDenied)):
        await capture.capture(request(), scope)
    assert not session.calls and not repo.saves


@pytest.mark.asyncio
@pytest.mark.parametrize("raw", [detail(project=FOREIGN), detail(question=FOREIGN)])
async def test_foreign_response_never_becomes_a_source_revision(raw):
    capture, repo, session = service(raw)
    with pytest.raises(CorpusReadAccessDenied):
        await capture.capture(request(), SCOPE)
    assert len(session.calls) == 1 and not repo.saves


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "raw,status",
    [
        (b"x" * 1025, 200),
        (b"private-response", 401),
        (b"private-response", 302),
        (b"invalid-json-secret", 200),
        (requests.ConnectionError("private-endpoint-secret"), 200),
    ],
)
async def test_bounded_failures_do_not_expose_remote_response_or_credentials(
    raw, status
):
    capture, repo, _session = service(
        raw,
        config=configured().model_copy(update={"max_response_bytes": 1024}),
        status=status,
    )
    with pytest.raises(InvalidRequest) as failed:
        await capture.capture(request(), SCOPE)
    assert "private" not in str(failed.value) and "secret" not in str(failed.value)
    assert "opaque-accessToken" not in str(failed.value)
    assert not repo.saves


@pytest.mark.asyncio
async def test_capture_replay_preserves_raw_evidence_and_ordinary_materials(
    monkeypatch,
):
    raw = detail()
    capture, repo, session = service(raw)
    first = await capture.capture(request(), SCOPE)
    session.content = detail(version=2)
    assert await capture.capture(request(), SCOPE) == first
    assert len(session.calls) == len(repo.saves) == 1
    assert repo.saves[0]["sections"][1].encode() == raw
    assert first.captured_by == "editor"
    assert first.evidence.remote_created_at is first.evidence.remote_updated_at is None
    assert first.evidence.remote_version == 1
    call = session.calls[0]
    assert call[0] == f"https://cq.example/api/questions/{QUESTION}"
    assert call[1]["headers"]["Authorization"] == "opaque-accessToken"
    assert call[1]["allow_redirects"] is False and call[1]["stream"] is True
    assert session.trust_env is False
    assert "rationale" not in json.loads(repo.saves[0]["sections"][1])

    from datamodel_workflow.runtime.settings.application import ApplicationSettings
    from datamodel_workflow.projects.config import ProjectConfig
    from datamodel_workflow.runtime.inputs import load_reference_materials
    from MongoDBAPI import database_connector
    import datamodel_workflow.runtime.inputs as inputs

    settings = ApplicationSettings(
        project=ProjectConfig(project_id="project", corpus_id="corpus"),
    )
    monkeypatch.setattr(database_connector, "get_db", AsyncMock(return_value=object()))
    monkeypatch.setattr(inputs, "_runtime_corpus_source", lambda *_args: capture.corpus)
    monkeypatch.setattr(
        inputs, "load_current_project", AsyncMock(return_value=settings.project)
    )
    materials = await load_reference_materials(
        {"selected_cq": first.document}, (), SCOPE, settings
    )
    assert len(materials) == 1 and materials[0].document == first.document
    assert materials[0].text.endswith(raw.decode())


@pytest.mark.asyncio
async def test_capture_replay_returns_original_after_ordinary_source_edit():
    capture, repo, session = service()
    first = await capture.capture(request(), SCOPE)
    later = await capture.corpus.save(
        first.document.document_id,
        sections=("Historian correction of captured source evidence",),
        expected_revision=first.document.revision,
        operation_id="later-edit",
        author_id=SCOPE.owner_id,
        reason="Correct the selected source",
    )
    assert later.parent == first.document
    assert await capture.capture(request(), SCOPE) == first
    assert repo.rows[first.document.document_id] == later
    assert len(session.calls) == 1 and len(repo.saves) == 2


@pytest.mark.asyncio
async def test_current_editor_revocation_during_remote_read_prevents_save():
    capture, repo, session = service()
    original = session.get

    def revoked(*args, **kwargs):
        response = original(*args, **kwargs)
        capture.policy = AsyncMock(return_value=CorpusPolicy(edit_user_ids=()))
        return response

    session.get = revoked
    with pytest.raises(CorpusReadAccessDenied):
        await capture.capture(request(), SCOPE)
    assert not repo.saves


@pytest.mark.asyncio
async def test_operation_reuse_for_another_question_fails_before_remote_read():
    capture, repo, session = service()
    await capture.capture(request(), SCOPE)
    with pytest.raises(InvalidRequest) as failure:
        await capture.capture(
            request().model_copy(update={"question_id": FOREIGN}), SCOPE
        )
    assert failure.value.code == "cq.capture.operation_reuse"
    assert len(session.calls) == len(repo.saves) == 1


def test_public_capture_requires_explicit_project_visibility_and_rejects_secrets():
    body = request().model_dump(mode="json")
    for changed in (
        {key: value for key, value in body.items() if key != "visibility"},
        {**body, "visibility": "private"},
        {**body, "url": "https://other"},
        {**body, "token": "private"},
        {**body, "owner_id": "someone"},
    ):
        with pytest.raises(ValidationError):
            CQCaptureRequest.model_validate(changed)
    assert not CQManagerCaptureConfig().enabled
    assert load_cq_manager_token(environ={}) is None
    assert (
        load_cq_manager_token(environ={"CQ_MANAGER_ACCESS_TOKEN": "unsafe\nheader"})
        is None
    )


def test_capture_route_uses_authenticated_owner_and_installed_project():
    capture, repo, _session = service()

    async def factory():
        return capture

    app = FastAPI()
    app.include_router(
        create_cq_capture_router(project_id="project", service_factory=factory)
    )
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": "editor"}
    with TestClient(app) as client:
        response = client.post(
            "/api/corpus/captures/cq-manager", json=request().model_dump(mode="json")
        )
    assert response.status_code == 200, response.text
    assert response.json()["document"]["project_id"] == "project"
    assert repo.saves[0]["author_id"] == "editor"
