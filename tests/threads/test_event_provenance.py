"""Recorded provenance through the real scoped history and HTTP authorities."""

from __future__ import annotations

from datamodel_workflow.runtime.bounded_execution import run_bounded

import pytest
from fastapi import FastAPI, Header
from gta.completion import Usage
from httpx import ASGITransport, AsyncClient
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, PROV, RDF

from datamodel_workflow.core.content_hash import utf8_sha256
from datamodel_workflow.assertion_provenance import OA
from datamodel_workflow.extraction.candidate import prepare_candidate
from datamodel_workflow.extraction.prepared import prepare_extraction
from datamodel_workflow.generation.context import (
    AnnotationDraft,
    CompletionSelection,
    GenerationTurn,
)
from datamodel_workflow.core.reports import StageReport
from datamodel_workflow.routes.thread_modelling import create_modelling_router
from datamodel_workflow.threads.acceptance import AcceptanceService
from datamodel_workflow.threads.config import WorkerPolicy
from datamodel_workflow.threads.extraction import review_extraction
from datamodel_workflow.threads.models import ThreadCreate
from datamodel_workflow.core.scopes import ThreadScope
from datamodel_workflow.threads.service import ThreadService
from datamodel_workflow.threads.repository import ThreadRepository
from tests.support.annotation import prepared_annotation
from tests.support.extraction import (
    PROMPT,
    SOURCE,
    extraction_contract,
    extraction_source,
)
from tests.support.modelling_actions import saved_model_draft
from tests.support.modelling import cq_question

pytest_plugins = ("tests.support.mongo", "tests.support.modelling_routes")


def _graph(response):
    assert response.status_code == 200, response.text
    payload = response.json()
    assert utf8_sha256(payload["content"]) == payload["sha256"]
    assert "private response" not in payload["content"]
    assert "Identify names" not in payload["content"]
    assert "release_authorized" not in payload["content"]
    return Graph().parse(data=payload["content"], format="nt")


async def _draft_http(database, kind, *, proposal=None):
    repository = ThreadRepository(database)
    service = ThreadService(
        repository,
        AcceptanceService(database, bounded_executor=run_bounded),
        policy=WorkerPolicy(),
    )
    if kind == "annotation":
        prepared = prepared_annotation()
        source = prepared.document
        messages = prepared.messages
        content = {
            "draft": {"header": [], "subentries": [[]]},
            "report": {"valid": True},
            "section_spans": [
                [section.start, section.end]
                for section in (prepared.header, *prepared.subentries)
            ],
        }
    else:
        prepared = prepare_extraction(
            prepare_candidate(
                prompt_source=SOURCE, prompt_text=PROMPT, contract=extraction_contract()
            ),
            source=extraction_source(),
            intent="Identify names",
            selection=CompletionSelection(provider="test", model="test"),
        )
        source = prepared.source.document
        messages = ()
        content = {
            "kind": "extraction",
            "candidate_sha256": prepared.candidate.candidate_sha256,
            "run_input_sha256": prepared.input_sha256,
            "report": {"valid": True},
            "checker_report": None,
            "status": "proposed",
            "proposal": None,
            "unassessed_cqs": [],
            "interpretation_present": False,
        }
        if proposal is not None:
            content["proposal"] = proposal
    content["turns"] = [
        GenerationTurn(
            messages=messages,
            raw_response="private response",
            usage=Usage(input_tokens=2, output_tokens=3),
            report=StageReport(valid=True),
        ).model_dump(mode="json")
    ]
    owner = ThreadScope(project_id=source.project_id, owner_id="alice")
    created = await repository.create(
        ThreadCreate(
            **owner.model_dump(),
            thread_id=kind,
            task=kind,
            branch="main",
            documents=(source,),
            initial_message="Identify names",
            initial_status="needs_input",
        )
    )
    await service.run_prepared(kind, owner, prepared, created.revision)
    claim = await service.queue.claim()
    assert claim is not None
    assert await service.queue.finish(claim, content, valid=True)
    current = await repository.get(kind, owner)
    assert current.current_draft is not None

    async def factory():
        return service

    async def branch(_branch):
        return None

    async def scope(x_owner: str = Header("alice")):
        return ThreadScope(project_id=source.project_id, owner_id=x_owner)

    app = FastAPI()
    app.include_router(
        create_modelling_router(
            scope=scope,
            service_factory=factory,
            check_branch=branch,
            prepare=None,
        ),
        prefix="/api/threads",
    )
    client = AsyncClient(
        transport=ASGITransport(app=app, raise_app_exceptions=False),
        base_url="http://test",
    )
    return client, service, owner, current, prepared


