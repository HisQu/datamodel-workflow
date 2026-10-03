"""Neutral document HTTP reads over real runner, receipt and result authorities."""

from copy import deepcopy
from datetime import UTC, datetime
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from datamodel_workflow.core.errors import InvalidRequest, ResourceNotFound
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.corpus.documents import document_identity, document_key
from datamodel_workflow.corpus.models import CorpusScope, SourceRevision
from datamodel_workflow.corpus.service import CorpusService
from datamodel_workflow.corpus.sources import SourceRecord
from datamodel_workflow.pipeline.models import AutomationPolicy
from datamodel_workflow.routes.documents import create_documents_router
from datamodel_workflow.runtime.bounded_execution import run_bounded
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.runtime.documents import Documents
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.runtime.pipeline_acceptance import (
    PipelineAcceptance,
    build_result_resolver,
)
from datamodel_workflow.runtime.settings.application import ApplicationSettings
from datamodel_workflow.runtime.settings.deployment import load_database_settings
from datamodel_workflow.steps.kinds.installed import REGISTRY
from datamodel_workflow.steps.models import HumanInput, StepServices
from tests.pipeline.fixtures import (
    Collection,
    Database,
    model_response,
    plan_response,
    prepared,
    source_document,
)
from tests.support.accepted_examples import annotations
from tests.support.pipeline_recording import execute_recorded

pytest_plugins = ("tests.support.mongo",)
DOCUMENT = "Notebook/ä: page 7"


def matches(row, query):
    for key, expected in query.items():
        value = row.get(key)
        if isinstance(expected, dict) and "$elemMatch" in expected:
            if not any(matches(item, expected["$elemMatch"]) for item in value or ()):
                return False
        elif isinstance(expected, dict) and "$gt" in expected:
            if value is None or value <= expected["$gt"]:
                return False
        elif isinstance(expected, dict) and "$exists" in expected:
            if (key in row) != expected["$exists"]:
                return False
        elif value != expected:
            return False
    return True


class Cursor:
    def __init__(self, rows):
        self.rows = rows

    def sort(self, name, direction):
        self.rows.sort(key=lambda row: row[name], reverse=direction < 0)
        return self

    def limit(self, count):
        self.rows = self.rows[:count]
        return self

    async def to_list(self, length=None):
        return deepcopy(self.rows[:length])


class ReadCollection(Collection):
    async def find_one(self, query, *args, **kwargs):
        return next(
            (deepcopy(row) for row in self.rows.values() if matches(row, query)), None
        )

    def find(self, query, *args, **kwargs):
        return Cursor(
            [deepcopy(row) for row in self.rows.values() if matches(row, query)]
        )

    async def replace_one(self, query, row, **kwargs):
        previous = await self.find_one(query)
        self.rows[row["_id"]] = deepcopy(row)
        return SimpleNamespace(matched_count=int(previous is not None))


class ReadDatabase(Database):
    def __missing__(self, name):
        self[name] = ReadCollection()
        return self[name]


class Revisions:
    def __init__(self, document):
        self.scope = CorpusScope("project", "corpus")
        self.rows = {
            document.document.revision: SourceRevision(
                document=document.document,
                sections=(document.text,),
                parent=None,
                author_id="curator",
                reason="Fictional notebook import",
                created_at=datetime(2026, 10, 3, tzinfo=UTC),
                origin="import",
            )
        }
        self.current_revision = document.document.revision
        self.visible = {document.document}

    async def current(self, scope, identity):
        if scope != self.scope or identity != DOCUMENT:
            return None
        return self.rows[self.current_revision]

    async def source_view(self, scope, identity, revision=None):
        current = await self.current(scope, identity)
        selected = self.rows.get(revision or self.current_revision)
        if current is None or selected is None:
            raise ResourceNotFound("Source revision not found")
        return (
            selected,
            current,
            next(iter(self.rows.values())).document,
            selected.document in self.visible,
        )


