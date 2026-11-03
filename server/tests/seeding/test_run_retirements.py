"""Spec (decision 4A, the orchestrator's option 2 of 2 Nov): a seed names the recordings it
retired (`retired_runs`); its next load asks the project, through the API, to remove the Runs
imported from them, and reports what it did. A Run a person built on stays. Loading a seed
that retires nothing asks nothing.

A fictional seed and a fictional Run in a disposable MongoDB, through the in-process API."""

from __future__ import annotations

from dataclasses import replace
from typing import TYPE_CHECKING

import pytest

from dmw.seeding import DmwApiClient, SeedingFailedError, read_process_seed, seed_processes
from dmw.seeding.command import _report_text
from dmw.seeding.document_versions import documents_of, load_documents
from dmw.seeding.retired_runs import RetiredRun, RunsRetiredReport
from dmw.seeding.saved_run_seeding import seed_saved_runs
from dmw.seeding.saved_runs import SavedRun, export_saved_run
from tests.seed.seed_files import SEED_DIRECTORY
from tests.seeding.in_process import CURATOR_EMAIL, PASSWORD, TestClientTransport

if TYPE_CHECKING:
    from fastapi.testclient import TestClient

    from dmw.seeding import ProcessSeed, SeedReport

PROJECT = "Fictional retirements"
NOTHING_ADDED = dict.fromkeys(
    (
        "forks",
        "added_entries",
        "memories",
        "pins",
        "references",
        "discussions",
        "knowledge_data",
    ),
    0,
)


def _example(api: DmwApiClient, seeded: SeedReport, key: str) -> tuple[SavedRun, str]:
    """A fictional Run recorded on this server and imported back as a saved example."""
    assert seeded.corpus is not None
    corpus_id, commit = seeded.corpus.corpus_version.split("@")
    page = api.json("GET", f"/corpora/{corpus_id}/versions/{commit}/documents")
    assert isinstance(page, dict)
    assert isinstance(page["documents"], list)
    first = page["documents"][0]
    assert isinstance(first, dict)
    started = api.json(
        "POST",
        f"/projects/{seeded.project_id}/threads",
        json_body={
            "title": f"Read a fictional entry ({key})",
            "workflow": None,
            "bindings": {
                "content_version": api.project_content(seeded.project_id).latest_version,
                "corpus_version": seeded.corpus.corpus_version,
                "subject": first["reference"],
            },
            "settings": None,
            "client_request_id": key,
        },
    )
    assert isinstance(started, dict)
    run = export_saved_run(api, str(started["thread_id"]))
    loaded = load_documents(api, seeded.corpus.corpus_version, documents_of(run.thread))
    (imported,) = seed_saved_runs(api, seeded.project_id, (run,), loaded=loaded)
    assert imported.thread_id is not None
    return run, imported.thread_id


def _retiring(seed: ProcessSeed, *runs: SavedRun) -> ProcessSeed:
    return replace(
        seed,
        retired_runs=tuple(
            RetiredRun(
                recorded_at=run.provenance.recorded_at,
                model=run.provenance.model,
                connector_version=run.provenance.connector_version,
            )
            for run in runs
        ),
    )


@pytest.mark.mongo_integration
def test_a_seed_load_retires_the_imported_runs_nobody_built_on(client: TestClient) -> None:
    api = DmwApiClient(TestClientTransport(client))
    user = api.log_in(CURATOR_EMAIL, PASSWORD)
    seed = read_process_seed(SEED_DIRECTORY)
    seeded = seed_processes(api, seed, project_name=PROJECT, user=user)
    assert seeded.runs_retired is None, "a seed that retires nothing asks nothing"
    plain, plain_thread = _example(api, seeded, "plain")
    noted, noted_thread = _example(api, seeded, "noted")
    api.json(
        "POST",
        f"/threads/{noted_thread}/messages",
        json_body={"text": "A fictional note.", "mentions": [], "client_message_id": "note"},
    )

    report = seed_processes(api, _retiring(seed, plain, noted), project_name=PROJECT, user=user)

    retired = report.runs_retired
    assert retired is not None
    added = retired.built_on["added_entries"]
    assert added >= 1, "the note, and whatever it set off"
    assert retired == RunsRetiredReport(
        retired=1, kept=1, built_on=NOTHING_ADDED | {"added_entries": added}
    )
    with pytest.raises(SeedingFailedError) as gone:
        api.json("GET", f"/threads/{plain_thread}")
    assert "failed with 404" in str(gone.value)
    assert isinstance(api.json("GET", f"/threads/{noted_thread}"), dict)
    assert f"Retired Runs: 1 removed, 1 kept as people built on them, {added} added_entries" in (
        _report_text(PROJECT, report)
    )
