"""The HTTP adapter stays authenticated and explicitly draft-only."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.datamodel_workflow.auth import get_current_user
from src.datamodel_workflow.routes.validation import create_validation_router
from src.datamodel_workflow.validation.identity import digest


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
    assert "SHA-256 mismatch" in bad.json()["detail"]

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
