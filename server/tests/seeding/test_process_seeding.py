"""`dmw-seed-processes` against the real application over MongoDB (WP8b): the seed lands
in a new project as one merged change set with its item IDs and, for definitions, its exact
bytes; a second run changes nothing; a definition the server would rewrite is refused
before anything is merged; a seed without a corpus loads its `prepared/` layer as a second
change set (build plan M2-B4). Fictional seeds and people only."""

from __future__ import annotations

import json
import shutil
from typing import TYPE_CHECKING, Final
from unittest.mock import Mock, patch

import pygit2
import pytest

from dmw.api.routes.content.project_content.item_usage_bodies import ItemUsageBody
from dmw.kernel.json_forms import compact_json_text
from dmw.seeding import (
    DmwApiClient,
    HttpResponse,
    SeedingFailedError,
    read_process_seed,
    seed_processes,
)
from tests.seed.annual_reports_files import CHECKLIST_ITEM_ID, REPLACED_BY_PREPARED
from tests.seed.annual_reports_files import SEED_DIRECTORY as ANNUAL_REPORTS_DIRECTORY
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from pathlib import Path

    from fastapi.testclient import TestClient

    from dmw.seeding import ProcessSeed

PROJECT_NAME: Final = "Fictional demo"


def test_a_failed_library_load_stops_the_client_before_its_deadline() -> None:
    """Spec PI-2: failed raises at once with the server's reason, without a poll sleep."""
    transport = Mock()
    transport.send.return_value = HttpResponse(
        200, b'{"state":"failed","project_id":null,"reason":"A curator must review the load."}'
    )
    with (
        patch("dmw.seeding.api_client.time.sleep", side_effect=AssertionError("slept")),
        pytest.raises(SeedingFailedError, match="A curator must review the load"),
    ):
        DmwApiClient(transport).wait_for_dmw_library(seconds=0)


@pytest.mark.parametrize("installed", [False, True])
def test_a_loading_library_keeps_polling_until_installed_or_the_deadline(
    *, installed: bool
) -> None:
    """Spec PI-2: loading polls to installation, or reports the elapsed deadline."""
    transport = Mock()
    loading = HttpResponse(200, b'{"state":"loading","project_id":null,"reason":null}')
    transport.send.side_effect = [
        loading,
        HttpResponse(200, b'{"state":"installed","project_id":"fictional","reason":null}')
        if installed
        else loading,
    ]
    with (
        patch("dmw.seeding.api_client.time.monotonic", side_effect=[0, 0, 10]),
        patch("dmw.seeding.api_client.time.sleep"),
    ):
        api = DmwApiClient(transport)
        if installed:
            api.wait_for_dmw_library(seconds=10)
        else:
            with pytest.raises(SeedingFailedError, match="within 10 s"):
                api.wait_for_dmw_library(seconds=10)


def _seed(client: TestClient, seed: ProcessSeed) -> tuple[DmwApiClient, str]:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    report = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)
    return api, report.project_id


@pytest.mark.mongo_integration
def test_the_seed_lands_as_one_merged_change_set_and_a_second_run_changes_nothing(
    client: TestClient,
) -> None:
    seed = read_process_seed(SEED_DIRECTORY)
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)

    first = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)

    assert first.project_created
    assert first.items_added == len(seed.items)
    assert len(first.merged_change_set_ids) == 1
    assert first.corpus is not None
    assert first.corpus.corpus_changed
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
    assert {entry["kind_class"] for entry in library.json()["workflows"]} == {
        "https://w3id.org/hisqu/dmw/process#Workflow"
    }, "no seed Workflow has a purpose; each is named by its DMW class (P-19)"

    second = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)

    assert second.project_id == first.project_id
    assert not second.project_created
    assert second.curated_kinds_added == ()
    assert second.corpus is not None
    assert not second.corpus.corpus_changed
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
    workflow.write_text(compact_json_text(json.loads(workflow.read_bytes())), "utf-8")

    with pytest.raises(SeedingFailedError, match=r"improve-this-process\.json"):
        _seed(client, read_process_seed(copy))

    api = DmwApiClient(TestClientTransport(client))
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


