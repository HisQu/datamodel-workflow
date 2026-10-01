"""Signed pushes invalidate only configured sources, before any source I/O."""

import hashlib
import hmac
import json
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from datamodel_workflow.routes.github_webhook import create_github_webhook_router


def client(secret="fixture-secret"):
    calls = []
    app = FastAPI()
    app.include_router(
        create_github_webhook_router(
            secret=secret,
            repositories=frozenset({"HisQu/ontology"}),
            source_factory=lambda: SimpleNamespace(
                invalidate=lambda *args, **kwargs: calls.append((args, kwargs))
            ),
        )
    )
    return TestClient(app), calls


def push(
    api,
    *,
    repository="HisQu/ontology",
    ref="refs/heads/feature/a",
    secret="fixture-secret",
):
    body = json.dumps({"repository": {"full_name": repository}, "ref": ref}).encode()
    signature = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    return api.post(
        "/api/github/snapshot-webhook",
        content=body,
        headers={
            "X-Hub-Signature-256": "sha256=" + signature,
            "X-GitHub-Event": "push",
            "Content-Type": "application/json",
        },
    )


@pytest.mark.parametrize(
    "ref,kind,name",
    [
        ("refs/heads/feature/a", "branch", "feature/a"),
        ("refs/tags/main_v1.0.0", "tag", "main_v1.0.0"),
    ],
)
def test_signed_push_and_duplicate_only_invalidate_selected_ref(ref, kind, name):
    api, calls = client()
    for _ in range(2):
        response = push(api, ref=ref)
        assert response.status_code == 200
        assert response.json()["invalidated"] is True
    assert calls == [(("HisQu/ontology",), {"ref_type": kind, "ref_name": name})] * 2


@pytest.mark.parametrize(
    "options,status",
    [
        ({"secret": "wrong"}, 401),
        ({"repository": "HisQu/other"}, 403),
        ({"ref": "refs/pull/1"}, 400),
        ({"ref": "refs/heads/"}, 400),
    ],
)
def test_invalid_push_does_not_reach_cache(options, status):
    api, calls = client()
    assert push(api, **options).status_code == status
    assert not calls


def test_unconfigured_webhook_cannot_be_used():
    api, calls = client(secret="")
    assert push(api).status_code == 503
    assert not calls
