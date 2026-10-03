"""The HTTP adapter stays authenticated and explicitly draft-only."""

from __future__ import annotations

import asyncio
import threading
from copy import deepcopy

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from datamodel_workflow.http_transport.auth_dependencies import get_current_user
from datamodel_workflow.routes import validation as validation_route
from datamodel_workflow.routes.validation import (
    IntegrationCheckRequest,
    create_validation_router,
)
from datamodel_workflow.core.text_references import document_reference
from datamodel_workflow.datamodel.validation.datasets import (
    DatasetMember,
    dataset_manifest_sha256,
    member_fingerprint,
)
from datamodel_workflow.datamodel.validation.identity import digest
from datamodel_workflow.datamodel.validation.models import RdfInput


def _payload(path: str, text: str) -> dict[str, str]:
    return {"path": path, "content": text, "sha256": digest(text.encode("utf-8"))}


def test_draft_route_uses_shared_checker_without_claiming_verified_source():
    app = FastAPI()
    app.include_router(create_validation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reviewer"}
    payload = {
        "closure_sha256": "a" * 64,
        "modules": [
            _payload(
                "core.ttl",
                "<https://example.test/Person> a <http://www.w3.org/2002/07/owl#Class> .",
            )
        ],
        "abox": _payload(
            "draft.ttl",
            "<https://example.test/alice> a <https://example.test/Person> .",
        ),
    }
    client = TestClient(app)
    response = client.post("/api/validation/check", json=payload)
    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == "draft_validation"
    assert body["source_trust"] == "client_supplied_unverified"
    assert body["release_eligible"] is False
    assert body["report"]["syntax"]["status"] == "passed"
    assert body["report"]["cqs"] == []

    payload["abox"]["sha256"] = "0" * 64
    bad = client.post("/api/validation/check", json=payload)
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "rdf.input.content_hash_mismatch"

    payload["abox"]["sha256"] = digest(payload["abox"]["content"].encode())
    payload["accepted_examples"] = [{"fixture_id": "untrusted"}]
    assert client.post("/api/validation/check", json=payload).status_code == 422
    del payload["accepted_examples"]
    payload["cqs"] = [
        {
            "cq_id": str(index),
            "question": "q",
            "origin": "user",
            "revision": "1",
            "module_id": "core",
            "scope": "document",
        }
        for index in range(101)
    ]
    assert client.post("/api/validation/check", json=payload).status_code == 422


def test_checker_bug_is_a_private_server_failure(monkeypatch, caplog):
    app = FastAPI()
    app.include_router(create_validation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reviewer"}

    def fail(_candidate):
        raise ValueError("private worker detail: credential-and-source-text")

    monkeypatch.setattr(validation_route, "run_check", fail)
    response = TestClient(app).post(
        "/api/validation/check",
        json={
            "closure_sha256": "a" * 64,
            "modules": [_payload("core.ttl", "")],
            "abox": _payload("data.ttl", ""),
        },
    )
    assert response.status_code == 500
    assert response.json()["detail"]["code"] == "internal_error"
    assert response.json()["detail"]["error_id"] in caplog.text
    assert "credential-and-source-text" not in response.text + caplog.text


def _member(identifier: str, rdf: str) -> tuple[dict[str, object], DatasetMember]:
    source = document_reference(
        project_id="rg",
        corpus_id="rg",
        document_id=identifier,
        revision="source-v1",
        text=identifier,
    )
    path = f"{identifier}.ttl"
    member = DatasetMember(
        identifier,
        "rdf-v1",
        source,
        RdfInput(path, rdf.encode("utf-8"), digest(rdf.encode("utf-8"))),
    )
    payload = {
        "member_id": identifier,
        "revision": member.revision,
        "source": source.model_dump(mode="json"),
        "rdf": _payload(path, rdf),
    }
    return payload, member


def _integration_payload() -> dict[str, object]:
    alice_payload, alice = _member(
        "alice",
        """@prefix ex: <https://example.test/> .
ex:alice a ex:Person ; ex:name "Alice" .""",
    )
    bob_payload, _ = _member(
        "bob",
        """@prefix ex: <https://example.test/> .
ex:bob a ex:Person .""",
    )
    return {
        "project_id": "rg",
        "corpus_id": "rg",
        "contract": {
            "closure_sha256": "a" * 64,
            "modules": [
                _payload(
                    "core.ttl",
                    """@prefix ex: <https://example.test/> .
@prefix owl: <http://www.w3.org/2002/07/owl#> .
ex:Person a owl:Class . ex:name a owl:DatatypeProperty .""",
                )
            ],
            "shapes": _payload(
                "shapes.ttl",
                """@prefix ex: <https://example.test/> .
@prefix sh: <http://www.w3.org/ns/shacl#> .
ex:PersonShape a sh:NodeShape ; sh:targetClass ex:Person ;
    sh:property [ sh:path ex:name ; sh:minCount 1 ] .""",
            ),
        },
        "snapshot": {
            "revision": "local-ref-1",
            "manifest_sha256": dataset_manifest_sha256((alice,)),
            "members": [alice_payload],
        },
        "changes": [{"kind": "add", "member_id": "bob", "member": bob_payload}],
    }


def test_integration_route_checks_prospective_members_without_release_authority():
    app = FastAPI()
    app.include_router(create_validation_router())
    client = TestClient(app)
    payload = _integration_payload()
    assert (
        client.post("/api/validation/integration/check", json=payload).status_code
        == 401
    )

    app.dependency_overrides[get_current_user] = lambda: {"_id": "reviewer"}
    response = client.post("/api/validation/integration/check", json=payload)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["kind"] == "draft_integration_validation"
    assert body["source_trust"] == "client_supplied_unverified"
    assert body["release_eligible"] is False
    assert body["report"]["shacl"]["status"] == "failed"
    assert body["report"]["blocking"] is True
    assert (
        body["composition"]["prior_manifest_sha256"]
        == payload["snapshot"]["manifest_sha256"]
    )
    assert {item["member_id"] for item in body["composition"]["members"]} == {
        "alice",
        "bob",
    }
    _, alice = _member("alice", payload["snapshot"]["members"][0]["rdf"]["content"])
    assert next(
        item for item in body["composition"]["members"] if item["member_id"] == "alice"
    )["member_sha256"] == member_fingerprint(alice)
    assert len(body["composition"]["abox"]["sha256"]) == 64
    assert body["check_sha256"] and "content" not in str(body["composition"])


def test_integration_route_rejects_hash_and_change_precondition_failures():
    app = FastAPI()
    app.include_router(create_validation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reviewer"}
    client = TestClient(app)
    payload = _integration_payload()

    changed = deepcopy(payload)
    changed["snapshot"]["members"][0]["rdf"]["sha256"] = "0" * 64
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    changed = deepcopy(payload)
    changed["snapshot"]["manifest_sha256"] = "0" * 64
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    for kind in ("replace", "remove"):
        changed = deepcopy(payload)
        old = changed["snapshot"]["members"][0]
        changed["changes"] = [
            {
                "kind": kind,
                "member_id": "alice",
                "expected_member_sha256": "0" * 64,
                **({"member": old} if kind == "replace" else {}),
            }
        ]
        assert (
            client.post("/api/validation/integration/check", json=changed).status_code
            == 422
        )

    changed = deepcopy(payload)
    changed["changes"][0]["expected_member_sha256"] = "0" * 64
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    changed = deepcopy(payload)
    changed["changes"].append(deepcopy(changed["changes"][0]))
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    changed = deepcopy(payload)
    changed["contract"]["policy"] = {"scope": "document"}
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    changed = deepcopy(payload)
    changed["changes"][0]["member"]["source"]["project_id"] = "elsewhere"
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    changed = deepcopy(payload)
    changed["changes"][0]["member_id"] = "x" * 121
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )

    changed = deepcopy(payload)
    changed["changes"] = [deepcopy(changed["changes"][0]) for _ in range(501)]
    assert (
        client.post("/api/validation/integration/check", json=changed).status_code
        == 422
    )


def test_integration_route_applies_exact_replace_and_remove_metadata():
    app = FastAPI()
    app.include_router(create_validation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reviewer"}
    client = TestClient(app)
    payload = _integration_payload()
    _, old = _member("alice", payload["snapshot"]["members"][0]["rdf"]["content"])

    replacement, _ = _member(
        "alice",
        """@prefix ex: <https://example.test/> .
ex:alice a ex:Person ; ex:name "Alice revised" .""",
    )
    replacement["revision"] = "rdf-v2"
    for kind in ("replace", "remove"):
        changed = deepcopy(payload)
        changed["changes"] = [
            {
                "kind": kind,
                "member_id": "alice",
                "expected_member_sha256": member_fingerprint(old),
                **({"member": replacement} if kind == "replace" else {}),
            }
        ]
        response = client.post("/api/validation/integration/check", json=changed)
        assert response.status_code == 200, response.text
        body = response.json()
        assert body["release_eligible"] is False
        assert body["composition"]["changes"][0]["kind"] == kind
        assert {item["member_id"] for item in body["composition"]["members"]} == (
            {"alice"} if kind == "replace" else set()
        )


def test_integration_route_capacity_guard_and_core_module_bound(monkeypatch):
    payload = _integration_payload()
    payload["contract"]["modules"] = [
        _payload(
            f"module-{index}.ttl",
            f"<https://example.test/C{index}> a "
            "<http://www.w3.org/2002/07/owl#Class> .",
        )
        for index in range(15)
    ]
    assert len(IntegrationCheckRequest.model_validate(payload).contract.modules) == 15

    app = FastAPI()
    app.include_router(create_validation_router())
    app.dependency_overrides[get_current_user] = lambda: {"_id": "reviewer"}
    client = TestClient(app)

    def timeout(*_args, **_kwargs):
        raise TimeoutError("prospective dataset composition exceeded 30 seconds")

    with monkeypatch.context() as patcher:
        patcher.setattr(validation_route, "check_dataset", timeout)
        response = client.post(
            "/api/validation/integration/check", json=_integration_payload()
        )
        assert response.status_code == 503
        assert response.json()["detail"] == "validation timed out"
    assert (
        client.post(
            "/api/validation/integration/check", json=_integration_payload()
        ).status_code
        == 200
    )


@pytest.mark.asyncio
async def test_cancelled_check_holds_slot_until_late_failure_is_observed(monkeypatch):
    slots = asyncio.Semaphore(1)
    monkeypatch.setattr(validation_route, "_CHECK_SLOTS", slots)
    started = threading.Event()
    release = threading.Event()
    unhandled: list[dict[str, object]] = []
    loop = asyncio.get_running_loop()
    prior_handler = loop.get_exception_handler()
    loop.set_exception_handler(lambda _loop, context: unhandled.append(context))

    def blocked_check() -> None:
        started.set()
        if not release.wait(3):
            raise TimeoutError("test worker was not released")
        raise ValueError("late check failure")

    try:
        caller = asyncio.create_task(validation_route._checked_job(blocked_check))
        assert await asyncio.wait_for(asyncio.to_thread(started.wait, 2), 3)
        caller.cancel()
        with pytest.raises(asyncio.CancelledError):
            await caller
        assert slots.locked()

        with pytest.raises(HTTPException) as busy:
            await validation_route._checked_job(lambda: "too soon")
        assert busy.value.status_code == 503

        release.set()
        for _ in range(100):
            if not slots.locked():
                break
            await asyncio.sleep(0.01)
        assert not slots.locked()
        assert await validation_route._checked_job(lambda: "reused") == "reused"
        await asyncio.sleep(0)
        assert not unhandled
    finally:
        release.set()
        loop.set_exception_handler(prior_handler)