async def produced(database, document, *, model=False):
    kinds = ("annotate", "plan", "turtle") if model else ("annotate",)
    frozen = await prepared(
        REGISTRY,
        name="ner_opa" if model else "annotation",
        documents=(document,),
        automation=AutomationPolicy(human_steps=kinds),
    )
    inputs = {
        "annotate": HumanInput(
            step_id="annotate",
            actor_id="owner",
            reason="Exact source annotation",
            payload=annotations("Alice").payload,
        )
    }
    if model:
        inputs.update(
            {
                kind: HumanInput(
                    step_id=kind,
                    actor_id="owner",
                    reason="Fictional checked modelling",
                    payload=value,
                )
                for kind, value in (
                    ("plan", plan_response()),
                    ("turtle", model_response()),
                )
            }
        )
    outcome, runtime, thread = await execute_recorded(
        frozen,
        StepServices(run_bounded),
        database=database,
        human_inputs=inputs,
    )
    assert outcome.status == "paused"
    return frozen, runtime, thread, outcome.checkpoints[-1].result


def http_app(service):
    async def scope(x_owner: str = Header("owner"), x_project: str = Header("project")):
        return ThreadScope(project_id=x_project, owner_id=x_owner)

    async def factory():
        return service

    app = FastAPI()
    app.include_router(create_documents_router(service_factory=factory, scope=scope))
    return app


@pytest_asyncio.fixture
async def documents(monkeypatch):
    database = ReadDatabase()
    database.client = MagicMock()
    session = database.client.start_session.return_value.__aenter__.return_value
    session.start_transaction = AsyncMock(return_value=MagicMock())
    source = source_document(DOCUMENT)
    revisions = Revisions(source)
    settings = ApplicationSettings(
        project={
            "project_id": "project",
            "corpus_id": "corpus",
            "corpus_policy": {"read_user_ids": ["owner", "reader"]},
        }
    )
    for identity in ("owner", "reader"):
        await database[load_database_settings().users_collection].insert_one(
            {
                "_id": identity,
                "permission_level": 1,
            }
        )

    async def visible(_repository, scope, references):
        return (
            set(references) & revisions.visible if scope == revisions.scope else set()
        )

    monkeypatch.setattr(CorpusRepository, "visible_references", visible)

    async def current_many(_repository, scope, identities):
        current = await revisions.current(scope, DOCUMENT)
        return {DOCUMENT: current} if DOCUMENT in identities and current else {}

    async def source_view(_repository, scope, identity, revision=None):
        return await revisions.source_view(scope, identity, revision)

    monkeypatch.setattr(CorpusRepository, "current_many", current_many)
    monkeypatch.setattr(CorpusRepository, "source_view", source_view)
    access = CurrentCorpusAccess(settings, database)
    frozen, runtime, thread, result = await produced(database, source)
    resolver, _ = build_result_resolver(runtime.store, REGISTRY, access)
    service = Documents(
        CorpusService(revisions, revisions.scope, search=AsyncMock()), access, resolver
    )

    async def accept(
        target=result, run=frozen, accepted_thread=thread, operation="accept-1"
    ):
        return await PipelineAcceptance(
            database,
            run,
            branch="main",
            thread_id=accepted_thread.thread_id,
            access=access,
        )(target, "owner", operation)

    app = http_app(service)
    client = AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )
    async with client:
        yield SimpleNamespace(
            client=client,
            app=app,
            service=service,
            database=database,
            source=source,
            revisions=revisions,
            settings=settings,
            accept=accept,
            result=result,
        )


@pytest.mark.asyncio
async def test_document_discovers_opaque_key_and_only_genuinely_accepted_layers(
    documents,
):
    client = documents.client
    response = await client.get(
        "/api/corpus/documents", params={"document_id": DOCUMENT, "corpus_id": "corpus"}
    )
    assert response.status_code == 200
    view = response.json()
    assert view["source"]["revision"][
        "document"
    ] == documents.source.document.model_dump(mode="json")
    assert view["source"]["revision"]["sections"] == ["Alice"]
    key = view["source"]["document_key"]
    assert document_identity(key) == ("corpus", DOCUMENT)
    assert view["results"]["items"] == []  # Valid, recorded draft is not accepted.
    receipt = await documents.accept()
    accepted = await client.get(
        f"/api/corpus/documents/{key}/results", params={"type": "annotations"}
    )
    assert accepted.status_code == 200
    item = accepted.json()["items"][0]
    assert item["receipt"] == receipt.model_dump(mode="json")
    assert item["result"]["reference"] == documents.result.reference.model_dump(
        mode="json"
    )
    assert item["current_acceptance"] and item["matches_selected_revision"]
    assert item["provenance"][
        "producer"
    ] == documents.result.reference.origin.model_dump(mode="json")
    assert item["provenance"]["lineage_path"] == "/api/results/lineage"
    assert (
        await client.get(
            f"/api/corpus/documents/{key}/results", params={"type": "model"}
        )
    ).json()["items"] == []
    rejected = await client.get(
        f"/api/corpus/documents/{key}/results", params={"type": "datamodel"}
    )
    assert (
        rejected.status_code == 422
        and rejected.json()["detail"]["code"] == "pipeline.unknown_result"
    )


