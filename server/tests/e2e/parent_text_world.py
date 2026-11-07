"""BND06 fictional parent-owned source prefix, staged for before/after sandbox walks."""

from urllib.parse import quote

from fastapi.testclient import TestClient

from tests.api.threads_setup import _ok, build_api_world
from tests.e2e.sandbox_seed import Seed, administrator, staged_in_process
from tests.support import at


def stage(client: TestClient) -> Seed:
    world = build_api_world(client)
    corpus = _ok(
        client.post(
            f"/api/projects/{world.project_id}/corpora",
            headers=world.headers,
            json={
                "name": "Parent text fixture",
                "segmentation": {
                    "format": "dmw-segmentation/1",
                    "document_segment_type": "document",
                    "rules": {
                        "document": {
                            "boundary_pattern": "echo",
                            "repeated_segment_type": "line",
                            "leading_segment_type": None,
                            "trim_whitespace": False,
                        }
                    },
                },
            },
        ),
        201,
    )
    corpus_id = str(at(corpus, "corpus_id"))
    imported = _ok(
        client.post(
            f"/api/corpora/{corpus_id}/imports",
            headers=world.headers,
            json={
                "mode": "upsert",
                "expected_version": None,
                "segmentation": None,
                "documents": [{"key": "Parent text", "text": "A😀 echo echo", "metadata": {}}],
            },
        )
    )
    commit = str(at(imported, "version")).split("@")[1]
    listing = _ok(
        client.get(
            f"/api/corpora/{corpus_id}/versions/{commit}/documents",
            headers=world.headers,
        )
    )
    document = str(at(listing, "documents", 0, "reference"))
    return Seed(
        {"administrator": administrator(world)},
        {"document": f"/documents/{quote(document, safe='@')}"},
    )


if __name__ == "__main__":
    raise SystemExit(staged_in_process(stage))
