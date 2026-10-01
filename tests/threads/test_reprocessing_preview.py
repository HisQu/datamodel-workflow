"""Read-only HTTP selection over real scoped batch/source/acceptance selectors.

Release verification is injected; shared release engineering proofs cover approval.
The accepted metadata fixtures deliberately contain no historical RDF payload.
"""

from datamodel_workflow.runtime.bounded_execution import run_bounded

from datamodel_workflow.application_settings import ApplicationSettings
from datamodel_workflow.routes.thread_dependencies import ExtractionPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadPreparations
from datamodel_workflow.routes.thread_dependencies import ThreadServices
from copy import deepcopy
from types import SimpleNamespace

import httpx
import pytest
from fastapi import FastAPI

from datamodel_workflow.auth import get_authorized_user
from datamodel_workflow.corpus.config import CorpusPolicy
from datamodel_workflow.corpus.models import CorpusScope
from datamodel_workflow.runtime.corpus.repository import CorpusRepository
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import (
    prepare_extraction,
    extraction_configuration_sha256,
)
from datamodel_workflow.extraction.config import ExtractionLimits
from datamodel_workflow.extraction.release import ExtractionReleaseRef
from datamodel_workflow.generation.context import CompletionSelection
from datamodel_workflow.core.source import SourceDocument
from datamodel_workflow.projects.config import ProjectConfig
from datamodel_workflow.corpus.sources import SourceRecord
from datamodel_workflow.runtime.corpus.sources import reprocessing_source_references
from datamodel_workflow.routes.thread_batches import BatchRequest, create_batch_router
from datamodel_workflow.runtime.inputs import CurrentCorpusAccess
from datamodel_workflow.core.text_references import segment_reference
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.acceptance.projection import slot_key
from datamodel_workflow.threads.batch_inputs import BatchStartRequest
from datamodel_workflow.threads.batches import BatchService
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.core.scopes import AcceptedScope, ThreadScope
from datamodel_workflow.threads.repository import ThreadRepository
from datamodel_workflow.threads.queue import queued_work, now_utc
from datamodel_workflow.threads.prepared import make_attempt
from datamodel_workflow.threads.service import ThreadService
from tests.support.extraction import PROMPT, SOURCE, extraction_contract

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def _snapshot(database):
    return {
        name: await database[name].find({}).sort("_id", 1).to_list(None)
        for name in await database.list_collection_names()
    }