@pytest.mark.asyncio
async def test_type_filter_reads_real_model_acceptance_and_paginates(documents):
    await documents.accept()
    frozen, _runtime, thread, model = await produced(
        documents.database, documents.source, model=True
    )
    await documents.accept(model, frozen, thread, "accept-model")
    key = document_key("corpus", DOCUMENT)
    response = await documents.client.get(
        f"/api/corpus/documents/{key}/results", params={"type": "model"}
    )
    assert response.status_code == 200
    assert [item["result_type"] for item in response.json()["items"]] == ["model"]
    assert response.json()["items"][0]["result"]["payload"] == model.payload
    first = (
        await documents.client.get(
            f"/api/corpus/documents/{key}/results", params={"limit": 1}
        )
    ).json()
    assert first["next_after"]
    second = (
        await documents.client.get(
            f"/api/corpus/documents/{key}/results",
            params={"limit": 1, "after": first["next_after"]},
        )
    ).json()
    assert len(second["items"]) == 1 and second["next_after"] is None
    assert first["items"][0]["result_type"] != second["items"][0]["result_type"]


@pytest.mark.asyncio
async def test_current_document_retains_exact_old_acceptance_and_revision_history(
    documents,
):
    receipt = await documents.accept()
    original = documents.source.document
    changed = document_reference(
        project_id=original.project_id,
        corpus_id=original.corpus_id,
        document_id=original.document_id,
        revision="corrected:2",
        text="Alice Smith",
    )
    documents.revisions.rows[changed.revision] = SourceRevision(
        document=changed,
        sections=("Alice Smith",),
        parent=original,
        author_id="curator",
        reason="Fictional correction",
        created_at=datetime(2026, 10, 3, tzinfo=UTC),
    )
    documents.revisions.current_revision = changed.revision
    documents.revisions.visible.add(changed)
    key = document_key("corpus", DOCUMENT)
    response = await documents.client.get(f"/api/corpus/documents/{key}/results")
    assert response.status_code == 200
    assert response.json()["selected"] == changed.model_dump(mode="json")
    item = response.json()["items"][0]
    assert item["receipt"] == receipt.model_dump(mode="json")
    assert item["documents"] == [original.model_dump(mode="json")]
    assert not item["matches_selected_revision"]
    old = await documents.client.get(
        f"/api/corpus/documents/{key}/results", params={"revision": original.revision}
    )
    assert (
        old.status_code == 200 and old.json()["items"][0]["matches_selected_revision"]
    )
    documents.revisions.visible.remove(original)
    assert (
        await documents.client.get(f"/api/corpus/documents/{key}/results")
    ).status_code == 403


@pytest.mark.asyncio
async def test_revision_history_preserves_replaced_acceptance_receipts(documents):
    first = await documents.accept()
    second = await documents.accept(operation="replace")
    key = document_key("corpus", DOCUMENT)
    current = await documents.client.get(f"/api/corpus/documents/{key}/results")
    assert current.status_code == 200
    assert [item["receipt"] for item in current.json()["items"]] == [
        second.model_dump(mode="json")
    ]
    archived = await documents.client.get(
        f"/api/corpus/documents/{key}/results",
        params={"revision": documents.source.document.revision},
    )
    assert archived.status_code == 200
    items = {item["receipt"]["operation_id"]: item for item in archived.json()["items"]}
    assert items[first.operation_id]["receipt"] == first.model_dump(mode="json")
    assert not items[first.operation_id]["current_acceptance"]
    assert items[second.operation_id]["current_acceptance"]


@pytest.mark.asyncio
async def test_read_scope_never_exposes_another_owners_acceptance(documents):
    await documents.accept()
    key = document_key("corpus", DOCUMENT)
    response = await documents.client.get(
        f"/api/corpus/documents/{key}/results", headers={"x-owner": "reader"}
    )
    assert response.status_code == 200 and response.json()["items"] == []
    assert (
        await documents.client.get(
            f"/api/corpus/documents/{key}/results", headers={"x-project": "foreign"}
        )
    ).status_code == 404
    assert (
        await documents.client.get(
            f"/api/corpus/documents/{document_key('foreign', DOCUMENT)}/results"
        )
    ).status_code == 404
    assert (
        await documents.client.get(
            f"/api/corpus/documents/{key}/results", headers={"x-owner": "denied"}
        )
    ).status_code == 403