@pytest.mark.integration
@pytest.mark.asyncio
async def test_annotation_generated_edit_parent_and_old_unknown_editor(
    disposable_mongo,
):
    client, service, owner, thread, _prepared = await _draft_http(
        disposable_mongo, "annotation"
    )
    async with client:
        first = thread.current_draft
        path = f"/api/threads/annotation/drafts/{first.item_id}/provenance"
        generated = await client.get(path, params={"revision": 1})
        graph = _graph(generated)
        recipe = next(
            graph.subjects(DCTERMS.identifier, Literal(_prepared.prompt_sha256))
        )
        assert (recipe, RDF.type, PROV.Plan) in graph
        requested = next(graph.subjects(DCTERMS.type, Literal("requested_model")))
        action = next(graph.subjects(PROV.used, recipe))
        assert (action, PROV.used, requested) in graph
        assert not list(graph.subjects(RDF.type, PROV.SoftwareAgent))
        assert not list(graph.triples((action, PROV.wasAssociatedWith, None)))
        assert not list(graph.subjects(RDF.type, PROV.Person))
        assert (
            await client.get(path, params={"revision": 1}, headers={"x-owner": "bob"})
        ).status_code == 404
        assert (await client.get(path, params={"revision": 2})).status_code == 404
        edited = await service.edit(
            "annotation",
            owner,
            draft=AnnotationDraft(header=(), subentries=((),)),
            expected_revision=thread.revision,
        )
        edit_path = (
            f"/api/threads/annotation/drafts/{edited.current_draft.item_id}/provenance"
        )
        reviewed = await client.get(edit_path, params={"revision": 2})
        graph = _graph(reviewed)
        assert len(list(graph.triples((None, PROV.wasRevisionOf, None)))) == 1
        assert len(list(graph.subjects(RDF.type, PROV.Person))) == 1
        assert (
            await client.get(edit_path, params={"revision": 2})
        ).json() == reviewed.json()
        query = {"thread_id": "annotation", "item_id": edited.current_draft.item_id}
        await disposable_mongo.thread_items.update_one(
            query,
            {
                "$set": {
                    "body.human_annotation_edit.parent_output_sha256": "0" * 64,
                }
            },
        )
        assert (await client.get(edit_path, params={"revision": 2})).status_code == 500
        await disposable_mongo.thread_items.update_one(
            query, {"$unset": {"body.human_annotation_edit": ""}}
        )
        old_graph = _graph(await client.get(edit_path, params={"revision": 2}))
        assert not list(old_graph.subjects(RDF.type, PROV.Person))
        assert not list(old_graph.triples((None, PROV.wasRevisionOf, None)))


@pytest.mark.integration
@pytest.mark.asyncio
async def test_extraction_historical_hashes_do_not_reapply_current_checker(
    disposable_mongo, monkeypatch
):
    client, service, owner, thread, _prepared = await _draft_http(
        disposable_mongo, "extraction"
    )
    await review_extraction(
        service,
        "extraction",
        owner,
        expected_revision=thread.revision,
        draft_item_id=thread.current_draft.item_id,
        draft_revision=1,
        decision="reviewed",
    )

    def forbidden(*_args, **_kwargs):
        raise AssertionError(
            "historical projection cannot execute today's checker or parser"
        )

    monkeypatch.setattr(
        "datamodel_workflow.extraction.candidate.verify_candidate", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.extraction.candidate.parse_prompt_set", forbidden
    )
    monkeypatch.setattr(
        "datamodel_workflow.validation.identity.report_identity", forbidden
    )
    async with client:
        path = (
            f"/api/threads/extraction/drafts/{thread.current_draft.item_id}/provenance"
        )
        projected = await client.get(path, params={"revision": 1})
        graph = _graph(projected)
        recipe = next(
            graph.subjects(
                DCTERMS.identifier, Literal(_prepared.candidate.prompt_sha256)
            )
        )
        assert (recipe, RDF.type, PROV.Plan) in graph
        requested = next(graph.subjects(DCTERMS.type, Literal("requested_model")))
        action = next(graph.subjects(PROV.used, recipe))
        assert (action, PROV.used, requested) in graph
        assert not list(graph.triples((action, PROV.wasAssociatedWith, None)))
        assert len(list(graph.subjects(RDF.type, PROV.Person))) == 1
        assert list(graph.triples((None, PROV.value, None)))
        assert (
            await client.get(path, params={"revision": 1})
        ).json() == projected.json()
        attempt_row = await disposable_mongo.thread_items.find_one(
            {"thread_id": "extraction", "type": "attempt"}
        )
        address = attempt_row["body"]["prepared"]["payload"]["sha256"]
        await disposable_mongo.thread_items.update_one(
            {"_id": attempt_row["_id"]},
            {"$set": {"body.prepared.payload.sha256": "0" * 64}},
        )
        assert (await client.get(path, params={"revision": 1})).status_code == 500
        await disposable_mongo.thread_items.update_one(
            {"_id": attempt_row["_id"]},
            {"$set": {"body.prepared.payload.sha256": address}},
        )
        assert (
            await client.get(path, params={"revision": 1})
        ).json() == projected.json()
        assert (await client.get(path, params={"revision": 0})).status_code == 422
        assert (
            await client.get(path, params={"revision": 1}, headers={"x-owner": "bob"})
        ).status_code == 404
        await disposable_mongo.thread_items.update_one(
            {"thread_id": "extraction", "type": "extraction_review"},
            {"$set": {"body.run_input_sha256": "0" * 64}},
        )
        assert (await client.get(path, params={"revision": 1})).status_code == 500
        await disposable_mongo.thread_items.update_one(
            {"thread_id": "extraction", "type": "extraction_review"},
            {"$set": {"body.run_input_sha256": _prepared.input_sha256}},
        )
        await disposable_mongo.thread_items.update_one(
            {"thread_id": "extraction", "type": "draft"},
            {"$set": {"body.content.sha256": "0" * 64}},
        )
        assert (await client.get(path, params={"revision": 1})).status_code == 500