async def _environment(database, monkeypatch, *, count=2, maximum=200):
    import datamodel_workflow.threads.reprocessing as domain
    from datamodel_workflow.threads.extraction_releases import ExtractionReleases

    owner = ThreadScope(project_id="test", owner_id="human")
    corpus = CorpusScope("test", "records")
    policy = CorpusPolicy(read_user_ids=("human",))
    access = CurrentCorpusAccess(
        ApplicationSettings(
            project=ProjectConfig(
                project_id="test",
                corpus_id="records",
                corpus_adapter="versioned",
                corpus_policy=policy,
            )
        ),
        database,
    )
    flags = {"denied": False, "owner": "human", "checks": 0, "factory": 0}
    monkeypatch.setattr(
        CurrentCorpusAccess,
        "current_policy",
        lambda _self: CorpusPolicy(read_user_ids=()) if flags["denied"] else policy,
    )
    repository = ThreadRepository(database)
    acceptance = AcceptanceService(database, bounded_executor=run_bounded)
    service = ThreadService(repository, acceptance, policy=WorkerPolicy())
    batch = BatchService(service, max_batch_documents=maximum)
    candidate = prepare_candidate(
        prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
    )
    reference = ExtractionReleaseRef(
        release_sha256="a" * 64,
        candidate_sha256=candidate.candidate_sha256,
        publication_commit_sha="b" * 40,
        policy_sha256="c" * 64,
        mapping_sha256="d" * 64,
    )
    identifiers = [f"record-{number}" for number in range(count)]
    sources = {}
    corpus_repository = CorpusRepository(database)
    for identifier in identifiers:
        row = await corpus_repository.bootstrap(
            corpus, SourceRecord(identifier, "v1", ("Alice is a person.",))
        )
        text = "Alice is a person."
        sources[identifier] = SourceDocument(
            source_id=identifier,
            document=row.document,
            text=text,
            segments=(
                segment_reference(
                    document=row.document,
                    segment_id="whole",
                    text=text,
                    start=0,
                    end=len(text),
                ),
            ),
        )
    selection = CompletionSelection(provider="test", model="test")

    def prepared(identifier):
        return prepare_extraction(
            candidate,
            source=sources[identifier],
            intent="Extract people.",
            selection=selection,
            release=reference,
        )

    async def checked(_repository, scope, refs):
        flags["checks"] += 1
        assert scope == owner
        await access.require_readonly_sources(scope.owner_id, refs)

    async def prepare(identifier, *_args):
        return prepared(identifier)

    await batch.start(
        owner,
        BatchStartRequest(
            batch_id="prior",
            branch="main",
            intent="Extract people.",
            document_ids=identifiers,
            selection=selection,
            personal_prompt=None,
            task="extraction",
            candidate_sha256=candidate.candidate_sha256,
            release_sha256=reference.release_sha256,
        ),
        prepare=prepare,
        check_frozen_sources=checked,
    )
    for position, identifier in enumerate(identifiers):
        thread_id = f"prior_{position:03d}"
        thread = await repository.get(thread_id, owner)
        operation_id = f"accepted-{position}"
        provenance = {
            "operation_id": operation_id,
            "thread_id": thread_id,
            "attempt_id": thread.current_attempt_id,
            "draft_item_id": f"draft-{position}",
            "draft_revision": 1,
        }
        accepted_scope = AcceptedScope(
            project_id="test",
            branch="main",
            task="extraction",
            snapshot_sha256=reference.release_sha256,
            document=sources[identifier].document,
        ).model_dump(mode="json")
        await database.acceptance_operations.insert_one(
            {
                "_id": operation_id,
                **owner.model_dump(),
                "state": "complete",
                "scope": accepted_scope,
                "dataset_published": True,
                "result": {"accepted_revision": 1},
                "record": {"provenance": provenance},
            }
        )
        await database.accepted_results.insert_one(
            {
                "_id": slot_key(accepted_scope),
                "scope": accepted_scope,
                "published": True,
                "current": {"revision": 1, "provenance": provenance},
            }
        )
        await database.threads.update_one(
            {"_id": thread_id},
            {
                "$set": {
                    "status": "accepted",
                    "accept_operation_id": operation_id,
                    "accepted_revision": 1,
                    "current_draft": {"item_id": f"draft-{position}", "revision": 1},
                }
            },
        )
    target = deepcopy(await database.threads.find_one({"_id": "prior_000"}))
    target.update({"_id": "target", "lane": "interactive", "batch_id": None})
    await database.threads.insert_one(target)
    for row in await database.thread_items.find({"thread_id": "prior_000"}).to_list(
        None
    ):
        copied = {**row, "thread_id": "target", "_id": "target:" + row["item_id"]}
        await database.thread_items.insert_one(copied)

    async def release_get(_self, scope, sha, *, branch):
        assert scope == owner and branch == "main"
        return SimpleNamespace(
            reference=reference.model_copy(update={"release_sha256": sha})
        )

    monkeypatch.setattr(ExtractionReleases, "get", release_get)
    monkeypatch.setattr(domain, "release_reference", lambda release: release.reference)
    monkeypatch.setattr(
        domain, "require_current_provenance_mapping", lambda _release: None
    )

    async def factory():
        flags["factory"] += 1
        return service

    async def forbidden(*_args, **_kwargs):
        pytest.fail("preview must not prepare, invoke a provider or schedule work")

    async def branch(value):
        assert value == "main"

    app = FastAPI()
    app.dependency_overrides[get_authorized_user] = lambda: {"_id": flags["owner"]}
    app.include_router(
        create_batch_router(
            source_references=reprocessing_source_references,
            project_id="test",
            max_batch_documents=maximum,
            check_reprocessing_sources=checked,
            services=ThreadServices(
                service_factory=factory,
                check_branch=branch,
                corpus_policy=access.allows_read,
                check_frozen_sources=forbidden,
            ),
            preparations=ThreadPreparations(annotation=forbidden),
            extraction=ExtractionPreparations(released=forbidden),
        )
    )
    return SimpleNamespace(
        app=app,
        database=database,
        owner=owner,
        corpus=corpus,
        sources=sources,
        reference=reference,
        prepared=prepared,
        flags=flags,
        access=access,
        body={
            "corpus_id": "records",
            "document_ids": identifiers,
            "target_thread_id": "target",
            "target_release_sha256": reference.release_sha256,
        },
    )


