"""`dmw-seed-processes` against the real application over MongoDB (WP8b): the seed lands
in a new project as one merged change set with its item IDs and, for definitions, its exact
bytes; a second run changes nothing; a definition the server would rewrite is refused
before anything is merged. Fictional seed and people only."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING, Final

import pygit2
import pytest
from fastapi.testclient import TestClient

from dmw.api.application import create_app
from dmw.seeding import (
    DmwApiClient,
    HttpRequest,
    HttpResponse,
    SeedingFailedError,
    read_process_seed,
    seed_processes,
)
from tests.content.mongo_support import (
    SEEDING_TEST_DATABASE_PREFIX,
    SETUP_TOKEN,
    drop_test_database,
    mongo_test_settings,
)
from tests.seed.seed_files import SEED_DIRECTORY

if TYPE_CHECKING:
    from collections.abc import Iterator
    from pathlib import Path

    from dmw.seeding import ProcessSeed

CURATOR_EMAIL: Final = "ada.fictional@example.invalid"
PASSWORD: Final = "correct horse battery staple"  # noqa: S105 - fictional
PROJECT_NAME: Final = "Fictional demo"


class _TestClientTransport:
    """The seed client's transport over the in-process application."""

    def __init__(self, client: TestClient) -> None:
        self._client = client

    def send(self, request: HttpRequest) -> HttpResponse:
        headers = {}
        if request.content_type is not None:
            headers["Content-Type"] = request.content_type
        if request.bearer_token is not None:
            headers["Authorization"] = f"Bearer {request.bearer_token}"
        response = self._client.request(
            request.method,
            request.path,
            params=dict(request.query),
            content=request.body,
            headers=headers,
        )
        return HttpResponse(status=response.status_code, body=response.content)


@pytest.fixture
def client(tmp_path: Path) -> Iterator[TestClient]:
    settings = mongo_test_settings(tmp_path, database_prefix=SEEDING_TEST_DATABASE_PREFIX)
    try:
        with TestClient(create_app(settings)) as test_client:
            created = test_client.post(
                "/api/accounts/first-administrator",
                json={
                    "setup_token": SETUP_TOKEN,
                    "email": CURATOR_EMAIL,
                    "password": PASSWORD,
                    "display_name": "Ada Fictional",
                },
            )
            assert created.status_code == 201, created.text
            yield test_client
    finally:
        drop_test_database(settings)


def _seed(client: TestClient, seed: ProcessSeed) -> tuple[DmwApiClient, str]:
    api = DmwApiClient(_TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    report = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)
    return api, report.project_id


@pytest.mark.mongo_integration
def test_the_seed_lands_as_one_merged_change_set_and_a_second_run_changes_nothing(
    client: TestClient,
) -> None:
    seed = read_process_seed(SEED_DIRECTORY)
    api = DmwApiClient(_TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)

    first = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)

    assert first.project_created
    assert first.items_added == len(seed.items)
    assert len(first.merged_change_set_ids) == 1
    assert first.corpus_changed
    for item in seed.items:
        reference = api.item_reference(first.project_id, str(item.file.item_id))
        assert reference is not None
        if item.stored_as_written:
            assert reference == f"{item.file.item_id}@{pygit2.hash(item.path.read_bytes())}"
    session = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    ).json()
    library = client.get(
        f"/api/projects/{first.project_id}/content/workflows",
        headers={"Authorization": f"Bearer {session['session_token']}"},
    )
    assert library.status_code == 200, library.text
    assert len(library.json()["workflows"]) == len(list(SEED_DIRECTORY.glob("items/workflows/*")))

    second = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)

    assert second.project_id == first.project_id
    assert not second.project_created
    assert second.curated_kinds_added == ()
    assert not second.corpus_changed
    assert (second.items_added, second.items_present) == (0, len(seed.items))
    assert second.merged_change_set_ids == ()


@pytest.mark.mongo_integration
def test_a_definition_the_server_would_rewrite_is_refused_before_merging(
    client: TestClient, tmp_path: Path
) -> None:
    copy = tmp_path / "seed"
    shutil.copytree(SEED_DIRECTORY / "items", copy / "items")
    shutil.copytree(SEED_DIRECTORY / "corpus", copy / "corpus")
    workflow = copy / "items" / "workflows" / "improve-this-process.json"
    workflow.write_text(json.dumps(json.loads(workflow.read_bytes()), indent=4), "utf-8")

    with pytest.raises(SeedingFailedError, match=r"improve-this-process\.json"):
        _seed(client, read_process_seed(copy))

    api = DmwApiClient(_TestClientTransport(client))
    api.log_in(CURATOR_EMAIL, PASSWORD)
    (project,) = api.projects()
    (change_set,) = api.change_sets(project.id, state="open")
    assert api.item_reference(project.id, "01a153ae-35c1-736a-b530-cd87165cf9ec") is None
    assert change_set.state == "open"


def test_a_file_in_the_wrong_folder_names_itself(tmp_path: Path) -> None:
    copy = tmp_path / "seed"
    shutil.copytree(SEED_DIRECTORY / "items", copy / "items")
    shutil.copytree(SEED_DIRECTORY / "corpus", copy / "corpus")
    shutil.move(copy / "items" / "steps" / "annotate.json", copy / "items" / "prompts")

    with pytest.raises(SeedingFailedError, match=r"annotate\.json holds a step, not a prompt"):
        read_process_seed(copy)
