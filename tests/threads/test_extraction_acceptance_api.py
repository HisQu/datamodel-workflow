"""Public revisions, reviewed CQ JSON and read-only prospective dataset checks."""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from datamodel_workflow.core.errors import ResourceNotFound
from datamodel_workflow.corpus.models import CorpusReadAccessDenied
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.extraction.release import (
    ExtractionReleaseRef,
    ProvenanceMapping,
)
from datamodel_workflow.provenance import (
    PROVENANCE_SERIALIZER_SHA256,
    PROVENANCE_SERIALIZER_VERSION,
    PROVENANCE_TERM_ROLES,
)
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.routes.extraction_acceptance import (
    create_extraction_acceptance_router,
)
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.validation.models import ExpectedAnswer
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def _api(database, monkeypatch):
    import datamodel_workflow.threads.acceptance.extraction as domain
    import datamodel_workflow.threads.extraction as drafts
    from datamodel_workflow.threads.extraction_releases import ExtractionReleases

    owner = ThreadScope(project_id="test", owner_id="human")
    source = extraction_source()
    contract = extraction_contract()
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=contract
    )
    reference = ExtractionReleaseRef(
        release_sha256="a" * 64,
        candidate_sha256=candidate.candidate_sha256,
        publication_commit_sha="b" * 40,
        policy_sha256="c" * 64,
        mapping_sha256="d" * 64,
    )
    prepared = prepare_extraction(
        candidate,
        source=source,
        intent="Extract.",
        selection=CompletionSelection(provider="test", model="test"),
    ).model_copy(update={"release": reference})
    flags = {"denied": False, "branch_denied": False}

    async def check_sources(_repository, scope, refs):
        assert scope.project_id == owner.project_id and scope.owner_id == owner.owner_id
        assert refs == (source.document,)
        if flags["denied"]:
            raise CorpusReadAccessDenied("Revoked source grant")

    acceptance = AcceptanceService(
        database, check_sources=check_sources, bounded_executor=run_bounded
    )

    async def thread_get(thread_id, scope):
        if thread_id != "mine" or scope != owner:
            raise ResourceNotFound("Thread not found")
        return SimpleNamespace(branch="main")

    async def frozen(_thread):
        return prepared

    async def factory():
        return SimpleNamespace(
            repository=SimpleNamespace(get=thread_get, prepared_for=frozen),
            acceptance=acceptance,
        )

    async def branch(_branch):
        if flags["branch_denied"]:
            raise ResourceNotFound("Branch not found")

    async def release_get(_self, scope, release_sha256, *, branch):
        assert scope.project_id == owner.project_id and scope.owner_id == owner.owner_id
        assert release_sha256 == reference.release_sha256 and branch == "main"
        return SimpleNamespace(
            candidate=candidate,
            mapping=ProvenanceMapping(
                revision="synthetic-current-mapping",
                serializer=PROVENANCE_SERIALIZER_VERSION,
                serializer_sha256=PROVENANCE_SERIALIZER_SHA256,
                term_roles=PROVENANCE_TERM_ROLES,
            ),
        )

    async def reviewed(_repository, thread_id, scope, **_kwargs):
        assert thread_id == "mine" and scope.project_id == owner.project_id
        return SimpleNamespace(
            thread=SimpleNamespace(branch="main"),
            prepared=prepared,
            output=SimpleNamespace(
                proposal=SimpleNamespace(summary="No person.", abox="")
            ),
        )

    monkeypatch.setattr(ExtractionReleases, "get", release_get)
    monkeypatch.setattr(drafts, "load_reviewed_extraction", reviewed)
    monkeypatch.setattr(domain, "release_reference", lambda _release: reference)
    app = FastAPI()
    app.include_router(
        create_extraction_acceptance_router(
            scope=lambda: owner, service_factory=factory, check_branch=branch
        )
    )
    return app, acceptance, flags, reference


async def test_public_state_and_preview_are_read_only_and_have_no_inherited_oracle(
    disposable_mongo, monkeypatch
):
    app, service, _flags, reference = await _api(disposable_mongo, monkeypatch)
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        state = await client.get("/mine/extraction/acceptance")
        assert state.status_code == 200, state.text
        assert (
            state.json()["expected_accepted_revision"]
            == state.json()["expected_dataset_revision"]
            == 0
        )
        assert state.json()["release_sha256"] == reference.release_sha256
        assert state.json()["pending_operation"] is False
        assert state.json()["corpus_cqs"] == []
        preview = await client.post(
            "/mine/extraction/acceptance-preview",
            json={
                "draft_item_id": "draft:1",
                "draft_revision": 1,
                "expected_dataset_revision": 0,
            },
        )
        assert preview.status_code == 200, preview.text
        assert preview.json()["report"]["cqs"][0]["comparison"]["status"] == "skipped"
        assert (
            len(preview.json()["manifest_sha256"])
            == len(preview.json()["check_sha256"])
            == 64
        )
        stale = await client.post(
            "/mine/extraction/acceptance-preview",
            json={
                "draft_item_id": "draft:1",
                "draft_revision": 1,
                "expected_dataset_revision": 1,
            },
        )
        assert stale.status_code == 409
    assert (
        await service.operations.count_documents({})
        == await service.slots.count_documents({})
        == 0
    )


