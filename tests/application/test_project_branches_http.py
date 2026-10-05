"""Actual app neutral branch checks preserve the configured source snapshot."""

import pytest

from tests.support.demo_http import demo_http

pytest_plugins = ("tests.support.mongo",)
pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def test_registered_branch_prepares_exact_configured_snapshot_without_legacy_bootstrap(
    disposable_mongo, tmp_path, monkeypatch
):
    async with demo_http(disposable_mongo, tmp_path, monkeypatch) as demo:
        client = demo.client
        path = "/api/projects/fictional-demo/branches"
        response = await client.get(path)
        assert response.status_code == 200, response.text
        main = response.json()[0]
        assert main["branch_id"] == "main" and main["latest_release"] is None
        response = await client.post(
            path,
            json={
                "branch_id": "review",
                "name": "Review",
                "base_branch": "main",
                "expected_base_head_sha": main["head_sha"],
                "operation_id": "http-fork",
            },
        )
        assert response.status_code == 200, response.text
        response = await client.post(
            "/api/corpus/imports/upload",
            files={"file": ("source.txt", b"Alice is a person.", "text/plain")},
            data={
                "operation_id": "branch-source",
                "recipe": '{"version":1,"format":"text","document_id":"branch-source"}',
            },
        )
        assert response.status_code == 201, response.text
        imported = response.json()
        response = await client.post(
            f"/api/corpus/imports/{imported['import_id']}/activate",
            json={"expected_preview_sha256": imported["preview_sha256"]},
        )
        assert response.status_code == 200, response.text
        snapshots = []
        for branch in ("main", "review"):
            response = await client.post(
                "/api/threads",
                json={
                    "thread_id": "branch-" + branch,
                    "recipe_id": "annotation",
                    "document_ids": ["branch-source"],
                    "intent": "Check the fictional branch source",
                    "branch": branch,
                },
            )
            assert response.status_code == 200, response.text
            response = await client.post(
                "/api/runs/preview",
                json={
                    "thread_id": "branch-" + branch,
                    "expected_revision": response.json()["revision"],
                    "recipe_id": "annotation",
                    "selection": {"provider": "test", "model": "test"},
                    "context_choice": {"example_count": 0},
                },
            )
            assert response.status_code == 200, response.text
            snapshots.append(response.json()["snapshot"])
        assert snapshots[0] == snapshots[1]
        assert snapshots[0]["commit_sha"] == main["registered_head_sha"]
        assert (await client.get("/api/projects/foreign/branches")).status_code == 404
        collections = await disposable_mongo.list_collection_names()
        assert "project_branches" in collections
        assert "ontology_branches" not in collections
        assert "annotations__main" not in collections
        assert "ontologies__main" not in collections