async def _post(env, body=None):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=env.app), base_url="http://test"
    ) as client:
        return await client.post(
            "/api/thread-batches/prior/reprocessing-preview", json=body or env.body
        )


async def test_exact_accepted_cohort_is_unchanged_and_preview_never_writes(
    disposable_mongo, monkeypatch
):
    env = await _environment(disposable_mongo, monkeypatch)
    before = await _snapshot(disposable_mongo)
    response = await _post(env)
    assert response.status_code == 200, response.text
    value = response.json()
    assert value["document_ids"] == [] and value["batch_request"] is None
    assert all(
        member["status"] == "unchanged" and member["reasons"] == []
        for member in value["members"]
    )
    assert (
        value["members"][0]["prior"]["input_sha256"]
        == env.prepared("record-0").input_sha256
    )
    assert await _snapshot(disposable_mongo) == before
    assert (
        env.flags["checks"] == 3
    )  # initial batch authorization, target, bulk evidence


@pytest.mark.parametrize(
    "change",
    ["source", "target_source", "release", "intent", "selection", "output", "budget"],
)
async def test_exact_source_or_configuration_change_selects_conservatively(
    disposable_mongo, monkeypatch, change
):
    env = await _environment(disposable_mongo, monkeypatch)
    expected = ["record-0", "record-1"]
    source_change = change in {"source", "target_source"}
    if source_change:
        identifier = "record-0" if change == "target_source" else "record-1"
        repository = CorpusRepository(disposable_mongo)
        changed = await repository.save(
            env.corpus,
            identifier,
            sections=("Alice is another person.",),
            expected_revision="v1",
            operation_id="correct",
            author_id="human",
            reason="Reviewed correction",
        )
        # Restore the exact original bytes as a separately reviewed revision.
        restored = await repository.save(
            env.corpus,
            identifier,
            sections=("Alice is a person.",),
            expected_revision=changed.document.revision,
            operation_id="restore",
            author_id="human",
            reason="Review restored original wording",
        )
        assert (
            restored.document.text_sha256
            == env.sources[identifier].document.text_sha256
        )
        assert restored.document.revision != env.sources[identifier].document.revision
        expected = [identifier]
    else:
        payload = env.prepared("record-0").model_dump(mode="json")
        if change == "release":
            payload["release"]["release_sha256"] = "e" * 64
            env.body["target_release_sha256"] = "e" * 64
        elif change == "intent":
            payload["intent"] = "Extract names conservatively."

        elif change == "selection":
            payload["selection"] = CompletionSelection(
                provider="openai",
                model="fixture-model",
                connection_id="chosen-personal",
            ).model_dump(mode="json")
        elif change == "output":
            payload["max_output_tokens"] = 1000
        else:
            payload["request_token_budget"] = 30000
        repository = ThreadRepository(disposable_mongo)
        target = await repository.get("target", env.owner)
        item = await repository.item_for(target, target.current_attempt_id)
        assert item.type == "attempt"
        updated_preparation = prepare_extraction(
            env.prepared("record-0").candidate,
            source=env.sources["record-0"],
            intent=payload["intent"],
            selection=CompletionSelection.model_validate(payload["selection"]),
            release=ExtractionReleaseRef.model_validate(payload["release"]),
            limits=ExtractionLimits.model_validate(
                {
                    key: payload[key]
                    for key in ExtractionLimits.model_fields
                    if key in payload
                }
            ),
        )
        stored = await repository.store_prepared(updated_preparation)
        attempt = make_attempt(
            updated_preparation, item.body.intent_item_ids
        ).model_copy(update={"attempt_id": item.item_id})
        body, _ = repository.attempt_state(
            attempt, queued_work(stored, WorkerPolicy(), now_utc()), stored
        )
        await disposable_mongo.thread_items.update_one(
            {"thread_id": "target", "item_id": item.item_id}, {"$set": {"body": body}}
        )
    before = await _snapshot(disposable_mongo)
    response = await _post(env)
    assert response.status_code == 200, response.text
    value = response.json()
    assert value["document_ids"] == expected
    reasons = value["members"][0 if change == "target_source" else 1]["reasons"]
    assert ("source_changed" if source_change else "configuration_changed") in reasons
    if change == "release":
        assert "release_changed" in reasons
    starter = BatchRequest.model_validate(value["batch_request"])
    assert (
        starter.document_ids == expected
        and starter.release_sha256 == env.body["target_release_sha256"]
    )
    assert await _snapshot(disposable_mongo) == before