@pytest.mark.parametrize("boundary", ["thread", "branch", "source"])
async def test_state_and_preview_enforce_owner_branch_and_current_source_grants(
    disposable_mongo, monkeypatch, boundary
):
    app, service, flags, _reference = await _api(disposable_mongo, monkeypatch)
    path = "other" if boundary == "thread" else "mine"
    flags["branch_denied"] = boundary == "branch"
    flags["denied"] = boundary == "source"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        state = await client.get(f"/{path}/extraction/acceptance")
        preview = await client.post(
            f"/{path}/extraction/acceptance-preview",
            json={
                "draft_item_id": "draft:1",
                "draft_revision": 1,
                "expected_dataset_revision": 0,
            },
        )
    assert (
        state.status_code
        == preview.status_code
        == (403 if boundary == "source" else 404)
    )
    assert (
        await service.operations.count_documents({})
        == await service.slots.count_documents({})
        == 0
    )


async def test_accept_json_decodes_explicit_cq_outcomes_without_nested_dataclass_failure(
    disposable_mongo, monkeypatch
):
    app, service, _flags, reference = await _api(disposable_mongo, monkeypatch)
    calls = []

    async def accept(command):
        calls.append(command)
        assert command.corpus_expectations == {
            "canonical:corpus": ExpectedAnswer(reviewed_revision="review:2", ask=False)
        }
        return {
            "accepted_revision": 1,
            "operation_id": command.operation_id,
            "scope": {
                "project_id": command.project_id,
                "branch": "main",
                "task": "extraction",
                "snapshot_sha256": reference.release_sha256,
                "document": command.document.model_dump(mode="json"),
            },
        }

    monkeypatch.setattr(service, "accept_extraction", accept)
    body = {
        "operation_id": "accept:1",
        "draft_item_id": "draft:1",
        "draft_revision": 1,
        "expected_accepted_revision": 0,
        "release_sha256": reference.release_sha256,
        "expected_dataset_revision": 0,
        "dataset_review_revision": "review:dataset",
        "corpus_cqs": [
            {
                "question_id": "canonical:corpus",
                "reviewed_revision": "review:2",
                "ask": False,
            }
        ],
    }
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        accepted = await client.post("/mine/extraction/accept", json=body)
        assert accepted.status_code == 200, accepted.text
        duplicate = await client.post(
            "/mine/extraction/accept",
            json={**body, "corpus_cqs": body["corpus_cqs"] * 2},
        )
        assert duplicate.status_code == 422
    assert len(calls) == 1
    assert (
        await service.operations.count_documents({})
        == await service.slots.count_documents({})
        == 0
    )


async def test_state_reads_verified_member_refs_without_loading_rdf_and_reports_pending_head(
    disposable_mongo, monkeypatch
):
    import datamodel_workflow.threads.acceptance.extraction as domain
    from datamodel_workflow.core.content_hash import json_sha256

    app, service, _flags, reference = await _api(disposable_mongo, monkeypatch)
    source = extraction_source().document
    owner = ThreadScope(project_id="test", owner_id="human")
    key = domain._dataset_key(owner, source, reference.release_sha256, "main")
    previous = {
        "revision": 1,
        "operation_id": "prior",
        "manifest_sha256": "e" * 64,
        "check_sha256": "f" * 64,
    }
    record = {
        "dataset": {
            "key": key,
            "revision": 1,
            "manifest_sha256": previous["manifest_sha256"],
            "check_sha256": previous["check_sha256"],
            "members": [{"source": source.model_dump(mode="json")}],
        }
    }
    record["record_sha256"] = json_sha256(record)
    await service.operations.insert_one(
        {"_id": "prior", "state": "complete", "record": record}
    )
    await service.slots.insert_one(
        {
            "_id": key,
            "revision": 2,
            "current": {"operation_id": "pending"},
            "previous": previous,
            "pending_operation_id": "pending",
            "published": False,
        }
    )

    async def forbid_rdf(*_args, **_kwargs):
        raise AssertionError("State reads must not load member ABoxes")

    monkeypatch.setattr(domain, "_members", forbid_rdf)

    async def authorize(_repository, _owner, refs):
        assert refs == (source, source)

    service.check_sources = authorize
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        state = await client.get("/mine/extraction/acceptance")
        assert state.status_code == 200, state.text
        assert state.json()["expected_dataset_revision"] == 1
        assert state.json()["pending_operation"] is True
        stale = await client.post(
            "/mine/extraction/acceptance-preview",
            json={
                "draft_item_id": "draft:1",
                "draft_revision": 1,
                "expected_dataset_revision": 1,
            },
        )
        assert stale.status_code == 409
    assert (
        await service.operations.count_documents({})
        == await service.slots.count_documents({})
        == 1
    )