@pytest.mark.mongo_integration
def test_a_seed_with_an_empty_corpus_loads_its_prepared_layer_as_a_second_change_set(
    client: TestClient,
) -> None:
    """Build plan M2-B4: the annual-reports seed creates its corpus empty (its documents
    come through "Ingest a report"); the user curates it as the project's creator
    (`creator_curates`), so the seed adds no curation. `prepared/` comes after `items/` and
    gives the starter's placeholders their prepared versions."""
    seed = read_process_seed(ANNUAL_REPORTS_DIRECTORY, with_prepared=True)
    starter, prepared = seed.layers
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)

    first = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)
    second = seed_processes(api, seed, project_name=PROJECT_NAME, user=user)

    assert first.corpus is not None
    assert first.corpus.corpus_changed
    assert first.curated_kinds_added == ()
    assert second.corpus is not None
    assert (second.corpus.corpus_id, second.corpus.corpus_changed) == (
        first.corpus.corpus_id,
        False,
    )
    items, prepared_report = first.layers
    assert (items.items_added, items.items_replaced) == (len(starter.items), 0)
    assert prepared_report.items_replaced == len(REPLACED_BY_PREPARED)
    assert prepared_report.items_added == len(prepared.items) - len(REPLACED_BY_PREPARED)
    assert len(first.merged_change_set_ids) == len(seed.layers)
    for item in prepared.items:
        reference = api.item_reference(first.project_id, str(item.file.item_id))
        if item.stored_as_written:
            assert reference == f"{item.file.item_id}@{item.blob}", item.path.name
    assert second.merged_change_set_ids == ()
    assert [layer.items_present for layer in second.layers] == [
        len(starter.items),
        len(prepared.items),
    ]
    usage = _checklist_usage(client, first.project_id)
    assert [
        version.made_by.change_set_id if version.made_by else None for version in usage.versions
    ] == list(reversed(first.merged_change_set_ids)), (
        "the prepared checklist, then the starter's placeholder, each from its seed layer"
    )
    reads = {(reader.kind.value, reader.name): reader.read.kind.value for reader in usage.read_by}
    assert reads[("step", "Draft the disclosure checklist")] == "selector"
    assert reads[("workflow", "Draft the disclosure checklist")] == "step"
    assert reads[("skill", "disclosure-checklist")] == "bundled"
    assert "skill" in reads.values(), "steps that offer the skill read the checklist through it"


def _checklist_usage(client: TestClient, project_id: str) -> ItemUsageBody:
    session = client.post(
        "/api/accounts/sessions",
        json={"email": CURATOR_EMAIL, "password": PASSWORD, "transport": "bearer"},
    ).json()
    usage = client.get(
        f"/api/projects/{project_id}/content/items/by-id/{CHECKLIST_ITEM_ID}/usage",
        headers={"Authorization": f"Bearer {session['session_token']}"},
    )
    assert usage.status_code == 200, usage.text
    return ItemUsageBody.model_validate_json(usage.content)


def test_a_seed_has_a_corpus_and_a_prepared_layer_only_if_it_holds_them(tmp_path: Path) -> None:
    with pytest.raises(SeedingFailedError, match="no prepared/ folder"):
        read_process_seed(SEED_DIRECTORY, with_prepared=True)
    copy = tmp_path / "items-only"
    shutil.copytree(SEED_DIRECTORY / "items", copy / "items")

    seed = read_process_seed(copy)

    assert seed.corpus is None
    assert seed.name == "items-only"
    assert [layer.name for layer in seed.layers] == ["items"]


def test_the_starter_alone_curates_what_the_demo_makes_live() -> None:
    """The MVP 2 demo loads the starter only and creates the model live, so its user must
    be able to merge the model's kinds too: the kinds of `prepared/` are curated even when
    that layer is not loaded (found rehearsing a fresh setup, 2026-10-19)."""
    starter_only = read_process_seed(ANNUAL_REPORTS_DIRECTORY)
    both = read_process_seed(ANNUAL_REPORTS_DIRECTORY, with_prepared=True)

    assert len(starter_only.layers) == 1
    assert starter_only.curated_kinds == both.curated_kinds
    assert {kind.value for kind in starter_only.curated_kinds} >= {
        "ontology_module",
        "shapes",
        "competency_question",
        "few_shot_example",
        "label_list",
        "artifact",
        "step",
        "workflow",
        "capability_overrides",
    }
    assert {item.kind for item in starter_only.items} < starter_only.curated_kinds