@pytest.mark.parametrize(
    "change,reason",
    [
        ("unaccepted", "prior_not_accepted"),
        ("foreign_operation", "prior_not_accepted"),
        ("missing", "missing_prior"),
        ("unknown", "unknown_prior"),
    ],
)
async def test_missing_unknown_and_unrelated_accepted_evidence_never_marks_unchanged(
    disposable_mongo, monkeypatch, change, reason
):
    env = await _environment(disposable_mongo, monkeypatch)
    if change == "unaccepted":
        await disposable_mongo.threads.update_one(
            {"_id": "prior_001"}, {"$set": {"status": "failed"}}
        )
    elif change == "foreign_operation":
        await disposable_mongo.acceptance_operations.update_one(
            {"_id": "accepted-1"}, {"$set": {"owner_id": "other"}}
        )
    elif change == "missing":
        await disposable_mongo.threads.delete_one({"_id": "prior_001"})
    else:
        await disposable_mongo.threads.update_one(
            {"_id": "prior_001"}, {"$set": {"work": None}}
        )
    response = await _post(env)
    assert response.status_code == 200, response.text
    assert response.json()["document_ids"] == ["record-1"]
    assert reason in response.json()["members"][1]["reasons"]


@pytest.mark.parametrize(
    "change", ["grant", "owner", "cohort_bound", "duplicate", "release", "corpus"]
)
async def test_scope_and_bounds_fail_without_repair_or_provider_calls(
    disposable_mongo, monkeypatch, change
):
    env = await _environment(disposable_mongo, monkeypatch, maximum=2)
    expected_status = 422
    if change == "grant":
        env.flags["denied"] = True
        expected_status = 403
    elif change == "owner":
        env.flags["owner"] = "other"
        monkeypatch.setattr(
            CurrentCorpusAccess, "current_policy", lambda _self: CorpusPolicy()
        )
        expected_status = 404
    elif change == "cohort_bound":
        env.body["document_ids"].append("extra")
    elif change == "duplicate":
        env.body["document_ids"] = ["record-0", "record-0"]
    elif change == "release":
        env.body["target_release_sha256"] = "e" * 64
    else:
        env.body["corpus_id"] = "other"
    before = await _snapshot(disposable_mongo)
    response = await _post(env)
    assert response.status_code == expected_status, response.text
    assert await _snapshot(disposable_mongo) == before
    if change == "grant":
        assert env.flags["factory"] == 0


@pytest.mark.parametrize("change", ["batch_link", "document"])
async def test_corrupt_prior_child_identity_rejects_instead_of_guessing(
    disposable_mongo, monkeypatch, change
):
    env = await _environment(disposable_mongo, monkeypatch)
    if change == "batch_link":
        await disposable_mongo.threads.update_one(
            {"_id": "prior_001"}, {"$set": {"batch_id": "elsewhere"}}
        )
    else:
        await disposable_mongo.thread_items.update_one(
            {"thread_id": "prior_001", "type": "attempt"},
            {"$set": {"body.prepared.source.document.document_id": "elsewhere"}},
        )
    response = await _post(env)
    assert response.status_code == 500, response.text
    assert response.json()["detail"]["code"] == "integrity_violation"