@pytest.mark.integration
@pytest.mark.asyncio
@pytest.mark.parametrize("quote,selector_count", (("Alice", 1), ("invented", 0)))
async def test_extraction_claim_projection_uses_actual_frozen_source_and_event(
    disposable_mongo,
    quote,
    selector_count,
):
    proposal = {
        "summary": "Source claim for review",
        "abox": "<urn:person:alice> a <https://example.test/Person> .",
        "evidence": [
            {
                "subject_iri": "urn:person:alice",
                "predicate_iri": str(RDF.type),
                "object": {"kind": "uri", "value": "https://example.test/Person"},
                "source_id": "record-1",
                "segment_id": "whole",
                "start": 0,
                "end": 5,
                "quote": quote,
                "basis": "explicit",
            }
        ],
    }
    client, _service, _owner, thread, prepared = await _draft_http(
        disposable_mongo,
        "extraction",
        proposal=proposal,
    )
    async with client:
        path = (
            f"/api/threads/extraction/drafts/{thread.current_draft.item_id}/provenance"
        )
        response = await client.get(path, params={"revision": 1})
        graph = _graph(response)
        assert (
            len(list(graph.subjects(RDF.type, OA.TextPositionSelector)))
            == selector_count
        )
        assert len(list(graph.subjects(RDF.type, PROV.Activity))) == 1
        if selector_count:
            assertion = next(graph.subjects(RDF.type, RDF.Statement))
            assert (assertion, RDF.subject, URIRef("urn:person:alice")) in graph
            from datamodel_workflow.provenance import identity_iri

            source = identity_iri(
                "test",
                "entity:document",
                prepared.source.document.model_dump(mode="json"),
            )
            assert (assertion, PROV.wasDerivedFrom, source) in graph
            target = next(graph.subjects(OA.hasSource, source))
            assert (target, RDF.type, OA.SpecificResource) in graph
            assert (
                graph.value(assertion, PROV.wasGeneratedBy),
                PROV.used,
                source,
            ) in graph
        assert quote not in response.json()["content"]
        assert (
            await client.get(path, params={"revision": 1})
        ).json() == response.json()


@pytest.mark.integration
@pytest.mark.asyncio
async def test_cq_decision_provenance_reuses_exact_lineage_and_current_grants(
    model_http,
):
    client, _service, database, state = model_http
    current, source = await saved_model_draft(client, _service, state, "cq-provenance")
    result = await client.post(
        "/api/threads/cq-provenance/cq-decisions",
        json={
            "operation_id": "decision",
            "expected_revision": current["revision"],
            "source_selections": [{"source": source, "source_question_ids": ["q1"]}],
            "action": "reword",
            "results": [cq_question("q1", "Which people petitioned?")],
            "reason": "private reason",
        },
    )
    assert result.status_code == 200, result.text
    path = "/api/threads/cq-provenance/cq-decisions/decision/provenance"
    projected = await client.get(path)
    graph = _graph(projected)
    assert len(list(graph.subjects(RDF.type, PROV.Person))) == 1
    assert not list(graph.triples((None, PROV.hadPlan, None)))
    assert "private reason" not in projected.text
    assert "Which people petitioned?" not in projected.text
    assert (await client.get(path)).json() == projected.json()
    assert (await client.get(path, headers={"x-test-owner": "bob"})).status_code == 404
    state["excluded_sources"] = {state["sources"]["s1"].document}
    assert (await client.get(path)).status_code == 403
    state["excluded_sources"] = set()
    # Hash validation is checked independently of the now-revoked source grant.
    item = await database.thread_items.find_one(
        {"thread_id": "cq-provenance", "item_id": "decision"}
    )
    item["body"]["result"]["questions"][0]["question"] = "tampered"
    from datamodel_workflow.core.errors import IntegrityViolation
    from datamodel_workflow.threads.cq import selected_cqs_from_item
    from datamodel_workflow.threads.records import stored_item

    with pytest.raises(IntegrityViolation) as rejection:
        selected_cqs_from_item(stored_item(item))
    assert rejection.value.code == "integrity_violation"
    await database.thread_items.update_one(
        {"thread_id": "cq-provenance", "item_id": "decision"},
        {"$set": {"body": item["body"]}},
    )
    assert (await client.get(path)).status_code == 500