@pytest.mark.asyncio
async def test_current_row_without_matching_receipt_cannot_claim_acceptance(documents):
    await documents.accept()
    documents.database["acceptance_operations"].rows.clear()
    response = await documents.client.get(
        f"/api/corpus/documents/{document_key('corpus', DOCUMENT)}/results"
    )
    assert (
        response.status_code == 500
        and response.json()["detail"]["code"] == "integrity_violation"
    )


@pytest.mark.parametrize(
    "key", ["not-a-json-key", "W10", document_key("corpus", DOCUMENT) + "="]
)
def test_document_identity_rejects_invalid_or_noncanonical_keys(key):
    with pytest.raises(InvalidRequest):
        document_identity(key)


@pytest.mark.asyncio
async def test_document_route_schemas_are_concrete(documents):
    schema = documents.app.openapi()
    assert schema["paths"]["/api/corpus/documents"]["get"]["responses"]["200"][
        "content"
    ]["application/json"]["schema"] == {"$ref": "#/components/schemas/DocumentView"}
    assert "AcceptedDocumentResult" in schema["components"]["schemas"]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_document_http_uses_real_source_and_acceptance_journals(disposable_mongo):
    database = disposable_mongo
    repository = CorpusRepository(database)
    await repository.ensure_indexes()
    corpus_scope = CorpusScope("project", "corpus")
    source = source_document(DOCUMENT)
    original = await repository.bootstrap(
        corpus_scope,
        SourceRecord(DOCUMENT, source.document.revision, (source.text,)),
        origin="fictional-notebook",
    )
    assert original.document == source.document
    settings = ApplicationSettings(
        project={
            "project_id": "project",
            "corpus_id": "corpus",
            "corpus_policy": {"read_user_ids": ["owner", "reader"]},
        }
    )
    for identity in ("owner", "reader"):
        await database[load_database_settings().users_collection].insert_one(
            {"_id": identity, "permission_level": 1}
        )
    access = CurrentCorpusAccess(settings, database)
    frozen, runtime, thread, result = await produced(database, source)
    resolver, _ = build_result_resolver(runtime.store, REGISTRY, access)
    service = Documents(
        CorpusService(repository, corpus_scope, search=AsyncMock()), access, resolver
    )
    acceptance = PipelineAcceptance(
        database, frozen, branch="main", thread_id=thread.thread_id, access=access
    )
    async with AsyncClient(
        transport=ASGITransport(app=http_app(service)), base_url="http://test"
    ) as client:
        query = {"document_id": DOCUMENT, "corpus_id": "corpus"}
        draft = await client.get("/api/corpus/documents", params=query)
        assert draft.status_code == 200 and draft.json()["results"]["items"] == []
        key = draft.json()["source"]["document_key"]
        receipt = await acceptance(result, "owner", "accept-notebook")
        accepted = await client.get(
            f"/api/corpus/documents/{key}/results", params={"type": "annotations"}
        )
        assert accepted.status_code == 200
        assert accepted.json()["items"][0]["receipt"] == receipt.model_dump(mode="json")
        changed = await repository.save(
            corpus_scope,
            DOCUMENT,
            sections=("Alice Smith",),
            expected_revision=original.document.revision,
            operation_id="correct-notebook",
            author_id="owner",
            reason="Fictional OCR correction",
        )
        current = await client.get("/api/corpus/documents", params=query)
        assert current.json()["source"]["revision"][
            "document"
        ] == changed.document.model_dump(mode="json")
        assert not current.json()["results"]["items"][0]["matches_selected_revision"]
        archived = await client.get(
            f"/api/corpus/documents/{key}/results",
            params={"revision": original.document.revision},
        )
        assert archived.status_code == 200
        assert archived.json()["selected"] == original.document.model_dump(mode="json")
        assert archived.json()["items"][0]["receipt"] == receipt.model_dump(mode="json")
        private = await client.get(
            f"/api/corpus/documents/{key}/results", headers={"x-owner": "reader"}
        )
        assert private.status_code == 200 and private.json()["items"] == []
        assert (
            await client.get(
                f"/api/corpus/documents/{key}/results", params={"type": "model"}
            )
        ).json()["items"] == []