@pytest.mark.parametrize("race", [False, True])
async def test_pending_publication_never_repairs_even_between_snapshot_and_authorization(
    disposable_mongo, monkeypatch, race
):
    env = await _environment(disposable_mongo, monkeypatch)

    async def forbidden(*_args, **_kwargs):
        pytest.fail("read-only preview must not repair or bootstrap corpus data")

    monkeypatch.setattr(CorpusRepository, "_flush_pending", forbidden)
    monkeypatch.setattr(CorpusRepository, "bootstrap", forbidden)
    before = None

    async def make_pending():
        nonlocal before
        await disposable_mongo.corpus_heads.update_one(
            {"document_id": "record-1"}, {"$set": {"pending_revision": "v2"}}
        )
        before = await _snapshot(disposable_mongo)

    if race:
        original = CorpusRepository.current_references
        calls = 0

        async def read_then_publish(self, *args):
            nonlocal calls
            value = await original(self, *args)
            calls += 1
            if calls == 2:  # after target access read and cohort snapshot
                await make_pending()
            return value

        monkeypatch.setattr(CorpusRepository, "current_references", read_then_publish)
    else:
        await make_pending()
    response = await _post(env)
    assert response.status_code == 503, response.text
    assert response.json()["detail"]["code"] == "source_unavailable"
    assert before is not None and await _snapshot(disposable_mongo) == before


async def test_full_configuration_identity_excludes_source_and_preserves_original_run_hashes(
    disposable_mongo, monkeypatch
):
    env = await _environment(disposable_mongo, monkeypatch)
    first, second = env.prepared("record-0"), env.prepared("record-1")
    serialized = first.model_dump_json()
    assert first.input_sha256 != second.input_sha256
    assert extraction_configuration_sha256(first) == extraction_configuration_sha256(
        second
    )
    assert first.model_dump_json() == serialized


async def test_missing_current_source_needs_attention_but_does_not_poison_runnable_cohort(
    disposable_mongo, monkeypatch
):
    env = await _environment(disposable_mongo, monkeypatch)
    await disposable_mongo.corpus_heads.delete_one({"document_id": "record-1"})
    await CorpusRepository(disposable_mongo).bootstrap(
        env.corpus, SourceRecord("new", "v1", ("A new person.",))
    )
    env.body["document_ids"] = ["record-1", "new"]
    before = await _snapshot(disposable_mongo)
    response = await _post(env)
    assert response.status_code == 200, response.text
    value = response.json()
    unavailable, new = value["members"]
    assert unavailable["status"] == "unavailable" and unavailable["prior"] is None
    assert (
        unavailable["current_source"] is None
        and "source_unavailable" in unavailable["reasons"]
    )
    assert new["status"] == "reprocess" and new["reasons"] == ["missing_prior"]
    assert value["document_ids"] == ["new"]
    assert BatchRequest.model_validate(value["batch_request"]).document_ids == ["new"]
    assert await _snapshot(disposable_mongo) == before


async def test_two_hundred_member_preview_only_reads_pins_and_batches_source_grants(
    disposable_mongo, monkeypatch
):
    from rdflib import Graph
    from pymongo.asynchronous.collection import AsyncCollection
    import datamodel_workflow.extraction.engine as engine
    import datamodel_workflow.threads.acceptance.extraction as accepted

    env = await _environment(disposable_mongo, monkeypatch, count=200)

    def forbidden(*_args, **_kwargs):
        pytest.fail(
            "preview must not parse RDF, check results, or load historic graphs"
        )

    monkeypatch.setattr(Graph, "parse", forbidden)
    monkeypatch.setattr(engine, "run_check", forbidden)
    monkeypatch.setattr(accepted, "load_accepted_extraction", forbidden)
    original = AsyncCollection.find_one

    async def metadata_only(self, filter=None, projection=None, *args, **kwargs):
        if self.name == "acceptance_operations":
            assert projection is not None and set(projection) <= {
                "_id",
                "dataset_published",
                "record.dataset.key",
            }
        return await original(self, filter, projection, *args, **kwargs)

    monkeypatch.setattr(AsyncCollection, "find_one", metadata_only)
    before = await _snapshot(disposable_mongo)
    response = await _post(env)
    assert response.status_code == 200, response.text
    assert (
        len(response.json()["members"]) == 200 and response.json()["document_ids"] == []
    )
    assert env.flags["checks"] == 3
    assert await _snapshot(disposable_mongo) == before
