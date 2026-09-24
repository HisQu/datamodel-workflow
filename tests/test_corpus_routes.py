"""HTTP corpus correction flow against disposable standalone Mongo."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from fastapi import FastAPI, Header
from httpx import ASGITransport, AsyncClient

from src.datamodel_workflow.auth import get_current_user
from src.datamodel_workflow.content_hash import utf8_sha256
from src.datamodel_workflow.corpus.config import CorpusPolicy
from src.datamodel_workflow.projects.config import ProjectConfig
from src.datamodel_workflow.projects.corpus_sources import (
    accepted_current_texts,
    installed_corpus_source,
)
from src.datamodel_workflow.routes.corpus import create_corpus_router
from src.datamodel_workflow.text_references import DocumentRef

pytest_plugins = ("tests.wp5_fixtures",)


def _client(database: Any, config: ProjectConfig, *,
            customize: Callable[[Any], None] | None = None,
            calls: list[str] | None = None) -> AsyncClient:
    async def factory():
        if calls is not None:
            calls.append("source")
        service = installed_corpus_source(config, database)
        if customize:
            customize(service)
        return service

    async def identity(x_owner: str = Header("reader"),
                       x_level: int = Header(0)) -> dict[str, Any]:
        return {"_id": x_owner, "permission_level": x_level}

    app = FastAPI()
    app.dependency_overrides[get_current_user] = identity
    app.include_router(create_corpus_router(service_factory=factory,
                                            policy=config.corpus_policy, imports=config.corpus_imports))
    return AsyncClient(transport=ASGITransport(app=app, raise_app_exceptions=False),
                       base_url="http://test")


def _edit(document_id: str, expected: str | None, operation: str,
          sections: list[str]) -> dict[str, Any]:
    return {"document_id": document_id, "expected_revision": expected,
            "operation_id": operation, "sections": sections, "reason": "OCR correction"}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_rg_first_read_bootstrap_preview_save_reload_and_old_refs(disposable_wp5_db):
    identifier = "RG/Ä 14"
    sections = ["Petcr\r\nä", "Second"]
    original_text = "\n".join(sections)
    await disposable_wp5_db["RG_raw"].insert_one(
        {"id": identifier, "header": sections[0], "subentries": sections[1:]},
    )
    config = ProjectConfig(corpus_policy=CorpusPolicy(
        read_user_ids=("editor", "reader"), edit_user_ids=("editor",),
    ))
    service = installed_corpus_source(config, disposable_wp5_db)
    await service.repository.ensure_indexes()
    async with _client(disposable_wp5_db, config) as client:
        first = await client.get("/api/corpus/source", params={"document_id": identifier})
        assert first.status_code == 200, first.text
        baseline = first.json()["revision"]["document"]
        assert baseline["revision"] == utf8_sha256(original_text)
        assert first.json()["revision"]["sections"] == sections
        assert first.json()["original"] == baseline
        assert first.json()["can_edit"] is False

        # RG_raw can change after capture; the managed baseline remains exact.
        await disposable_wp5_db["RG_raw"].update_one(
            {"id": identifier}, {"$set": {"header": "upstream changed"}},
        )
        again = await client.get("/api/corpus/source", params={"document_id": identifier})
        assert again.json()["revision"]["sections"] == sections
        preview = await client.post("/api/corpus/preview", headers={"x-owner": "editor",
                                                                  "x-level": "1"},
                                    json={key: value for key, value in _edit(
                                        identifier, baseline["revision"], "ignored",
                                        ["Peter\r\nä", "Second"],
                                    ).items() if key != "operation_id"})
        assert preview.status_code == 200, preview.text
        assert "Peter" in preview.json()["diff"]
        unchanged = await client.get("/api/corpus/source", params={"document_id": identifier})
        assert unchanged.json()["current"] == baseline

        saved = await client.post("/api/corpus/revisions",
                                  headers={"x-owner": "editor", "x-level": "1"},
                                  json=_edit(identifier, baseline["revision"], "fix-1",
                                             ["Peter\r\nä", "Second"]))
        assert saved.status_code == 201, saved.text
        corrected = saved.json()["revision"]["document"]
        assert saved.json()["revision"]["parent"] == baseline
        assert saved.json()["revision"]["author_id"] == "editor"
        assert saved.json()["original"] == baseline

        old = await client.get("/api/corpus/source", params={"document_id": identifier,
                                                              "revision": baseline["revision"]})
        assert old.status_code == 200
        assert old.json()["revision"]["sections"] == sections
        assert old.json()["current"] == corrected
        history = await client.get("/api/corpus/history", params={"document_id": identifier,
                                                                  "limit": 1})
        assert history.status_code == 200
        assert history.json()["items"][0]["document"] == corrected
        assert "sections" not in history.json()["items"][0]
        older = await client.get("/api/corpus/history", params={"document_id": identifier,
                                                                 "before": history.json()["next_before"]})
        assert [item["document"] for item in older.json()["items"]] == [baseline]

    current = await service.read_current_many((identifier,))
    assert current[identifier].revision == corrected["revision"]
    old_ref = DocumentRef.model_validate(baseline)
    assert await accepted_current_texts(service, (old_ref,), project_id="rg", corpus_id="rg") == {}


@pytest.mark.integration
@pytest.mark.asyncio
async def test_versioned_save_replay_conflict_and_candidate_visibility(disposable_wp5_db):
    policy = CorpusPolicy(read_user_ids=("alice", "bob", "reader"),
                          edit_user_ids=("alice", "bob"))
    config = ProjectConfig(project_id="demo", corpus_id="archive",
                           corpus_adapter="versioned", corpus_policy=policy)
    service = installed_corpus_source(config, disposable_wp5_db)
    await service.repository.ensure_indexes()
    identifier = "new/Ω record"
    headers = {"x-owner": "alice", "x-level": "1"}
    async with _client(disposable_wp5_db, config) as client:
        proposal = _edit(identifier, None, "create", ["first"])
        preview = await client.post("/api/corpus/preview", headers=headers,
                                    json={key: value for key, value in proposal.items()
                                          if key != "operation_id"})
        assert preview.status_code == 200, preview.text
        assert preview.json()["current"] is None
        assert "+first\n" in preview.json()["diff"]
        assert await service.repository.current(service.scope, identifier) is None
        created = await client.post("/api/corpus/revisions", headers=headers,
                                    json=_edit(identifier, None, "create", ["first"]))
        assert created.status_code == 201, created.text
        base = created.json()["revision"]["document"]
        assert base["project_id"] == "demo" and base["corpus_id"] == "archive"
        assert created.json()["original"] == base

        request = _edit(identifier, base["revision"], "edit-1", ["second"])
        preview = await client.post("/api/corpus/preview", headers=headers,
                                    json={key: value for key, value in request.items()
                                          if key != "operation_id"})
        assert preview.status_code == 200, preview.text
        assert "-first\n" in preview.json()["diff"]
        assert "+second\n" in preview.json()["diff"]
        first = await client.post("/api/corpus/revisions", headers=headers, json=request)
        assert first.status_code == 201, first.text
        first_ref = first.json()["revision"]["document"]
        later = await client.post("/api/corpus/revisions", headers={"x-owner": "bob",
                                                                    "x-level": "1"},
                                  json=_edit(identifier, first_ref["revision"], "edit-2",
                                             ["third"]))
        assert later.status_code == 201, later.text
        replay = await client.post("/api/corpus/revisions", headers=headers, json=request)
        assert replay.status_code == 201 and replay.json()["revision"]["document"] == first_ref
        assert replay.json()["current"] == later.json()["current"]

        stale = await client.post("/api/corpus/revisions", headers=headers,
                                  json=_edit(identifier, base["revision"], "loser",
                                             ["alternative"]))
        assert stale.status_code == 409, stale.text
        candidate = stale.json()["detail"]["candidate"]
        assert stale.json()["detail"]["current"] == later.json()["current"]
        reviewer = await client.get("/api/corpus/source", headers=headers,
                                    params={"document_id": identifier,
                                            "revision": candidate["revision"]})
        assert reviewer.status_code == 200
        assert reviewer.json()["revision"]["sections"] == ["alternative"]
        assert reviewer.json()["activated"] is False
        reader = await client.get("/api/corpus/source", headers={"x-owner": "reader"},
                                  params={"document_id": identifier,
                                          "revision": candidate["revision"]})
        assert reader.status_code == 404
        history = await client.get("/api/corpus/history", params={"document_id": identifier},
                                   headers={"x-owner": "reader"})
        assert candidate not in [item["document"] for item in history.json()["items"]]


@pytest.mark.integration
@pytest.mark.asyncio
async def test_lost_response_replay_and_access_limits_before_source_io(disposable_wp5_db):
    policy = CorpusPolicy(read_user_ids=("editor", "reader"),
                          edit_user_ids=("editor",), max_sections=2, max_characters=8)
    config = ProjectConfig(project_id="demo", corpus_id="archive",
                           corpus_adapter="versioned", corpus_policy=policy)
    service = installed_corpus_source(config, disposable_wp5_db)
    await service.repository.ensure_indexes()
    calls: list[str] = []
    crash = {"enabled": False}

    def customize(source):
        if crash["enabled"]:
            def stop(step):
                if step == "head":
                    crash["enabled"] = False
                    raise RuntimeError("lost response")
            source.repository.after_step = stop

    async with _client(disposable_wp5_db, config, customize=customize, calls=calls) as client:
        assert (await client.get("/api/corpus/source", headers={"x-owner": "stranger"},
                                 params={"document_id": "d"})).status_code == 403
        assert (await client.post("/api/corpus/revisions", headers={"x-owner": "reader",
                                                                       "x-level": "1"},
                                  json=_edit("d", None, "x", ["text"]))).status_code == 403
        assert (await client.post("/api/corpus/revisions", headers={"x-owner": "editor",
                                                                       "x-level": "0"},
                                  json=_edit("d", None, "x", ["text"]))).status_code == 403
        assert calls == []

        headers = {"x-owner": "editor", "x-level": "1"}
        injected = dict(_edit("d", None, "x", ["text"]), author_id="other",
                        project_id="other")
        assert (await client.post("/api/corpus/revisions", headers=headers,
                                  json=injected)).status_code == 422
        assert calls == []
        too_large = await client.post("/api/corpus/revisions", headers=headers,
                                      json=_edit("d", None, "big", ["123456789"]))
        assert too_large.status_code == 422
        too_many = await client.post("/api/corpus/revisions", headers=headers,
                                     json=_edit("d", None, "many", ["a", "b", "c"]))
        assert too_many.status_code == 422
        assert await service.repository.current(service.scope, "d") is None

        crash["enabled"] = True
        request = _edit("d", None, "create", ["text"])
        lost = await client.post("/api/corpus/revisions", headers=headers, json=request)
        assert lost.status_code == 500
        replay = await client.post("/api/corpus/revisions", headers=headers, json=request)
        assert replay.status_code == 201, replay.text
        assert replay.json()["revision"]["sections"] == ["text"]
        assert (await service.repository.current(service.scope, "d")).document.model_dump() == \
            replay.json()["current"]
