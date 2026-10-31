"""The Sources page's commit dates come from the exact fictional source commits."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Final

import pytest

from dmw.content.public.git_host import MirrorIn
from dmw.kernel.ids import CollectionId
from dmw.kernel.refs import GitObjectId
from tests.content.fictional_corpora import REGISTER_SEGMENTATION
from tests.source_control.live_git import commit_file, live_server, new_local_repository

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = pytest.mark.mongo_integration
FIRST_COMMIT: Final = datetime(2020, 1, 2, 3, 4, 5, tzinfo=UTC)
REVISED_COMMIT: Final = datetime(2021, 2, 3, 4, 5, 6, tzinfo=UTC)


def test_connection_status_dates_are_exact_and_reads_do_not_request_updates(tmp_path: Path) -> None:
    with live_server(tmp_path, "\n[content.hosting]\nallow_local_mirrors = true\n") as live:
        source = live.create_source()
        repository = new_local_repository(tmp_path / "upstream")
        a = commit_file(
            repository, "register.txt", b"Fabelbach, first entry.", committed_at=FIRST_COMMIT
        )
        source_id = CollectionId.parse(source)

        async def fetch() -> None:
            await live.resources.content.hosting.configure_mirror(
                source_id, MirrorIn(str(repository), ("main",), None)
            )
            await live.resources.content.hosting.fetch_mirror(source_id)

        live.run_on_server(fetch)
        corpus = live.api.post(
            f"/api/projects/{live.project_id}/corpora",
            headers=live.administrator,
            json={
                "name": "Fictional register",
                "segmentation": REGISTER_SEGMENTATION.model_dump(mode="json"),
            },
        )
        assert corpus.status_code == 201, corpus.text
        created = live.api.post(
            f"/api/sources/{source}/connections",
            headers=live.administrator,
            json={
                "corpus_id": corpus.json()["corpus_id"],
                "policy": "on_demand",
                "workflow": "01a15e50-0000-7000-8000-000000000009@" + "a" * 40,
            },
        )
        assert created.status_code == 201, created.text

        async def imported() -> None:
            await live.resources.content.source_connections.imported(
                source_id, created.json()["connection_id"], GitObjectId.parse(a)
            )

        live.run_on_server(imported)
        b = commit_file(
            repository, "register.txt", b"Fabelbach, revised entry.", committed_at=REVISED_COMMIT
        )
        live.run_on_server(fetch)
        path = f"/api/sources/{source}/connections"
        assert live.api.get(path).status_code == 401
        response = live.api.get(path, headers=live.administrator)
        assert response.status_code == 200, response.text
        (status,) = response.json()
        assert (status["upstream"], status["imported"]) == (b, a)
        assert datetime.fromisoformat(status["upstream_at"]) == REVISED_COMMIT
        assert datetime.fromisoformat(status["imported_at"]) == FIRST_COMMIT
        assert status["requests"] == []
        assert status["state"] == "update_available"
