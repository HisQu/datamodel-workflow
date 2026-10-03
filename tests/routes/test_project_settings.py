"""Typed project management HTTP boundary."""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from datamodel_workflow.routes.project_settings import create_project_settings_router
from datamodel_workflow.projects.permissions import Permission
from tests.support.project_settings import service


def test_settings_member_enum_history_candidates():
    backend = service()
    actor = {"_id": "root"}

    async def factory():
        return backend

    async def authenticated():
        return actor

    app = FastAPI()
    app.include_router(
        create_project_settings_router(
            service_factory=factory, authenticated=authenticated
        )
    )
    with TestClient(app) as client:
        defaults = client.get("/api/projects/rg/settings").json()
        assert defaults["revision"] == 0
        permissions = client.get("/api/projects/rg/permissions").json()
        assert permissions["permissions"] == list(Permission)
        assert permissions["granted_permissions"] == list(Permission)
        actor["_id"] = "inactive"
        assert client.get("/api/projects/rg/permissions").json()[
            "granted_permissions"
        ] == ["corpus.read"]
        actor["_id"] = "root"
        response = client.put(
            "/api/projects/rg/settings",
            json={
                "expected_revision": 0,
                "operation_id": "initialize",
                "reason": "Reviewed",
                "config": defaults["config"],
            },
        )
        assert response.status_code == 200, response.text
        response = client.put(
            "/api/projects/rg/members/alice",
            json={
                "expected_revision": 1,
                "operation_id": "alice-admin",
                "reason": "Reviewed",
                "member": {"user_id": "alice", "role": "admin"},
            },
        )
        assert response.status_code == 200, response.text
        actor["_id"] = "alice"
        assert client.get("/api/projects/rg/members").status_code == 200
        history = client.get("/api/projects/rg/settings/history").json()
        assert len(history) == 2
        assert "state" not in history[0] and "request_sha256" not in history[0]
        candidates = client.get("/api/projects/rg/members/candidates").json()
        assert set(candidates[0]) == {"id", "username", "activated"}
        permissions = client.get("/api/projects/rg/permissions").json()
        assert permissions["granted_permissions"] == list(Permission)
        assert len(permissions["roles"]) == 5
        assert backend.accounts.levels["alice"] == 1
        assert client.get("/api/projects/other/settings").status_code == 404
        invalid = client.put(
            "/api/projects/rg/members/bob",
            json={
                "expected_revision": 2,
                "operation_id": "invalid",
                "reason": "Reviewed",
                "member": {
                    "user_id": "bob",
                    "role": "reader",
                    "permissions": ["project.manage", "corpus.read"],
                },
            },
        )
        assert invalid.status_code == 422
        assert (
            invalid.json()["detail"][0]["type"]
            == "project.members.manage_requires_admin"
        )
        mismatch = client.put(
            "/api/projects/rg/members/bob",
            json={
                "expected_revision": 2,
                "operation_id": "mismatch",
                "reason": "Reviewed",
                "member": {"user_id": "alice", "role": "reader"},
            },
        )
        assert mismatch.status_code == 422
        assert mismatch.json()["detail"]["code"] == "project.members.identity"
        current = client.get("/api/projects/rg/settings").json()["config"]
        current["corpus_policy"]["max_characters"] = 200001
        invalid_limits = client.put(
            "/api/projects/rg/settings",
            json={
                "expected_revision": 2,
                "operation_id": "limits",
                "reason": "Reviewed",
                "config": current,
            },
        )
        assert invalid_limits.status_code == 422
        assert len(backend.store.rows) == 2
        removed = client.request(
            "DELETE",
            "/api/projects/rg/members/inactive",
            json={
                "expected_revision": 2,
                "operation_id": "remove-inactive",
                "reason": "Reviewed",
            },
        )
        assert removed.status_code == 200, removed.text
        actor["_id"] = "inactive"
        assert client.get("/api/projects/rg/settings").status_code == 403
        actor["_id"] = "bob"
        forbidden = client.put(
            "/api/projects/rg/members/alice",
            json={
                "expected_revision": 3,
                "operation_id": "forbidden",
                "reason": "Reviewed",
                "member": {"user_id": "alice", "role": "reader"},
            },
        )
        assert forbidden.status_code == 403
        assert forbidden.json()["detail"]["code"] == "project.access_denied"
        assert client.get("/api/projects/rg/settings").status_code == 200
        assert client.get("/api/projects/rg/settings/history").status_code == 403
        assert client.get("/api/projects/rg/members/candidates").status_code == 403
        actor["_id"] = "root"
        custom = client.put(
            "/api/projects/rg/members/bob",
            json={
                "expected_revision": 3,
                "operation_id": "custom-bob",
                "reason": "Restrict to review",
                "member": {
                    "user_id": "bob",
                    "role": "curator",
                    "permissions": ["corpus.read", "result.review"],
                },
            },
        )
        assert custom.status_code == 200, custom.text
        actor["_id"] = "bob"
        assert client.get("/api/projects/rg/permissions").json()[
            "granted_permissions"
        ] == ["corpus.read", "result.review"]
        backend.accounts.levels["bob"] = 0
        assert client.get("/api/projects/rg/permissions").json()[
            "granted_permissions"
        ] == ["corpus.read"]
        actor["_id"] = "root"
        removed = client.request(
            "DELETE",
            "/api/projects/rg/members/bob",
            json={
                "expected_revision": 4,
                "operation_id": "remove-bob",
                "reason": "Revoke membership",
            },
        )
        assert removed.status_code == 200, removed.text
        actor["_id"] = "bob"
        denied = client.get("/api/projects/rg/permissions")
        assert denied.status_code == 403
        assert denied.json()["detail"]["code"] == "project.access_denied"
